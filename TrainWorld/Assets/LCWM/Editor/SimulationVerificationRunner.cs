// LCWM — P4-U1 verification, Unity FK MPJPE & joint rotation evaluation, and screenshot/sequence capture.
// Runs against SimulationScene.unity additively so the user's open scene is untouched.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using LCWM.Simulation;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace LCWM.EditorTools
{
    [InitializeOnLoad]
    public static class SimulationVerificationRunner
    {
        const string PlayTestKey = "LCWM_P4_PlayModeTest";
        static bool _playCaptured;

        static SimulationVerificationRunner()
        {
            EditorApplication.playModeStateChanged += OnPlayModeChanged;
            if (SessionState.GetBool(PlayTestKey, false) && EditorApplication.isPlaying)
                EditorApplication.update += DrivePlayModeTest;
        }

        [MenuItem("LCWM/Simulation/Verify Play Mode Runtime")]
        public static void StartPlayModeVerification()
        {
            if (EditorApplication.isPlaying) return;
            var prev = SceneManager.GetActiveScene();
            if (prev.IsValid() && prev.path != SimulationSceneBuilder.ScenePath)
            {
                foreach (var g in prev.GetRootGameObjects()) g.SetActive(false);
            }
            var sim = EditorSceneManager.OpenScene(SimulationSceneBuilder.ScenePath, OpenSceneMode.Additive);
            SceneManager.SetActiveScene(sim);
            _playCaptured = false;
            SessionState.SetBool(PlayTestKey, true);
            EditorApplication.isPlaying = true;
        }

        static void OnPlayModeChanged(PlayModeStateChange state)
        {
            if (!SessionState.GetBool(PlayTestKey, false)) return;
            if (state == PlayModeStateChange.EnteredPlayMode)
            {
                _playCaptured = false;
                EditorApplication.update += DrivePlayModeTest;
            }
            else if (state == PlayModeStateChange.EnteredEditMode)
            {
                EditorApplication.update -= DrivePlayModeTest;
                SessionState.SetBool(PlayTestKey, false);
                var sim = SceneManager.GetSceneByPath(SimulationSceneBuilder.ScenePath);
                if (sim.IsValid() && SceneManager.sceneCount > 1)
                    EditorSceneManager.CloseScene(sim, true);
                var active = SceneManager.GetActiveScene();
                if (active.IsValid())
                    foreach (var g in active.GetRootGameObjects()) g.SetActive(true);
            }
        }

        static void DrivePlayModeTest()
        {
            if (!EditorApplication.isPlaying)
            {
                EditorApplication.update -= DrivePlayModeTest;
                return;
            }
            EditorApplication.QueuePlayerLoopUpdate();
            if (_playCaptured) return;

            var director = UnityEngine.Object.FindFirstObjectByType<SimulationDirector>();
            if (director == null) return;
            if (director.CurrentFrame < 37) return; // wait until h=+30 (1.0s into rollout)

            _playCaptured = true;
            var anims = UnityEngine.Object.FindObjectsByType<Animator>(FindObjectsInactive.Include, FindObjectsSortMode.None);
            int withCtrl = anims.Count(a => a.runtimeAnimatorController != null);
            int enabledCount = anims.Count(a => a.enabled);
            var cam = director.cameraRig != null ? director.cameraRig.targetCamera : Camera.main;
            string pngPath = Path.Combine(OutRoot, "playmode_runtime_check.png");
            CaptureCameraBaked(cam, null, pngPath);

            string jsonPath = Path.Combine(OutRoot, "playmode_check.json");
            string json = string.Format(CI,
                "{{\n" +
                "  \"verified_at\": \"{0}\",\n" +
                "  \"scene\": \"{1}\",\n" +
                "  \"isPlaying\": true,\n" +
                "  \"mode\": \"{2}\",\n" +
                "  \"current_frame\": {3},\n" +
                "  \"animator_count\": {4},\n" +
                "  \"animators_with_controller\": {5},\n" +
                "  \"enabled_animators\": {6},\n" +
                "  \"pass\": {7},\n" +
                "  \"screenshot\": \"results/roundtrip/p4_sim/playmode_runtime_check.png\"\n" +
                "}}\n",
                DateTimeOffset.Now.ToString("yyyy-MM-ddTHH:mm:sszzz", CI),
                SimulationSceneBuilder.ScenePath,
                director.mode,
                director.CurrentFrame,
                anims.Length,
                withCtrl,
                enabledCount,
                (withCtrl == 0 && enabledCount == 0 && director.CurrentFrame >= 37) ? "true" : "false");
            Directory.CreateDirectory(OutRoot);
            File.WriteAllText(jsonPath, json, new UTF8Encoding(false));
            EditorApplication.isPlaying = false;
        }

        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        // Core 20 body joints (standard whole-body Humanoid skeleton excluding eyes, toes, fingers).
        public static readonly HumanBodyBones[] Core20Joints =
        {
            HumanBodyBones.Hips,
            HumanBodyBones.Spine,
            HumanBodyBones.Chest,
            HumanBodyBones.UpperChest,
            HumanBodyBones.Neck,
            HumanBodyBones.Head,
            HumanBodyBones.LeftShoulder,
            HumanBodyBones.LeftUpperArm,
            HumanBodyBones.LeftLowerArm,
            HumanBodyBones.LeftHand,
            HumanBodyBones.RightShoulder,
            HumanBodyBones.RightUpperArm,
            HumanBodyBones.RightLowerArm,
            HumanBodyBones.RightHand,
            HumanBodyBones.LeftUpperLeg,
            HumanBodyBones.LeftLowerLeg,
            HumanBodyBones.LeftFoot,
            HumanBodyBones.RightUpperLeg,
            HumanBodyBones.RightLowerLeg,
            HumanBodyBones.RightFoot,
        };

        public static readonly HumanBodyBones[] AllCandidateBones = Enum.GetValues(typeof(HumanBodyBones))
            .Cast<HumanBodyBones>()
            .Where(b => b != HumanBodyBones.LastBone)
            .ToArray();

        public struct ComparisonSpec
        {
            public string windowId;
            public string modelLabel; // "C" or "B"
            public string gtPath;
            public string predPath;
            public int contextLength;
        }

        static string F(float v) => v.ToString("G9", CI);
        static string F4(double v) => v.ToString("F4", CI);
        static string OutRoot => SimulationEpisodeData.ResolvePath("results/roundtrip/p4_sim");

        static Scene OpenSimScene(out Scene prevActive, out SimulationDirector director)
        {
            prevActive = SceneManager.GetActiveScene();
            var scene = EditorSceneManager.OpenScene(SimulationSceneBuilder.ScenePath, OpenSceneMode.Additive);
            SceneManager.SetActiveScene(scene);
            director = scene.GetRootGameObjects()
                .SelectMany(g => g.GetComponentsInChildren<SimulationDirector>(true))
                .First();
            director.EnsureNoAnimators();
            return scene;
        }

        static void CloseSimScene(Scene scene, Scene prevActive)
        {
            SimulationVrmVisual.CleanupRuntimeMaterials();
            if (prevActive.IsValid()) SceneManager.SetActiveScene(prevActive);
            EditorSceneManager.CloseScene(scene, true);
        }

        // -----------------------------------------------------------------------------------------
        // 1. GT JSON Round-Trip Numerical Verification inside SimulationScene (vs Teacher ref + JSON)
        // -----------------------------------------------------------------------------------------
        public static string VerifyGtRoundTrip(string[] relEpisodePaths, string subFolder = "")
        {
            var outDir = string.IsNullOrEmpty(subFolder) ? OutRoot : Path.Combine(OutRoot, subFolder);
            Directory.CreateDirectory(outDir);

            var scene = OpenSimScene(out var prev, out var director);
            var frameRows = new List<string>
            {
                "episode_id,t,root_pos_err_m,root_yaw_err_deg,hips_vs_json_mm,hips_vs_ref_mm,bones54_pos_mean_mm,bones54_pos_max_mm,bones54_rot_mean_deg,bones54_rot_max_deg,reread_muscle_max_abs"
            };
            var epSummaries = new List<string>();

            try
            {
                var predRenderer = director.predictionRenderer;
                var anim = predRenderer.target;
                var mappedBones = AllCandidateBones.Where(b => anim.GetBoneTransform(b) != null).ToArray();
                var boneByName = mappedBones.ToDictionary(b => b.ToString(), b => anim.GetBoneTransform(b));

                // Separate adapter only to verify HumanPose Read-back symmetry
                using (var verifyAdapter = new HumanoidPoseAdapter(anim))
                {
                    var rereadMuscles = new float[HumanTrait.MuscleCount];

                    foreach (var relPath in relEpisodePaths)
                    {
                        var data = SimulationEpisodeData.Load(relPath);
                        director.SetupPlayback(data.FilePath, "Teacher GT");

                        // Load original Teacher reference bones if available
                        string refPath = SimulationEpisodeData.ResolvePath("results/roundtrip/p2_cmu_v1/" + data.EpisodeId + "_teacher_ref.txt");
                        var refFrames = File.Exists(refPath) ? ParseTeacherRef(refPath) : null;

                        double maxRootM = 0, maxYawDeg = 0, maxHipsJsonMm = 0, maxHipsRefMm = 0;
                        double sumBonePosMm = 0, maxBonePosMm = 0, sumBoneRotDeg = 0, maxBoneRotDeg = 0, maxMuscleDiff = 0;
                        int nFrames = data.FrameCount;
                        int nRefMatched = 0;

                        for (int t = 0; t < nFrames; t++)
                        {
                            var st = data.Episode.states[t];
                            predRenderer.Show(st);

                            Vector3 expRoot = EpisodeFile.V(st.root_position);
                            Quaternion expRot = EpisodeFile.Q(st.root_rotation).normalized;
                            float rootErr = Vector3.Distance(anim.transform.position, expRoot);
                            float yawErr = Quaternion.Angle(anim.transform.rotation, expRot);

                            var hipsTr = anim.GetBoneTransform(HumanBodyBones.Hips);
                            float hipsJsonMm = (st.debug != null && st.debug.hips_world_position != null && st.debug.hips_world_position.Length == 3)
                                ? Vector3.Distance(hipsTr.position, EpisodeFile.V(st.debug.hips_world_position)) * 1000f
                                : -1f;

                            // Re-read HumanPose symmetry check
                            verifyAdapter.Read(out _, out _, rereadMuscles);
                            float mDiff = 0f;
                            for (int m = 0; m < Math.Min(st.muscles.Length, rereadMuscles.Length); m++)
                                mDiff = Mathf.Max(mDiff, Mathf.Abs(st.muscles[m] - rereadMuscles[m]));

                            double bonePosMeanMm = -1, bonePosMaxMm = -1, boneRotMeanDeg = -1, boneRotMaxDeg = -1, hipsRefMm = -1;
                            if (refFrames != null && refFrames.TryGetValue(t, out var refMap))
                            {
                                double posSum = 0, posMax = 0, rotSum = 0, rotMax = 0;
                                int cnt = 0;
                                foreach (var kv in refMap)
                                {
                                    if (!boneByName.TryGetValue(kv.Key, out var tr)) continue;
                                    float pm = Vector3.Distance(tr.position, kv.Value.pos) * 1000f;
                                    float rd = Quaternion.Angle(tr.rotation, kv.Value.rot);
                                    if (kv.Key == "Hips") hipsRefMm = pm;
                                    posSum += pm;
                                    if (pm > posMax) posMax = pm;
                                    rotSum += rd;
                                    if (rd > rotMax) rotMax = rd;
                                    cnt++;
                                }
                                if (cnt > 0)
                                {
                                    bonePosMeanMm = posSum / cnt;
                                    bonePosMaxMm = posMax;
                                    boneRotMeanDeg = rotSum / cnt;
                                    boneRotMaxDeg = rotMax;
                                    sumBonePosMm += bonePosMeanMm;
                                    if (bonePosMaxMm > maxBonePosMm) maxBonePosMm = bonePosMaxMm;
                                    sumBoneRotDeg += boneRotMeanDeg;
                                    if (boneRotMaxDeg > maxBoneRotDeg) maxBoneRotDeg = boneRotMaxDeg;
                                    if (hipsRefMm > maxHipsRefMm) maxHipsRefMm = hipsRefMm;
                                    nRefMatched++;
                                }
                            }

                            if (rootErr > maxRootM) maxRootM = rootErr;
                            if (yawErr > maxYawDeg) maxYawDeg = yawErr;
                            if (hipsJsonMm > maxHipsJsonMm) maxHipsJsonMm = hipsJsonMm;
                            if (mDiff > maxMuscleDiff) maxMuscleDiff = mDiff;

                            frameRows.Add(string.Format(CI, "{0},{1},{2},{3},{4},{5},{6},{7},{8},{9},{10}",
                                data.EpisodeId, t, F(rootErr), F(yawErr), F(hipsJsonMm), F((float)hipsRefMm),
                                F((float)bonePosMeanMm), F((float)bonePosMaxMm), F((float)boneRotMeanDeg), F((float)boneRotMaxDeg), F(mDiff)));
                        }

                        double meanBonePos = nRefMatched > 0 ? sumBonePosMm / nRefMatched : -1;
                        double meanBoneRot = nRefMatched > 0 ? sumBoneRotDeg / nRefMatched : -1;
                        epSummaries.Add(string.Format(CI,
                            "    {{\n" +
                            "      \"episode_id\": \"{0}\",\n" +
                            "      \"frames\": {1},\n" +
                            "      \"teacher_ref_matched_frames\": {2},\n" +
                            "      \"mapped_bones\": {3},\n" +
                            "      \"animator_controller_null\": true,\n" +
                            "      \"animator_enabled\": false,\n" +
                            "      \"root_pos_max_m\": {4},\n" +
                            "      \"root_yaw_max_deg\": {5},\n" +
                            "      \"hips_vs_json_max_mm\": {6},\n" +
                            "      \"hips_vs_teacher_ref_max_mm\": {7},\n" +
                            "      \"all_bones_pos_mean_mm\": {8},\n" +
                            "      \"all_bones_pos_max_mm\": {9},\n" +
                            "      \"all_bones_rot_mean_deg\": {10},\n" +
                            "      \"all_bones_rot_max_deg\": {11},\n" +
                            "      \"reread_muscle_max_abs\": {12}\n" +
                            "    }}",
                            data.EpisodeId, nFrames, nRefMatched, mappedBones.Length,
                            F((float)maxRootM), F((float)maxYawDeg), F((float)maxHipsJsonMm), F((float)maxHipsRefMm),
                            F((float)meanBonePos), F((float)maxBonePosMm), F((float)meanBoneRot), F((float)maxBoneRotDeg), F((float)maxMuscleDiff)));
                    }
                }

                string csvPath = Path.Combine(outDir, "gt_roundtrip_frames.csv");
                File.WriteAllLines(csvPath, frameRows, new UTF8Encoding(false));

                string jsonPath = Path.Combine(outDir, "gt_roundtrip_summary.json");
                string json = "{\n" +
                    "  \"scene\": \"" + SimulationSceneBuilder.ScenePath + "\",\n" +
                    "  \"renderer\": \"LCWM.VRMPoseRenderer (HumanoidPoseAdapter / HumanPoseHandler.SetHumanPose)\",\n" +
                    "  \"verified_at\": \"" + DateTimeOffset.Now.ToString("yyyy-MM-ddTHH:mm:sszzz", CI) + "\",\n" +
                    "  \"episodes\": [\n" + string.Join(",\n", epSummaries) + "\n  ]\n}\n";
                File.WriteAllText(jsonPath, json, new UTF8Encoding(false));
                return "GT roundtrip verified (" + relEpisodePaths.Length + " episodes) -> " + jsonPath;
            }
            finally
            {
                CloseSimScene(scene, prev);
            }
        }

        struct RefBone { public Vector3 pos; public Quaternion rot; }

        static Dictionary<int, Dictionary<string, RefBone>> ParseTeacherRef(string path)
        {
            var frames = new Dictionary<int, Dictionary<string, RefBone>>();
            foreach (var line in File.ReadLines(path))
            {
                if (string.IsNullOrWhiteSpace(line)) continue;
                var parts = line.Split(',');
                if (parts.Length < 2 || !int.TryParse(parts[0], NumberStyles.Integer, CI, out int t)) continue;
                var map = new Dictionary<string, RefBone>(parts.Length);
                for (int i = 1; i < parts.Length; i++)
                {
                    int colon = parts[i].IndexOf(':');
                    if (colon <= 0) continue;
                    string bName = parts[i].Substring(0, colon);
                    var nums = parts[i].Substring(colon + 1).Split(' ');
                    if (nums.Length != 7) continue;
                    var pos = new Vector3(
                        float.Parse(nums[0], CI), float.Parse(nums[1], CI), float.Parse(nums[2], CI));
                    var rot = new Quaternion(
                        float.Parse(nums[3], CI), float.Parse(nums[4], CI), float.Parse(nums[5], CI), float.Parse(nums[6], CI)).normalized;
                    map[bName] = new RefBone { pos = pos, rot = rot };
                }
                frames[t] = map;
            }
            return frames;
        }

        // -----------------------------------------------------------------------------------------
        // 2. Unity FK MPJPE & Joint Rotation Error Evaluation (Comparison Windows: GT vs Pred)
        // -----------------------------------------------------------------------------------------
        class HorizonAccum
        {
            public int count;
            public double mpjpeWorldCore20, mpjpePelvisCore20, mpjpeWorldAll54, mpjpePelvisAll54;
            public double rotWorldCore20, rotLocalCore20, rotWorldAll54, rotLocalAll54;
            public double rootPosM, rootYawDeg, hipsPosMm;

            public void Add(double w20, double p20, double w54, double p54, double rw20, double rl20, double rw54, double rl54, double rootM, double yawD, double hipsMm)
            {
                count++;
                mpjpeWorldCore20 += w20;
                mpjpePelvisCore20 += p20;
                mpjpeWorldAll54 += w54;
                mpjpePelvisAll54 += p54;
                rotWorldCore20 += rw20;
                rotLocalCore20 += rl20;
                rotWorldAll54 += rw54;
                rotLocalAll54 += rl54;
                rootPosM += rootM;
                rootYawDeg += yawD;
                hipsPosMm += hipsMm;
            }
        }

        public static string EvaluateFkComparisonBatch(ComparisonSpec[] specs, string subFolder = "")
        {
            var outDir = string.IsNullOrEmpty(subFolder) ? OutRoot : Path.Combine(OutRoot, subFolder);
            var jointDir = Path.Combine(outDir, "fk_joints");
            Directory.CreateDirectory(jointDir);

            var scene = OpenSimScene(out var prev, out var director);
            var frameRows = new List<string>
            {
                "window_id,model,t,horizon,root_pos_err_m,root_yaw_err_deg,hips_pos_err_mm," +
                "mpjpe_world_core20_mm,mpjpe_pelvis_core20_mm,rot_world_core20_deg,rot_local_core20_deg," +
                "mpjpe_world_all54_mm,mpjpe_pelvis_all54_mm,rot_world_all54_deg,rot_local_all54_deg"
            };

            // Key: (model, horizonKey) where horizonKey is "h1","h15","h30","h60","h120","mean_1_120"
            var agg = new Dictionary<string, HorizonAccum>();
            int[] targetHorizons = { 1, 15, 30, 60, 120 };

            HorizonAccum Bucket(string model, string key)
            {
                string k = model + "|" + key;
                if (!agg.TryGetValue(k, out var a)) { a = new HorizonAccum(); agg[k] = a; }
                return a;
            }

            try
            {
                var gtRenderer = director.groundTruthRenderer;
                var predRenderer = director.predictionRenderer;
                gtRenderer.gameObject.SetActive(true);
                predRenderer.gameObject.SetActive(true);
                var gtAnim = gtRenderer.target;
                var predAnim = predRenderer.target;

                var core20 = Core20Joints.Where(b => gtAnim.GetBoneTransform(b) != null && predAnim.GetBoneTransform(b) != null).ToArray();
                var all54 = AllCandidateBones.Where(b => gtAnim.GetBoneTransform(b) != null && predAnim.GetBoneTransform(b) != null).ToArray();

                var gtCoreTr = core20.Select(b => gtAnim.GetBoneTransform(b)).ToArray();
                var predCoreTr = core20.Select(b => predAnim.GetBoneTransform(b)).ToArray();
                var gtAllTr = all54.Select(b => gtAnim.GetBoneTransform(b)).ToArray();
                var predAllTr = all54.Select(b => predAnim.GetBoneTransform(b)).ToArray();
                var gtHips = gtAnim.GetBoneTransform(HumanBodyBones.Hips);
                var predHips = predAnim.GetBoneTransform(HumanBodyBones.Hips);

                foreach (var sp in specs)
                {
                    var gtData = SimulationEpisodeData.Load(sp.gtPath);
                    var predData = SimulationEpisodeData.Load(sp.predPath);
                    int n = Math.Min(gtData.FrameCount, predData.FrameCount);
                    int ctx = sp.contextLength > 0 ? sp.contextLength : predData.ContextLength;

                    var jointCsv = new List<string>(n * core20.Length + 1)
                    {
                        "window_id,model,t,horizon,joint,gt_x,gt_y,gt_z,pred_x,pred_y,pred_z,pos_err_mm,pelvis_rel_err_mm,rot_world_err_deg,rot_local_err_deg"
                    };

                    for (int t = 0; t < n; t++)
                    {
                        var sg = gtData.Episode.states[t];
                        var spState = predData.Episode.states[t];
                        gtRenderer.Show(sg);
                        predRenderer.Show(spState);

                        int horizon = t - ctx + 1; // <= 0 is context; 1..120 is autoregressive rollout
                        Vector3 gtRoot = EpisodeFile.V(sg.root_position);
                        Vector3 predRoot = EpisodeFile.V(spState.root_position);
                        float rootErrM = Vector3.Distance(gtRoot, predRoot);
                        float yawErrDeg = Quaternion.Angle(EpisodeFile.Q(sg.root_rotation).normalized, EpisodeFile.Q(spState.root_rotation).normalized);

                        Vector3 gtHipsPos = gtHips.position;
                        Vector3 predHipsPos = predHips.position;
                        float hipsErrMm = Vector3.Distance(gtHipsPos, predHipsPos) * 1000f;

                        double w20 = 0, p20 = 0, rw20 = 0, rl20 = 0;
                        for (int j = 0; j < core20.Length; j++)
                        {
                            Vector3 gp = gtCoreTr[j].position;
                            Vector3 pp = predCoreTr[j].position;
                            float pe = Vector3.Distance(gp, pp) * 1000f;
                            float pre = Vector3.Distance(gp - gtHipsPos, pp - predHipsPos) * 1000f;
                            float rwe = Quaternion.Angle(gtCoreTr[j].rotation, predCoreTr[j].rotation);
                            float rle = Quaternion.Angle(gtCoreTr[j].localRotation, predCoreTr[j].localRotation);
                            w20 += pe; p20 += pre; rw20 += rwe; rl20 += rle;

                            jointCsv.Add(string.Format(CI, "{0},{1},{2},{3},{4},{5},{6},{7},{8},{9},{10},{11},{12},{13},{14}",
                                sp.windowId, sp.modelLabel, t, horizon, core20[j],
                                F(gp.x), F(gp.y), F(gp.z), F(pp.x), F(pp.y), F(pp.z),
                                F(pe), F(pre), F(rwe), F(rle)));
                        }
                        w20 /= core20.Length; p20 /= core20.Length; rw20 /= core20.Length; rl20 /= core20.Length;

                        double w54 = 0, p54 = 0, rw54 = 0, rl54 = 0;
                        for (int j = 0; j < all54.Length; j++)
                        {
                            Vector3 gp = gtAllTr[j].position;
                            Vector3 pp = predAllTr[j].position;
                            w54 += Vector3.Distance(gp, pp) * 1000f;
                            p54 += Vector3.Distance(gp - gtHipsPos, pp - predHipsPos) * 1000f;
                            rw54 += Quaternion.Angle(gtAllTr[j].rotation, predAllTr[j].rotation);
                            rl54 += Quaternion.Angle(gtAllTr[j].localRotation, predAllTr[j].localRotation);
                        }
                        w54 /= all54.Length; p54 /= all54.Length; rw54 /= all54.Length; rl54 /= all54.Length;

                        frameRows.Add(string.Format(CI, "{0},{1},{2},{3},{4},{5},{6},{7},{8},{9},{10},{11},{12},{13},{14}",
                            sp.windowId, sp.modelLabel, t, horizon,
                            F(rootErrM), F(yawErrDeg), F(hipsErrMm),
                            F((float)w20), F((float)p20), F((float)rw20), F((float)rl20),
                            F((float)w54), F((float)p54), F((float)rw54), F((float)rl54)));

                        if (horizon >= 1)
                        {
                            Bucket(sp.modelLabel, "mean_rollout").Add(w20, p20, w54, p54, rw20, rl20, rw54, rl54, rootErrM, yawErrDeg, hipsErrMm);
                            foreach (int th in targetHorizons)
                                if (horizon == th)
                                    Bucket(sp.modelLabel, "h" + th).Add(w20, p20, w54, p54, rw20, rl20, rw54, rl54, rootErrM, yawErrDeg, hipsErrMm);
                        }
                    }

                    string safeWin = string.Concat(sp.windowId.Select(c => char.IsLetterOrDigit(c) || c == '_' || c == '-' ? c : '_'));
                    File.WriteAllLines(Path.Combine(jointDir, safeWin + "_" + sp.modelLabel + "_joints.csv"), jointCsv, new UTF8Encoding(false));
                }

                File.WriteAllLines(Path.Combine(outDir, "fk_mpjpe_frames.csv"), frameRows, new UTF8Encoding(false));

                // Summary CSV & JSON
                var summaryCsv = new List<string>
                {
                    "model,horizon,n_samples,root_pos_err_m,root_yaw_err_deg,hips_pos_err_mm," +
                    "mpjpe_world_core20_mm,mpjpe_pelvis_core20_mm,rot_world_core20_deg,rot_local_core20_deg," +
                    "mpjpe_world_all54_mm,mpjpe_pelvis_all54_mm,rot_world_all54_deg,rot_local_all54_deg"
                };
                var summaryJsonRows = new List<string>();

                var orderedModels = specs.Select(s => s.modelLabel).Distinct().OrderBy(x => x, StringComparer.Ordinal).ToArray();
                string[] orderedKeys = { "h1", "h15", "h30", "h60", "h120", "mean_rollout" };
                foreach (var m in orderedModels)
                {
                    foreach (var hk in orderedKeys)
                    {
                        if (!agg.TryGetValue(m + "|" + hk, out var a) || a.count == 0) continue;
                        double inv = 1.0 / a.count;
                        summaryCsv.Add(string.Format(CI, "{0},{1},{2},{3},{4},{5},{6},{7},{8},{9},{10},{11},{12},{13}",
                            m, hk, a.count,
                            F4(a.rootPosM * inv), F4(a.rootYawDeg * inv), F4(a.hipsPosMm * inv),
                            F4(a.mpjpeWorldCore20 * inv), F4(a.mpjpePelvisCore20 * inv), F4(a.rotWorldCore20 * inv), F4(a.rotLocalCore20 * inv),
                            F4(a.mpjpeWorldAll54 * inv), F4(a.mpjpePelvisAll54 * inv), F4(a.rotWorldAll54 * inv), F4(a.rotLocalAll54 * inv)));

                        summaryJsonRows.Add(string.Format(CI,
                            "    {{\"model\": \"{0}\", \"horizon\": \"{1}\", \"n\": {2}, \"root_pos_err_m\": {3}, \"root_yaw_err_deg\": {4}, \"hips_pos_err_mm\": {5}, " +
                            "\"mpjpe_world_core20_mm\": {6}, \"mpjpe_pelvis_core20_mm\": {7}, \"rot_world_core20_deg\": {8}, \"rot_local_core20_deg\": {9}, " +
                            "\"mpjpe_world_all54_mm\": {10}, \"mpjpe_pelvis_all54_mm\": {11}, \"rot_world_all54_deg\": {12}, \"rot_local_all54_deg\": {13}}}",
                            m, hk, a.count,
                            F4(a.rootPosM * inv), F4(a.rootYawDeg * inv), F4(a.hipsPosMm * inv),
                            F4(a.mpjpeWorldCore20 * inv), F4(a.mpjpePelvisCore20 * inv), F4(a.rotWorldCore20 * inv), F4(a.rotLocalCore20 * inv),
                            F4(a.mpjpeWorldAll54 * inv), F4(a.mpjpePelvisAll54 * inv), F4(a.rotWorldAll54 * inv), F4(a.rotLocalAll54 * inv)));
                    }
                }

                File.WriteAllLines(Path.Combine(outDir, "fk_mpjpe_summary.csv"), summaryCsv, new UTF8Encoding(false));
                string summaryJson = "{\n" +
                    "  \"method\": {\n" +
                    "    \"fk_engine\": \"Unity 6000.3.11f1 HumanPoseHandler.SetHumanPose via LCWM.VRMPoseRenderer (Animator Controller = null, Animator.enabled = false)\",\n" +
                    "    \"avatar_asset\": \"Assets/Character/character.vrm\",\n" +
                    "    \"core20_joints\": [" + string.Join(", ", core20.Select(b => "\"" + b + "\"")) + "],\n" +
                    "    \"all54_joint_count\": " + all54.Length + ",\n" +
                    "    \"mpjpe_world_mm\": \"Mean Euclidean distance ||p_pred - p_gt|| * 1000 across joints in Unity world space (includes global root drift)\",\n" +
                    "    \"mpjpe_pelvis_mm\": \"Mean Euclidean distance ||(p_pred - p_pred_hips) - (p_gt - p_gt_hips)|| * 1000 across joints (pelvis-aligned pose error)\",\n" +
                    "    \"rot_world_deg\": \"Mean geodesic rotation angle Quaternion.Angle(q_gt_world, q_pred_world) in degrees\",\n" +
                    "    \"rot_local_deg\": \"Mean geodesic rotation angle Quaternion.Angle(q_gt_local, q_pred_local) in degrees\"\n" +
                    "  },\n" +
                    "  \"windows_evaluated\": " + specs.Length + ",\n" +
                    "  \"summary\": [\n" + string.Join(",\n", summaryJsonRows) + "\n  ]\n}\n";
                File.WriteAllText(Path.Combine(outDir, "fk_mpjpe_summary.json"), summaryJson, new UTF8Encoding(false));

                return "FK MPJPE evaluated (" + specs.Length + " specs, core=" + core20.Length + ", all=" + all54.Length + ") -> " + outDir;
            }
            finally
            {
                CloseSimScene(scene, prev);
            }
        }

        // -----------------------------------------------------------------------------------------
        // 3. Deterministic Screenshot & Frame Sequence Capture from SimulationScene
        // -----------------------------------------------------------------------------------------
        public static void CaptureCameraBaked(Camera cam, GameObject[] liveVrms, string outputPngPath, int width = 1280, int height = 720)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(outputPngPath));
            Canvas.ForceUpdateCanvases();

            // In Edit mode, SkinnedMeshRenderer skinning does not auto-update right after SetHumanPose,
            // so we temporarily bake each active VRM's SkinnedMeshRenderers with their exact current materials.
            var tempClones = new List<(SkinnedMeshRenderer smr, GameObject go, Mesh mesh)>();
            if (!Application.isPlaying && liveVrms != null)
            {
                foreach (var vrm in liveVrms)
                {
                    if (vrm == null || !vrm.activeInHierarchy) continue;
                    foreach (var smr in vrm.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                    {
                        if (!smr.gameObject.activeInHierarchy || !smr.enabled) continue;
                        var mesh = new Mesh { name = smr.name + "_CapBaked" };
                        smr.BakeMesh(mesh, true);
                        mesh.RecalculateBounds();
                        var go = new GameObject(smr.name + "_CapTemp");
                        go.transform.SetParent(smr.transform.parent, false);
                        go.transform.SetPositionAndRotation(smr.transform.position, smr.transform.rotation);
                        go.transform.localScale = Vector3.one;
                        go.AddComponent<MeshFilter>().sharedMesh = mesh;
                        var mr = go.AddComponent<MeshRenderer>();
                        mr.sharedMaterials = smr.sharedMaterials;
                        mr.shadowCastingMode = smr.shadowCastingMode;
                        smr.enabled = false;
                        tempClones.Add((smr, go, mesh));
                    }
                }
            }

            var prevTarget = cam.targetTexture;
            var prevActive = RenderTexture.active;
            var rt = RenderTexture.GetTemporary(width, height, 24, RenderTextureFormat.ARGB32);
            var tex = new Texture2D(width, height, TextureFormat.RGB24, false);
            try
            {
                cam.targetTexture = rt;
                cam.Render();
                RenderTexture.active = rt;
                tex.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                tex.Apply();
                File.WriteAllBytes(outputPngPath, tex.EncodeToPNG());
            }
            finally
            {
                cam.targetTexture = prevTarget;
                RenderTexture.active = prevActive;
                RenderTexture.ReleaseTemporary(rt);
                UnityEngine.Object.DestroyImmediate(tex);
                foreach (var item in tempClones)
                {
                    if (item.smr != null) item.smr.enabled = true;
                    if (item.go != null) UnityEngine.Object.DestroyImmediate(item.go);
                    if (item.mesh != null) UnityEngine.Object.DestroyImmediate(item.mesh);
                }
            }
        }

        public static string CapturePlaybackEvidence(string jsonPath, string tag, int[] sampleFrames, string modelOverride = null, string subFolder = "")
        {
            var outDir = string.IsNullOrEmpty(subFolder) ? OutRoot : Path.Combine(OutRoot, subFolder);
            var seqDir = Path.Combine(outDir, "seq_" + tag);
            Directory.CreateDirectory(seqDir);

            var scene = OpenSimScene(out var prev, out var director);
            try
            {
                director.SetupPlayback(jsonPath, modelOverride);
                var cam = director.cameraRig.targetCamera;
                var liveVrms = new[] { director.predictionRenderer.gameObject };
                var allPts = director.PrimaryData.Episode.states.Select(s => EpisodeFile.V(s.root_position)).ToArray();

                for (int i = 0; i < sampleFrames.Length; i++)
                {
                    int f = Mathf.Clamp(sampleFrames[i], 0, director.PrimaryData.FrameCount - 1);
                    director.SeekFrame(f);
                    Vector3 cur = EpisodeFile.V(director.PrimaryData.Episode.states[f].root_position);
                    director.cameraRig.FramePoints(new[] { cur, cur + Vector3.forward * 0.4f }, 38f, 18f, 3.0f, 1.55f, 1.08f);
                    director.hud.BillboardAll(cam);
                    string p = Path.Combine(seqDir, string.Format(CI, "frame_{0:D4}.png", f));
                    CaptureCameraBaked(cam, liveVrms, p);
                    if (i == sampleFrames.Length / 2)
                        File.Copy(p, Path.Combine(outDir, tag + ".png"), true);
                }

                // Also capture a room overview frame showing full trajectory
                int mid = Mathf.Clamp(sampleFrames[sampleFrames.Length / 2], 0, director.PrimaryData.FrameCount - 1);
                director.SeekFrame(mid);
                director.cameraRig.FramePoints(allPts, 40f, 30f, 3.8f, 1.45f, 0.75f);
                director.hud.BillboardAll(cam);
                CaptureCameraBaked(cam, liveVrms, Path.Combine(outDir, tag + "_overview.png"));

                return "Captured playback " + tag + " (" + sampleFrames.Length + " frames) -> " + outDir;
            }
            finally
            {
                CloseSimScene(scene, prev);
            }
        }

        public static string CaptureComparisonEvidence(
            string gtPath,
            string predPath,
            string tag,
            SimulationDirector.ComparisonStyle style,
            int[] sampleFrames,
            string modelOverride = null,
            int contextLen = 8,
            string subFolder = "")
        {
            var outDir = string.IsNullOrEmpty(subFolder) ? OutRoot : Path.Combine(OutRoot, subFolder);
            var seqDir = Path.Combine(outDir, "seq_" + tag);
            Directory.CreateDirectory(seqDir);

            var scene = OpenSimScene(out var prev, out var director);
            try
            {
                // Frame camera first around midpoint so sideBySideOffset aligns nicely with camera right
                var tmpGt = SimulationEpisodeData.Load(gtPath);
                var tmpPred = SimulationEpisodeData.Load(predPath);
                var envPts = new List<Vector3>();
                for (int k = 0; k < Math.Min(tmpGt.FrameCount, tmpPred.FrameCount); k += 10)
                {
                    envPts.Add(EpisodeFile.V(tmpGt.Episode.states[k].root_position));
                    envPts.Add(EpisodeFile.V(tmpPred.Episode.states[k].root_position));
                }
                director.cameraRig.FramePoints(envPts.ToArray(), 34f, 22f, 3.3f, 1.55f, 0.90f);

                director.SetupComparison(gtPath, predPath, style, modelOverride, contextLen);
                var cam = director.cameraRig.targetCamera;
                var liveVrms = new[] { director.groundTruthRenderer.gameObject, director.predictionRenderer.gameObject };
                int maxF = Math.Min(director.GroundTruthData.FrameCount, director.PrimaryData.FrameCount) - 1;

                for (int i = 0; i < sampleFrames.Length; i++)
                {
                    int f = Mathf.Clamp(sampleFrames[i], 0, maxF);
                    director.SeekFrame(f);
                    Vector3 pGt = director.groundTruthRenderer.target.transform.position;
                    Vector3 pPr = director.predictionRenderer.target.transform.position;
                    director.cameraRig.FramePoints(new[] { pGt, pPr }, 34f, 20f, 3.35f, 1.80f, 1.08f);
                    director.hud.BillboardAll(cam);
                    string p = Path.Combine(seqDir, string.Format(CI, "frame_{0:D4}.png", f));
                    CaptureCameraBaked(cam, liveVrms, p);
                    if (i == sampleFrames.Length / 2)
                        File.Copy(p, Path.Combine(outDir, tag + ".png"), true);
                }

                return "Captured comparison " + tag + " (" + style + ", " + sampleFrames.Length + " frames) -> " + outDir;
            }
            finally
            {
                CloseSimScene(scene, prev);
            }
        }

        public static string CaptureImaginationEvidence(
            string[] branchPaths,
            string[] branchLabels,
            string tag,
            string modelOverride = null,
            int contextLen = 8,
            int[] markerOffsets = null,
            string subFolder = "")
        {
            var outDir = string.IsNullOrEmpty(subFolder) ? OutRoot : Path.Combine(OutRoot, subFolder);
            Directory.CreateDirectory(outDir);

            var scene = OpenSimScene(out var prev, out var director);
            try
            {
                director.SetupImagination(branchPaths, branchLabels, modelOverride, contextLen, markerOffsets);
                var cam = director.cameraRig.targetCamera;
                var liveVrms = new[] { director.predictionRenderer.gameObject };

                // Main angled 3/4 view (shows both 0.5/1/2s ghost poses and LineRenderer paths)
                director.hud.BillboardAll(cam);
                CaptureCameraBaked(cam, liveVrms, Path.Combine(outDir, tag + ".png"));

                // Elevated near-top-down view (shows branch divergence geometry clearly)
                director.cameraRig.pitchDeg = 58f;
                director.cameraRig.distance = Mathf.Clamp(director.cameraRig.distance * 1.15f, 4.2f, 6.8f);
                director.cameraRig.Apply();
                director.hud.BillboardAll(cam);
                CaptureCameraBaked(cam, liveVrms, Path.Combine(outDir, tag + "_top.png"));

                // Second viewpoint (free-viewpoint orbit verification)
                director.cameraRig.pitchDeg = 24f;
                director.cameraRig.yawDeg += 70f;
                director.cameraRig.distance = Mathf.Clamp(director.cameraRig.distance * 0.92f, 3.6f, 6.2f);
                director.cameraRig.Apply();
                director.hud.BillboardAll(cam);
                CaptureCameraBaked(cam, liveVrms, Path.Combine(outDir, tag + "_alt_angle.png"));

                return "Captured imagination " + tag + " (3 viewpoints) -> " + outDir;
            }
            finally
            {
                CloseSimScene(scene, prev);
            }
        }

        [MenuItem("LCWM/Simulation/Run P4 Evidence & FK MPJPE")]
        public static void RunAllP4Menu()
        {
            Debug.Log("[LCWM-P4] " + RunAllP4EvidenceAndMetrics());
        }

        public static string RunAllP4EvidenceAndMetrics()
        {
            var sb = new StringBuilder();
            const string p4 = "results/prediction_sequences/p4";

            // 1. Audit scene (Animator Controller non-use)
            sb.AppendLine(SimulationSceneBuilder.AuditScene());

            // 2. GT JSON round-trip verification against original Teacher reference bones
            sb.AppendLine(VerifyGtRoundTrip(new[]
            {
                "data/raw/p2_cmu_v1/p2_cmu_v1_7200.json",
                "data/raw/p2_cmu_v1/p2_cmu_v1_7201.json",
                "data/raw/p2_cmu_v1/p2_cmu_v1_7202.json"
            }));

            // 3. Unity FK MPJPE & joint rotation error across all 6 Comparison windows x (Model C, Model B)
            var windows = new[]
            {
                ("straight",   "straight__p2_cmu_v1_7209__s003"),
                ("run",        "run__p2_cmu_v1_7212__s006"),
                ("stop",       "stop__p2_cmu_v1_7218__s011"),
                ("turn_left",  "turn_left__p2_cmu_v1_7204__s017"),
                ("turn_right", "turn_right__p2_cmu_v1_7201__s021"),
                ("sit_stand",  "sit_stand__p2_cmu_v1_7202__s052"),
            };

            var fkSpecs = new List<ComparisonSpec>();
            foreach (var (cat, folder) in windows)
            {
                string gt = p4 + "/comparison/" + folder + "/gt.json";
                fkSpecs.Add(new ComparisonSpec { windowId = folder, modelLabel = "C", gtPath = gt, predPath = p4 + "/comparison/" + folder + "/pred_C.json", contextLength = 8 });
                fkSpecs.Add(new ComparisonSpec { windowId = folder, modelLabel = "B", gtPath = gt, predPath = p4 + "/comparison/" + folder + "/pred_B.json", contextLength = 8 });
            }
            sb.AppendLine(EvaluateFkComparisonBatch(fkSpecs.ToArray()));

            // 4. Playback captures (Model C primary + Model B comparison)
            sb.AppendLine(CapturePlaybackEvidence(
                p4 + "/playback/p2_cmu_v1_7200/pred_C.json",
                "playback_C_7200_walk_run",
                new[] { 0, 8, 15, 22, 30, 38, 45, 52, 60, 68, 75, 85, 95 },
                "Model C", "playback"));
            sb.AppendLine(CapturePlaybackEvidence(
                p4 + "/playback/p2_cmu_v1_7202/pred_C.json",
                "playback_C_7202_sit_stand",
                new[] { 0, 8, 25, 45, 60, 75, 90, 110, 130, 150, 170, 190, 209 },
                "Model C", "playback"));
            sb.AppendLine(CapturePlaybackEvidence(
                p4 + "/playback/p2_cmu_v1_7200/pred_B.json",
                "playback_B_7200_walk_run",
                new[] { 8, 22, 38, 60, 85 },
                "Model B", "playback"));

            // 5. Comparison captures (All 6 windows for Model C Overlay + representative SideBySide & Model B)
            int[] seqHorizons = { 7, 8, 15, 22, 30, 37, 50, 67, 85, 105, 127 }; // ctx end, h1, h8, h15, h23, h30, h43, h60, h78, h98, h120
            int[] keyHorizons = { 22, 37, 67, 127 }; // h15(0.5s), h30(1s), h60(2s), h120(4s)

            foreach (var (cat, folder) in windows)
            {
                string gt = p4 + "/comparison/" + folder + "/gt.json";
                string predC = p4 + "/comparison/" + folder + "/pred_C.json";
                bool detailed = (cat == "sit_stand" || cat == "run" || cat == "turn_left");
                sb.AppendLine(CaptureComparisonEvidence(
                    gt, predC, "comp_C_" + cat + "_overlay",
                    SimulationDirector.ComparisonStyle.Overlay,
                    detailed ? seqHorizons : keyHorizons,
                    "Model C", 8, "comparison"));
            }

            // Side-by-side comparison for sit_stand & run (Model C) and representative Model B vs GT
            sb.AppendLine(CaptureComparisonEvidence(
                p4 + "/comparison/sit_stand__p2_cmu_v1_7202__s052/gt.json",
                p4 + "/comparison/sit_stand__p2_cmu_v1_7202__s052/pred_C.json",
                "comp_C_sit_stand_side",
                SimulationDirector.ComparisonStyle.SideBySide,
                new[] { 22, 37, 67, 105 },
                "Model C", 8, "comparison"));
            sb.AppendLine(CaptureComparisonEvidence(
                p4 + "/comparison/run__p2_cmu_v1_7212__s006/gt.json",
                p4 + "/comparison/run__p2_cmu_v1_7212__s006/pred_C.json",
                "comp_C_run_side",
                SimulationDirector.ComparisonStyle.SideBySide,
                new[] { 22, 37, 67 },
                "Model C", 8, "comparison"));
            sb.AppendLine(CaptureComparisonEvidence(
                p4 + "/comparison/run__p2_cmu_v1_7212__s006/gt.json",
                p4 + "/comparison/run__p2_cmu_v1_7212__s006/pred_B.json",
                "comp_B_run_overlay",
                SimulationDirector.ComparisonStyle.Overlay,
                keyHorizons,
                "Model B", 8, "comparison"));
            sb.AppendLine(CaptureComparisonEvidence(
                p4 + "/comparison/sit_stand__p2_cmu_v1_7202__s052/gt.json",
                p4 + "/comparison/sit_stand__p2_cmu_v1_7202__s052/pred_B.json",
                "comp_B_sit_stand_overlay",
                SimulationDirector.ComparisonStyle.Overlay,
                keyHorizons,
                "Model B", 8, "comparison"));

            // 6. Imagination captures (Both starts x Model C & Model B, 6 branches, +0.5s/+1.0s/+2.0s = states 23/38/68)
            var branchFiles = new[] { "stop.json", "straight.json", "run.json", "turn_left.json", "turn_right.json", "sit.json" };
            var branchLabels = new[] { "정지(stop)", "직진(walk)", "달리기(run)", "좌회전(L)", "우회전(R)", "착석(sit)" };
            var starts = new[] { "p2_cmu_v1_7202__s052", "p2_cmu_v1_7205__s054" };
            foreach (var st in starts)
            {
                foreach (var mdl in new[] { "C", "B" })
                {
                    var paths = branchFiles.Select(bf => p4 + "/imagination/" + st + "/" + mdl + "/" + bf).ToArray();
                    sb.AppendLine(CaptureImaginationEvidence(
                        paths, branchLabels,
                        "imag_" + mdl + "_" + st,
                        "Model " + mdl,
                        8,
                        new[] { 15, 30, 60 },
                        "imagination"));
                }
            }

            return sb.ToString();
        }
    }
}
