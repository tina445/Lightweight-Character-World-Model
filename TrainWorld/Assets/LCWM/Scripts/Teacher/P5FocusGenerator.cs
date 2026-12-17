// LCWM P5-U4 — Focused data augmentation generator (separate mode compatible with TeacherScene/TeacherController/StateRecorder/CmuRoom).
// Preserves ActionSequenceGenerator, CmuRoom, TeacherController, StateRecorder, SampleScene, and U3 untouched.
// Atomic group staging: multi-member prefix-fork groups commit to data/raw/p5_focus_v1/ only after ALL members pass
// collision, zero-rejected-input, occupancy-delay, clearance, and drift checks.
// Limitation: TeacherController has no physical wall/furniture collision response; obstacle_stop episodes teach
// collision-free approach, deceleration, stopping, and optional turn-away near walls/furniture.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using UnityEditor;
using UnityEngine;

namespace LCWM
{
    [DefaultExecutionOrder(-110)]
    public class P5FocusGenerator : MonoBehaviour
    {
        const int MaxGroupAttempts = 2000; // 80 -> 400 -> 2000 (2026-12-18): grp_chair_tr_011 exhausted 80, grp_obs_tr_009 (wall_decel_turn, ~1/250 accept) exhausted 400. Deterministic per-group RNG: accepted groups unaffected
        const float WalkSpeedMps = 0.951f;
        const float RunSpeedMps = 3.036f;

        public bool Finished { get; private set; }
        public string StatusMessage { get; private set; } = "";
        public int CompletedEpisodes => _completedRows.Count;
        public int TotalPlannedEpisodes { get; private set; }

        bool _pilot;
        string _batch;
        string _stageBatch;
        string _repoRoot;
        string _rawOutDir;
        string _reportDir;
        string _stageRawDir;
        string _stageRefDir;

        TeacherController _t;
        StateRecorder _rec;
        Transform _chair;
        Transform _table;
        CmuRoom _room;
        MeshRenderer[] _decorRenderers;
        Bounds _localChair;

        List<P5FocusSpec.GroupPlanSpec> _groups;
        int _groupIdx;
        int _memberIdx;
        int _attempt;
        System.Random _groupRng;

        // Current group shared state (locked across all members of the group)
        P5FocusSpec.LayoutRecord _curLayout;
        Vector3 _groupStartPos;
        float _groupStartYaw;
        List<ActionData> _groupPrefix = new List<ActionData>();
        List<List<ActionData>> _groupPlans = new List<List<ActionData>>();
        List<StagedMember> _stagedMembers = new List<StagedMember>();

        // Current episode runtime state & QC trackers
        P5FocusSpec.EpisodePlanSpec _curSpec;
        List<ActionData> _curPlan;
        int _step;
        float _minClearanceM;
        int _sitAccepted;
        int _standAccepted;
        int _occupiedSteps;
        int _rejectedActionSteps;
        int _curIdleRun;
        int _maxIdleRun;
        bool _hasIdleRef;
        Vector3 _idleRefPos;
        float _maxIdleDriftM;
        bool _hasSeatedRef;
        Vector3 _seatedRefPos;
        float _maxSeatedDriftM;
        int _pendingSitAt = -1;
        int _pendingStandAt = -1;
        int _lastSitAt = -1;
        int _prevOccupied;
        readonly List<int> _sitToStandDeltas = new List<int>();
        readonly List<int> _observedSitDelays = new List<int>();
        readonly List<int> _observedStandDelays = new List<int>();

        // Persistent manifest & layouts
        readonly List<P5FocusSpec.ManifestRow> _completedRows = new List<P5FocusSpec.ManifestRow>();
        readonly Dictionary<string, P5FocusSpec.LayoutRecord> _completedLayouts = new Dictionary<string, P5FocusSpec.LayoutRecord>(StringComparer.Ordinal);
        readonly HashSet<int> _completedSeeds = new HashSet<int>();
        readonly List<string> _rejectionLog = new List<string>();

        sealed class StagedMember
        {
            public P5FocusSpec.ManifestRow row;
            public string stagedJsonPath;
            public string stagedRefPath;
        }

        public static P5FocusGenerator Launch(bool pilot)
        {
            var runner = FindFirstObjectByType<EpisodeRunner>();
            if (!Application.isPlaying || !runner || runner.gameObject.scene.name != "TeacherScene" ||
                runner.recorder.IsRecording || FindFirstObjectByType<ActionSequenceGenerator>() ||
                FindFirstObjectByType<P5FocusGenerator>())
                throw new InvalidOperationException("P5FocusGenerator requires idle TeacherScene Play mode with no other generator active.");

            var g = runner.gameObject.AddComponent<P5FocusGenerator>();
            g._pilot = pilot;
            g._batch = pilot ? P5FocusSpec.PilotBatchName : P5FocusSpec.BatchName;
            g._stageBatch = g._batch + "_stage";
            g._repoRoot = Path.GetFullPath(Path.Combine(Application.dataPath, "../.."));
            g._reportDir = Path.Combine(g._repoRoot, "results", "roundtrip", g._batch);
            g._rawOutDir = pilot
                ? Path.Combine(g._reportDir, "raw")
                : Path.Combine(g._repoRoot, "data", "raw", g._batch);
            g._stageRawDir = Path.Combine(g._repoRoot, "results", "roundtrip", g._stageBatch, "raw");
            g._stageRefDir = Path.Combine(g._repoRoot, "results", "roundtrip", g._stageBatch);
            g._t = runner.teacher;
            g._rec = runner.recorder;
            g._chair = runner.chairRoot;
            return g;
        }

        void Start()
        {
            enabled = false;
            try
            {
                Directory.CreateDirectory(_reportDir);
                Directory.CreateDirectory(_rawOutDir);
                CleanStageDir();

                _groups = P5FocusSpec.BuildSchedule(_pilot);
                TotalPlannedEpisodes = _groups.Sum(g => g.members.Count);

                LoadResumeState();

                // Verify TeacherController seat support / obstacle controls (same isolation check as P1-T7/P2)
                RunIsolatedSeatControls();

                // Measure local chair footprint at origin
                _chair.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                Physics.SyncTransforms();
                _localChair = Footprint(_chair);

                // Instantiate Table1 (scale 0.78) and CmuRoom (exact same indoor studio as P2)
                var tablePrefab = AssetDatabase.LoadAssetAtPath<GameObject>(P5FocusSpec.TablePrefabPath);
                if (tablePrefab == null) throw new FileNotFoundException("Missing Table1 prefab: " + P5FocusSpec.TablePrefabPath);
                _table = Instantiate(tablePrefab).transform;
                _table.localScale *= P5FocusSpec.TableScaleFactor;
                _room = CmuRoom.Build(_chair, _table);
                _decorRenderers = P5FocusSpec.DecorNames
                    .Select(n => _room.transform.Find(n)?.GetComponent<MeshRenderer>())
                    .ToArray();
                if (_decorRenderers.Any(r => r == null))
                    throw new InvalidOperationException("Failed to locate all 7 CmuRoom decor MeshRenderers.");
                VerifyCmuRoomSensorBounds();

                Time.captureDeltaTime = 1f / 30f;

                _groupIdx = 0;
                AdvanceToNextIncompleteGroup();
            }
            catch (Exception ex)
            {
                StatusMessage = "ERROR: " + ex.Message;
                Finished = true;
                Debug.LogError("[LCWM-U4] Startup failed: " + ex);
            }
        }

        void VerifyCmuRoomSensorBounds()
        {
            var interior = _room.transform.Find("Interior");
            var floorMr = interior != null ? interior.Find("Plane001")?.GetComponent<MeshRenderer>() : null;
            var sillMr = interior != null ? interior.Find("Box065")?.GetComponent<MeshRenderer>() : null;
            if (floorMr == null || sillMr == null)
                throw new InvalidOperationException("Missing CmuRoom Interior Plane001 or Box065.");
            float minX = floorMr.bounds.min.x + P5FocusSpec.WallInsetM;
            float minZ = floorMr.bounds.min.z + P5FocusSpec.WallInsetM;
            float maxX = Mathf.Min(floorMr.bounds.max.x - P5FocusSpec.WallInsetM, sillMr.bounds.min.x);
            float maxZ = floorMr.bounds.max.z - P5FocusSpec.WallInsetM;
            float err = Mathf.Max(
                Mathf.Max(Mathf.Abs(minX - P5FocusSpec.RoomMinX), Mathf.Abs(minZ - P5FocusSpec.RoomMinZ)),
                Mathf.Max(Mathf.Abs(maxX - P5FocusSpec.RoomMaxX), Mathf.Abs(maxZ - P5FocusSpec.RoomMaxZ)));
            if (err > 1e-4f)
                throw new InvalidOperationException($"CmuRoom sensor bounds mismatch: err={err:F6}m");
        }

        void LoadResumeState()
        {
            string manifestPath = Path.Combine(_rawOutDir, "manifest.jsonl");
            string layoutsPath = Path.Combine(_rawOutDir, "layouts.json");
            if (!File.Exists(manifestPath)) return;

            var lines = File.ReadAllLines(manifestPath, Encoding.UTF8);
            foreach (var rawLine in lines)
            {
                string line = rawLine.Trim();
                if (string.IsNullOrEmpty(line)) continue;
                var parsed = ParseMinimalManifestRow(line);
                string epPath = Path.Combine(_rawOutDir, parsed.file);
                if (!File.Exists(epPath))
                    throw new IOException("Resume check failed: missing file " + epPath);
                string actualSha = HashFile(epPath);
                if (!string.Equals(actualSha, parsed.sha256, StringComparison.OrdinalIgnoreCase))
                    throw new IOException("Resume check failed: sha256 mismatch for " + parsed.file);
                _completedRows.Add(parsed);
                _completedSeeds.Add(parsed.seed);
            }

            if (File.Exists(layoutsPath))
            {
                // Keep existing layout entries via lightweight parser so resumed runs preserve prior layouts
                foreach (var kv in ParseLayoutsFile(layoutsPath))
                    _completedLayouts[kv.Key] = kv.Value;
            }
            Debug.Log($"[LCWM-U4] Resumed {_completedRows.Count}/{TotalPlannedEpisodes} existing episodes in {_rawOutDir}");
        }

        void RunIsolatedSeatControls()
        {
            var a = _t.sitAnchor;
            var target = TargetSitStartPos();
            _t.transform.SetPositionAndRotation(target + a.forward * 0.55f, Quaternion.Euler(0f, a.eulerAngles.y - _t.seatFacingYaw, 0f));
            var seat = _chair.GetComponentInChildren<Collider>();
            var block = new GameObject("U4Block").AddComponent<BoxCollider>();
            block.size = Vector3.one * 0.08f;
            block.transform.position = target + a.forward * 0.27f + Vector3.up * 0.55f;
            var csv = new List<string> { "case,accepted,distance_m,angle_deg,front_m,reason" };
            try
            {
                foreach (var expected in new[] { "ok", "no_seat_support", "obstacle:U4Block" })
                {
                    seat.enabled = expected != "no_seat_support";
                    block.enabled = expected.StartsWith("obstacle", StringComparison.Ordinal);
                    Physics.SyncTransforms();
                    bool ok = _t.SitAllowedDetailed(out float d, out float angle, out string why);
                    float front = Vector3.Dot(_t.transform.position - a.position, a.forward);
                    csv.Add(FormattableString.Invariant($"{expected},{ok},{d},{angle},{front},{why}"));
                    if (why != expected || ok != (expected == "ok") || front < 0f)
                        throw new InvalidOperationException("Isolated seat control failed: expected=" + expected + " got=" + why);
                }
                File.WriteAllLines(Path.Combine(_reportDir, "isolated_controls.csv"), csv, new UTF8Encoding(false));
            }
            finally
            {
                seat.enabled = true;
                block.enabled = false;
                Destroy(block.gameObject);
            }
        }

        void AdvanceToNextIncompleteGroup()
        {
            while (_groupIdx < _groups.Count)
            {
                var grp = _groups[_groupIdx];
                bool allDone = grp.members.All(m => _completedSeeds.Contains(m.seed));
                if (allDone)
                {
                    _groupIdx++;
                    continue;
                }
                bool anyDone = grp.members.Any(m => _completedSeeds.Contains(m.seed));
                if (anyDone)
                    throw new IOException($"Partial group detected on resume: {grp.groupId}. Clean incomplete group before resuming.");

                _attempt = 0;
                _groupRng = new System.Random(grp.groupSeed);
                StartGroupAttempt();
                return;
            }

            // All groups complete!
            FinalizeBatch();
        }

        void StartGroupAttempt()
        {
            enabled = false;
            CleanStagedMembers();
            var grp = _groups[_groupIdx];

            while (true)
            {
                _attempt++;
                if (_attempt > MaxGroupAttempts)
                {
                    SaveRejectionLog();
                    StatusMessage = $"FAILED: Retry limit ({MaxGroupAttempts}) exceeded for group {grp.groupId}";
                    Finished = true;
                    Debug.LogError("[LCWM-U4] " + StatusMessage);
                    return;
                }

                string placeErr = BuildGroupLayoutAndPlans(grp);
                if (placeErr == null) break;
                _rejectionLog.Add($"{grp.groupId},attempt={_attempt},place:{placeErr}");
            }

            _memberIdx = 0;
            StartCurrentMember();
        }

        void StartCurrentMember()
        {
            enabled = false;
            var grp = _groups[_groupIdx];
            _curSpec = grp.members[_memberIdx];
            _curPlan = _groupPlans[_memberIdx];

            // Reset trackers
            _step = 0;
            _minClearanceM = float.PositiveInfinity;
            _sitAccepted = 0;
            _standAccepted = 0;
            _occupiedSteps = 0;
            _rejectedActionSteps = 0;
            _curIdleRun = 0;
            _maxIdleRun = 0;
            _hasIdleRef = false;
            _maxIdleDriftM = 0f;
            _hasSeatedRef = false;
            _maxSeatedDriftM = 0f;
            _pendingSitAt = -1;
            _pendingStandAt = -1;
            _lastSitAt = -1;
            _prevOccupied = 0;
            _sitToStandDeltas.Clear();
            _observedSitDelays.Clear();
            _observedStandDelays.Clear();

            // Place static furniture & chair (identical across all members of this group)
            ApplyLayoutToScene(_curLayout);
            _t.chairEnabled = true;
            _t.ResetEpisode(_groupStartPos, _groupStartYaw, _chair, _curLayout.chairPos, _curLayout.chairYawDeg);
            Physics.SyncTransforms();

            string epId = _batch + "_" + _curSpec.seed;
            _rec.Begin(epId, "seeded", $"{_curSpec.scenario}:{_curSpec.subMode}", _curSpec.seed);
            enabled = true;
        }

        void Update()
        {
            // First frame after ResetEpisode records states[0] in LateUpdate before any input is applied.
            if (_rec.StateCount == 0) return;

            Vector3 pos = _t.transform.position;
            Vector2 posXZ = new Vector2(pos.x, pos.z);

            // 1. Validate previous step's accepted vs raw action (ZERO rejected inputs allowed!)
            if (_step > 0)
            {
                var raw = _curPlan[_step - 1];
                var acc = _t.LastAcceptedAction;
                if (!ActionsEqual(raw, acc))
                {
                    _rejectedActionSteps++;
                    RejectCurrentGroup($"action_rejected@{_step - 1}({_curSpec.scenario})");
                    return;
                }
                if (acc.sit)
                {
                    _sitAccepted++;
                    _pendingSitAt = _step - 1;
                    _lastSitAt = _step - 1;
                }
                if (acc.stand)
                {
                    _standAccepted++;
                    _pendingStandAt = _step - 1;
                    if (_lastSitAt >= 0) _sitToStandDeltas.Add((_step - 1) - _lastSitAt);
                }

                int curOcc = _t.ChairOccupied ? 1 : 0;
                if (curOcc == 1) _occupiedSteps++;
                int diff = curOcc - _prevOccupied;
                if (diff > 0)
                {
                    if (_pendingSitAt < 0)
                    {
                        RejectCurrentGroup($"spontaneous_occupy@{_step}");
                        return;
                    }
                    int delay = _step - _pendingSitAt;
                    _observedSitDelays.Add(delay);
                    _pendingSitAt = -1;
                    if (delay != 27)
                    {
                        RejectCurrentGroup($"sit_delay_{delay}@{_step}");
                        return;
                    }
                }
                else if (diff < 0)
                {
                    if (_pendingStandAt < 0)
                    {
                        RejectCurrentGroup($"spontaneous_release@{_step}");
                        return;
                    }
                    int delay = _step - _pendingStandAt;
                    _observedStandDelays.Add(delay);
                    _pendingStandAt = -1;
                    if (delay != 11)
                    {
                        RejectCurrentGroup($"stand_delay_{delay}@{_step}");
                        return;
                    }
                }
                _prevOccupied = curOcc;
            }

            // 2. Collision & clearance tracking
            bool inSeatContact = _t.CurrentPhase != TeacherController.Phase.Locomotion || _t.Animator.IsInTransition(0);
            float clear = P5FocusSpec.MinClearanceToLayout(posXZ, _curLayout, out string hitName);
            if (clear < _minClearanceM) _minClearanceM = clear;
            if (clear < P5FocusSpec.RootClearanceM)
            {
                RejectCurrentGroup($"collision:{hitName}({clear:F3}m)@{_step}");
                return;
            }
            if (!inSeatContact)
            {
                var localRoot = new Bounds(_chair.InverseTransformPoint(pos), new Vector3(0.24f, 2f, 0.24f));
                if (localRoot.Intersects(_localChair))
                {
                    RejectCurrentGroup($"collision:chair@{_step}");
                    return;
                }
            }

            // 3. Idle run & drift tracking
            if (_step > 0)
            {
                var acc = _t.LastAcceptedAction;
                bool isPureIdle = acc.moveForward <= 0f && !acc.sit && !acc.stand &&
                                  _t.CurrentPhase == TeacherController.Phase.Locomotion && !_t.Animator.IsInTransition(0);
                if (isPureIdle)
                {
                    _curIdleRun++;
                    if (_curIdleRun > _maxIdleRun) _maxIdleRun = _curIdleRun;
                    // Measure drift after 12 frames of velocity settling
                    if (_curIdleRun == 12)
                    {
                        _hasIdleRef = true;
                        _idleRefPos = pos;
                    }
                    else if (_curIdleRun > 12 && _hasIdleRef)
                    {
                        float d = Vector2.Distance(new Vector2(pos.x, pos.z), new Vector2(_idleRefPos.x, _idleRefPos.z));
                        if (d > _maxIdleDriftM) _maxIdleDriftM = d;
                    }
                }
                else
                {
                    _curIdleRun = 0;
                    _hasIdleRef = false;
                }

                if (_t.CurrentPhase == TeacherController.Phase.Seated && !_t.Animator.IsInTransition(0))
                {
                    if (!_hasSeatedRef)
                    {
                        _hasSeatedRef = true;
                        _seatedRefPos = pos;
                    }
                    else
                    {
                        float d = Vector2.Distance(new Vector2(pos.x, pos.z), new Vector2(_seatedRefPos.x, _seatedRefPos.z));
                        if (d > _maxSeatedDriftM) _maxSeatedDriftM = d;
                    }
                }
                else
                {
                    _hasSeatedRef = false;
                }
            }

            // 4. Pre-apply gate verification for next action
            if (_step < _curPlan.Count)
            {
                var nextAct = _curPlan[_step];
                if (nextAct.sit)
                {
                    if (_t.CurrentPhase != TeacherController.Phase.Locomotion ||
                        !_t.SitAllowedDetailed(out _, out _, out string gateWhy))
                    {
                        RejectCurrentGroup($"sit_gate:{(_t.CurrentPhase != TeacherController.Phase.Locomotion ? _t.CurrentPhase.ToString() : "blocked")}@{_step}");
                        return;
                    }
                }
                if (nextAct.stand)
                {
                    if (_t.CurrentPhase != TeacherController.Phase.Seated || !_t.ChairOccupied)
                    {
                        RejectCurrentGroup($"stand_gate:{_t.CurrentPhase}_occ{_t.ChairOccupied}@{_step}");
                        return;
                    }
                }
                _t.Apply(nextAct);
                _step++;
                return;
            }

            // 5. End-of-episode scenario-specific QC checks
            enabled = false;
            string epQcErr = ValidateEpisodeQc();
            if (epQcErr != null)
            {
                RejectCurrentGroup(epQcErr);
                return;
            }

            // Stage recording (diagnostic=true writes to results/roundtrip/<stageBatch>/raw/<ep>.json)
            string epId = _batch + "_" + _curSpec.seed;
            string stagedJson = _rec.End(ActionSemantics.Json(_t), _stageBatch, diagnostic: true);
            string stagedRef = Path.Combine(_stageRefDir, epId + "_teacher_ref.txt");
            string sha = HashFile(stagedJson);

            var row = new P5FocusSpec.ManifestRow
            {
                seed = _curSpec.seed,
                split = _curSpec.split,
                groupId = _curSpec.groupId,
                scenario = _curSpec.scenario,
                file = epId + ".json",
                layoutId = _curSpec.layoutId,
                episodeId = epId,
                subMode = _curSpec.subMode,
                states = _rec.StateCount,
                actions = _curPlan.Count,
                sha256 = sha,
                attempt = _attempt,
                chairEnabled = _t.chairEnabled,
                sitAccepted = _sitAccepted,
                standAccepted = _standAccepted,
                sitToStandDeltas = new List<int>(_sitToStandDeltas),
                occupiedSteps = _occupiedSteps,
                maxIdleRun = _maxIdleRun,
                minObstacleClearanceM = _minClearanceM,
                maxIdleDriftM = _maxIdleDriftM,
                maxSeatedDriftM = _maxSeatedDriftM,
                rejectedActionSteps = _rejectedActionSteps
            };

            _stagedMembers.Add(new StagedMember
            {
                row = row,
                stagedJsonPath = stagedJson,
                stagedRefPath = stagedRef
            });

            _memberIdx++;
            if (_memberIdx < _groups[_groupIdx].members.Count)
            {
                StartCurrentMember();
                return;
            }

            // All members of this group succeeded! Commit group atomically.
            CommitCurrentGroup();
            _groupIdx++;
            AdvanceToNextIncompleteGroup();
        }

        string ValidateEpisodeQc()
        {
            if (_rejectedActionSteps > 0) return "rejected_actions_" + _rejectedActionSteps;
            if (_pendingSitAt >= 0 || _pendingStandAt >= 0) return "unclosed_seat_transition";

            switch (_curSpec.scenario)
            {
                case P5FocusSpec.ScenLongIdle:
                    if (_sitAccepted != 0 || _standAccepted != 0 || _occupiedSteps != 0) return "long_idle_unexpected_seat";
                    if (_maxIdleRun < _curSpec.targetIdleSteps) return $"long_idle_short({_maxIdleRun}<{_curSpec.targetIdleSteps})";
                    if (_maxIdleDriftM > 0.05f) return $"long_idle_drift({_maxIdleDriftM:F4}m)";
                    break;
                case P5FocusSpec.ScenChairFrontNoSit:
                    if (_sitAccepted != 0 || _standAccepted != 0 || _occupiedSteps != 0) return "no_sit_unexpected_seat";
                    if (_maxIdleRun < 55) return $"no_sit_short_idle({_maxIdleRun})";
                    break;
                case P5FocusSpec.ScenSitEarlyStand:
                    if (_sitAccepted != 1 || _standAccepted != 1) return $"sit_early_counts({_sitAccepted}/{_standAccepted})";
                    if (_sitToStandDeltas.Count != 1 || _sitToStandDeltas[0] < 53 || _sitToStandDeltas[0] > 60)
                        return "sit_early_delta_oob";
                    if (_maxSeatedDriftM > 0.03f) return $"sit_early_drift({_maxSeatedDriftM:F4}m)";
                    break;
                case P5FocusSpec.ScenSitVariedLong:
                    if (_sitAccepted != 1 || _standAccepted != 1) return $"sit_long_counts({_sitAccepted}/{_standAccepted})";
                    if (_sitToStandDeltas.Count != 1 || _sitToStandDeltas[0] < 61 || _sitToStandDeltas[0] > 180)
                        return "sit_long_delta_oob";
                    if (_maxSeatedDriftM > 0.03f) return $"sit_long_drift({_maxSeatedDriftM:F4}m)";
                    break;
                case P5FocusSpec.ScenSitRepeat:
                    if (_sitAccepted != 2 || _standAccepted != 2) return $"sit_repeat_counts({_sitAccepted}/{_standAccepted})";
                    if (_sitToStandDeltas.Count != 2) return "sit_repeat_deltas_missing";
                    if (_maxSeatedDriftM > 0.03f) return $"sit_repeat_drift({_maxSeatedDriftM:F4}m)";
                    break;
                case P5FocusSpec.ScenLocoRepeat:
                    if (_sitAccepted != 0 || _standAccepted != 0 || _occupiedSteps != 0) return "loco_unexpected_seat";
                    break;
                case P5FocusSpec.ScenObstacleStop:
                    if (_sitAccepted != 0 || _standAccepted != 0 || _occupiedSteps != 0) return "obs_unexpected_seat";
                    if (_minClearanceM > 1.15f) return $"obs_not_close({_minClearanceM:F3}m)";
                    if (_maxIdleRun < 30) return $"obs_no_stop_idle({_maxIdleRun})";
                    break;
            }
            return null;
        }

        void RejectCurrentGroup(string reason)
        {
            enabled = false;
            // Cancel active recording cleanly without saving
            if (_rec.IsRecording)
            {
                // Re-calling Begin resets internal state; simply discard by finishing to stage and deleting
                string tmp = _rec.End(ActionSemantics.Json(_t), _stageBatch, diagnostic: true);
                SafeDelete(tmp);
                SafeDelete(Path.Combine(_stageRefDir, _batch + "_" + _curSpec.seed + "_teacher_ref.txt"));
            }
            _rejectionLog.Add($"{_groups[_groupIdx].groupId},member={_memberIdx},attempt={_attempt},{reason}");
            StartGroupAttempt();
        }

        void CommitCurrentGroup()
        {
            var grp = _groups[_groupIdx];
            foreach (var sm in _stagedMembers)
            {
                string destJson = Path.Combine(_rawOutDir, sm.row.file);
                if (File.Exists(destJson))
                    throw new IOException("Refusing to overwrite existing episode: " + destJson);
                File.Move(sm.stagedJsonPath, destJson);

                string destRef = Path.Combine(_reportDir, sm.row.episodeId + "_teacher_ref.txt");
                if (File.Exists(sm.stagedRefPath))
                {
                    if (File.Exists(destRef)) File.Delete(destRef);
                    File.Move(sm.stagedRefPath, destRef);
                }

                _completedRows.Add(sm.row);
                _completedSeeds.Add(sm.row.seed);
            }
            _completedLayouts[_curLayout.layoutId] = CloneLayout(_curLayout);
            _stagedMembers.Clear();

            PersistManifestAndLayouts();
            if (_completedRows.Count % 20 == 0 || _completedRows.Count == TotalPlannedEpisodes)
                Debug.Log($"[LCWM-U4] Progress: {_completedRows.Count}/{TotalPlannedEpisodes} episodes ({_completedRows.Sum(r => r.states)} states)");
        }

        void PersistManifestAndLayouts()
        {
            var utf8NoBom = new UTF8Encoding(false);
            string manifestPath = Path.Combine(_rawOutDir, "manifest.jsonl");
            var lines = _completedRows.Select(P5FocusSpec.SerializeManifestRow).ToArray();
            AtomicWrite(manifestPath, string.Join("\n", lines) + "\n", utf8NoBom);

            string layoutsPath = Path.Combine(_rawOutDir, "layouts.json");
            AtomicWrite(layoutsPath, P5FocusSpec.SerializeLayoutsJson(_completedLayouts), utf8NoBom);
        }

        void FinalizeBatch()
        {
            CleanStageDir();
            SaveRejectionLog();
            int totalStates = _completedRows.Sum(r => r.states);
            StatusMessage = $"COMPLETE {_batch}: episodes={_completedRows.Count}/{TotalPlannedEpisodes}, states={totalStates}, layouts={_completedLayouts.Count}, rejections={_rejectionLog.Count}";
            Debug.Log("[LCWM-U4] " + StatusMessage);
            if (_table != null) Destroy(_table.gameObject);
            Finished = true;
            enabled = false;
        }

        void SaveRejectionLog()
        {
            if (_rejectionLog.Count == 0) return;
            File.WriteAllLines(Path.Combine(_reportDir, "rejections.log"), _rejectionLog, new UTF8Encoding(false));
        }

        // =========================================================================
        // Layout & Action Plan Synthesis (diverse furniture, approach angles, stops)
        // =========================================================================

        string BuildGroupLayoutAndPlans(P5FocusSpec.GroupPlanSpec grp)
        {
            _groupPlans.Clear();
            _groupPrefix.Clear();

            // 1. Place static decor (7 axis-aligned items) with two layout variants
            var decorBounds = PlaceDecorWithDiversity(_groupRng);

            // 2. Place Chair2 with full 360 deg yaw diversity (60% free yaw, 40% axis-aligned +/-15 deg)
            Vector3 chairPos = new Vector3(Range(-3.4f, 3.2f), 0f, Range(-3.4f, 3.4f));
            float chairYaw = _groupRng.NextDouble() < 0.60
                ? Range(0f, 360f)
                : _groupRng.Next(4) * 90f + Range(-15f, 15f);

            // 3. Place Table1: 50% companion to chair (varied offset/angle), 50% independent mid-room obstacle
            Vector3 tablePos;
            float tableYaw;
            if (_groupRng.NextDouble() < 0.50 && grp.kind != "obstacle_stop")
            {
                tableYaw = chairYaw + Range(-35f, 35f);
                Vector3 rel = Quaternion.Euler(0f, chairYaw, 0f) * new Vector3(Range(-0.55f, 0.55f), 0f, Range(1.70f, 2.55f));
                tablePos = chairPos + rel;
            }
            else
            {
                tablePos = new Vector3(Range(-3.5f, 3.3f), 0f, Range(-3.5f, 3.5f));
                tableYaw = Range(0f, 360f);
            }

            // Build LayoutRecord (target chair EXCLUDED from obstacles!)
            _chair.SetPositionAndRotation(chairPos, Quaternion.Euler(0f, chairYaw, 0f));
            _table.SetPositionAndRotation(tablePos, Quaternion.Euler(0f, tableYaw, 0f));
            float tableMinY = _table.GetComponentsInChildren<Renderer>().Min(r => r.bounds.min.y);
            _table.position -= Vector3.up * tableMinY;
            tablePos = _table.position;
            Physics.SyncTransforms();

            var tableObb = P5FocusSpec.Obb2D.FromTable(tablePos, tableYaw);
            var tableAabb = tableObb.ToWorldAabb();
            var chairAabb = Footprint(_chair);

            if (!P5FocusSpec.IsInsideSensorRoom(chairAabb, P5FocusSpec.FurnitureMarginM) ||
                !P5FocusSpec.IsInsideSensorRoom(tableAabb, P5FocusSpec.FurnitureMarginM))
                return "furniture_wall";
            if (tableAabb.Intersects(ExpandXZ(chairAabb, 0.25f)))
                return "chair_table_overlap";

            var layout = new P5FocusSpec.LayoutRecord
            {
                layoutId = grp.layoutId,
                chairPos = chairPos,
                chairYawDeg = chairYaw,
                tablePos = tablePos,
                tableYawDeg = tableYaw
            };
            layout.obstacles.Add(tableObb);

            for (int i = 0; i < decorBounds.Length; i++)
            {
                var db = decorBounds[i];
                if (!P5FocusSpec.IsInsidePlacementEnvelope(db, 0.01f)) return "decor_wall";
                if (db.Intersects(ExpandXZ(tableAabb, 0.15f)) || db.Intersects(ExpandXZ(chairAabb, 0.30f)))
                    return "decor_furniture_overlap";
                for (int j = 0; j < i; j++)
                    if (db.Intersects(decorBounds[j])) return "decor_pair_overlap";
                layout.obstacles.Add(P5FocusSpec.Obb2D.FromWorldAabb(P5FocusSpec.DecorNames[i], db));
            }
            _curLayout = layout;

            // Verify chair front access & SitAllowed at nominal front position
            var target = TargetSitStartPos();
            var anchorFwd = _t.sitAnchor.forward; anchorFwd.y = 0f; anchorFwd.Normalize();
            float nominalYaw = chairYaw - _t.seatFacingYaw;
            _t.transform.SetPositionAndRotation(target + anchorFwd * 0.30f, Quaternion.Euler(0f, nominalYaw, 0f));
            Physics.SyncTransforms();
            if (!_t.SitAllowedDetailed(out _, out _, out string sitWhy)) return "seat_access:" + sitWhy;
            for (int k = 0; k <= 8; k++)
            {
                Vector3 probe = target + anchorFwd * (k * 0.12f);
                if (P5FocusSpec.MinClearanceToLayout(new Vector2(probe.x, probe.z), layout, out _) < P5FocusSpec.RootClearanceM)
                    return "seat_corridor_blocked";
            }

            // 4. Synthesize start pose & action plans per group kind
            string planErr = grp.kind switch
            {
                "chair_fork" => BuildChairForkPlans(grp, target, anchorFwd, nominalYaw),
                "sit_early" => BuildSingleSitPlan(grp.members[0], target, anchorFwd, nominalYaw),
                "long_idle" => BuildLongIdlePlan(grp.members[0], target, anchorFwd, nominalYaw),
                "sit_repeat" => BuildSitRepeatPlan(grp.members[0], target, anchorFwd, nominalYaw),
                "loco_pair" => BuildLocoPairPlans(grp),
                "loco_single" => BuildLocoSinglePlan(grp.members[0]),
                "obstacle_stop" => BuildObstacleStopPlan(grp.members[0]),
                _ => "unknown_group_kind"
            };
            if (planErr != null) return planErr;

            // Pre-check start pose clearance (and non-overlap with chair)
            Vector2 sXZ = new Vector2(_groupStartPos.x, _groupStartPos.z);
            if (P5FocusSpec.MinClearanceToLayout(sXZ, layout, out _) < P5FocusSpec.RootClearanceM + 0.04f)
                return "start_obstacle_clearance";
            var startLocalChair = new Bounds(_chair.InverseTransformPoint(_groupStartPos), new Vector3(0.24f, 2f, 0.24f));
            if (startLocalChair.Intersects(_localChair))
                return "start_inside_chair";

            // Pre-check analytical trajectory clearance for all member plans to reject obviously doomed layouts fast
            foreach (var pl in _groupPlans)
            {
                if (!PrecheckAnalyticalPath(pl, layout))
                    return "analytical_path_blocked";
            }

            return null;
        }

        Bounds[] PlaceDecorWithDiversity(System.Random rng)
        {
            var boxes = _room.Place(rng);
            // Variant 1 (50%): wider valid shifts along north/south/west walls while keeping exact 0/90/180 deg axis alignment
            if (rng.NextDouble() < 0.50)
            {
                float nx = Mathf.Lerp(-1.4f, 1.4f, (float)rng.NextDouble());
                float sx = Mathf.Lerp(-2.6f, 2.6f, (float)rng.NextDouble());
                float wz = Mathf.Lerp(-2.2f, 2.6f, (float)rng.NextDouble());
                float tz = Mathf.Lerp(-4.3f, -2.8f, (float)rng.NextDouble());
                var targets = new[]
                {
                    new Vector3(nx - 2.0f, 0f, 5.5f),
                    new Vector3(nx - 0.96f, 0f, 5.5f),
                    new Vector3(nx + 0.08f, 0f, 5.5f),
                    new Vector3(nx + 1.46f, 0f, 5.5f),
                    new Vector3(sx, 0f, -5.05f),
                    new Vector3(-5.05f, 0f, wz),
                    new Vector3(-5.42f, 0f, tz)
                };
                for (int i = 0; i < _decorRenderers.Length; i++)
                {
                    var r = _decorRenderers[i];
                    r.transform.position = Vector3.zero;
                    var b = r.bounds;
                    r.transform.position = targets[i] - new Vector3(b.center.x, b.min.y, b.center.z);
                    boxes[i] = r.bounds;
                }
            }
            return boxes;
        }

        void ApplyLayoutToScene(P5FocusSpec.LayoutRecord lay)
        {
            _chair.SetPositionAndRotation(lay.chairPos, Quaternion.Euler(0f, lay.chairYawDeg, 0f));
            _table.SetPositionAndRotation(lay.tablePos, Quaternion.Euler(0f, lay.tableYawDeg, 0f));
            // Decor starts at index 1 in lay.obstacles (index 0 is table)
            for (int i = 0; i < _decorRenderers.Length && (i + 1) < lay.obstacles.Count; i++)
            {
                var r = _decorRenderers[i];
                var ob = lay.obstacles[i + 1];
                r.transform.position = Vector3.zero;
                var b = r.bounds;
                r.transform.position = new Vector3(ob.cx - b.center.x, -b.min.y, ob.cz - b.center.z);
            }
            Physics.SyncTransforms();
        }

        // --- Approach Prefix Builder (backward-integrated for multi-angle approaches) ---

        List<ActionData> BuildChairApproachPrefix(string subMode, Vector3 target, Vector3 anchorFwd, float nominalYaw)
        {
            var prefix = new List<ActionData>();
            AddSteps(prefix, _groupRng.Next(12, 26)); // initial idle

            float side = subMode.Contains("right") ? -1f : 1f;
            float walkSpd = Range(0.76f, 1.0f);

            int straightSteps, turnSteps;
            float turnMag;
            if (subMode.StartsWith("wide_arc", StringComparison.Ordinal))
            {
                straightSteps = _groupRng.Next(14, 22);
                turnSteps = _groupRng.Next(24, 34); // ~65-90 deg arc
                turnMag = Range(0.80f, 1.0f);
            }
            else if (subMode.StartsWith("diag", StringComparison.Ordinal))
            {
                straightSteps = _groupRng.Next(16, 26);
                turnSteps = _groupRng.Next(10, 17); // ~25-42 deg diagonal merge
                turnMag = Range(0.55f, 0.85f);
            }
            else // arc_left / arc_right (~50-65 deg)
            {
                straightSteps = _groupRng.Next(16, 23);
                turnSteps = _groupRng.Next(17, 23);
                turnMag = Range(0.80f, 1.0f);
            }

            AddSteps(prefix, straightSteps, walkSpd);
            AddSteps(prefix, turnSteps, walkSpd, side * turnMag);

            // Desired arrival pose inside SitAllowed zone (with varied angle & small front offset)
            float endFrontOff = Range(0.06f, 0.30f);
            float endSideOff = Range(-0.14f, 0.14f);
            float endYawOff = Range(-28f, 28f);
            Vector3 right = Vector3.Cross(Vector3.up, anchorFwd).normalized;
            Vector3 endPos = target + anchorFwd * endFrontOff + right * endSideOff;
            float endYaw = nominalYaw + endYawOff;

            ComputeStartFromEnd(prefix, endPos, endYaw, out _groupStartPos, out _groupStartYaw);
            return prefix;
        }

        string BuildChairForkPlans(P5FocusSpec.GroupPlanSpec grp, Vector3 target, Vector3 anchorFwd, float nominalYaw)
        {
            _groupPrefix = BuildChairApproachPrefix(grp.members[0].subMode, target, anchorFwd, nominalYaw);

            // Member 0: chair_front_no_sit (same prefix -> stop & hold idle at chair front, optional walk away)
            var p0 = new List<ActionData>(_groupPrefix);
            bool leaveAfter = grp.members[0].subMode.EndsWith("_leave", StringComparison.Ordinal);
            if (leaveAfter)
            {
                AddSteps(p0, _groupRng.Next(65, 95)); // stand in front of chair without sitting
                float turnDir = _groupRng.Next(2) == 0 ? 1f : -1f;
                AddSteps(p0, _groupRng.Next(18, 28), Range(0.70f, 0.95f), turnDir * Range(0.75f, 1.0f));
                AddSteps(p0, _groupRng.Next(18, 30), Range(0.70f, 0.95f));
                AddSteps(p0, _groupRng.Next(16, 28));
            }
            else
            {
                AddSteps(p0, _groupRng.Next(95, 145)); // extended idle in front of chair without sitting
            }
            _groupPlans.Add(p0);

            // Member 1: sit_early_stand (same prefix -> sit -> +53..+60 stand -> settle & optional walk away)
            var m1 = grp.members[1];
            var p1 = new List<ActionData>(_groupPrefix);
            p1.Add(new ActionData { sit = true });
            AddSteps(p1, m1.targetSitDelta - 1); // exact delta = t_stand - t_sit
            p1.Add(new ActionData { stand = true });
            AddSteps(p1, 48); // StandingUp + transition fully back to Locomotion
            if (_groupRng.NextDouble() < 0.50)
            {
                AddSteps(p1, _groupRng.Next(16, 28), Range(0.70f, 0.95f), (_groupRng.Next(2) == 0 ? 1f : -1f) * Range(0.3f, 0.8f));
                AddSteps(p1, _groupRng.Next(15, 25));
            }
            else
            {
                AddSteps(p1, _groupRng.Next(16, 30));
            }
            _groupPlans.Add(p1);

            // Member 2: sit_varied_long (same prefix -> sit -> +61..+180 stand -> settle & idle)
            var m2 = grp.members[2];
            var p2 = new List<ActionData>(_groupPrefix);
            p2.Add(new ActionData { sit = true });
            AddSteps(p2, m2.targetSitDelta - 1);
            p2.Add(new ActionData { stand = true });
            AddSteps(p2, _groupRng.Next(50, 68));
            _groupPlans.Add(p2);

            return null;
        }

        string BuildSingleSitPlan(P5FocusSpec.EpisodePlanSpec spec, Vector3 target, Vector3 anchorFwd, float nominalYaw)
        {
            _groupPrefix = BuildChairApproachPrefix(spec.subMode, target, anchorFwd, nominalYaw);
            var p = new List<ActionData>(_groupPrefix);
            p.Add(new ActionData { sit = true });
            AddSteps(p, spec.targetSitDelta - 1);
            p.Add(new ActionData { stand = true });
            AddSteps(p, 48);
            if (_groupRng.NextDouble() < 0.50)
            {
                AddSteps(p, _groupRng.Next(16, 26), Range(0.70f, 0.95f));
                AddSteps(p, _groupRng.Next(15, 25));
            }
            else
            {
                AddSteps(p, _groupRng.Next(16, 28));
            }
            _groupPlans.Add(p);
            return null;
        }

        string BuildLongIdlePlan(P5FocusSpec.EpisodePlanSpec spec, Vector3 target, Vector3 anchorFwd, float nominalYaw)
        {
            Vector3 right = Vector3.Cross(Vector3.up, anchorFwd).normalized;
            switch (spec.subMode)
            {
                case "chair_front":
                    // Inside valid sit zone (0.12..0.60 m front, +/-42 deg), ZERO sit for 180..300f!
                    _groupStartPos = target + anchorFwd * Range(0.12f, 0.58f) + right * Range(-0.22f, 0.22f);
                    _groupStartYaw = nominalYaw + Range(-42f, 42f);
                    break;
                case "chair_near":
                    // Side or behind chair (0.85..1.65 m), arbitrary angle
                    float ang = Range(0f, 360f) * Mathf.Deg2Rad;
                    float rad = Range(0.85f, 1.65f);
                    _groupStartPos = _curLayout.chairPos + new Vector3(Mathf.Sin(ang) * rad, 0f, Mathf.Cos(ang) * rad);
                    _groupStartYaw = Range(0f, 360f);
                    break;
                case "near_obstacle":
                    // Placed 0.34..0.85 m from a wall or furniture face
                    if (!SampleNearObstacleSpot(Range(0.34f, 0.85f), out _groupStartPos, out _groupStartYaw))
                        return "idle_near_obs_failed";
                    _groupStartYaw += Range(-60f, 60f);
                    break;
                default: // open_room
                    _groupStartPos = new Vector3(Range(-3.8f, 3.6f), 0f, Range(-3.8f, 3.8f));
                    _groupStartYaw = Range(0f, 360f);
                    break;
            }
            var p = new List<ActionData>();
            AddSteps(p, spec.targetIdleSteps); // pure zero-input 180..300 steps
            _groupPlans.Add(p);
            return null;
        }

        string BuildSitRepeatPlan(P5FocusSpec.EpisodePlanSpec spec, Vector3 target, Vector3 anchorFwd, float nominalYaw)
        {
            _groupPrefix = BuildChairApproachPrefix(spec.subMode, target, anchorFwd, nominalYaw);
            var p = new List<ActionData>(_groupPrefix);
            // Cycle 1
            p.Add(new ActionData { sit = true });
            AddSteps(p, spec.targetSitDelta - 1);
            p.Add(new ActionData { stand = true });
            // Wait long enough for StandingUp + transition to Locomotion to complete completely (52..68f)
            AddSteps(p, _groupRng.Next(52, 69));
            // Cycle 2 (character is standing right in front of chair within SitAllowed range)
            p.Add(new ActionData { sit = true });
            AddSteps(p, spec.targetSitDelta2 - 1);
            p.Add(new ActionData { stand = true });
            AddSteps(p, _groupRng.Next(50, 62));
            _groupPlans.Add(p);
            return null;
        }

        string BuildLocoPairPlans(P5FocusSpec.GroupPlanSpec grp)
        {
            _groupStartPos = new Vector3(Range(-2.6f, 2.4f), 0f, Range(-2.6f, 2.6f));
            _groupStartYaw = Range(0f, 360f);
            float firstDir = grp.members[0].subMode.StartsWith("left", StringComparison.Ordinal) ? -1f : 1f;
            float spd0 = Range(0.55f, 0.95f);

            // Shared prefix: idle + walk
            _groupPrefix = new List<ActionData>();
            AddSteps(_groupPrefix, _groupRng.Next(15, 28));
            AddSteps(_groupPrefix, _groupRng.Next(22, 34), spd0);

            // Branch 0: crisp stop -> long idle -> turn & walk -> stop -> walk -> stop
            var p0 = new List<ActionData>(_groupPrefix);
            AddSteps(p0, _groupRng.Next(40, 65)); // stop & hold idle
            AddSteps(p0, _groupRng.Next(20, 32), Range(0.60f, 0.95f), firstDir * Range(0.65f, 1.0f));
            AddSteps(p0, _groupRng.Next(18, 30), Range(0.55f, 0.95f));
            AddSteps(p0, _groupRng.Next(35, 55)); // stop again
            _groupPlans.Add(p0);

            // Branch 1: accelerate to run -> decel to walk -> opposite turn -> stop -> walk -> stop
            var p1 = new List<ActionData>(_groupPrefix);
            AddSteps(p1, _groupRng.Next(22, 36), Range(0.80f, 1.0f), 0f, run: true);
            AddSteps(p1, _groupRng.Next(14, 22), Range(0.55f, 0.85f), -firstDir * Range(0.70f, 1.0f));
            AddSteps(p1, _groupRng.Next(35, 55)); // stop & hold idle
            AddSteps(p1, _groupRng.Next(18, 28), Range(0.50f, 0.90f), firstDir * Range(0.55f, 0.95f));
            AddSteps(p1, _groupRng.Next(25, 42));
            _groupPlans.Add(p1);
            return null;
        }

        string BuildLocoSinglePlan(P5FocusSpec.EpisodePlanSpec spec)
        {
            _groupStartPos = new Vector3(Range(-2.6f, 2.4f), 0f, Range(-2.6f, 2.6f));
            _groupStartYaw = Range(0f, 360f);
            float dir = spec.subMode.StartsWith("left", StringComparison.Ordinal) ? -1f : 1f;

            var p = new List<ActionData>();
            AddSteps(p, _groupRng.Next(16, 28));
            // Cycle 1: walk + turn + stop
            AddSteps(p, _groupRng.Next(18, 28), Range(0.50f, 0.95f));
            AddSteps(p, _groupRng.Next(20, 32), Range(0.60f, 0.95f), dir * Range(0.65f, 1.0f));
            AddSteps(p, _groupRng.Next(28, 46)); // stop
            // Cycle 2: run burst + turn opposite + decel + stop
            AddSteps(p, _groupRng.Next(18, 30), Range(0.80f, 1.0f), 0f, run: true);
            AddSteps(p, _groupRng.Next(18, 28), Range(0.60f, 0.95f), -dir * Range(0.70f, 1.0f));
            AddSteps(p, _groupRng.Next(10, 16), Range(0.45f, 0.65f));
            AddSteps(p, _groupRng.Next(32, 52)); // final stop
            _groupPlans.Add(p);
            return null;
        }

        string BuildObstacleStopPlan(P5FocusSpec.EpisodePlanSpec spec)
        {
            float stopClear = Range(0.36f, 0.72f);
            if (!SampleObstacleApproachTarget(spec.subMode, stopClear, out Vector3 stopPos, out float approachYaw))
                return "obs_target_sample_failed";

            bool useRun = _groupRng.NextDouble() < 0.45;
            bool turnAway = spec.subMode.EndsWith("_turn", StringComparison.Ordinal);

            // Approach + explicit deceleration ramp ending at stopPos
            var approach = new List<ActionData>();
            AddSteps(approach, _groupRng.Next(12, 22)); // initial idle
            if (useRun)
            {
                AddSteps(approach, _groupRng.Next(14, 22), Range(0.80f, 1.0f), 0f, run: true);
                AddSteps(approach, _groupRng.Next(14, 22), Range(0.70f, 0.90f)); // decel to walk
                AddSteps(approach, _groupRng.Next(8, 14), Range(0.38f, 0.55f));  // slow approach
            }
            else
            {
                AddSteps(approach, _groupRng.Next(28, 44), Range(0.75f, 1.0f));
                AddSteps(approach, _groupRng.Next(10, 16), Range(0.38f, 0.58f)); // slow decel
            }

            // Back-integrate so the character arrives at stopPos facing the obstacle (+/-12 deg)
            float endYaw = approachYaw + Range(-12f, 12f);
            ComputeStartFromEnd(approach, stopPos, endYaw, out _groupStartPos, out _groupStartYaw);

            var p = new List<ActionData>(approach);
            if (turnAway)
            {
                AddSteps(p, _groupRng.Next(36, 56)); // stop & hold idle near obstacle
                float turnSign = _groupRng.Next(2) == 0 ? 1f : -1f;
                // Turn ~85-115 deg away from obstacle and walk back into open room
                AddSteps(p, _groupRng.Next(28, 38), Range(0.65f, 0.90f), turnSign * Range(0.85f, 1.0f));
                AddSteps(p, _groupRng.Next(16, 26), Range(0.65f, 0.90f));
                AddSteps(p, _groupRng.Next(20, 32));
            }
            else
            {
                AddSteps(p, _groupRng.Next(55, 95)); // extended stop near obstacle
            }
            _groupPlans.Add(p);
            return null;
        }

        bool SampleNearObstacleSpot(float clearDist, out Vector3 spot, out float faceYaw)
        {
            string[] modes = { "wall_decel_stop", "table_decel_stop", "decor_decel_stop" };
            return SampleObstacleApproachTarget(modes[_groupRng.Next(modes.Length)], clearDist, out spot, out faceYaw);
        }

        bool SampleObstacleApproachTarget(string subMode, float clearDist, out Vector3 stopPos, out float faceObstacleYaw)
        {
            stopPos = Vector3.zero;
            faceObstacleYaw = 0f;

            if (subMode.StartsWith("wall", StringComparison.Ordinal))
            {
                int w = _groupRng.Next(4);
                Vector3 surf, nOut;
                if (w == 0) { surf = new Vector3(P5FocusSpec.RoomMinX, 0f, Range(-3.5f, 3.5f)); nOut = Vector3.right; }
                else if (w == 1) { surf = new Vector3(P5FocusSpec.RoomMaxX, 0f, Range(-3.5f, 3.5f)); nOut = Vector3.left; }
                else if (w == 2) { surf = new Vector3(Range(-3.5f, 3.5f), 0f, P5FocusSpec.RoomMinZ); nOut = Vector3.forward; }
                else { surf = new Vector3(Range(-3.5f, 3.5f), 0f, P5FocusSpec.RoomMaxZ); nOut = Vector3.back; }
                stopPos = surf + nOut * clearDist;
                faceObstacleYaw = Mathf.Atan2(-nOut.x, -nOut.z) * Mathf.Rad2Deg;
                return true;
            }

            if (subMode.StartsWith("table", StringComparison.Ordinal) && _curLayout.obstacles.Count > 0)
            {
                return SampleObbFaceSpot(_curLayout.obstacles[0], clearDist, out stopPos, out faceObstacleYaw);
            }

            if (_curLayout.obstacles.Count > 1)
            {
                int idx = 1 + _groupRng.Next(_curLayout.obstacles.Count - 1);
                return SampleObbFaceSpot(_curLayout.obstacles[idx], clearDist, out stopPos, out faceObstacleYaw);
            }
            return false;
        }

        bool SampleObbFaceSpot(P5FocusSpec.Obb2D ob, float clearDist, out Vector3 stopPos, out float faceObstacleYaw)
        {
            float c = Mathf.Cos(ob.yawRad), s = Mathf.Sin(ob.yawRad);
            // Try 4 faces in random order; pick the first whose stopPos is clear of all other obstacles/walls
            int startFace = _groupRng.Next(4);
            for (int f = 0; f < 4; f++)
            {
                int face = (startFace + f) % 4;
                float lx, lz, nx, nz;
                if (face == 0) { lx = ob.halfX + clearDist; lz = Range(-ob.halfZ * 0.5f, ob.halfZ * 0.5f); nx = 1f; nz = 0f; }
                else if (face == 1) { lx = -(ob.halfX + clearDist); lz = Range(-ob.halfZ * 0.5f, ob.halfZ * 0.5f); nx = -1f; nz = 0f; }
                else if (face == 2) { lx = Range(-ob.halfX * 0.5f, ob.halfX * 0.5f); lz = ob.halfZ + clearDist; nx = 0f; nz = 1f; }
                else { lx = Range(-ob.halfX * 0.5f, ob.halfX * 0.5f); lz = -(ob.halfZ + clearDist); nx = 0f; nz = -1f; }

                float wx = ob.cx + c * lx + s * lz;
                float wz = ob.cz - s * lx + c * lz;
                float wnx = c * nx + s * nz;
                float wnz = -s * nx + c * nz;

                if (P5FocusSpec.MinClearanceToLayout(new Vector2(wx, wz), _curLayout, out _) >= P5FocusSpec.RootClearanceM + 0.04f)
                {
                    stopPos = new Vector3(wx, 0f, wz);
                    faceObstacleYaw = Mathf.Atan2(-wnx, -wnz) * Mathf.Rad2Deg;
                    return true;
                }
            }
            stopPos = Vector3.zero;
            faceObstacleYaw = 0f;
            return false;
        }

        // --- Analytical forward/backward kinematic model (SE(2)-equivariant) ---

        void ComputeStartFromEnd(List<ActionData> actions, Vector3 endPos, float endYawDeg, out Vector3 startPos, out float startYawDeg)
        {
            Vector3 relPos = Vector3.zero;
            float relYaw = 0f;
            float speedParam = 0f;
            const float dt = 1f / 30f;
            float dampAlpha = dt / (_t.speedDamp + dt);

            for (int i = 0; i < actions.Count; i++)
            {
                var a = actions[i];
                float target = a.moveForward * (a.run ? _t.runBlend : _t.walkBlend);
                speedParam += (target - speedParam) * dampAlpha;
                float spdMps = speedParam <= 1f
                    ? speedParam * WalkSpeedMps
                    : Mathf.Lerp(WalkSpeedMps, RunSpeedMps, speedParam - 1f);
                if (a.moveForward > 0f)
                    relYaw += a.turn * (a.run ? _t.turnRateRun : _t.turnRateWalk) * dt;
                float rad = relYaw * Mathf.Deg2Rad;
                relPos.x += Mathf.Sin(rad) * spdMps * dt;
                relPos.z += Mathf.Cos(rad) * spdMps * dt;
            }

            startYawDeg = endYawDeg - relYaw;
            startPos = endPos - Quaternion.Euler(0f, startYawDeg, 0f) * relPos;
            startPos.y = 0f;
        }

        bool PrecheckAnalyticalPath(List<ActionData> plan, P5FocusSpec.LayoutRecord lay)
        {
            Vector3 p = _groupStartPos;
            float yaw = _groupStartYaw;
            float speedParam = 0f;
            bool seated = false;
            const float dt = 1f / 30f;
            float dampAlpha = dt / (_t.speedDamp + dt);

            for (int i = 0; i < plan.Count; i++)
            {
                var a = plan[i];
                if (a.sit) { seated = true; speedParam = 0f; continue; }
                if (a.stand) { seated = false; speedParam = 0f; continue; }
                if (seated) continue;

                float target = a.moveForward * (a.run ? _t.runBlend : _t.walkBlend);
                speedParam += (target - speedParam) * dampAlpha;
                float spdMps = speedParam <= 1f
                    ? speedParam * WalkSpeedMps
                    : Mathf.Lerp(WalkSpeedMps, RunSpeedMps, speedParam - 1f);
                if (a.moveForward > 0f)
                    yaw += a.turn * (a.run ? _t.turnRateRun : _t.turnRateWalk) * dt;
                float rad = yaw * Mathf.Deg2Rad;
                p.x += Mathf.Sin(rad) * spdMps * dt;
                p.z += Mathf.Cos(rad) * spdMps * dt;

                if (P5FocusSpec.MinClearanceToLayout(new Vector2(p.x, p.z), lay, out _) < P5FocusSpec.RootClearanceM + 0.02f)
                    return false;
            }
            return true;
        }

        // ---- Small helpers ----

        Vector3 TargetSitStartPos()
        {
            var a = _t.sitAnchor;
            return new Vector3(a.position.x, 0f, a.position.z) -
                   Quaternion.Euler(0f, a.eulerAngles.y - _t.seatFacingYaw, 0f) *
                   new Vector3(_t.seatHipsOffset.x, 0f, _t.seatHipsOffset.y);
        }

        float Range(float lo, float hi) => Mathf.Lerp(lo, hi, (float)_groupRng.NextDouble());

        static void AddSteps(List<ActionData> dst, int count, float moveForward = 0f, float turn = 0f, bool run = false)
        {
            for (int i = 0; i < count; i++)
                dst.Add(new ActionData { moveForward = moveForward, turn = turn, run = run });
        }

        static bool ActionsEqual(ActionData a, ActionData b)
        {
            return Mathf.Abs(a.moveForward - b.moveForward) <= 1e-6f &&
                   Mathf.Abs(a.turn - b.turn) <= 1e-6f &&
                   a.run == b.run && a.sit == b.sit && a.stand == b.stand;
        }

        static Bounds Footprint(Transform tr)
        {
            var b = tr.GetComponentsInChildren<Renderer>().Select(r => r.bounds)
                .Concat(tr.GetComponentsInChildren<Collider>().Select(c => c.bounds))
                .Aggregate((x, y) => { x.Encapsulate(y); return x; });
            return new Bounds(new Vector3(b.center.x, 0f, b.center.z), new Vector3(b.size.x, 2f, b.size.z));
        }

        static Bounds ExpandXZ(Bounds b, float pad)
        {
            return new Bounds(b.center, new Vector3(b.size.x + pad * 2f, b.size.y, b.size.z + pad * 2f));
        }

        static P5FocusSpec.LayoutRecord CloneLayout(P5FocusSpec.LayoutRecord src)
        {
            return new P5FocusSpec.LayoutRecord
            {
                layoutId = src.layoutId,
                bounds = (float[])src.bounds.Clone(),
                obstacles = new List<P5FocusSpec.Obb2D>(src.obstacles),
                chairPos = src.chairPos,
                chairYawDeg = src.chairYawDeg,
                tablePos = src.tablePos,
                tableYawDeg = src.tableYawDeg
            };
        }

        void CleanStagedMembers()
        {
            foreach (var sm in _stagedMembers)
            {
                SafeDelete(sm.stagedJsonPath);
                SafeDelete(sm.stagedRefPath);
            }
            _stagedMembers.Clear();
        }

        void CleanStageDir()
        {
            try
            {
                if (Directory.Exists(_stageRefDir)) Directory.Delete(_stageRefDir, true);
            }
            catch (Exception) { }
        }

        static void SafeDelete(string path)
        {
            try { if (!string.IsNullOrEmpty(path) && File.Exists(path)) File.Delete(path); } catch (Exception) { }
        }

        static void AtomicWrite(string path, string content, Encoding enc)
        {
            string tmp = path + ".tmp";
            File.WriteAllText(tmp, content, enc);
            // Retry: an external reader (validator, preprocessing, AV scan) may briefly hold the
            // destination open, making File.Replace throw IOException (seen 2026-12-18 at 82/210).
            for (int attempt = 1; ; attempt++)
            {
                try
                {
                    if (File.Exists(path)) File.Replace(tmp, path, null);
                    else File.Move(tmp, path);
                    return;
                }
                catch (IOException) when (attempt < 20)
                {
                    System.Threading.Thread.Sleep(250);
                }
                catch (UnauthorizedAccessException) when (attempt < 20)
                {
                    System.Threading.Thread.Sleep(250);
                }
            }
        }

        static string HashFile(string file)
        {
            using var sha = SHA256.Create();
            using var stream = File.OpenRead(file);
            return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
        }

        [Serializable]
        class ResumeRowJson
        {
            public int seed, states, actions, attempt, sit_accepted, stand_accepted, occupied_steps, max_idle_run, rejected_action_steps;
            public string split, group_id, scenario, file, layout_id, episode_id, sub_mode, sha256;
            public bool chair_enabled;
            public int[] sit_to_stand_deltas;
            public float min_obstacle_clearance_m, max_idle_drift_m, max_seated_drift_m;
        }

        static P5FocusSpec.ManifestRow ParseMinimalManifestRow(string jsonLine)
        {
            var r = JsonUtility.FromJson<ResumeRowJson>(jsonLine);
            return new P5FocusSpec.ManifestRow
            {
                seed = r.seed, split = r.split, groupId = r.group_id, scenario = r.scenario,
                file = r.file, layoutId = r.layout_id, episodeId = r.episode_id, subMode = r.sub_mode,
                states = r.states, actions = r.actions, sha256 = r.sha256, attempt = r.attempt,
                chairEnabled = r.chair_enabled, sitAccepted = r.sit_accepted, standAccepted = r.stand_accepted,
                sitToStandDeltas = r.sit_to_stand_deltas != null ? new List<int>(r.sit_to_stand_deltas) : new List<int>(),
                occupiedSteps = r.occupied_steps, maxIdleRun = r.max_idle_run,
                minObstacleClearanceM = r.min_obstacle_clearance_m,
                maxIdleDriftM = r.max_idle_drift_m, maxSeatedDriftM = r.max_seated_drift_m,
                rejectedActionSteps = r.rejected_action_steps
            };
        }

        static Dictionary<string, P5FocusSpec.LayoutRecord> ParseLayoutsFile(string path)
        {
            // Simple parser for our own layouts.json format when resuming
            var dict = new Dictionary<string, P5FocusSpec.LayoutRecord>(StringComparer.Ordinal);
            var ci = CultureInfo.InvariantCulture;
            string text = File.ReadAllText(path, Encoding.UTF8);
            var rxLayout = new System.Text.RegularExpressions.Regex(
                "\"([^\"]+)\"\\s*:\\s*\\{\\s*\"bounds\"\\s*:\\s*\\[([^\\]]+)\\]\\s*,\\s*\"obstacles\"\\s*:\\s*\\[(.*?)\\]\\s*,\\s*\"obstacle_names\"\\s*:\\s*\\[([^\\]]+)\\]",
                System.Text.RegularExpressions.RegexOptions.Singleline);
            var rxObb = new System.Text.RegularExpressions.Regex("\\[([^\\]]+)\\]");
            var rxStr = new System.Text.RegularExpressions.Regex("\"([^\"]+)\"");
            foreach (System.Text.RegularExpressions.Match m in rxLayout.Matches(text))
            {
                string lid = m.Groups[1].Value;
                var bvals = m.Groups[2].Value.Split(',').Select(x => float.Parse(x.Trim(), ci)).ToArray();
                var names = rxStr.Matches(m.Groups[4].Value).Cast<System.Text.RegularExpressions.Match>().Select(x => x.Groups[1].Value).ToArray();
                var lay = new P5FocusSpec.LayoutRecord { layoutId = lid, bounds = bvals };
                var obMatches = rxObb.Matches(m.Groups[3].Value);
                for (int i = 0; i < obMatches.Count; i++)
                {
                    var v = obMatches[i].Groups[1].Value.Split(',').Select(x => float.Parse(x.Trim(), ci)).ToArray();
                    lay.obstacles.Add(new P5FocusSpec.Obb2D
                    {
                        name = i < names.Length ? names[i] : ("obs_" + i),
                        cx = v[0], cz = v[1], halfX = v[2], halfZ = v[3], yawRad = v[4]
                    });
                }
                dict[lid] = lay;
            }
            return dict;
        }
    }
}
#endif
