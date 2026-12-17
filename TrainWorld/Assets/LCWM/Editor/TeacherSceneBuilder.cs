// LCWM — builds Assets/LCWM/Animation/TeacherController.controller and Assets/LCWM/Scenes/TeacherScene.unity (P1-T3).
// The scene is created additively and closed after saving, so whatever scene is open (and unsaved) stays untouched.
// Every number that the TeacherController needs (seat offset, chair scale, seat height) is measured here and logged.
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;
using UnityEngine.SceneManagement;

namespace LCWM.EditorTools
{
    public static class TeacherSceneBuilder
    {
        public const string ControllerPath = "Assets/LCWM/Animation/TeacherController.controller";
        public const string ScenePath = "Assets/LCWM/Scenes/TeacherScene.unity";
        public const string ChairPrefabPath = "Assets/Tables and Chairs/Prefabs/Chair2.prefab";
        public const string ClipDir = CmuClipConverter.OutDir;
        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        // Turn rates: mean yaw rate over the turning part (|rate| > 20 deg/s) of the CMU turn clips
        // (16_17 -94.8, 16_19 +70.6 → walk 82.7; 16_41 -101.6, 16_44 +67.4 → run 84.5). DEVELOPMENT_LOG P1-T3.
        public const float TurnRateWalk = 82.7f, TurnRateRun = 84.5f;

        public struct SeatMeasure
        {
            public Vector2 hipsOffset;         // hips XZ at end of SittingDown in the start-root frame
            public float facingYaw;            // body yaw at end of SittingDown relative to start root yaw
            public float rootYawDelta;         // root yaw change over SittingDown (end, k=52)
            public Vector2 rootOffset;         // root XZ displacement over SittingDown (end, k=52)
            public Vector2 contactRootOffset;  // root XZ displacement at contact frame (k=26)
            public float contactYawDelta;      // root yaw delta at contact frame (k=26)
            public float hipsHeight;           // hips height when seated (SittingIdle first frame)
            public float contactHeight;        // lowest Body_00_SKIN point under hips/thighs when seated
        }

        [MenuItem("LCWM/Setup/Build Teacher Animator")]
        public static void BuildControllerMenu() { Debug.Log("[LCWM-T3] " + BuildController()); }

        [MenuItem("LCWM/Setup/Build Teacher Scene")]
        public static void BuildSceneMenu() { Debug.Log("[LCWM-T3] " + BuildScene()); }

        static AnimationClip Clip(string n) { return AssetDatabase.LoadAssetAtPath<AnimationClip>(ClipDir + n + ".anim"); }

        public static string BuildController()
        {
            System.IO.Directory.CreateDirectory("Assets/LCWM/Animation");
            if (AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath) != null) AssetDatabase.DeleteAsset(ControllerPath);
            var ac = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
            ac.AddParameter(TeacherController.ParamSpeed, AnimatorControllerParameterType.Float);
            var sm = ac.layers[0].stateMachine;

            var tree = new BlendTree { name = "LocomotionTree", blendType = BlendTreeType.Simple1D, blendParameter = TeacherController.ParamSpeed, useAutomaticThresholds = false };
            AssetDatabase.AddObjectToAsset(tree, ac);
            tree.AddChild(Clip("Idle"), 0f);
            tree.AddChild(Clip("Walk"), 1f);
            tree.AddChild(Clip("Run"), 2f);
            var children = tree.children;
            children[2].cycleOffset = TeacherController.RunCycleOffset;
            tree.children = children;
            var loco = sm.AddState(TeacherController.StateLocomotion, new Vector3(300, 0, 0));
            loco.motion = tree;
            sm.defaultState = loco;

            var down = sm.AddState(TeacherController.StateSittingDown, new Vector3(300, 120, 0)); down.motion = Clip("SittingDown");
            var idle = sm.AddState(TeacherController.StateSittingIdle, new Vector3(550, 120, 0)); idle.motion = Clip("SittingIdle");
            var up = sm.AddState(TeacherController.StateStandingUp, new Vector3(550, 0, 0)); up.motion = Clip("StandingUp");
            foreach (var s in new[] { loco, down, idle, up }) s.writeDefaultValues = true;

            // SittingDown ends on 113_15 f94 = SittingIdle's first key: no blend.
            var t1 = down.AddTransition(idle); t1.hasExitTime = true; t1.exitTime = 1f; t1.hasFixedDuration = true; t1.duration = 0f; t1.offset = 0f;
            // StandingUp ends standing (f172) → Locomotion (Speed 0 = Idle) with a short blend.
            var t2 = up.AddTransition(loco); t2.hasExitTime = true; t2.exitTime = 1f; t2.hasFixedDuration = true; t2.duration = 0.2f; t2.offset = 0f;
            // Enable IK pass on Base Layer so TeacherController.OnAnimatorIK can run foot grounding and turn look-ahead.
            var layers = ac.layers;
            layers[0].iKPass = true;
            ac.layers = layers;
            // Locomotion → SittingDown and SittingIdle → StandingUp are started by TeacherController (CrossFadeInFixedTime),
            // so a stand can be accepted at any phase of the seated loop.
            EditorUtility.SetDirty(ac);
            AssetDatabase.SaveAssets();
            return "controller " + ControllerPath + " states=" + sm.states.Length;
        }

        /// <summary>Plays SittingDown then SittingIdle on the VRM in a preview scene through a PlayableGraph with root motion.</summary>
        public static SeatMeasure MeasureSeat()
        {
            var m = new SeatMeasure();
            using (var v = new CmuRetarget.VrmSession())
            {
                var anim = v.Animator; anim.applyRootMotion = true;
                var hips = v.Bone(HumanBodyBones.Hips);
                var down = Clip("SittingDown"); var idle = Clip("SittingIdle");
                v.Vrm.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                var g = PlayableGraph.Create("seat"); g.SetTimeUpdateMode(DirectorUpdateMode.Manual);
                var o = AnimationPlayableOutput.Create(g, "o", anim);
                var cp = AnimationClipPlayable.Create(g, down); cp.SetApplyFootIK(false); o.SetSourcePlayable(cp); g.Play();
                int n = Mathf.RoundToInt(down.length * 30f);
                g.Evaluate(0f);
                for (int k = 1; k <= n; k++)
                {
                    g.Evaluate(1f / 30f);
                    if (k == 26)
                    {
                        var trc = v.Vrm.transform;
                        m.contactRootOffset = new Vector2(trc.position.x, trc.position.z);
                        m.contactYawDelta = Mathf.DeltaAngle(0, trc.eulerAngles.y);
                    }
                }
                var tr = v.Vrm.transform;
                var pose = new HumanPose(); v.Handler.GetHumanPose(ref pose);
                // GetHumanPose returns the body in world space (/humanScale), and the root started at identity.
                m.hipsOffset = new Vector2(hips.position.x, hips.position.z);
                m.rootOffset = new Vector2(tr.position.x, tr.position.z);
                m.rootYawDelta = Mathf.DeltaAngle(0, tr.eulerAngles.y);
                m.facingYaw = TeacherController.YawOf(pose.bodyRotation);
                g.Destroy();

                // seated pose for contact height: SittingIdle frame 0 at the origin (pure Body_00_SKIN only, excluding skirt/cloth)
                v.Vrm.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                idle.SampleAnimation(v.Vrm, 0f);
                m.hipsHeight = hips.position.y;
                float minY = float.MaxValue;
                var hp = hips.position;
                var keep = new HashSet<Transform> { hips, v.Bone(HumanBodyBones.LeftUpperLeg), v.Bone(HumanBodyBones.RightUpperLeg) };
                foreach (var smr in v.Vrm.GetComponentsInChildren<SkinnedMeshRenderer>())
                {
                    var src = smr.sharedMesh; if (src == null) continue;
                    var weights = src.boneWeights; var bones = smr.bones;
                    if (weights == null || weights.Length != src.vertexCount) continue;
                    var skinVerts = new bool[src.vertexCount];
                    bool hasSkinSub = false;
                    for (int sub = 0; sub < src.subMeshCount; sub++)
                    {
                        var mat = sub < smr.sharedMaterials.Length ? smr.sharedMaterials[sub] : null;
                        if (mat != null && mat.name.Contains("Body_00_SKIN"))
                        {
                            hasSkinSub = true;
                            foreach (int vi in src.GetTriangles(sub)) skinVerts[vi] = true;
                        }
                    }
                    if (!hasSkinSub) continue;
                    var mesh = new UnityEngine.Mesh(); smr.BakeMesh(mesh, true);
                    var mtx = smr.transform.localToWorldMatrix;
                    var verts = mesh.vertices;
                    for (int i = 0; i < verts.Length; i++)
                    {
                        if (!skinVerts[i]) continue;
                        var bw = weights[i];
                        if (bw.weight0 < 0.5f || bw.boneIndex0 >= bones.Length || !keep.Contains(bones[bw.boneIndex0])) continue; // pure skin of hips/thighs only
                        var w = mtx.MultiplyPoint3x4(verts[i]);
                        if (Mathf.Abs(w.x - hp.x) < 0.15f && Mathf.Abs(w.z - hp.z) < 0.15f && w.y < hp.y) minY = Mathf.Min(minY, w.y);
                    }
                    Object.DestroyImmediate(mesh);
                }
                m.contactHeight = minY;
            }
            return m;
        }

        /// <summary>Seat top (m) and seat centre (local XZ) of the chair prefab at scale 1, from its mesh vertices.</summary>
        public static void MeasureChair(GameObject chair, out float seatTop, out Vector3 seatCenterLocal, out Bounds bounds)
        {
            var area = new Dictionary<int, float>();
            var cx = new Dictionary<int, Vector3>();
            var all = new List<Vector3>();
            foreach (var mf in chair.GetComponentsInChildren<MeshFilter>())
            {
                var mesh = mf.sharedMesh; if (mesh == null) continue;
                var mtx = chair.transform.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                var v = mesh.vertices.Select(x => mtx.MultiplyPoint3x4(x)).ToArray();
                all.AddRange(v);
                var tri = mesh.triangles;
                for (int i = 0; i < tri.Length; i += 3)
                {
                    Vector3 a = v[tri[i]], b = v[tri[i + 1]], c = v[tri[i + 2]];
                    var n = Vector3.Cross(b - a, c - a);
                    float A = n.magnitude * 0.5f; if (A < 1e-8f) continue;
                    n.Normalize();
                    if (n.y < 0.9f) continue;                      // upward-facing faces only (the seat underside faces down)
                    var ctr = (a + b + c) / 3f;
                    int bin = Mathf.RoundToInt(ctr.y * 100f);      // 1 cm bins
                    area.TryGetValue(bin, out float s0); area[bin] = s0 + A;
                    cx.TryGetValue(bin, out Vector3 c0); cx[bin] = c0 + ctr * A;
                }
            }
            var bb = new Bounds(all[0], Vector3.zero);
            foreach (var x in all) bb.Encapsulate(x);
            bounds = bb;
            // seat = bin with the largest horizontal area between 25 % and 75 % of the chair height (excludes the floor feet and the top of the backrest)
            float lo = bb.min.y + 0.25f * bb.size.y, hi = bb.min.y + 0.75f * bb.size.y;
            var best = area.Where(kv => kv.Key / 100f > lo && kv.Key / 100f < hi).OrderByDescending(kv => kv.Value).First();
            // the seat top is the highest bin within 3 cm above the largest one that still has a comparable area (cushion top)
            int topBin = area.Where(kv => kv.Key >= best.Key && kv.Key <= best.Key + 3 && kv.Value > 0.3f * best.Value).Max(kv => kv.Key);
            seatTop = topBin / 100f;
            seatCenterLocal = cx[topBin] / area[topBin];
            seatCenterLocal.y = seatTop;
        }

        static Material ChairMaterial()
        {
            const string path = "Assets/LCWM/Materials/ChairURP.mat";
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m != null) return m;
            System.IO.Directory.CreateDirectory("Assets/LCWM/Materials");
            m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = new Color(0.45f, 0.32f, 0.22f) };
            AssetDatabase.CreateAsset(m, path);
            return m;
        }

        public static string BuildScene()
        {
            var log = new StringBuilder();
            log.AppendLine(CmuClipConverter.ConvertAll().TrimEnd());
            log.AppendLine(BuildController());
            var seat = MeasureSeat();
            log.AppendLine(string.Format(CI, "seat: hipsOffset=({0:F4},{1:F4}) facingYaw={2:F2} rootOffset=({3:F4},{4:F4}) rootYawDelta={5:F2} seatedHipsY={6:F4} contactY={7:F4}",
                seat.hipsOffset.x, seat.hipsOffset.y, seat.facingYaw, seat.rootOffset.x, seat.rootOffset.y, seat.rootYawDelta, seat.hipsHeight, seat.contactHeight));

            System.IO.Directory.CreateDirectory("Assets/LCWM/Scenes");
            var prevActive = SceneManager.GetActiveScene();
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            SceneManager.SetActiveScene(scene);
            try
            {
                // room: floor + light + camera
                var floor = GameObject.CreatePrimitive(PrimitiveType.Plane); floor.name = "Floor"; floor.transform.localScale = new Vector3(1.2f, 1, 1.2f); // 12 m x 12 m
                var walls = new GameObject("Walls");
                for (int i = 0; i < 4; i++)
                {
                    var w = GameObject.CreatePrimitive(PrimitiveType.Cube); w.name = "Wall" + i; w.transform.SetParent(walls.transform);
                    float a = i * 90f; var dir = Quaternion.Euler(0, a, 0) * Vector3.forward;
                    w.transform.position = dir * 6f + Vector3.up * 1.25f; w.transform.rotation = Quaternion.Euler(0, a, 0); w.transform.localScale = new Vector3(12f, 2.5f, 0.1f);
                }
                var light = new GameObject("Directional Light"); var l = light.AddComponent<Light>(); l.type = LightType.Directional; l.intensity = 1.2f; light.transform.rotation = Quaternion.Euler(50, -30, 0);
                var camGo = new GameObject("Main Camera"); camGo.tag = "MainCamera"; var cam = camGo.AddComponent<Camera>(); camGo.transform.position = new Vector3(0, 2.2f, -4.5f); camGo.transform.LookAt(new Vector3(0, 0.8f, 1f));

                // chair (prefab instance, uniform scale so the seat top meets the measured seated contact height)
                var chairPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(ChairPrefabPath);
                var chairRoot = new GameObject("Chair");
                var chair = (GameObject)PrefabUtility.InstantiatePrefab(chairPrefab, scene);
                chair.transform.SetParent(chairRoot.transform, false);
                MeasureChair(chair, out float seatTop, out Vector3 seatCenter, out Bounds cb);
                // the asset's materials use a built-in shader (pink under URP); override on the scene instance only
                var mat = ChairMaterial();
                foreach (var r in chair.GetComponentsInChildren<MeshRenderer>()) r.sharedMaterials = r.sharedMaterials.Select(_ => mat).ToArray();
                float scale = seat.contactHeight / seatTop;
                chair.transform.localScale = Vector3.one * scale;
                // chair root sits at the floor; SitAnchor = seated hips target, facing the chair's +Z (its front)
                var anchor = new GameObject("SitAnchor").transform; anchor.SetParent(chairRoot.transform, false);
                anchor.localPosition = new Vector3(seatCenter.x * scale, seat.hipsHeight, seatCenter.z * scale);
                anchor.localRotation = Quaternion.identity;
                var chairPos = new Vector3(0f, 0f, 2.5f); float chairYaw = 180f;   // faces the start position
                chairRoot.transform.SetPositionAndRotation(chairPos, Quaternion.Euler(0, chairYaw, 0));
                log.AppendLine(string.Format(CI, "chair {0}: bounds size=({1:F3},{2:F3},{3:F3}) seatTop={4:F4} seatCenter=({5:F4},{6:F4}) scale={7:F4} -> seatTop {8:F4} m",
                    ChairPrefabPath, cb.size.x, cb.size.y, cb.size.z, seatTop, seatCenter.x, seatCenter.z, scale, seatTop * scale));

                // teacher VRM
                var vrmPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(CmuRetarget.VrmPath);
                var teacherGo = (GameObject)PrefabUtility.InstantiatePrefab(vrmPrefab, scene); teacherGo.name = "Teacher";
                var anim = teacherGo.GetComponent<Animator>();
                anim.runtimeAnimatorController = AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath);
                anim.applyRootMotion = true; anim.cullingMode = AnimatorCullingMode.AlwaysAnimate; anim.updateMode = AnimatorUpdateMode.Normal;
                var tc = teacherGo.AddComponent<TeacherController>();
                tc.sitAnchor = anchor;
                tc.sitMaxDistance = 0.7f;
                tc.sitMaxAngle = 60f;
                tc.seatHipsOffset = seat.hipsOffset;
                tc.seatFacingYaw = seat.facingYaw;
                tc.seatContactRootOffset = seat.contactRootOffset;
                tc.seatContactYawDelta = seat.contactYawDelta;
                tc.seatEndRootOffset = seat.rootOffset;
                tc.seatEndYawDelta = seat.rootYawDelta;
                tc.turnRateWalk = TurnRateWalk; tc.turnRateRun = TurnRateRun;

                // replay VRM (controller-free), beside the teacher
                var replayGo = (GameObject)PrefabUtility.InstantiatePrefab(vrmPrefab, scene); replayGo.name = "Replay";
                replayGo.transform.position = new Vector3(2f, 0, 0);
                var ra = replayGo.GetComponent<Animator>(); ra.runtimeAnimatorController = null;
                var pr = replayGo.AddComponent<VRMPoseRenderer>(); pr.target = ra;
                var sp = replayGo.AddComponent<SequencePlayer>(); sp.poseRenderer = pr; sp.playOnStart = false; sp.enabled = false;

                // recorder + runner
                var recGo = new GameObject("Recorder");
                var rec = recGo.AddComponent<StateRecorder>();
                rec.teacher = tc; rec.chairRoot = chairRoot.transform; rec.chairPrefabPath = ChairPrefabPath;
                rec.cmuClips = AssetDatabase.LoadAssetAtPath<TextAsset>(ClipDir + "cmu_clips.json");
                var run = recGo.AddComponent<EpisodeRunner>();
                run.teacher = tc; run.recorder = rec; run.chairRoot = chairRoot.transform;
                run.chairPosition = chairPos; run.chairYaw = chairYaw; run.autoStart = false;

                EditorSceneManager.SaveScene(scene, ScenePath);
                log.AppendLine("scene " + ScenePath);
            }
            finally
            {
                if (prevActive.IsValid()) SceneManager.SetActiveScene(prevActive);
                EditorSceneManager.CloseScene(scene, true);
            }
            return log.ToString();
        }
    }
}
