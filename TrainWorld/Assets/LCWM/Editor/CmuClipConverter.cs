// LCWM — Converts CMU Generic 30 Hz source clips into Humanoid AnimationClips (muscle + RootT/RootQ curves)
// that the Teacher Animator can play. Source FBX files are never modified.
//
// Each output clip takes one contiguous range of ORIGINAL frames [first, last] (frame 0 of every CMU clip is a
// T-pose and is never used), keys every original frame at exactly (i - first) / 30 s, and re-bases the root so the
// first kept frame sits at XZ = 0 facing +Z. The frame correspondence and the source of every clip are written to
// results/roundtrip/cmu_convert/frame_map.json and Assets/LCWM/Animations/CMU/cmu_clips.json (motion_source).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;

namespace LCWM.EditorTools
{
    public static class CmuClipConverter
    {
        public const string OutDir = "Assets/LCWM/Animations/CMU/";
        public const string Dataset = "cmu";
        public const string DatasetName = "CMU Graphics Lab Motion Capture Database";
        public const string Provider = "huggingface:gbionics/cmu-fbx";
        public const string Revision = "d18e9d3d14c08318eaa6c0602a6ead7fac40e58c";

        public enum RootPolicy
        {
            /// <summary>XZ and yaw come out as root motion; Y stays in the pose.</summary>
            Locomotion,
            /// <summary>XZ, yaw and Y all stay in the pose (in place). For idles.</summary>
            InPlace,
            /// <summary>XZ comes out as root motion; yaw and Y stay in the pose. For gait loops.</summary>
            LoopLocomotion
        }

        public sealed class Spec
        {
            public string Name, Source, Note;
            public int First, Last; // original frame indices, inclusive
            public bool Loop;
            public RootPolicy Root;
            public Spec(string name, string src, int first, int last, bool loop, RootPolicy root, string note)
            { Name = name; Source = src; First = first; Last = last; Loop = loop; Root = root; Note = note; }
        }

        // Frame ranges measured in DEVELOPMENT_LOG 2026-12-17 04:56 P1-CMU.
        public static readonly Spec[] Specs =
        {
            // 140_06 "Idle" is a crouched stance after f70 and its upright part (f6-60) has a 11.7 cm foot jump at the
            // loop seam, so the standing idle comes from 113_21 "Standing Still" (best seam window f122-267).
            new Spec("Idle",        "113_21", 122, 267, true, RootPolicy.InPlace,    "standing still, loop window chosen for smallest seam"),
            // Gait-cycle loops (window with the smallest muscle/foot/hips-height seam, Loop Pose on, yaw baked so the
            // heading is driven only by TeacherController). 16_55 accelerates 0.9 -> 3.8 m/s and has no steady cycle,
            // so the run loop comes from 09_01 "run" (steady ~3.0 m/s).
            new Spec("Walk",        "16_15",  16,  50, true,  RootPolicy.LoopLocomotion, "walk cycle (1.133 s)"),
            new Spec("Run",         "09_01",   2,  24, true,  RootPolicy.LoopLocomotion, "run cycle (0.733 s)"),
            new Spec("WalkTurnL90", "16_17",   1, 129, false, RootPolicy.Locomotion, "walk, 90-degree left turn"),
            new Spec("WalkTurnR90", "16_19",   1, 102, false, RootPolicy.Locomotion, "walk, 90-degree right turn"),
            new Spec("RunTurnL90",  "16_41",   1,  39, false, RootPolicy.Locomotion, "run/jog, 90-degree left turn"),
            new Spec("RunTurnR90",  "16_44",   1,  53, false, RootPolicy.Locomotion, "run/jog, 90-degree right turn"),
            new Spec("RunStop",     "16_08",   1,  59, false, RootPolicy.Locomotion, "run/jog, sudden stop"),
            new Spec("WalkStop",    "16_33",   1,  71, false, RootPolicy.Locomotion, "slow walk, stop"),
            // 113_15 hip-height boundaries: sit f42-68, hold f68-146, stand f146-172. Clip cuts use the motion
            // boundaries (settled f94, stand lean onset f136) so the hold clip is quiet and StandUp keeps the lean.
            new Spec("SittingDown", "113_15", 42,  94, false, RootPolicy.Locomotion, "sit: hips reach seat at f68, settled f94"),
            new Spec("SittingIdle", "113_15", 94, 136, true,  RootPolicy.InPlace,    "quiet seated hold"),
            new Spec("StandingUp",  "113_15", 136, 172, false, RootPolicy.Locomotion, "lean onset f136, hips leave seat f146, standing f172"),
        };

        static readonly Regex FingerRx = new Regex(@"^(Left|Right) (Thumb|Index|Middle|Ring|Little) (1 Stretched|2 Stretched|3 Stretched|Spread)$");

        /// <summary>HumanTrait.MuscleName → Animator curve attribute name.</summary>
        public static string MuscleAttribute(string muscle)
        {
            var m = FingerRx.Match(muscle);
            if (!m.Success) return muscle;
            var part = m.Groups[3].Value;
            part = part == "Spread" ? "Spread" : part.Replace(" Stretched", " Stretched");
            return string.Format("{0}Hand.{1}.{2}", m.Groups[1].Value, m.Groups[2].Value, part);
        }

        [MenuItem("LCWM/CMU/Convert Clips")]
        public static void ConvertAllMenu()
        {
            Debug.Log("[LCWM-CMU] " + ConvertAll());
        }

        public static string ConvertAll()
        {
            Directory.CreateDirectory(OutDir);
            var report = new StringBuilder();
            var map = new StringBuilder("{\n  \"sample_rate_hz\": 30,\n  \"provider\": \"" + Provider + "\",\n  \"revision\": \"" + Revision + "\",\n  \"clips\": [\n");
            var meta = new StringBuilder("{\n  \"dataset\": \"" + Dataset + "\",\n  \"dataset_name\": \"" + DatasetName + "\",\n  \"provider\": \"" + Provider + "\",\n  \"revision\": \"" + Revision + "\",\n  \"clips\": [\n");
            var groups = Specs.GroupBy(s => s.Source);
            bool firstEntry = true;
            foreach (var g in groups)
            {
                using (var s = new CmuRetarget.Session(g.Key))
                {
                    var poses = s.SampleAll();
                    foreach (var spec in g)
                    {
                        var clip = Build(spec, poses);
                        string path = OutDir + spec.Name + ".anim";
                        var existing = AssetDatabase.LoadAssetAtPath<AnimationClip>(path);
                        if (existing != null) { EditorUtility.CopySerialized(clip, existing); UnityEngine.Object.DestroyImmediate(clip); clip = existing; }
                        else AssetDatabase.CreateAsset(clip, path);
                        EditorUtility.SetDirty(clip);
                        report.AppendFormat("{0}: {1} f{2}-{3} -> {4} frames, {5:F4}s\n", spec.Name, spec.Source, spec.First, spec.Last, spec.Last - spec.First + 1, clip.length);
                        if (!firstEntry) { map.Append(",\n"); meta.Append(",\n"); }
                        firstEntry = false;
                        map.AppendFormat(CultureInfo.InvariantCulture,
                            "    {{\"clip\": \"{0}\", \"source\": \"{1}\", \"source_first_frame\": {2}, \"source_last_frame\": {3}, \"frames\": {4}, \"rule\": \"converted frame k = source frame {2} + k, t = k / 30 s\", \"note\": \"{5}\"}}",
                            spec.Name, spec.Source, spec.First, spec.Last, spec.Last - spec.First + 1, spec.Note);
                        meta.AppendFormat("    {{\"clip\": \"{0}\", \"source_clip_id\": \"{1}\", \"source_file\": \"animations/{1}.fbx\", \"source_sha256\": \"{4}\", \"source_frames\": [{2}, {3}], \"source_frames_inclusive\": true, \"loop_pose\": {5}}}", spec.Name, spec.Source, spec.First, spec.Last, Sha256(CmuRetarget.SourceDir + spec.Source + ".fbx"), spec.Loop ? "true" : "false");
                    }
                }
            }
            map.Append("\n  ]\n}\n");
            meta.Append("\n  ]\n}\n");
            File.WriteAllText(OutDir + "cmu_clips.json", meta.ToString());
            var resDir = Path.GetFullPath(Path.Combine(Application.dataPath, "../../results/roundtrip/cmu_convert"));
            Directory.CreateDirectory(resDir);
            File.WriteAllText(Path.Combine(resDir, "frame_map.json"), map.ToString());
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            return report.ToString();
        }

        public static string Sha256(string assetPath)
        {
            using (var sha = System.Security.Cryptography.SHA256.Create())
            {
                var bytes = sha.ComputeHash(File.ReadAllBytes(Path.GetFullPath(assetPath)));
                return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
            }
        }

        public static AnimationClip Build(Spec spec, HumanPose[] poses)
        {
            int n = spec.Last - spec.First + 1;
            var p0 = poses[spec.First];
            // Re-base: first kept frame at XZ origin, facing +Z.
            float yaw0 = CmuRetarget.Yaw(p0.bodyRotation);
            var inv = Quaternion.Euler(0, -yaw0, 0);
            var origin = new Vector3(p0.bodyPosition.x, 0, p0.bodyPosition.z);

            int mc = HumanTrait.MuscleCount;
            var muscleKeys = new Keyframe[mc][];
            for (int m = 0; m < mc; m++) muscleKeys[m] = new Keyframe[n];
            var rt = new Keyframe[3][]; var rq = new Keyframe[4][];
            for (int c = 0; c < 3; c++) rt[c] = new Keyframe[n];
            for (int c = 0; c < 4; c++) rq[c] = new Keyframe[n];

            // Biomechanical CMU-independent calibration (no external/Mixamo reference numbers).
            // 1) Measure per-clip means for neck/head DC calibration offset removal (preserves dynamic motion, no locking)
            //    and for leg-driven opposite-arm / chest counter-coordination in Walk/Run.
            var muscles = HumanTrait.MuscleName;
            var mIdx = new Dictionary<string, int>(mc);
            for (int m = 0; m < mc; m++) mIdx[muscles[m]] = m;

            var mean = new float[mc];
            for (int k = 0; k < n; k++)
            {
                var pm = poses[spec.First + k].muscles;
                for (int m = 0; m < mc; m++) mean[m] += pm[m];
            }
            for (int m = 0; m < mc; m++) mean[m] /= n;

            // VRM sole-grounding offsets (m) measured directly from VRM sole min Y after posture/bounce calibration:
            float heightM = spec.Name == "Idle" ? 0.040f :
                            spec.Name == "Walk" ? -0.016f :
                            spec.Name == "Run" ? -0.019f :
                            (spec.Name == "SittingDown" || spec.Name == "SittingIdle" || spec.Name == "StandingUp") ? 0.020f : 0f;
            const float teacherHumanScale = 0.861704588f;

            int iSpineFB = mIdx["Spine Front-Back"], iSpineLR = mIdx["Spine Left-Right"];
            int iChestFB = mIdx["Chest Front-Back"], iChestLR = mIdx["Chest Left-Right"], iChestTw = mIdx["Chest Twist Left-Right"];
            int iNeckNod = mIdx["Neck Nod Down-Up"], iNeckTilt = mIdx["Neck Tilt Left-Right"], iNeckTurn = mIdx["Neck Turn Left-Right"];
            int iHeadNod = mIdx["Head Nod Down-Up"], iHeadTilt = mIdx["Head Tilt Left-Right"], iHeadTurn = mIdx["Head Turn Left-Right"];
            int iLArmDU = mIdx["Left Arm Down-Up"], iRArmDU = mIdx["Right Arm Down-Up"];
            int iLArmFB = mIdx["Left Arm Front-Back"], iRArmFB = mIdx["Right Arm Front-Back"];
            int iLArmTw = mIdx["Left Arm Twist In-Out"], iRArmTw = mIdx["Right Arm Twist In-Out"];
            int iLForeStr = mIdx["Left Forearm Stretch"], iRForeStr = mIdx["Right Forearm Stretch"];
            int iLForeTw = mIdx["Left Forearm Twist In-Out"], iRForeTw = mIdx["Right Forearm Twist In-Out"];
            int iLUpLegFB = mIdx["Left Upper Leg Front-Back"], iRUpLegFB = mIdx["Right Upper Leg Front-Back"];
            int iLLoLegStr = mIdx["Left Lower Leg Stretch"], iRLoLegStr = mIdx["Right Lower Leg Stretch"];
            int iLFootUD = mIdx["Left Foot Up-Down"], iRFootUD = mIdx["Right Foot Up-Down"];

            bool isIdle = spec.Name == "Idle";
            bool isWalk = spec.Name == "Walk";
            bool isRun = spec.Name == "Run";
            bool isSitDown = spec.Name == "SittingDown";
            bool isSitIdle = spec.Name == "SittingIdle";
            bool isStandUp = spec.Name == "StandingUp";
            bool isSitFamily = isSitDown || isSitIdle || isStandUp;

            // Precompute per-frame adjusted muscles, root positions, and root rotations so we can apply
            // zero-phase jitter/bounce/sway filtering without freezing intentional motion or breaking loop seams.
            var frameMuscles = new float[n][];
            var framePos = new Vector3[n];
            var frameRot = new Quaternion[n];

            for (int k = 0; k < n; k++)
            {
                var p = poses[spec.First + k];
                var mv = (float[])p.muscles.Clone();

                // 1) Neck & Head: remove static CMU marker-calibration DC bias & reduce excessive tilt/nod sway
                //    while preserving natural dynamic motion (never lock neck/head to 0).
                if (isIdle)
                {
                    mv[iNeckNod]  = Mathf.Clamp((mv[iNeckNod]  - mean[iNeckNod])  * 0.45f - 0.03f, -0.25f, 0.25f);
                    mv[iNeckTilt] = Mathf.Clamp((mv[iNeckTilt] - mean[iNeckTilt]) * 0.40f,         -0.20f, 0.20f);
                    mv[iNeckTurn] = Mathf.Clamp((mv[iNeckTurn] - mean[iNeckTurn]) * 0.45f,         -0.25f, 0.25f);
                    mv[iHeadNod]  = Mathf.Clamp((mv[iHeadNod]  - mean[iHeadNod])  * 0.30f - 0.02f, -0.25f, 0.25f);
                    mv[iHeadTilt] = Mathf.Clamp((mv[iHeadTilt] - mean[iHeadTilt]) * 0.30f,         -0.20f, 0.20f);
                    mv[iHeadTurn] = Mathf.Clamp((mv[iHeadTurn] - mean[iHeadTurn]) * 0.40f,         -0.25f, 0.25f);
                }
                else if (isWalk)
                {
                    mv[iNeckNod]  = Mathf.Clamp((mv[iNeckNod]  - mean[iNeckNod])  * 0.65f + mean[iNeckNod] * 0.5f, -0.25f, 0.25f);
                    mv[iHeadNod]  = Mathf.Clamp((mv[iHeadNod]  - mean[iHeadNod])  * 0.65f + mean[iHeadNod] * 0.5f, -0.25f, 0.25f);
                    mv[iNeckTilt] = Mathf.Clamp((mv[iNeckTilt] - mean[iNeckTilt]) * 0.55f, -0.18f, 0.18f);
                    mv[iHeadTilt] = Mathf.Clamp((mv[iHeadTilt] - mean[iHeadTilt]) * 0.55f, -0.18f, 0.18f);
                    mv[iNeckTurn] = Mathf.Clamp((mv[iNeckTurn] - mean[iNeckTurn]) * 0.60f, -0.20f, 0.20f);
                    mv[iHeadTurn] = Mathf.Clamp((mv[iHeadTurn] - mean[iHeadTurn]) * 0.60f, -0.20f, 0.20f);
                }
                else if (isRun)
                {
                    // Remove upward chin DC bias (09_01 avg HeadNod=+1.07, NeckNod=-0.30) and counter-level gaze against forward run lean.
                    mv[iNeckNod]  = Mathf.Clamp((mv[iNeckNod]  - mean[iNeckNod])  * 0.50f + 0.14f, -0.25f, 0.30f);
                    mv[iHeadNod]  = Mathf.Clamp((mv[iHeadNod]  - mean[iHeadNod])  * 0.45f + 0.16f, -0.25f, 0.30f);
                    mv[iNeckTilt] = Mathf.Clamp((mv[iNeckTilt] - mean[iNeckTilt]) * 0.50f,         -0.16f, 0.16f);
                    mv[iHeadTilt] = Mathf.Clamp((mv[iHeadTilt] - mean[iHeadTilt]) * 0.50f,         -0.16f, 0.16f);
                    mv[iNeckTurn] = Mathf.Clamp((mv[iNeckTurn] - mean[iNeckTurn]) * 0.55f,         -0.18f, 0.18f);
                    mv[iHeadTurn] = Mathf.Clamp((mv[iHeadTurn] - mean[iHeadTurn]) * 0.55f,         -0.18f, 0.18f);
                }
                else if (isSitFamily)
                {
                    // Subject 113 carries ~45-70 deg static marker bias on neck/head across all 113_15 frames.
                    mv[iNeckNod]  = Mathf.Clamp((mv[iNeckNod]  - mean[iNeckNod])  * 0.45f - 0.03f, -0.28f, 0.28f);
                    mv[iNeckTilt] = Mathf.Clamp((mv[iNeckTilt] - mean[iNeckTilt]) * 0.40f,         -0.20f, 0.20f);
                    mv[iNeckTurn] = Mathf.Clamp((mv[iNeckTurn] - mean[iNeckTurn]) * 0.45f,         -0.25f, 0.25f);
                    mv[iHeadNod]  = Mathf.Clamp((mv[iHeadNod]  - mean[iHeadNod])  * 0.35f - 0.02f, -0.32f, 0.28f);
                    mv[iHeadTilt] = Mathf.Clamp((mv[iHeadTilt] - mean[iHeadTilt]) * 0.40f,         -0.20f, 0.20f);
                    mv[iHeadTurn] = Mathf.Clamp((mv[iHeadTurn] - mean[iHeadTurn]) * 0.45f,         -0.25f, 0.25f);
                }

                // 2) Torso lateral sway damping (reduces excessive side-to-side torso rocking while preserving
                //    gait counter-rotation, weight shift, and intentional forward lean).
                if (isIdle)
                {
                    mv[iSpineLR] = mean[iSpineLR] * 0.4f + (mv[iSpineLR] - mean[iSpineLR]) * 0.50f;
                    mv[iChestLR] = mean[iChestLR] * 0.4f + (mv[iChestLR] - mean[iChestLR]) * 0.50f;
                }
                else if (isWalk || isRun)
                {
                    mv[iSpineLR] = mean[iSpineLR] * 0.5f + (mv[iSpineLR] - mean[iSpineLR]) * 0.65f;
                    mv[iChestLR] = mean[iChestLR] * 0.5f + (mv[iChestLR] - mean[iChestLR]) * 0.65f;
                }
                else if (isSitIdle)
                {
                    mv[iSpineLR] = mean[iSpineLR] * 0.5f + (mv[iSpineLR] - mean[iSpineLR]) * 0.55f;
                    mv[iChestLR] = mean[iChestLR] * 0.5f + (mv[iChestLR] - mean[iChestLR]) * 0.55f;
                }

                // 3) Whole-body posture, pelvis/torso coordination, and arm swing (CMU-self-derived)
                if (isIdle)
                {
                    // 113_21 stands with softly bent knees (~31 deg) and slight backward torso sway.
                    // Straighten knees gently, keep thighs vertical under hips, keep ankles flat (no toes-up),
                    // and relax spine upright while preserving natural dynamic weight shifts and breathing.
                    mv[iLLoLegStr] = Mathf.Clamp(mv[iLLoLegStr] + 0.16f, -1f, 0.94f);
                    mv[iRLoLegStr] = Mathf.Clamp(mv[iRLoLegStr] + 0.16f, -1f, 0.94f);
                    mv[iLUpLegFB]  = Mathf.Clamp(mv[iLUpLegFB]  - 0.04f, -1f, 1f);
                    mv[iRUpLegFB]  = Mathf.Clamp(mv[iRUpLegFB]  - 0.04f, -1f, 1f);
                    mv[iLFootUD]   = Mathf.Clamp(mv[iLFootUD]   - 0.18f, -1f, 1f);
                    mv[iRFootUD]   = Mathf.Clamp(mv[iRFootUD]   - 0.18f, -1f, 1f);
                    mv[iSpineFB]   = Mathf.Clamp(mv[iSpineFB]   - 0.16f, -1f, 1f);
                    mv[iLArmDU]    = Mathf.Clamp(mv[iLArmDU]    - 0.05f, -1f, 1f);
                    mv[iRArmDU]    = Mathf.Clamp(mv[iRArmDU]    - 0.05f, -1f, 1f);
                    mv[iLForeStr]  = Mathf.Clamp(mv[iLForeStr]  + 0.12f, -1f, 0.95f);
                    mv[iRForeStr]  = Mathf.Clamp(mv[iRForeStr]  + 0.12f, -1f, 0.95f);
                }
                else if (isWalk)
                {
                    // 16_15 has a clean leg gait cycle (amp ~0.88) but minimal arm swing (amp ~0.13) and inward arm twist.
                    // Couple natural opposite-phase arm swing and chest counter-rotation directly to 16_15's own leg phase.
                    float lLeg = mv[iLUpLegFB] - mean[iLUpLegFB];
                    float rLeg = mv[iRUpLegFB] - mean[iRUpLegFB];
                    float legDiff = lLeg - rLeg;
                    mv[iLArmFB]   = Mathf.Clamp((mv[iLArmFB] - mean[iLArmFB]) * 0.5f - 0.30f * legDiff - 0.02f, -0.65f, 0.65f);
                    mv[iRArmFB]   = Mathf.Clamp((mv[iRArmFB] - mean[iRArmFB]) * 0.5f + 0.30f * legDiff - 0.02f, -0.65f, 0.65f);
                    mv[iLArmTw]   = Mathf.Clamp(mv[iLArmTw]   - 0.24f, -0.5f, 0.5f);
                    mv[iRArmTw]   = Mathf.Clamp(mv[iRArmTw]   - 0.24f, -0.5f, 0.5f);
                    mv[iLForeTw]  = Mathf.Clamp(mv[iLForeTw]  + 0.20f, -0.5f, 0.5f);
                    mv[iRForeTw]  = Mathf.Clamp(mv[iRForeTw]  + 0.20f, -0.5f, 0.5f);
                    mv[iLForeStr] = Mathf.Clamp(mv[iLForeStr] + 0.08f - 0.08f * Mathf.Max(0f, legDiff), -1f, 0.92f);
                    mv[iRForeStr] = Mathf.Clamp(mv[iRForeStr] + 0.08f - 0.08f * Mathf.Max(0f, -legDiff), -1f, 0.92f);
                    mv[iChestTw]  = Mathf.Clamp(mv[iChestTw]  + 0.14f * legDiff, -0.6f, 0.6f);
                    mv[iLLoLegStr] = Mathf.Clamp(mv[iLLoLegStr] + 0.08f, -1f, 0.96f);
                    mv[iRLoLegStr] = Mathf.Clamp(mv[iRLoLegStr] + 0.08f, -1f, 0.96f);
                }
                else if (isRun)
                {
                    // 09_01 keeps arms tucked tightly across chest; open elbows slightly and balance swing symmetrically.
                    float lLeg = mv[iLUpLegFB] - mean[iLUpLegFB];
                    float rLeg = mv[iRUpLegFB] - mean[iRUpLegFB];
                    float legDiff = lLeg - rLeg;
                    mv[iLArmFB]   = Mathf.Clamp(mv[iLArmFB]   - 0.16f - 0.10f * legDiff, -0.75f, 0.75f);
                    mv[iRArmFB]   = Mathf.Clamp(mv[iRArmFB]   - 0.16f + 0.10f * legDiff, -0.75f, 0.75f);
                    mv[iLArmDU]   = Mathf.Clamp(mv[iLArmDU]   + 0.06f, -1f, 0.5f);
                    mv[iRArmDU]   = Mathf.Clamp(mv[iRArmDU]   + 0.06f, -1f, 0.5f);
                    mv[iLForeStr] = Mathf.Clamp(mv[iLForeStr] + 0.22f, -0.8f, 0.75f);
                    mv[iRForeStr] = Mathf.Clamp(mv[iRForeStr] + 0.14f, -0.8f, 0.75f);
                }
                else if (isSitIdle)
                {
                    mv[iSpineFB]  = Mathf.Clamp(mv[iSpineFB]  + 0.10f, -1f, 1f);
                    mv[iChestFB]  = Mathf.Clamp(mv[iChestFB]  - 0.08f, -1f, 1f);
                    mv[iLArmDU]   = Mathf.Clamp(mv[iLArmDU]   - 0.08f, -1f, 1f);
                    mv[iRArmDU]   = Mathf.Clamp(mv[iRArmDU]   - 0.06f, -1f, 1f);
                    mv[iLForeStr] = Mathf.Clamp(mv[iLForeStr] + 0.10f, -1f, 0.9f);
                    mv[iRForeStr] = Mathf.Clamp(mv[iRForeStr] + 0.10f, -1f, 0.9f);
                }
                else if (isSitDown || isStandUp)
                {
                    float u = n > 1 ? k / (float)(n - 1) : 0f;
                    float wSeated = isSitDown ? Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.55f, 1f, u))
                                              : Mathf.SmoothStep(1f, 0f, Mathf.InverseLerp(0f, 0.45f, u));
                    mv[iSpineFB]  = Mathf.Clamp(mv[iSpineFB]  + 0.10f * wSeated, -1f, 1f);
                    mv[iChestFB]  = Mathf.Clamp(mv[iChestFB]  - 0.08f * wSeated, -1f, 1f);
                    mv[iLArmDU]   = Mathf.Clamp(mv[iLArmDU]   - 0.08f * wSeated, -1f, 1f);
                    mv[iRArmDU]   = Mathf.Clamp(mv[iRArmDU]   - 0.06f * wSeated, -1f, 1f);
                    mv[iLForeStr] = Mathf.Clamp(mv[iLForeStr] + 0.10f * wSeated, -1f, 0.9f);
                    mv[iRForeStr] = Mathf.Clamp(mv[iRForeStr] + 0.10f * wSeated, -1f, 0.9f);
                }

                frameMuscles[k] = mv;
                var pos = inv * (p.bodyPosition - origin);
                pos.y += heightM / teacherHumanScale;
                framePos[k] = pos;
                frameRot[k] = inv * p.bodyRotation;
            }

            // 4) Zero-phase temporal jitter & excessive pelvis bounce / lateral sway smoothing
            //    (circular for Loop clips to keep k=0 == k=n-1 seam clean; endpoint-preserving for non-loop).
            Action<int[], float[]> smoothMuscles = (indices, kernel) =>
            {
                int half = kernel.Length / 2;
                int period = n - 1;
                foreach (int mi in indices)
                {
                    var tmp = new float[n];
                    for (int k = 0; k < n; k++)
                    {
                        if (!spec.Loop && (k == 0 || k == n - 1)) { tmp[k] = frameMuscles[k][mi]; continue; }
                        float acc = 0f;
                        for (int d = -half; d <= half; d++)
                        {
                            int j = spec.Loop ? ((k + d) % period + period) % period : Mathf.Clamp(k + d, 0, n - 1);
                            acc += kernel[d + half] * frameMuscles[j][mi];
                        }
                        tmp[k] = acc;
                    }
                    if (spec.Loop) tmp[n - 1] = tmp[0];
                    for (int k = 0; k < n; k++) frameMuscles[k][mi] = tmp[k];
                }
            };

            float[] k5 = { 0.10f, 0.20f, 0.40f, 0.20f, 0.10f };
            float[] k3 = { 0.22f, 0.56f, 0.22f };
            smoothMuscles(new[] { iNeckNod, iNeckTilt, iNeckTurn, iHeadNod, iHeadTilt, iHeadTurn }, k5);
            smoothMuscles(new[] { iSpineFB, iSpineLR, iChestFB, iChestLR, iChestTw }, k3);

            // Pelvis vertical bounce (Y) & Idle lateral sway (X) smoothing (preserves gait rhythm & sit continuity;
            // SittingIdle root pos/rot is kept untouched so f94/f136 boundaries stay continuous and feet stay grounded).
            if (isIdle || isWalk || isRun)
            {
                float meanY = 0f, meanX = 0f;
                int period = n - 1;
                for (int k = 0; k < period; k++) { meanY += framePos[k].y; meanX += framePos[k].x; }
                meanY /= period; meanX /= period;

                float yGain = isIdle ? 0.55f : isRun ? 0.80f : 0.85f;
                float xGain = isIdle ? 0.55f : 1.0f;
                var smoothY = new float[n];
                var smoothX = new float[n];
                for (int k = 0; k < n; k++)
                {
                    float ay = 0f, ax = 0f;
                    for (int d = -1; d <= 1; d++)
                    {
                        int j = ((k + d) % period + period) % period;
                        ay += k3[d + 1] * framePos[j].y;
                        ax += k3[d + 1] * framePos[j].x;
                    }
                    smoothY[k] = meanY + (ay - meanY) * yGain;
                    smoothX[k] = xGain < 1f ? (meanX + (ax - meanX) * xGain) : framePos[k].x;
                }
                smoothY[n - 1] = smoothY[0];
                if (xGain < 1f) smoothX[n - 1] = smoothX[0];
                for (int k = 0; k < n; k++)
                {
                    framePos[k].y = smoothY[k];
                    if (xGain < 1f) framePos[k].x = smoothX[k];
                }

                // Smooth pelvis orientation jitter (3-tap quaternion blend, circular)
                var smoothR = new Quaternion[n];
                for (int k = 0; k < period; k++)
                {
                    int jm = (k - 1 + period) % period;
                    int jp = (k + 1) % period;
                    var qAvg = Quaternion.Slerp(frameRot[jm], frameRot[jp], 0.5f);
                    smoothR[k] = Quaternion.Slerp(frameRot[k], qAvg, 0.35f);
                }
                smoothR[n - 1] = smoothR[0];
                frameRot = smoothR;
            }

            Quaternion prev = Quaternion.identity;
            for (int k = 0; k < n; k++)
            {
                float t = k / CmuRetarget.SampleRate;
                for (int m = 0; m < mc; m++) muscleKeys[m][k] = new Keyframe(t, frameMuscles[k][m]);
                var pos = framePos[k];
                var rot = frameRot[k];
                if (k > 0 && Quaternion.Dot(prev, rot) < 0) rot = new Quaternion(-rot.x, -rot.y, -rot.z, -rot.w);
                prev = rot;
                rt[0][k] = new Keyframe(t, pos.x); rt[1][k] = new Keyframe(t, pos.y); rt[2][k] = new Keyframe(t, pos.z);
                rq[0][k] = new Keyframe(t, rot.x); rq[1][k] = new Keyframe(t, rot.y); rq[2][k] = new Keyframe(t, rot.z); rq[3][k] = new Keyframe(t, rot.w);
            }

            var clip = new AnimationClip { name = spec.Name, frameRate = CmuRetarget.SampleRate };
            var bindings = new List<EditorCurveBinding>();
            var curves = new List<AnimationCurve>();
            Action<string, Keyframe[]> add = (attr, keys) =>
            {
                var curve = new AnimationCurve(keys);
                for (int i = 0; i < keys.Length; i++)
                {
                    AnimationUtility.SetKeyLeftTangentMode(curve, i, AnimationUtility.TangentMode.Linear);
                    AnimationUtility.SetKeyRightTangentMode(curve, i, AnimationUtility.TangentMode.Linear);
                }
                bindings.Add(EditorCurveBinding.FloatCurve("", typeof(Animator), attr));
                curves.Add(curve);
            };
            string[] xyz = { "x", "y", "z" }, xyzw = { "x", "y", "z", "w" };
            for (int c = 0; c < 3; c++) add("RootT." + xyz[c], rt[c]);
            for (int c = 0; c < 4; c++) add("RootQ." + xyzw[c], rq[c]);
            for (int m = 0; m < mc; m++) add(MuscleAttribute(HumanTrait.MuscleName[m]), muscleKeys[m]);
            AnimationUtility.SetEditorCurves(clip, bindings.ToArray(), curves.ToArray());

            var settings = AnimationUtility.GetAnimationClipSettings(clip);
            settings.loopTime = spec.Loop;
            settings.loopBlend = spec.Loop; // Loop Pose: removes the residual start/end pose difference of loop clips
            bool inPlace = spec.Root == RootPolicy.InPlace;
            settings.loopBlendOrientation = inPlace || spec.Root == RootPolicy.LoopLocomotion;  // bake rotation into pose
            settings.loopBlendPositionXZ = inPlace;   // bake XZ into pose
            settings.loopBlendPositionY = true;       // Y always stays in the pose (sitting lowers the body, not the root)
            settings.keepOriginalOrientation = true;
            settings.keepOriginalPositionXZ = true;
            settings.keepOriginalPositionY = true;
            settings.heightFromFeet = false;
            settings.mirror = false;
            AnimationUtility.SetAnimationClipSettings(clip, settings);
            return clip;
        }
    }
}
