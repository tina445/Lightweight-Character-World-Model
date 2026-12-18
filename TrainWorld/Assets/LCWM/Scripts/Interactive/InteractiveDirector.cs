// LCWM P5-U2 — real-time model control in InteractiveScene.
// Keyboard (manual) or a scripted input source (auto) -> InteractiveGate -> p5-live-1 step request (30 Hz, one in flight)
// -> predicted state -> VRMPoseRenderer.Show (root Transform + SetHumanPose; Animator disabled, no controller).
// Nothing here moves, rotates, re-poses the character or changes predicted occupancy: the server's state is shown as is.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using LCWM.Simulation;
using UnityEngine;
using UnityEngine.Rendering;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace LCWM.Interactive
{
    [DefaultExecutionOrder(-50)]
    public class InteractiveDirector : MonoBehaviour
    {
        public enum Source { Keyboard, Script }

        [Header("Scene")]
        public VRMPoseRenderer poseRenderer;
        public Transform chairRoot;
        public Transform sitAnchor;        // child of chairRoot; its local pose defines the chair placement
        public Transform tableRoot;        // optional P2 room furniture, placed from the P2 manifest of the context episode
        public Transform[] decorRoots;
        public SimulationCameraRig cameraRig;
        public InteractiveHud hud;

        [Header("Server")]
        public bool useMockServer = false;
        public string mockEpisode = "data/raw/p2_cmu_v1/p2_cmu_v1_8102.json"; // train split (8100-8339)
        public int port = LiveProtocol.Port;
        public float stepHz = 30f;

        [Header("Input")]
        public Source source = Source.Keyboard;
        public string scriptName = "full";

        [Header("Output")]
        public string outputDir = "results/p5/interactive/unity";
        public bool captureScreenshots = true;

        [Header("Display Bounds (Optional, Demo Only)")]
        [Tooltip("Default OFF (raw model output). Display-only XZ wall/furniture pass-through prevention; never modifies model/server state or raw logs.")]
        public bool enableRoomBounds = false;

        public static InteractiveDirector Instance { get; private set; }
        public InteractiveGate Gate { get; } = new InteractiveGate();
        public InteractiveRoomBounds Bounds { get; } = new InteractiveRoomBounds();
        public bool Ready => _ready;
        public bool Finished { get; private set; }
        public string SessionId { get; private set; }
        public string ServerLabel => useMockServer ? "mock" : "real";
        public EpisodeFile.State CurrentState => _state;
        public int CurrentSeq => _seq;

        LiveClient _client;
        MockLiveServer _mock;
        EpisodeFile.State _state;
        LiveProtocol.Environment _env;
        LiveProtocol.Info _info;
        bool _ready, _resetRequested = true;
        string _resetReason = "connect";
        int _seq;
        double _nextStep;
        Camera _cam;
        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        // input
        InteractiveGate.Raw _raw;
        bool _eLatch;
        long _inputMark;                 // ticks of the earliest input change not yet sent
        InteractiveGate.Raw _lastRaw;
        bool _lastE;
        struct Sent { public int seq; public InteractiveGate.Raw raw; public InteractiveGate.Result gate; public long inputMark; public string source; }
        Sent _sent;
        readonly List<long> _awaitRender = new List<long>();

        // metrics
        readonly List<double> _rtt = new List<double>(), _inf = new List<double>(), _i2s = new List<double>();
        int _renderFrames, _stepsSent, _stepsOk, _late, _timeouts, _disconnects, _connects, _protocolErrors, _serverErrors, _resets;
        double _pendingFinishAt;
        double _sessionStart, _fpsWindowStart, _fps, _stepWindowStart, _stepHzMeasured;
        int _fpsWindowFrames, _stepWindowSteps;
        double _lastRtt = double.NaN, _lastInf = double.NaN, _lastI2s = double.NaN;
        string _lastLinkReason = "";

        // logs
        StringBuilder _steps, _events, _boundsRows;
        bool _boundsEverEnabled;
        Vector3 _displayRoot;
        bool _hasDisplayRoot;
        readonly List<string> _shots = new List<string>();
        readonly Queue<string> _pendingShots = new Queue<string>();
        string _pendingFinishWhy;
        string _sessionDir;

        // script
        InteractiveScript _script;

        public const string LaunchKey = "LCWM.U2.Launch"; // "keyboard|real", "script:full|mock", ... (Editor launcher)

        void Awake()
        {
            Instance = this;
            Application.runInBackground = true;
#if UNITY_EDITOR
            string launch = UnityEditor.SessionState.GetString(LaunchKey, "");
            if (!string.IsNullOrEmpty(launch))
            {
                var parts = launch.Split('|');
                if (parts[0].StartsWith("script:", StringComparison.Ordinal)) { source = Source.Script; scriptName = parts[0].Substring(7); }
                else source = Source.Keyboard;
                useMockServer = parts.Length > 1 && parts[1] == "mock";
                if (parts.Length > 2 && !string.IsNullOrEmpty(parts[2])) enableRoomBounds = parts[2] == "bounds";
                if (parts.Length > 3 && !string.IsNullOrEmpty(parts[3])) outputDir = parts[3];
            }
#endif
        }

        void Start()
        {
            _cam = cameraRig != null ? cameraRig.GetComponent<Camera>() : Camera.main;
            if (hud != null) hud.Build(_cam);
            SimulationVrmVisual.EnforceNoAnimatorController(poseRenderer.gameObject, out _);
            BeginSession();
            RenderPipelineManager.endCameraRendering += OnEndCamera;
        }

        public void BeginSession()
        {
            EndSession();
            Finished = false;
            string mode = source == Source.Script ? "auto-" + scriptName : "manual";
            SessionId = "u2_" + DateTime.Now.ToString("yyyyMMdd_HHmmss", CI) + "_" + mode + "_" + ServerLabel;
            _sessionDir = Path.Combine(SimulationEpisodeData.ResolvePath(outputDir), "sessions", SessionId);
            Directory.CreateDirectory(_sessionDir);
            _steps = new StringBuilder(1 << 16);
            _steps.AppendLine("seq,wall_s,source,raw_fwd,raw_turn,raw_run,raw_e,fwd,turn,run,sit,stand,phase_before,gate_reason,sit_available,sit_dist,sit_angle,front_side,root_x,root_y,root_z,yaw_deg,body_y,chair_occupied,rtt_ms,inference_ms,input_to_screen_ms,outcome,connection");
            _events = new StringBuilder();
            _events.AppendLine("wall_s,event,detail");
            _boundsRows = new StringBuilder(1 << 15);
            _boundsRows.AppendLine("seq,bounds_enabled,raw_x,raw_z,display_x,display_z,step_blocked_m,cum_divergence_m,hit_obstacle,chair_bypass,raw_anchor_dist_m,display_anchor_dist_m,chair_mismatch_m,chair_occupied");
            Bounds.Enabled = enableRoomBounds;
            Bounds.ResetSessionCounters();
            _boundsEverEnabled = enableRoomBounds;
            _hasDisplayRoot = false;
            _rtt.Clear(); _inf.Clear(); _i2s.Clear(); _shots.Clear(); _rows.Clear();
            _renderFrames = _stepsSent = _stepsOk = _late = _timeouts = _disconnects = _connects = _protocolErrors = _serverErrors = _resets = 0;
            _pendingFinishWhy = null; _pendingFinishAt = 0;
            _sessionStart = Now; _fpsWindowStart = Now; _stepWindowStart = Now;

            if (useMockServer)
            {
                _mock = new MockLiveServer(SimulationEpisodeData.ResolvePath(mockEpisode));
                try { _mock.Start(port); Event("mock_start", Path.GetFileName(mockEpisode) + " port " + port); }
                catch (Exception e) { Event("mock_start_failed", e.Message); }
            }
            _client = new LiveClient { Port = port };
            _client.Start();
            _ready = false; _resetRequested = true; _resetReason = "connect";
            _script = source == Source.Script ? InteractiveScript.Create(scriptName, this) : null;
            Event("session_start", SessionId + " source=" + source + " server=" + ServerLabel);
        }

        static double Now => Time.realtimeSinceStartupAsDouble;
        double Wall => Now - _sessionStart;
        bool IsClosingOrFinished => Finished || _pendingFinishWhy != null;

        void Update()
        {
            if (Finished) return;
            PumpEvents();
            PumpResults();
            if (!IsClosingOrFinished)
            {
                SampleInput();
                if (!IsClosingOrFinished && _client != null && _client.State == LiveClient.Link.Connected && !_client.InFlight)
                {
                    if (_resetRequested) SendReset();
                    else if (_ready && Now >= _nextStep) SendStep();
                }
            }
            UpdateCamera();
            UpdateHud();
        }

        bool _shotRoutineRunning;

        void LateUpdate()
        {
            if (Finished) return;
            if (_pendingShots.Count > 0 && !_shotRoutineRunning)
            {
                _shotRoutineRunning = true;
                StartCoroutine(CapturePendingAtEndOfFrame());
            }
            else if (_pendingFinishWhy != null && !Finished && CanFinishNow())
            {
                string why = _pendingFinishWhy;
                _pendingFinishWhy = null;
                DoFinishNow(why);
            }
        }

        bool CanFinishNow()
        {
            if (_pendingShots.Count > 0 || _shotRoutineRunning) return false;
            bool waitingNet = _pendingFinishWhy == "script end" && _client != null && _client.InFlight && (Now - _pendingFinishAt) < 1.0;
            bool waitingRender = _awaitRender.Count > 0 && (Now - _pendingFinishAt) < 0.25;
            return !waitingNet && !waitingRender;
        }

        IEnumerator CapturePendingAtEndOfFrame()
        {
            yield return new WaitForEndOfFrame();
            Canvas.ForceUpdateCanvases();
            while (_pendingShots.Count > 0) CaptureScreenshotNow(_pendingShots.Dequeue());
            _shotRoutineRunning = false;
            if (_pendingFinishWhy != null && !Finished && CanFinishNow())
            {
                string why = _pendingFinishWhy;
                _pendingFinishWhy = null;
                DoFinishNow(why);
            }
        }

        // ---------------- network ----------------
        void PumpEvents()
        {
            while (_client != null && _client.TryGetEvent(out var e))
            {
                if (e.Connected)
                {
                    _connects++;
                    _ready = false; _resetRequested = true; _resetReason = "connected #" + e.ConnectionId;
                    Event("connected", "connection " + e.ConnectionId);
                }
                else
                {
                    _disconnects++;
                    if (e.Reason.IndexOf("timeout", StringComparison.OrdinalIgnoreCase) >= 0) _timeouts++;
                    _ready = false; _resetRequested = true; // safe stop: no steps, last pose frozen
                    _awaitRender.Clear(); _inputMark = 0;
                    _lastLinkReason = e.Reason;
                    Event("disconnected", e.Reason);
                }
            }
        }

        void PumpResults()
        {
            while (_client != null && _client.TryGetResult(out var r))
            {
                if (r.ConnectionId != _client.ConnectionId) continue; // stale
                _lastRtt = r.RttMs;
                if (r.Problem != null)
                {
                    _protocolErrors++;
                    Event("protocol_error", (r.IsReset ? "reset" : "step") + " seq " + r.Seq + ": " + r.Problem);
                    continue; // the client closes the connection and reconnects
                }
                if (!r.Response.Ok)
                {
                    _serverErrors++;
                    Event("server_error", "seq " + r.Seq + ": " + r.Response.Error);
                    _ready = false; _resetRequested = true; _resetReason = "after server error";
                    continue;
                }
                _rtt.Add(r.RttMs);
                if (!double.IsNaN(r.Response.InferenceMs)) { _inf.Add(r.Response.InferenceMs); _lastInf = r.Response.InferenceMs; }
                if (r.IsReset) ApplyReset(r);
                else ApplyStep(r);
            }
        }

        void SendReset()
        {
            if (IsClosingOrFinished || _client == null) return;
            if (_client.TrySend(0, true, LiveProtocol.ResetRequest(0)))
            {
                _resetRequested = false;
                _ready = false;
                Event("reset_sent", _resetReason);
            }
        }

        void ApplyReset(LiveClient.Result r)
        {
            _resets++;
            _env = r.Response.Environment;
            _state = r.Response.State;
            _info = r.Response.Info;
            var info = _info;
            string ctxEpisode = info != null ? info.episode_id : (useMockServer ? Path.GetFileNameWithoutExtension(mockEpisode) : null);
            if (info != null)
            {
                var ck = info.checkpoint;
                string ckText = ck != null && !string.IsNullOrEmpty(ck.run_id)
                    ? string.Format(CI, "{0} kind={1} epoch={2} hidden={3} params={4} sha256={5}",
                        ck.run_id, ck.kind, ck.epoch, ck.hidden_dim, ck.param_count, ck.sha256 ?? "")
                    : "(none)";
                Event("server_info", string.Format(CI, "protocol={0} episode={1} seed={2} context_t={3} scale={4:G9} muscles={5} checkpoint=[{6}]",
                    info.protocol, info.episode_id, info.seed, info.context_t, info.human_scale, info.muscle_count, ckText));
            }
            PlaceRoom(ctxEpisode);
            PlaceChair(_env);
            Bounds.RebuildFromScene(chairRoot != null ? chairRoot.parent : null, tableRoot, decorRoots, chairRoot, sitAnchor);
            Vector3 resetRawRoot = EpisodeFile.V(_state.root_position);
            Bounds.Enabled = enableRoomBounds;
            Bounds.ResetToRaw(resetRawRoot);
            _displayRoot = resetRawRoot;
            _hasDisplayRoot = true;
            Event("bounds_layout", string.Format(CI, "enabled={0} room=[{1:F2},{2:F2}]x[{3:F2},{4:F2}] obstacles={5}",
                enableRoomBounds, Bounds.RoomMinX, Bounds.RoomMaxX, Bounds.RoomMinZ, Bounds.RoomMaxZ, Bounds.Obstacles.Count));
            poseRenderer.Show(_state);
            Gate.Reset(_env, _state);
            _seq = 0;
            _ready = true;
            _nextStep = Now + 1.0 / stepHz;
            _eLatch = false; _inputMark = 0;
            Event("reset_ok", string.Format(CI, "rtt {0:F1} ms root ({1:F3},{2:F3}) occ {3} chair {4}",
                r.RttMs, _state.root_position[0], _state.root_position[2], _state.chair_occupied, _env != null ? _env.chair_prefab : "null"));
        }

        void SendStep()
        {
            if (IsClosingOrFinished || _client == null) return;
            // V2a fix: capture phase_before strictly BEFORE Gate.Evaluate mutates Gate.Current.
            string phaseBefore = Gate.Current.ToString();
            int seq = _seq + 1;
            var g = Gate.Evaluate(_raw, _state, seq);
            if (!_client.TrySend(seq, false, LiveProtocol.StepRequest(seq, g.action))) return;
            _seq = seq;
            _stepsSent++;
            if (_raw.ePressed && !g.action.sit && !g.action.stand && !string.IsNullOrEmpty(g.reason))
                Event("gate_drop", "seq " + seq + ": " + g.reason);
            _sent = new Sent { seq = seq, raw = _raw, gate = g, inputMark = _inputMark, source = source == Source.Script ? "auto" : "manual" };
            _sentPhaseBefore = phaseBefore;
            _inputMark = 0;
            _raw.ePressed = false; _eLatch = false;
            _nextStep += 1.0 / stepHz;
            if (Now - _nextStep > 1.0 / stepHz) { _late++; _nextStep = Now + 1.0 / stepHz; }
            _script?.OnStepSent(g);
        }
        string _sentPhaseBefore = "";

        void ApplyStep(LiveClient.Result r)
        {
            if (r.Seq != _sent.seq) { Event("seq_skew", r.Seq + " vs " + _sent.seq); return; }
            _state = r.Response.State;
            poseRenderer.Show(_state);
            string outcome = Gate.Observe(_state);
            if (outcome != null) Event("gate", "seq " + r.Seq + ": " + outcome);
            Vector3 rawRoot = EpisodeFile.V(_state.root_position);
            var br = Bounds.Resolve(rawRoot, Gate.Current, _state.chair_occupied, _sent.gate.sitAvailable);
            _displayRoot = br.DisplayRoot;
            _hasDisplayRoot = true;
            if (br.Enabled && br.CumDivergenceM > 1e-6f)
                poseRenderer.transform.position = br.DisplayRoot;
            _boundsRows.Append(r.Seq.ToString(CI)).Append(',').Append(br.Enabled ? 1 : 0).Append(',')
                .Append(F(br.RawRoot.x)).Append(',').Append(F(br.RawRoot.z)).Append(',')
                .Append(F(br.DisplayRoot.x)).Append(',').Append(F(br.DisplayRoot.z)).Append(',')
                .Append(F(br.StepBlockedM)).Append(',').Append(F(br.CumDivergenceM)).Append(',')
                .Append(Csv(br.HitObstacle)).Append(',').Append(br.ChairBypass ? 1 : 0).Append(',')
                .Append(F(br.RawAnchorDistM)).Append(',').Append(F(br.DisplayAnchorDistM)).Append(',')
                .Append(F(br.ChairMismatchM)).Append(',').Append(_state.chair_occupied).Append('\n');
            _stepsOk++; _stepWindowSteps++;
            if (_sent.inputMark != 0) _awaitRender.Add(_sent.inputMark);

            var s = _state;
            var q = EpisodeFile.Q(s.root_rotation).normalized;
            var g = _sent.gate;
            var row = new StepRow { i2s = double.NaN, waiting = _sent.inputMark != 0 };
            var _stepsRow = new StringBuilder(512);
            _stepsRow.Append(r.Seq.ToString(CI)).Append(',').Append(Wall.ToString("F4", CI)).Append(',').Append(_sent.source).Append(',')
                .Append(F(_sent.raw.moveForward)).Append(',').Append(F(_sent.raw.turn)).Append(',').Append(_sent.raw.run ? 1 : 0).Append(',').Append(_sent.raw.ePressed ? 1 : 0).Append(',')
                .Append(F(g.action.moveForward)).Append(',').Append(F(g.action.turn)).Append(',').Append(g.action.run ? 1 : 0).Append(',').Append(g.action.sit ? 1 : 0).Append(',').Append(g.action.stand ? 1 : 0).Append(',')
                .Append(_sentPhaseBefore).Append(',').Append(Csv(g.reason)).Append(',').Append(g.sitAvailable ? 1 : 0).Append(',').Append(F(g.sitDistance)).Append(',').Append(F(g.sitAngle)).Append(',').Append(g.frontSide ? 1 : 0).Append(',')
                .Append(F(s.root_position[0])).Append(',').Append(F(s.root_position[1])).Append(',').Append(F(s.root_position[2])).Append(',').Append(F(q.eulerAngles.y)).Append(',').Append(F(s.body_position[1])).Append(',')
                .Append(s.chair_occupied).Append(',').Append(r.RttMs.ToString("F3", CI)).Append(',').Append(double.IsNaN(r.Response.InferenceMs) ? "" : r.Response.InferenceMs.ToString("F3", CI)).Append(',');
            row.head = _stepsRow.ToString();
            row.tail = "," + Csv(outcome ?? "") + "," + r.ConnectionId;
            _rows.Add(row);
        }
        class StepRow { public string head, tail; public double i2s; public bool waiting; }
        readonly List<StepRow> _rows = new List<StepRow>();

        void OnEndCamera(ScriptableRenderContext ctx, Camera cam)
        {
            if (cam != _cam || !Application.isPlaying || Finished) return;
            _renderFrames++; _fpsWindowFrames++;
            double t = Now;
            if (t - _fpsWindowStart >= 1.0) { _fps = _fpsWindowFrames / (t - _fpsWindowStart); _fpsWindowFrames = 0; _fpsWindowStart = t; }
            if (t - _stepWindowStart >= 1.0) { _stepHzMeasured = _stepWindowSteps / (t - _stepWindowStart); _stepWindowSteps = 0; _stepWindowStart = t; }
            if (_awaitRender.Count > 0)
            {
                long nowTicks = LiveClient.Now;
                double ms = 0;
                foreach (var mark in _awaitRender) { ms = LiveClient.TicksToMs(nowTicks - mark); _i2s.Add(ms); }
                _lastI2s = ms;
                _awaitRender.Clear();
                for (int i = _rows.Count - 1; i >= 0 && i >= _rows.Count - 8; i--)
                    if (_rows[i].waiting) { _rows[i].i2s = ms; _rows[i].waiting = false; }
            }
        }

        // ---------------- input ----------------
        void SampleInput()
        {
            var raw = new InteractiveGate.Raw();
            bool ePress = false;
            if (_script != null)
            {
                _script.Tick(ref raw, ref ePress);
            }
            else
            {
#if ENABLE_INPUT_SYSTEM
                var kb = Keyboard.current;
                if (kb != null)
                {
                    raw.moveForward = kb.wKey.isPressed ? InteractiveGate.MoveForwardKey : 0f;
                    raw.turn = (kb.aKey.isPressed ? -1f : 0f) + (kb.dKey.isPressed ? 1f : 0f);
                    raw.run = kb.leftShiftKey.isPressed || kb.rightShiftKey.isPressed;
                    ePress = kb.eKey.wasPressedThisFrame;
                    if (kb.rKey.wasPressedThisFrame) RequestReset("R key");
                    if (kb.bKey.wasPressedThisFrame) SetRoomBounds(!enableRoomBounds, "B key");
                    if (kb.f12Key.wasPressedThisFrame) Screenshot("manual");
                }
#endif
            }
            if (ePress) _eLatch = true;
            raw.ePressed = _eLatch;
            bool changed = raw.moveForward != _lastRaw.moveForward || raw.turn != _lastRaw.turn || raw.run != _lastRaw.run || (ePress && !_lastE);
            if (changed && _inputMark == 0) _inputMark = LiveClient.Now;
            _lastRaw = raw; _lastE = ePress;
            _raw = raw;
        }

        public void SetRoomBounds(bool enabled, string reason)
        {
            enableRoomBounds = enabled;
            if (enabled) _boundsEverEnabled = true;
            Vector3 rawRoot = _state != null ? EpisodeFile.V(_state.root_position) : Vector3.zero;
            Bounds.SetEnabled(enabled, rawRoot);
            if (_state != null)
            {
                _displayRoot = enabled ? new Vector3(Bounds.DisplayXZ.x, rawRoot.y, Bounds.DisplayXZ.y) : rawRoot;
                _hasDisplayRoot = true;
                poseRenderer.transform.position = _displayRoot;
            }
            Event("bounds_toggle", string.Format(CI, "enabled={0} reason={1} seq={2}", enabled, reason ?? "", _seq));
        }

        public void RequestReset(string reason)
        {
            _ready = false; _resetRequested = true; _resetReason = reason;
            Event("reset_requested", reason);
        }

        public void DropConnection(string reason)
        {
            Event("drop_requested", reason);
            _client?.Drop(reason);
        }

        public MockLiveServer Mock => _mock;

        // ---------------- scene ----------------
        void PlaceRoom(string episodeId)
        {
            if (tableRoot == null) return;
            if (!P2ManifestLookup.TryGetLayout(episodeId, out var layout) || layout == null)
            {
                tableRoot.gameObject.SetActive(false);
                Event("room_layout", "no P2 manifest layout for " + (episodeId ?? "(none)") + ": table hidden, decor default");
                return;
            }
            tableRoot.gameObject.SetActive(true);
            tableRoot.SetPositionAndRotation(layout.table, Quaternion.Euler(0f, layout.tableYaw, 0f));
            if (decorRoots != null && layout.decor != null)
            {
                int n = Mathf.Min(decorRoots.Length, layout.decor.Length);
                for (int i = 0; i < n; i++)
                {
                    var r = decorRoots[i];
                    var mr = r != null ? r.GetComponentInChildren<Renderer>() : null;
                    if (mr == null) continue;
                    r.position = Vector3.zero;
                    var b = mr.bounds;
                    var t = layout.decor[i];
                    r.position = new Vector3(t.center.x - b.center.x, t.min.y - b.min.y, t.center.z - b.center.z);
                }
            }
            Event("room_layout", "P2 manifest layout of " + episodeId + " (table + " + (layout.decor != null ? layout.decor.Length : 0) + " decor)");
        }

        void PlaceChair(LiveProtocol.Environment env)
        {
            bool has = env != null && !string.IsNullOrEmpty(env.chair_prefab);
            chairRoot.gameObject.SetActive(has);
            if (!has) return;
            var p = EpisodeFile.V(env.sit_anchor_position);
            var q = EpisodeFile.Q(env.sit_anchor_rotation).normalized;
            // SitAnchor local rotation is identity, so the chair root takes the anchor rotation and is offset by the local anchor.
            chairRoot.rotation = q * Quaternion.Inverse(sitAnchor.localRotation);
            chairRoot.position = p - chairRoot.rotation * Vector3.Scale(sitAnchor.localPosition, chairRoot.lossyScale);
            float err = (sitAnchor.position - p).magnitude;
            Event("chair_placed", string.Format(CI, "anchor ({0:F4},{1:F4},{2:F4}) yaw {3:F2} chairRoot y {4:F4} anchor error {5:E2} m {6}",
                p.x, p.y, p.z, q.eulerAngles.y, chairRoot.position.y, err, env.chair_prefab));
        }

        Vector3 _camPivot; float _camDist; bool _camInit;
        void UpdateCamera()
        {
            if (cameraRig == null || _state == null) return;
            var root = _hasDisplayRoot ? _displayRoot : EpisodeFile.V(_state.root_position);
            Vector3 a = root, b = chairRoot.gameObject.activeSelf ? sitAnchor.position : root;
            var mid = (a + b) * 0.5f; mid.y = 0.85f;
            float sep = new Vector2(a.x - b.x, a.z - b.z).magnitude;
            float dist = Mathf.Clamp(sep * 1.25f + 2.4f, 2.6f, 7.5f);
            if (!_camInit) { _camPivot = mid; _camDist = dist; _camInit = true; }
            float k = 1f - Mathf.Exp(-Time.unscaledDeltaTime * 3f);
            _camPivot = Vector3.Lerp(_camPivot, mid, k);
            _camDist = Mathf.Lerp(_camDist, dist, k);
            cameraRig.pivot = _camPivot;
            cameraRig.distance = _camDist;
            cameraRig.Apply();
        }

        void UpdateHud()
        {
            if (hud == null) return;
            string link;
            Color bar;
            var st = _client != null ? _client.State : LiveClient.Link.Stopped;
            if (st == LiveClient.Link.Connected && _ready) { link = "연결됨 · 조작 가능"; bar = InteractiveHud.Good; }
            else if (st == LiveClient.Link.Connected) { link = "연결됨 · 초기화 대기"; bar = InteractiveHud.Warn; }
            else { link = "연결 끊김 · 안전 정지 · 재연결 시도 중"; bar = InteractiveHud.Bad; }
            string reason = st == LiveClient.Link.Connected ? "" : "\n이유: " + (string.IsNullOrEmpty(_lastLinkReason) ? _client?.LastReason : _lastLinkReason);
            string boundsText = enableRoomBounds
                ? string.Format(CI, "\n경계 보정: 켜짐(표시전용) · 괴리 {0:F2} m{1}", Bounds.LastCumDivergenceM, string.IsNullOrEmpty(Bounds.LastHitObstacle) ? "" : " · " + Bounds.LastHitObstacle)
                : "\n경계 보정: 꺼짐 (원본 모델)";
            hud.SetStatus(string.Format(CI,
                "서버 {0} ({1} {2}:{3}) · 연결 #{4}\n입력: {5} · seq {6} · 위상 {7}\n점유 {8} · {9}{10}{11}",
                link, ServerLabel, LiveProtocol.Host, port, _client != null ? _client.ConnectionId : 0,
                source == Source.Script ? "자동 스크립트(" + scriptName + ")" : "수동 키보드", _seq, Gate.Current,
                _state != null ? _state.chair_occupied : 0, Gate.LastOutcome, boundsText, reason), bar);

            hud.SetMetrics(string.Format(CI,
                "FPS {0:F1} · 스텝 {1:F1} Hz (목표 {2:F0})\n왕복 {3} ms (중앙 {4}, p95 {5})\n샘플→렌더 {6} ms (중앙 {7})\n추론 {8} ms (중앙 {9})\n지연 스텝 {10} · 타임아웃 {11} · 재연결 {12}\n프로토콜 오류 {13} · 서버 오류 {14}",
                _fps, _stepHzMeasured, stepHz, Ms(_lastRtt), Ms(Pct(_rtt, 50)), Ms(Pct(_rtt, 95)), Ms(_lastI2s), Ms(Pct(_i2s, 50)),
                Ms(_lastInf), Ms(Pct(_inf, 50)), _late, _timeouts, Math.Max(0, _connects - 1), _protocolErrors, _serverErrors));

            var r = new InteractiveGate.Result();
            Gate.SitCheck(_state, ref r);
            if (!Gate.HasChair) hud.SetSit("의자 없음 · 착석 불가", InteractiveHud.Neutral);
            else if (Gate.Current == InteractiveGate.Phase.SitPending) hud.SetSit("착석 중… (입력 차단)", InteractiveHud.Warn);
            else if (Gate.Current == InteractiveGate.Phase.Seated)
            {
                if (Gate.CanStandAt(_state, _seq + 1, out int stepsSinceSit))
                    hud.SetSit("착석 상태 · E로 기립", InteractiveHud.Good);
                else if (Gate.AcceptedSitActionIndex >= 0)
                    hud.SetSit(string.Format(CI, "착석 전환 마무리 중 ({0}/{1} · E 차단)", Math.Max(0, stepsSinceSit), InteractiveGate.StandMinStepsAfterSit), InteractiveHud.Warn);
                else
                    hud.SetSit("자발 점유 (수락 sit 없음 · E 차단)", InteractiveHud.Warn);
            }
            else if (Gate.Current == InteractiveGate.Phase.StandPending) hud.SetSit("기립 중… (입력 차단)", InteractiveHud.Warn);
            else if (r.sitAvailable) hud.SetSit(string.Format(CI, "착석 가능 · E\n거리 {0:F2} m · 각도 {1:F0}°", r.sitDistance, r.sitAngle), InteractiveHud.Good);
            else hud.SetSit(string.Format(CI, "착석 불가{0}\n거리 {1:F2} m (≤0.7) · 각도 {2:F0}° (≤60)", r.frontSide ? "" : " · 의자 뒤쪽", r.sitDistance, r.sitAngle), InteractiveHud.Neutral);
        }

        // ---------------- output ----------------
        public string Screenshot(string label)
        {
            if (!captureScreenshots || _cam == null || _sessionDir == null) return null;
            _pendingShots.Enqueue(label);
            return label;
        }

        string CaptureScreenshotNow(string label)
        {
            if (!captureScreenshots || _cam == null || _sessionDir == null) return null;
            int w = 1280, h = 720;
            var rt = RenderTexture.GetTemporary(w, h, 24);
            var prev = _cam.targetTexture;
            _cam.targetTexture = rt;
            _cam.Render();
            _cam.targetTexture = prev;
            var prevActive = RenderTexture.active;
            RenderTexture.active = rt;
            var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            tex.Apply();
            RenderTexture.active = prevActive;
            RenderTexture.ReleaseTemporary(rt);
            string name = string.Format(CI, "{0:D2}_{1}_seq{2}.png", _shots.Count, label, _seq);
            File.WriteAllBytes(Path.Combine(_sessionDir, name), tex.EncodeToPNG());
            Destroy(tex);
            _shots.Add(name);
            Event("screenshot", name);
            return name;
        }

        public void Event(string kind, string detail)
        {
            if (_events == null) return;
            _events.Append(Wall.ToString("F4", CI)).Append(',').Append(kind).Append(',').Append(Csv(detail)).Append('\n');
            Debug.Log("[LCWM-U2] " + kind + ": " + detail);
        }

        public void Finish(string why)
        {
            if (Finished) return;
            _pendingFinishWhy = why;
            _pendingFinishAt = Now;
            if (CanFinishNow())
            {
                _pendingFinishWhy = null;
                DoFinishNow(why);
            }
        }

        void DoFinishNow(string why)
        {
            if (Finished) return;
            PumpResults(); // drain any response already queued by the worker before computing counters/writing CSV
            _ready = false;
            _resetRequested = false;
            int unrecorded = Math.Max(0, _stepsSent - _stepsOk);
            bool inFlight = _client != null && _client.InFlight;
            if (unrecorded > 0 || inFlight)
                Event("unrecorded_at_end", string.Format(CI, "last_seq_sent={0} steps_sent={1} steps_ok={2} unrecorded={3} in_flight={4}", _seq, _stepsSent, _stepsOk, unrecorded, inFlight));
            Event("session_end", why);
            WriteOutputs(unrecorded, inFlight);
            Finished = true;
            // Close client/mock immediately on session_end so no async socket send can ever occur post-finish.
            _client?.Dispose(); _client = null;
            _mock?.Dispose(); _mock = null;
        }

        void WriteOutputs(int unrecordedAtEnd = 0, bool inFlightAtEnd = false)
        {
            if (_sessionDir == null) return;
            foreach (var row in _rows)
                _steps.Append(row.head).Append(double.IsNaN(row.i2s) ? "" : row.i2s.ToString("F3", CI)).Append(row.tail).Append('\n');
            _rows.Clear();
            File.WriteAllText(Path.Combine(_sessionDir, "steps.csv"), _steps.ToString(), new UTF8Encoding(false));
            File.WriteAllText(Path.Combine(_sessionDir, "events.csv"), _events.ToString(), new UTF8Encoding(false));
            bool writeBoundsCsv = _boundsEverEnabled || (!string.IsNullOrEmpty(outputDir) && outputDir.IndexOf("bounds", StringComparison.OrdinalIgnoreCase) >= 0);
            if (writeBoundsCsv && _boundsRows != null)
                File.WriteAllText(Path.Combine(_sessionDir, "bounds_steps.csv"), _boundsRows.ToString(), new UTF8Encoding(false));
            var sb = new StringBuilder();
            sb.Append("{\n");
            sb.Append("  \"session_id\": \"").Append(SessionId).Append("\",\n");
            sb.Append("  \"protocol\": \"").Append(LiveProtocol.ProtocolName).Append("\",\n");
            sb.Append("  \"server\": \"").Append(ServerLabel).Append("\",\n");
            if (useMockServer) sb.Append("  \"mock_episode\": \"").Append(mockEpisode).Append("\",\n");
            sb.Append("  \"server_info\": ").Append(_info != null ? JsonUtility.ToJson(_info) : "null").Append(",\n");
            sb.Append("  \"input_source\": \"").Append(source == Source.Script ? "auto" : "manual").Append("\",\n");
            sb.Append("  \"script\": ").Append(source == Source.Script ? "\"" + scriptName + "\"" : "null").Append(",\n");
            sb.Append("  \"editor\": ").Append(Application.isEditor ? "true" : "false").Append(",\n");
            sb.Append("  \"wall_s\": ").Append(Wall.ToString("F3", CI)).Append(",\n");
            sb.Append("  \"last_seq_sent\": ").Append(_seq).Append(",\n");
            sb.Append("  \"steps_sent\": ").Append(_stepsSent).Append(",\n");
            sb.Append("  \"steps_ok\": ").Append(_stepsOk).Append(",\n");
            sb.Append("  \"unrecorded_responses_at_end\": ").Append(unrecordedAtEnd).Append(",\n");
            sb.Append("  \"in_flight_at_end\": ").Append(inFlightAtEnd ? "true" : "false").Append(",\n");
            sb.Append("  \"render_frames\": ").Append(_renderFrames).Append(",\n");
            sb.Append("  \"render_fps_mean\": ").Append(J(_renderFrames / Math.Max(1e-6, Wall))).Append(",\n");
            sb.Append("  \"late_steps\": ").Append(_late).Append(",\n");
            sb.Append("  \"resets\": ").Append(_resets).Append(", \"connects\": ").Append(_connects).Append(", \"disconnects\": ").Append(_disconnects)
              .Append(", \"timeouts\": ").Append(_timeouts).Append(", \"protocol_errors\": ").Append(_protocolErrors).Append(", \"server_errors\": ").Append(_serverErrors).Append(",\n");
            sb.Append("  \"rtt_ms\": ").Append(Stats(_rtt)).Append(",\n");
            sb.Append("  \"inference_ms\": ").Append(Stats(_inf)).Append(",\n");
            string i2sStats = Stats(_i2s);
            sb.Append("  \"input_to_screen_ms\": ").Append(i2sStats).Append(",\n");
            sb.Append("  \"input_sample_to_camera_render_end_ms\": ").Append(i2sStats).Append(",\n");
            sb.Append("  \"input_to_screen_definition\": \"SampleInput() input-change tick to RenderPipelineManager.endCameraRendering (includes 30 Hz step pacing wait; excludes OS input driver and display scanout)\",\n");
            sb.Append("  \"gate\": {\"sit_accepted\": ").Append(Gate.SitAccepted).Append(", \"sit_occupied\": ").Append(Gate.SitOccupied)
              .Append(", \"sit_failed\": ").Append(Gate.SitFailed).Append(", \"stand_accepted\": ").Append(Gate.StandAccepted)
              .Append(", \"stand_released\": ").Append(Gate.StandReleased).Append(", \"stand_failed\": ").Append(Gate.StandFailed)
              .Append(", \"stand_rejected_settling\": ").Append(Gate.StandRejectedSettling)
              .Append(", \"stand_rejected_spontaneous\": ").Append(Gate.StandRejectedSpontaneous)
              .Append(", \"spontaneous_occupancies\": ").Append(Gate.SpontaneousOccupancies)
              .Append(", \"occupancy_lost_without_stand\": ").Append(Gate.OccupancyLostWithoutStand).Append("},\n");
            sb.Append("  \"display_bounds\": {\"display_only_not_model_metric\": true, \"enabled_default\": false, \"enabled_final\": ")
              .Append(enableRoomBounds ? "true" : "false").Append(", \"ever_enabled\": ").Append(_boundsEverEnabled ? "true" : "false")
              .Append(", \"total_steps\": ").Append(Bounds.TotalSteps).Append(", \"enabled_steps\": ").Append(Bounds.EnabledSteps)
              .Append(", \"clamped_steps\": ").Append(Bounds.ClampedSteps)
              .Append(", \"max_step_blocked_m\": ").Append(J(Bounds.MaxStepBlockedM))
              .Append(", \"max_cum_divergence_m\": ").Append(J(Bounds.MaxCumDivergenceM))
              .Append(", \"final_cum_divergence_m\": ").Append(J(Bounds.LastCumDivergenceM))
              .Append(", \"max_chair_dist_mismatch_m\": ").Append(J(Bounds.MaxChairMismatchM))
              .Append(", \"hit_counts\": {")
              .Append(string.Join(", ", Bounds.HitCounts.OrderBy(kv => kv.Key, StringComparer.Ordinal).Select(kv => "\"" + kv.Key.Replace("\"", "'") + "\": " + kv.Value)))
              .Append("}},\n");
            sb.Append("  \"script_result\": ").Append(_script != null ? "\"" + _script.ResultText.Replace("\"", "'") + "\"" : "null").Append(",\n");
            sb.Append("  \"screenshots\": [").Append(string.Join(", ", _shots.Select(s => "\"" + s + "\""))).Append("]\n}\n");
            File.WriteAllText(Path.Combine(_sessionDir, "summary.json"), sb.ToString(), new UTF8Encoding(false));
            Debug.Log("[LCWM-U2] wrote " + _sessionDir);
        }

        void EndSession()
        {
            _pendingShots.Clear();
            _pendingFinishWhy = null;
            if (_client == null && _mock == null) return;
            if (!Finished) DoFinishNow("session closed");
            _client?.Dispose(); _client = null;
            _mock?.Dispose(); _mock = null;
        }

        void OnDestroy()
        {
            RenderPipelineManager.endCameraRendering -= OnEndCamera;
            EndSession();
            if (Instance == this) Instance = null;
        }

        // ---------------- helpers ----------------
        static string F(float v) { return float.IsNaN(v) ? "" : v.ToString("G6", CI); }
        static string Csv(string s) { if (string.IsNullOrEmpty(s)) return ""; return "\"" + s.Replace("\"", "'") + "\""; }
        static string Ms(double v) { return double.IsNaN(v) ? "-" : v.ToString("F1", CI); }
        static string J(double v) { return double.IsNaN(v) || double.IsInfinity(v) ? "null" : v.ToString("G6", CI); }

        public static double Pct(List<double> xs, double p)
        {
            if (xs.Count == 0) return double.NaN;
            var a = xs.OrderBy(x => x).ToArray();
            double idx = (a.Length - 1) * p / 100.0;
            int lo = (int)Math.Floor(idx), hi = (int)Math.Ceiling(idx);
            return a[lo] + (a[hi] - a[lo]) * (idx - lo);
        }

        static string Stats(List<double> xs)
        {
            if (xs.Count == 0) return "{\"n\": 0}";
            return string.Format(CI, "{{\"n\": {0}, \"mean\": {1}, \"median\": {2}, \"p95\": {3}, \"max\": {4}}}",
                xs.Count, J(xs.Average()), J(Pct(xs, 50)), J(Pct(xs, 95)), J(xs.Max()));
        }
    }
}
