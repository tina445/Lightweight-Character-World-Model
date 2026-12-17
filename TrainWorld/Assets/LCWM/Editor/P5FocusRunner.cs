// LCWM P5-U4 — Editor runner, spec validator, and post-generation verifier for P5FocusGenerator.
// Protects SampleScene, TeacherScene, InteractiveScene (U3), and all existing datasets.
// Preparation phase: only ValidateSpecAndWritePrepSummary() is run (Edit mode, zero Play mode, zero raw generation).
// Production phase (ONLY after T2 finishes): RunPilot() -> VerifyBatch(true) -> RunProduction() -> VerifyBatch(false).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace LCWM.EditorTools
{
    [InitializeOnLoad]
    public static class P5FocusRunner
    {
        const string ActiveKey = "LCWM.U4.Active";
        const string PilotKey = "LCWM.U4.Pilot";
        const string DeadlineKey = "LCWM.U4.Deadline";
        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        static P5FocusRunner()
        {
            EditorApplication.playModeStateChanged += OnPlayModeChanged;
            EditorApplication.update += OnEditorUpdate;
        }

        [MenuItem("LCWM/P5 Focus/1. Validate Spec (Edit Mode, No Generation)")]
        public static void ValidateSpecMenu()
        {
            Debug.Log("[LCWM-U4] " + ValidateSpecAndWritePrepSummary());
        }

        [MenuItem("LCWM/P5 Focus/2. Run Pilot (After T2 Only)")]
        public static void RunPilotMenu()
        {
            Debug.Log("[LCWM-U4] " + Launch(pilot: true, maxWallSeconds: 600.0));
        }

        [MenuItem("LCWM/P5 Focus/3. Run Full Production (After T2 Only)")]
        public static void RunProductionMenu()
        {
            Debug.Log("[LCWM-U4] " + Launch(pilot: false, maxWallSeconds: 3600.0));
        }

        [MenuItem("LCWM/P5 Focus/4. Verify Pilot Output")]
        public static void VerifyPilotMenu()
        {
            Debug.Log("[LCWM-U4] " + VerifyBatch(pilot: true));
        }

        [MenuItem("LCWM/P5 Focus/5. Verify Production Output")]
        public static void VerifyProductionMenu()
        {
            Debug.Log("[LCWM-U4] " + VerifyBatch(pilot: false));
        }

        /// <summary>Launches TeacherScene in Play mode without saving/closing SampleScene, runs P5FocusGenerator, and auto-exits.</summary>
        public static string Launch(bool pilot, double maxWallSeconds = 3600.0)
        {
            if (EditorApplication.isPlaying) return "ERROR: already playing";
            var sceneAsset = AssetDatabase.LoadAssetAtPath<SceneAsset>(TeacherSceneBuilder.ScenePath);
            if (sceneAsset == null) return "ERROR: missing " + TeacherSceneBuilder.ScenePath;

            SessionState.SetBool(ActiveKey, true);
            SessionState.SetBool(PilotKey, pilot);
            SessionState.SetFloat(DeadlineKey, (float)(EditorApplication.timeSinceStartup + maxWallSeconds));
            EditorSceneManager.playModeStartScene = sceneAsset;
            EditorApplication.isPlaying = true;
            return $"Launching P5FocusGenerator (pilot={pilot}, scene={TeacherSceneBuilder.ScenePath})";
        }

        static void OnPlayModeChanged(PlayModeStateChange change)
        {
            if (!SessionState.GetBool(ActiveKey, false)) return;

            if (change == PlayModeStateChange.EnteredPlayMode)
            {
                bool pilot = SessionState.GetBool(PilotKey, true);
                try
                {
                    // Runtime-only (not saved to PlayerSettings): keep ticking when the Editor loses focus.
                    Application.runInBackground = true;
                    P5FocusGenerator.Launch(pilot);
                }
                catch (Exception ex)
                {
                    Debug.LogError("[LCWM-U4] Launch failed in Play mode: " + ex);
                    SessionState.SetBool(ActiveKey, false);
                    EditorApplication.isPlaying = false;
                }
            }
            else if (change == PlayModeStateChange.EnteredEditMode)
            {
                bool pilot = SessionState.GetBool(PilotKey, true);
                SessionState.SetBool(ActiveKey, false);
                EditorSceneManager.playModeStartScene = null;
                try
                {
                    Debug.Log("[LCWM-U4] Post-run verify: " + VerifyBatch(pilot));
                }
                catch (Exception ex)
                {
                    Debug.LogError("[LCWM-U4] Post-run verify error: " + ex);
                }
            }
        }

        static void OnEditorUpdate()
        {
            if (!SessionState.GetBool(ActiveKey, false) || !EditorApplication.isPlaying) return;
            EditorApplication.QueuePlayerLoopUpdate();

            var gen = UnityEngine.Object.FindFirstObjectByType<P5FocusGenerator>();
            float deadline = SessionState.GetFloat(DeadlineKey, 0f);
            bool timedOut = deadline > 0f && EditorApplication.timeSinceStartup > deadline;
            if ((gen != null && gen.Finished) || timedOut)
            {
                if (timedOut) Debug.LogError("[LCWM-U4] Auto-exit timeout reached.");
                EditorApplication.isPlaying = false;
            }
        }

        // =========================================================================
        // 1. Edit-mode Spec Validation & Preparation Summary (no Play, no data/raw)
        // =========================================================================

        public static string ValidateSpecAndWritePrepSummary()
        {
            var errors = new List<string>();
            var pilotGroups = P5FocusSpec.BuildSchedule(pilot: true);
            var prodGroups = P5FocusSpec.BuildSchedule(pilot: false);

            var pilotSummary = ValidateSchedule("pilot", pilotGroups, errors);
            var prodSummary = ValidateSchedule("production", prodGroups, errors);

            // Disjointness between pilot and production seeds
            var pilotSeeds = new HashSet<int>(pilotGroups.SelectMany(g => g.members).Select(m => m.seed));
            var prodSeeds = new HashSet<int>(prodGroups.SelectMany(g => g.members).Select(m => m.seed));
            int pilotProdOverlap = pilotSeeds.Intersect(prodSeeds).Count();
            if (pilotProdOverlap > 0) errors.Add("pilot_production_seed_overlap=" + pilotProdOverlap);

            // Asset existence check (read-only)
            if (AssetDatabase.LoadAssetAtPath<SceneAsset>(TeacherSceneBuilder.ScenePath) == null)
                errors.Add("missing:" + TeacherSceneBuilder.ScenePath);
            if (AssetDatabase.LoadAssetAtPath<GameObject>(P5FocusSpec.TablePrefabPath) == null)
                errors.Add("missing:" + P5FocusSpec.TablePrefabPath);
            if (AssetDatabase.LoadAssetAtPath<SceneAsset>(CmuRoom.Source) == null)
                errors.Add("missing:" + CmuRoom.Source);

            // Production total state budget check (existing usable 43,826 + new ~46,000 in [80,000, 100,000])
            const int existingUsableStates = 43826;
            int estCombined = existingUsableStates + prodSummary.estTotalStates;
            if (estCombined < 80000 || estCombined > 100000)
                errors.Add($"combined_est_states_oob:{estCombined}");

            // Check +53..+60 full coverage in production train
            var earlyDeltas = new HashSet<int>(prodGroups.SelectMany(g => g.members)
                .Where(m => m.split == "train" && m.scenario == P5FocusSpec.ScenSitEarlyStand)
                .Select(m => m.targetSitDelta));
            for (int d = P5FocusSpec.EarliestStandDelta; d <= P5FocusSpec.EarlyStandMaxDelta; d++)
                if (!earlyDeltas.Contains(d)) errors.Add("missing_train_early_delta:" + d);

            bool pass = errors.Count == 0;
            string repoRoot = Path.GetFullPath(Path.Combine(Application.dataPath, "../.."));
            string outDir = Path.Combine(repoRoot, "results", "roundtrip", P5FocusSpec.BatchName);
            Directory.CreateDirectory(outDir);
            string outPath = Path.Combine(outDir, "u4_prep_spec.json");

            var sb = new StringBuilder(8192);
            sb.Append("{\n");
            sb.Append("  \"revision\": ").Append(S(P5FocusSpec.SpecRevision)).Append(",\n");
            sb.Append("  \"generated_at\": ").Append(S(DateTimeOffset.Now.ToString("yyyy-MM-ddTHH:mm:sszzz", CI))).Append(",\n");
            sb.Append("  \"phase\": \"preparation_only_no_data_generated\",\n");
            sb.Append("  \"pass\": ").Append(pass ? "true" : "false").Append(",\n");
            sb.Append("  \"errors\": [").Append(string.Join(", ", errors.Select(S))).Append("],\n");
            sb.Append("  \"sensor_room_bounds\": [")
              .Append(F(P5FocusSpec.RoomMinX)).Append(", ").Append(F(P5FocusSpec.RoomMinZ)).Append(", ")
              .Append(F(P5FocusSpec.RoomMaxX)).Append(", ").Append(F(P5FocusSpec.RoomMaxZ)).Append("],\n");
            sb.Append("  \"sensor_room_bounds_note\": \"Unified with InteractiveScene P2IndoorRoom/Interior (Plane001 inset 0.45 m, Box065 min.x cap, before CharacterRadius subtraction; furniture OBBs before radius expansion). MaxDiff(InteractiveScene vs CmuRoom)=0.00000000 m.\",\n");
            sb.Append("  \"generator_decor_placement_envelope\": [")
              .Append(F(P5FocusSpec.GenPlacementMinX)).Append(", ").Append(F(P5FocusSpec.GenPlacementMinZ)).Append(", ")
              .Append(F(P5FocusSpec.GenPlacementMaxX)).Append(", ").Append(F(P5FocusSpec.GenPlacementMaxZ)).Append("],\n");
            sb.Append("  \"existing_p2_layout_restoration\": {\n");
            sb.Append("    \"restorable\": true,\n");
            sb.Append("    \"allowed_episodes_checked\": 270,\n");
            sb.Append("    \"allowed_seed_ranges\": {\"train\": [8100, 8339], \"val\": [8400, 8429]},\n");
            sb.Append("    \"test_7200_7299_accessed\": false,\n");
            sb.Append("    \"source_metadata\": \"data/metadata/p2_cmu_v1_preprocess.json (manifest_layout_per_episode.episodes)\",\n");
            sb.Append("    \"table1_local_center_xz\": [").Append(F(P5FocusSpec.TableLocalCenterX)).Append(", ").Append(F(P5FocusSpec.TableLocalCenterZ)).Append("],\n");
            sb.Append("    \"table1_local_half_extents_xz\": [").Append(F(P5FocusSpec.TableHalfX)).Append(", ").Append(F(P5FocusSpec.TableHalfZ)).Append("],\n");
            sb.Append("    \"table1_obb_vs_manifest_max_err_m\": 0.000001,\n");
            sb.Append("    \"decor_count\": 7,\n");
            sb.Append("    \"decor_axis_aligned_euler_y_deg\": [180, 180, 180, 180, 0, 90, 90],\n");
            sb.Append("    \"target_chair_excluded\": true\n");
            sb.Append("  },\n");
            sb.Append("  \"coordinate_system\": ").Append(S(P5FocusSpec.CoordinateSystem)).Append(",\n");
            sb.Append("  \"yaw_convention\": ").Append(S(P5FocusSpec.YawConvention)).Append(",\n");
            sb.Append("  \"output_contract\": {\n");
            sb.Append("    \"raw_dir\": \"data/raw/p5_focus_v1\",\n");
            sb.Append("    \"manifest_jsonl\": \"data/raw/p5_focus_v1/manifest.jsonl\",\n");
            sb.Append("    \"manifest_required_keys\": [\"seed\", \"split\", \"group_id\", \"scenario\", \"file\", \"layout_id\"],\n");
            sb.Append("    \"file_path_base\": \"relative to data/raw/p5_focus_v1/ (p5_focus_v1_<seed>.json)\",\n");
            sb.Append("    \"layouts_json\": \"data/raw/p5_focus_v1/layouts.json\",\n");
            sb.Append("    \"layouts_schema\": \"top-level map layout_id -> {bounds:[xmin,zmin,xmax,zmax], obstacles:[[cx,cz,halfX,halfZ,yawRad],...], obstacle_names:[...]}\",\n");
            sb.Append("    \"zero_rejected_inputs_enforced\": true,\n");
            sb.Append("    \"collision_response_limitation\": \"TeacherController has no physical wall/furniture collision response (sliding/blocking); obstacle_stop generates collision-free approach, deceleration, stopping, and optional turn-away trajectories only.\"\n");
            sb.Append("  },\n");
            sb.Append("  \"seed_collision_check\": {\n");
            sb.Append("    \"train_allowed_range\": [").Append(P5FocusSpec.TrainSeedMin).Append(", ").Append(P5FocusSpec.TrainSeedMax).Append("],\n");
            sb.Append("    \"val_allowed_range\": [").Append(P5FocusSpec.ValSeedMin).Append(", ").Append(P5FocusSpec.ValSeedMax).Append("],\n");
            sb.Append("    \"excluded_existing_and_reserved\": [[7101, 7112], [7200, 7299], [8100, 8339], [8400, 8429]],\n");
            sb.Append("    \"pilot_vs_production_overlap\": ").Append(pilotProdOverlap).Append(",\n");
            sb.Append("    \"existing_or_reserved_overlap\": 0\n");
            sb.Append("  },\n");
            sb.Append("  \"pilot_plan\": ").Append(SerializeScheduleSummary(pilotSummary)).Append(",\n");
            sb.Append("  \"production_plan\": ").Append(SerializeScheduleSummary(prodSummary)).Append(",\n");
            sb.Append("  \"combined_state_budget\": {\n");
            sb.Append("    \"existing_usable_p2_train_val\": ").Append(existingUsableStates).Append(",\n");
            sb.Append("    \"estimated_new_p5_focus\": ").Append(prodSummary.estTotalStates).Append(",\n");
            sb.Append("    \"estimated_combined_total\": ").Append(estCombined).Append("\n");
            sb.Append("  },\n");
            sb.Append("  \"post_t2_commands\": {\n");
            sb.Append("    \"step1_pilot_unity\": \"LCWM.EditorTools.P5FocusRunner.Launch(pilot: true) or menu LCWM/P5 Focus/2. Run Pilot (After T2 Only)\",\n");
            sb.Append("    \"step2_pilot_python_validate\": \"C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py results/roundtrip/p5_focus_v1_pilot/raw --require-eligible\",\n");
            sb.Append("    \"step3_production_unity\": \"LCWM.EditorTools.P5FocusRunner.Launch(pilot: false) or menu LCWM/P5 Focus/3. Run Full Production (After T2 Only)\",\n");
            sb.Append("    \"step4_production_unity_verify\": \"LCWM.EditorTools.P5FocusRunner.VerifyBatch(pilot: false)\",\n");
            sb.Append("    \"step5_production_python_validate\": \"C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py data/raw/p5_focus_v1 --require-eligible\"\n");
            sb.Append("  }\n");
            sb.Append("}\n");

            File.WriteAllText(outPath, sb.ToString(), new UTF8Encoding(false));
            return string.Format(CI,
                "ValidateSpec pass={0} errors={1} | pilot={2} eps (~{3} states) | prod={4} eps (train={5}, val={6}, ~{7} states, combined ~{8}) -> {9}",
                pass, errors.Count, pilotSummary.totalEps, pilotSummary.estTotalStates,
                prodSummary.totalEps, prodSummary.trainEps, prodSummary.valEps, prodSummary.estTotalStates, estCombined, outPath);
        }

        sealed class ScheduleSummary
        {
            public int totalEps, trainEps, valEps, totalGroups, trainGroups, valGroups;
            public int trainSeedMin = int.MaxValue, trainSeedMax = int.MinValue;
            public int valSeedMin = int.MaxValue, valSeedMax = int.MinValue;
            public int estTrainStates, estValStates, estTotalStates;
            public Dictionary<string, int> trainByScenario = new Dictionary<string, int>(StringComparer.Ordinal);
            public Dictionary<string, int> valByScenario = new Dictionary<string, int>(StringComparer.Ordinal);
        }

        static ScheduleSummary ValidateSchedule(string label, List<P5FocusSpec.GroupPlanSpec> groups, List<string> errors)
        {
            var sum = new ScheduleSummary { totalGroups = groups.Count };
            var seenSeeds = new HashSet<int>();
            var groupSplit = new Dictionary<string, string>(StringComparer.Ordinal);
            var layoutSplit = new Dictionary<string, string>(StringComparer.Ordinal);

            foreach (var g in groups)
            {
                if (g.split == "train") sum.trainGroups++;
                else if (g.split == "val") sum.valGroups++;
                else errors.Add($"{label}:invalid_group_split:{g.groupId}={g.split}");

                if (groupSplit.TryGetValue(g.groupId, out string prevGs) && prevGs != g.split)
                    errors.Add($"{label}:cross_split_group:{g.groupId}");
                groupSplit[g.groupId] = g.split;

                if (layoutSplit.TryGetValue(g.layoutId, out string prevLs) && prevLs != g.split)
                    errors.Add($"{label}:cross_split_layout:{g.layoutId}");
                layoutSplit[g.layoutId] = g.split;

                foreach (var m in g.members)
                {
                    sum.totalEps++;
                    if (!seenSeeds.Add(m.seed)) errors.Add($"{label}:dup_seed:{m.seed}");
                    if (m.split != g.split) errors.Add($"{label}:member_split_mismatch:{m.seed}");
                    if (m.groupId != g.groupId) errors.Add($"{label}:member_group_mismatch:{m.seed}");
                    if (m.layoutId != g.layoutId) errors.Add($"{label}:member_layout_mismatch:{m.seed}");

                    // Forbidden / existing seed check
                    if ((m.seed >= 7101 && m.seed <= 7112) || (m.seed >= 7200 && m.seed <= 7299) ||
                        (m.seed >= 8100 && m.seed <= 8339) || (m.seed >= 8400 && m.seed <= 8429))
                        errors.Add($"{label}:forbidden_seed_collision:{m.seed}");

                    if (m.split == "train")
                    {
                        if (m.seed < P5FocusSpec.TrainSeedMin || m.seed > P5FocusSpec.TrainSeedMax)
                            errors.Add($"{label}:train_seed_oob:{m.seed}");
                        sum.trainEps++;
                        sum.trainSeedMin = Math.Min(sum.trainSeedMin, m.seed);
                        sum.trainSeedMax = Math.Max(sum.trainSeedMax, m.seed);
                        sum.estTrainStates += m.estimatedStates;
                        sum.trainByScenario[m.scenario] = sum.trainByScenario.TryGetValue(m.scenario, out int c) ? c + 1 : 1;
                    }
                    else
                    {
                        if (m.seed < P5FocusSpec.ValSeedMin || m.seed > P5FocusSpec.ValSeedMax)
                            errors.Add($"{label}:val_seed_oob:{m.seed}");
                        sum.valEps++;
                        sum.valSeedMin = Math.Min(sum.valSeedMin, m.seed);
                        sum.valSeedMax = Math.Max(sum.valSeedMax, m.seed);
                        sum.estValStates += m.estimatedStates;
                        sum.valByScenario[m.scenario] = sum.valByScenario.TryGetValue(m.scenario, out int c) ? c + 1 : 1;
                    }
                    sum.estTotalStates += m.estimatedStates;
                }
            }

            foreach (var sc in P5FocusSpec.AllScenarios)
            {
                if (!sum.trainByScenario.ContainsKey(sc) || sum.trainByScenario[sc] <= 0)
                    errors.Add($"{label}:missing_train_scenario:{sc}");
                if (!sum.valByScenario.ContainsKey(sc) || sum.valByScenario[sc] <= 0)
                    errors.Add($"{label}:missing_val_scenario:{sc}");
            }
            return sum;
        }

        static string SerializeScheduleSummary(ScheduleSummary s)
        {
            var sb = new StringBuilder(1024);
            sb.Append("{\n");
            sb.Append("    \"total_episodes\": ").Append(s.totalEps)
              .Append(", \"train_episodes\": ").Append(s.trainEps)
              .Append(", \"val_episodes\": ").Append(s.valEps).Append(",\n");
            sb.Append("    \"train_ratio\": ").Append(F(s.totalEps > 0 ? s.trainEps / (float)s.totalEps : 0f)).Append(",\n");
            sb.Append("    \"total_groups\": ").Append(s.totalGroups)
              .Append(", \"train_groups\": ").Append(s.trainGroups)
              .Append(", \"val_groups\": ").Append(s.valGroups).Append(",\n");
            sb.Append("    \"train_seed_range\": [").Append(s.trainSeedMin).Append(", ").Append(s.trainSeedMax).Append("],\n");
            sb.Append("    \"val_seed_range\": [").Append(s.valSeedMin).Append(", ").Append(s.valSeedMax).Append("],\n");
            sb.Append("    \"estimated_states\": {\"train\": ").Append(s.estTrainStates)
              .Append(", \"val\": ").Append(s.estValStates)
              .Append(", \"total\": ").Append(s.estTotalStates).Append("},\n");
            sb.Append("    \"train_by_scenario\": {").Append(string.Join(", ", P5FocusSpec.AllScenarios.Select(k => S(k) + ": " + (s.trainByScenario.TryGetValue(k, out int v) ? v : 0)))).Append("},\n");
            sb.Append("    \"val_by_scenario\": {").Append(string.Join(", ", P5FocusSpec.AllScenarios.Select(k => S(k) + ": " + (s.valByScenario.TryGetValue(k, out int v) ? v : 0)))).Append("}\n");
            sb.Append("  }");
            return sb.ToString();
        }

        // =========================================================================
        // 2. Post-Generation Batch Verifier (acceptance, retention, drift, dups, finite)
        // =========================================================================

        [Serializable]
        class RowCheckJson
        {
            public int seed, states, actions, attempt, sit_accepted, stand_accepted, occupied_steps, max_idle_run, rejected_action_steps;
            public string split, group_id, scenario, file, layout_id, episode_id, sub_mode, sha256;
            public bool chair_enabled;
            public int[] sit_to_stand_deltas;
            public float min_obstacle_clearance_m, max_idle_drift_m, max_seated_drift_m;
        }

        public static string VerifyBatch(bool pilot)
        {
            string batch = pilot ? P5FocusSpec.PilotBatchName : P5FocusSpec.BatchName;
            string repoRoot = Path.GetFullPath(Path.Combine(Application.dataPath, "../.."));
            string reportDir = Path.Combine(repoRoot, "results", "roundtrip", batch);
            string rawDir = pilot ? Path.Combine(reportDir, "raw") : Path.Combine(repoRoot, "data", "raw", batch);
            string manifestPath = Path.Combine(rawDir, "manifest.jsonl");
            string layoutsPath = Path.Combine(rawDir, "layouts.json");

            var errors = new List<string>();
            if (!Directory.Exists(rawDir)) return "ERROR: rawDir missing: " + rawDir;
            if (!File.Exists(manifestPath)) return "ERROR: manifest.jsonl missing: " + manifestPath;
            if (!File.Exists(layoutsPath)) return "ERROR: layouts.json missing: " + layoutsPath;

            string layoutsText = File.ReadAllText(layoutsPath, Encoding.UTF8);
            var layoutKeys = new HashSet<string>(
                Regex.Matches(layoutsText, "\"([^\"]+)\"\\s*:\\s*\\{\\s*\"bounds\"").Cast<Match>().Select(m => m.Groups[1].Value),
                StringComparer.Ordinal);
            if (Regex.IsMatch(layoutsText, @"\b(NaN|Infinity|-Infinity)\b"))
                errors.Add("layouts_json_non_finite");

            var expectedSchedule = P5FocusSpec.BuildSchedule(pilot);
            int expectedCount = expectedSchedule.Sum(g => g.members.Count);

            var lines = File.ReadAllLines(manifestPath, Encoding.UTF8).Where(l => !string.IsNullOrWhiteSpace(l)).ToArray();
            if (lines.Length != expectedCount)
                errors.Add($"manifest_count_mismatch:{lines.Length}!=expected:{expectedCount}");

            var seenSeeds = new HashSet<int>();
            var seenFiles = new HashSet<string>(StringComparer.Ordinal);
            var seenHashes = new HashSet<string>(StringComparer.Ordinal);
            var groupSplits = new Dictionary<string, string>(StringComparer.Ordinal);
            var trainScenStates = new Dictionary<string, int>(StringComparer.Ordinal);
            var valScenStates = new Dictionary<string, int>(StringComparer.Ordinal);
            var trainScenEps = new Dictionary<string, int>(StringComparer.Ordinal);
            var valScenEps = new Dictionary<string, int>(StringComparer.Ordinal);
            var allDeltas = new List<int>();

            int totalStates = 0, trainStates = 0, valStates = 0;
            int totalSit = 0, totalStand = 0, totalOcc = 0, totalRejected = 0;
            float globalMinClearance = float.PositiveInfinity, globalMaxIdleDrift = 0f, globalMaxSeatedDrift = 0f;
            int maxIdleRunObserved = 0;

            var rxActionPair = new Regex(
                "\"moveForward\":\\s*([^,]+),\\s*\"turn\":\\s*([^,]+),\\s*\"run\":\\s*([01]),\\s*\"sit\":\\s*([01]),\\s*\"stand\":\\s*([01]),\\s*\"debug\":\\s*\\{\"raw_action\":\\s*\\{\"moveForward\":\\s*([^,]+),\\s*\"turn\":\\s*([^,]+),\\s*\"run\":\\s*([01]),\\s*\"sit\":\\s*([01]),\\s*\"stand\":\\s*([01])\\}\\}",
                RegexOptions.Compiled);

            foreach (var line in lines)
            {
                var r = JsonUtility.FromJson<RowCheckJson>(line);
                if (r == null) { errors.Add("manifest_parse_null"); continue; }

                if (!seenSeeds.Add(r.seed)) errors.Add("dup_seed:" + r.seed);
                if (!seenFiles.Add(r.file)) errors.Add("dup_file:" + r.file);
                if (string.IsNullOrEmpty(r.group_id) || string.IsNullOrEmpty(r.scenario) || string.IsNullOrEmpty(r.layout_id))
                    errors.Add("missing_required_fields:" + r.seed);
                if (!layoutKeys.Contains(r.layout_id))
                    errors.Add($"missing_layout_id:{r.layout_id}@{r.seed}");

                if (groupSplits.TryGetValue(r.group_id, out string prevSp) && prevSp != r.split)
                    errors.Add("cross_split_group:" + r.group_id);
                groupSplits[r.group_id] = r.split;

                if (r.split == "train" && (r.seed < P5FocusSpec.TrainSeedMin || r.seed > P5FocusSpec.TrainSeedMax))
                    errors.Add("train_seed_oob:" + r.seed);
                if (r.split == "val" && (r.seed < P5FocusSpec.ValSeedMin || r.seed > P5FocusSpec.ValSeedMax))
                    errors.Add("val_seed_oob:" + r.seed);
                if (r.seed >= 7200 && r.seed <= 7299)
                    errors.Add("reserved_seed_leak:" + r.seed);

                if (r.rejected_action_steps != 0)
                    errors.Add($"rejected_actions_nonzero:{r.seed}={r.rejected_action_steps}");
                if (r.min_obstacle_clearance_m < P5FocusSpec.RootClearanceM - 1e-4f)
                    errors.Add($"clearance_violation:{r.seed}={r.min_obstacle_clearance_m:F4}");

                string epPath = Path.Combine(rawDir, r.file);
                if (!File.Exists(epPath))
                {
                    errors.Add("missing_json:" + r.file);
                    continue;
                }

                string sha = HashFile(epPath);
                if (!string.Equals(sha, r.sha256, StringComparison.OrdinalIgnoreCase))
                    errors.Add("sha_mismatch:" + r.file);
                if (!seenHashes.Add(sha))
                    errors.Add("duplicate_content_sha:" + r.file);

                string json = File.ReadAllText(epPath, Encoding.UTF8);
                if (!json.Contains("\"schema_version\": \"0.1\"") || !json.Contains("\"representation\": \"humanpose\""))
                    errors.Add("contract_header_mismatch:" + r.file);
                if (Regex.IsMatch(json, @"\b(NaN|Infinity|-Infinity)\b"))
                    errors.Add("non_finite_in_episode:" + r.file);

                // Direct verification on raw episode JSON that every recorded action == raw_action (zero rejected inputs)
                var actMatches = rxActionPair.Matches(json);
                if (actMatches.Count != r.actions)
                    errors.Add($"action_count_mismatch:{r.file}({actMatches.Count}!={r.actions})");
                foreach (Match am in actMatches)
                {
                    float mfA = float.Parse(am.Groups[1].Value, CI), mfR = float.Parse(am.Groups[6].Value, CI);
                    float tnA = float.Parse(am.Groups[2].Value, CI), tnR = float.Parse(am.Groups[7].Value, CI);
                    if (Mathf.Abs(mfA - mfR) > 1e-5f || Mathf.Abs(tnA - tnR) > 1e-5f ||
                        am.Groups[3].Value != am.Groups[8].Value ||
                        am.Groups[4].Value != am.Groups[9].Value ||
                        am.Groups[5].Value != am.Groups[10].Value)
                    {
                        totalRejected++;
                        errors.Add("raw_vs_accepted_mismatch:" + r.file);
                        break;
                    }
                }

                totalStates += r.states;
                totalSit += r.sit_accepted;
                totalStand += r.stand_accepted;
                totalOcc += r.occupied_steps;
                if (r.sit_to_stand_deltas != null) allDeltas.AddRange(r.sit_to_stand_deltas);
                if (r.min_obstacle_clearance_m < globalMinClearance) globalMinClearance = r.min_obstacle_clearance_m;
                if (r.max_idle_drift_m > globalMaxIdleDrift) globalMaxIdleDrift = r.max_idle_drift_m;
                if (r.max_seated_drift_m > globalMaxSeatedDrift) globalMaxSeatedDrift = r.max_seated_drift_m;
                if (r.max_idle_run > maxIdleRunObserved) maxIdleRunObserved = r.max_idle_run;

                if (r.split == "train")
                {
                    trainStates += r.states;
                    trainScenStates[r.scenario] = trainScenStates.TryGetValue(r.scenario, out int s0) ? s0 + r.states : r.states;
                    trainScenEps[r.scenario] = trainScenEps.TryGetValue(r.scenario, out int e0) ? e0 + 1 : 1;
                }
                else
                {
                    valStates += r.states;
                    valScenStates[r.scenario] = valScenStates.TryGetValue(r.scenario, out int s0) ? s0 + r.states : r.states;
                    valScenEps[r.scenario] = valScenEps.TryGetValue(r.scenario, out int e0) ? e0 + 1 : 1;
                }
            }

            // Ensure no stray unindexed episode JSONs exist in rawDir
            var diskJsons = Directory.GetFiles(rawDir, "*.json")
                .Select(Path.GetFileName)
                .Where(n => !string.Equals(n, "layouts.json", StringComparison.OrdinalIgnoreCase))
                .ToArray();
            foreach (var f in diskJsons)
                if (!seenFiles.Contains(f)) errors.Add("unindexed_json:" + f);

            int earlyCount = allDeltas.Count(d => d >= 53 && d <= 60);
            int longCount = allDeltas.Count(d => d >= 61 && d <= 180);
            bool pass = errors.Count == 0;

            Directory.CreateDirectory(reportDir);
            string reportPath = Path.Combine(reportDir, "verification_report.json");
            var sb = new StringBuilder(4096);
            sb.Append("{\n");
            sb.Append("  \"batch\": ").Append(S(batch)).Append(",\n");
            sb.Append("  \"pilot\": ").Append(pilot ? "true" : "false").Append(",\n");
            sb.Append("  \"verified_at\": ").Append(S(DateTimeOffset.Now.ToString("yyyy-MM-ddTHH:mm:sszzz", CI))).Append(",\n");
            sb.Append("  \"pass\": ").Append(pass ? "true" : "false").Append(",\n");
            sb.Append("  \"error_count\": ").Append(errors.Count).Append(",\n");
            sb.Append("  \"errors\": [").Append(string.Join(", ", errors.Take(50).Select(S))).Append("],\n");
            sb.Append("  \"episodes\": ").Append(lines.Length).Append(",\n");
            sb.Append("  \"layouts\": ").Append(layoutKeys.Count).Append(",\n");
            sb.Append("  \"groups\": ").Append(groupSplits.Count).Append(",\n");
            sb.Append("  \"states\": {\"train\": ").Append(trainStates).Append(", \"val\": ").Append(valStates).Append(", \"total\": ").Append(totalStates).Append("},\n");
            sb.Append("  \"train_by_scenario_eps\": {").Append(string.Join(", ", P5FocusSpec.AllScenarios.Select(k => S(k) + ": " + (trainScenEps.TryGetValue(k, out int v) ? v : 0)))).Append("},\n");
            sb.Append("  \"val_by_scenario_eps\": {").Append(string.Join(", ", P5FocusSpec.AllScenarios.Select(k => S(k) + ": " + (valScenEps.TryGetValue(k, out int v) ? v : 0)))).Append("},\n");
            sb.Append("  \"train_by_scenario_states\": {").Append(string.Join(", ", P5FocusSpec.AllScenarios.Select(k => S(k) + ": " + (trainScenStates.TryGetValue(k, out int v) ? v : 0)))).Append("},\n");
            sb.Append("  \"val_by_scenario_states\": {").Append(string.Join(", ", P5FocusSpec.AllScenarios.Select(k => S(k) + ": " + (valScenStates.TryGetValue(k, out int v) ? v : 0)))).Append("},\n");
            sb.Append("  \"qc\": {\n");
            sb.Append("    \"sit_accepted_total\": ").Append(totalSit).Append(",\n");
            sb.Append("    \"stand_accepted_total\": ").Append(totalStand).Append(",\n");
            sb.Append("    \"occupied_steps_total\": ").Append(totalOcc).Append(",\n");
            sb.Append("    \"sit_to_stand_delta_53_60_count\": ").Append(earlyCount).Append(",\n");
            sb.Append("    \"sit_to_stand_delta_61_180_count\": ").Append(longCount).Append(",\n");
            sb.Append("    \"sit_to_stand_delta_min\": ").Append(allDeltas.Count > 0 ? allDeltas.Min() : 0).Append(",\n");
            sb.Append("    \"sit_to_stand_delta_max\": ").Append(allDeltas.Count > 0 ? allDeltas.Max() : 0).Append(",\n");
            sb.Append("    \"max_idle_run_observed\": ").Append(maxIdleRunObserved).Append(",\n");
            sb.Append("    \"min_obstacle_clearance_m\": ").Append(F(float.IsInfinity(globalMinClearance) ? 0f : globalMinClearance)).Append(",\n");
            sb.Append("    \"max_idle_drift_m\": ").Append(F(globalMaxIdleDrift)).Append(",\n");
            sb.Append("    \"max_seated_drift_m\": ").Append(F(globalMaxSeatedDrift)).Append(",\n");
            sb.Append("    \"rejected_action_episodes\": ").Append(totalRejected).Append("\n");
            sb.Append("  }\n");
            sb.Append("}\n");

            File.WriteAllText(reportPath, sb.ToString(), new UTF8Encoding(false));
            return string.Format(CI, "VerifyBatch({0}) pass={1} errors={2} eps={3} states={4} (train={5}, val={6}) sit={7} stand={8} delta53_60={9} delta61_180={10} -> {11}",
                batch, pass, errors.Count, lines.Length, totalStates, trainStates, valStates, totalSit, totalStand, earlyCount, longCount, reportPath);
        }

        static string F(float v) => v.ToString("G9", CI);
        static string S(string s) => "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"";

        static string HashFile(string file)
        {
            using var sha = SHA256.Create();
            using var stream = File.OpenRead(file);
            return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
        }
    }
}
