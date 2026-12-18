// LCWM — builds Assets/LCWM/Scenes/InteractiveScene.unity (P5-U2) and launches it in Play mode.
// Same P2 indoor studio, Chair2 + SitAnchor and VRM as SimulationScene (P4), rendered with VRMPoseRenderer only:
// no TeacherController, no Animator Controller, no movement rules. SimulationScene and TeacherScene are not touched.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using LCWM.Interactive;
using LCWM.Simulation;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace LCWM.EditorTools
{
    [InitializeOnLoad]
    public static class InteractiveSceneBuilder
    {
        public const string ScenePath = "Assets/LCWM/Scenes/InteractiveScene.unity";
        const string LaunchFlagKey = "LCWM.U2.LaunchedByBuilder";
        const string AutoExitKey = "LCWM.U2.AutoExit";
        const string AutoExitDeadlineKey = "LCWM.U2.AutoExitDeadline";
        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        static InteractiveSceneBuilder()
        {
            EditorApplication.playModeStateChanged += ClearStartScene;
            EditorApplication.update += PollAutoExit;
        }

        [MenuItem("LCWM/Interactive/Build InteractiveScene")]
        public static void BuildMenu() { Debug.Log("[LCWM-U2] " + Build()); }

        [MenuItem("LCWM/Interactive/Audit InteractiveScene (Animator Non-Use)")]
        public static void AuditMenu() { Debug.Log("[LCWM-U2] " + Audit()); }

        [MenuItem("LCWM/Interactive/Play - Keyboard, Real Server")]
        public static void PlayKeyboardReal() { Launch("keyboard", false); }

        [MenuItem("LCWM/Interactive/Play - Keyboard, Real Server (Display Bounds ON)")]
        public static void PlayKeyboardRealBounds() { Launch("keyboard", false, true); }

        [MenuItem("LCWM/Interactive/Play - Keyboard, Mock Server")]
        public static void PlayKeyboardMock() { Launch("keyboard", true); }

        /// <summary>Starts InteractiveScene in Play mode without closing or saving the scenes the user has open.</summary>
        public static string Launch(string input, bool mock, bool bounds = false, string outputDir = "")
        {
            if (EditorApplication.isPlaying) return "already playing";
            SessionState.SetBool(LaunchFlagKey, true);
            SessionState.SetString(InteractiveDirector.LaunchKey, input + "|" + (mock ? "mock" : "real") + "|" + (bounds ? "bounds" : "raw") + "|" + (outputDir ?? ""));
            EditorSceneManager.playModeStartScene = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath);
            EditorApplication.isPlaying = true;
            return "launching " + ScenePath + " input=" + input + " server=" + (mock ? "mock" : "real") + " bounds=" + bounds;
        }

        /// <summary>Launches a scripted verification session and automatically exits Play mode once Finished is true.</summary>
        public static string LaunchAuto(string scriptName, bool mock, double maxWallSeconds = 180.0, bool bounds = false, string outputDir = "")
        {
            if (EditorApplication.isPlaying) return "already playing";
            SessionState.SetBool(AutoExitKey, true);
            SessionState.SetFloat(AutoExitDeadlineKey, (float)(EditorApplication.timeSinceStartup + maxWallSeconds));
            return Launch("script:" + scriptName, mock, bounds, outputDir);
        }

        static void PollAutoExit()
        {
            if (!SessionState.GetBool(AutoExitKey, false) || !EditorApplication.isPlaying) return;
            EditorApplication.QueuePlayerLoopUpdate();
            var dir = InteractiveDirector.Instance;
            float deadline = SessionState.GetFloat(AutoExitDeadlineKey, 0f);
            bool timedOut = deadline > 0f && EditorApplication.timeSinceStartup > deadline;
            if ((dir != null && dir.Finished) || timedOut)
            {
                if (timedOut && dir != null && !dir.Finished) dir.Finish("auto_exit_timeout");
                SessionState.SetBool(AutoExitKey, false);
                EditorApplication.isPlaying = false;
            }
        }

        static void ClearStartScene(PlayModeStateChange s)
        {
            if (s != PlayModeStateChange.EnteredEditMode) return;
            if (!SessionState.GetBool(LaunchFlagKey, false)) return;
            SessionState.SetBool(LaunchFlagKey, false);
            SessionState.SetBool(AutoExitKey, false);
            EditorSceneManager.playModeStartScene = null;
            SessionState.EraseString(InteractiveDirector.LaunchKey);
        }

        static Material Mat(Material src, string fallbackName, Color fallback)
        {
            // Reuse the URP materials SimulationSceneBuilder already saved (same naming); create only if missing.
            string raw = src != null && !string.IsNullOrEmpty(src.name) ? src.name : fallbackName;
            string safe = string.Concat(raw.Select(c => char.IsLetterOrDigit(c) || c == '_' || c == '-' ? c : '_'));
            string path = SimulationSceneBuilder.MatDir + "/" + safe + ".mat";
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m != null) return m;
            Directory.CreateDirectory(SimulationSceneBuilder.MatDir);
            m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = safe };
            m.SetFloat("_Smoothness", 0.2f);
            if (src != null && src.mainTexture != null)
            {
                m.mainTexture = src.mainTexture;
                if (m.HasProperty("_BaseMap")) m.SetTexture("_BaseMap", src.mainTexture);
                if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", Color.white);
            }
            else { m.color = fallback; if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", fallback); }
            AssetDatabase.CreateAsset(m, path);
            return m;
        }

        static void ToUrp(Transform root, string prefix, Color fallback)
        {
            int idx = 0;
            foreach (var r in root.GetComponentsInChildren<MeshRenderer>(true))
                r.sharedMaterials = r.sharedMaterials.Select(m => Mat(m, prefix + "_" + (idx++), fallback)).ToArray();
        }

        public static string Build()
        {
            var prevActive = SceneManager.GetActiveScene();
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            SceneManager.SetActiveScene(scene);
            var log = new StringBuilder();
            try
            {
                var dirGo = new GameObject("Directional Light");
                var dl = dirGo.AddComponent<Light>();
                dl.type = LightType.Directional; dl.intensity = 0.78f; dl.shadows = LightShadows.Soft;
                dirGo.transform.rotation = Quaternion.Euler(50f, -30f, 0f);

                var room = new GameObject("P2IndoorRoom");
                var fillGo = new GameObject("WindowFillLight");
                fillGo.transform.SetParent(room.transform, false);
                fillGo.transform.position = new Vector3(3f, 3f, 0f);
                var fill = fillGo.AddComponent<Light>();
                fill.type = LightType.Point; fill.range = 12f; fill.intensity = 3f; fill.color = new Color(1f, 0.91f, 0.8f);

                // Room shell and decor copied (read-only) from Assets/Furniture_ges1/scene.unity, as in SimulationSceneBuilder.
                var decor = new List<Transform>();
                var src = EditorSceneManager.OpenPreviewScene(SimulationSceneBuilder.RoomSourceScene);
                try
                {
                    var all = src.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<MeshRenderer>()).ToArray();
                    MeshRenderer Copy(string id, Transform parent, Color fb)
                    {
                        var s = all.First(r => r.name == id);
                        var go = new GameObject(id);
                        go.transform.SetPositionAndRotation(s.transform.position, s.transform.rotation);
                        go.transform.localScale = s.transform.lossyScale;
                        go.transform.SetParent(parent, true);
                        go.AddComponent<MeshFilter>().sharedMesh = s.GetComponent<MeshFilter>().sharedMesh;
                        var mr = go.AddComponent<MeshRenderer>();
                        mr.sharedMaterials = s.sharedMaterials.Select((m, i) => Mat(m, id + "_" + i, fb)).ToArray();
                        return mr;
                    }
                    var shell = new GameObject("Interior").transform;
                    shell.SetParent(room.transform, false);
                    var floor = Copy("Plane001", shell, new Color(0.55f, 0.45f, 0.35f));
                    Copy("Box066", shell, new Color(0.85f, 0.82f, 0.78f));
                    Copy("Box065", shell, new Color(0.85f, 0.82f, 0.78f));
                    Copy("Plane002", shell, new Color(0.85f, 0.82f, 0.78f));
                    Copy("background", shell, new Color(0.75f, 0.82f, 0.90f));
                    var ceiling = Copy("Cube (1)", shell, new Color(0.97f, 0.95f, 0.90f));
                    ceiling.sharedMaterial = Mat(null, "SimCeilingWhite", new Color(0.97f, 0.95f, 0.90f));
                    shell.localScale = new Vector3(0.515f, 0.44f, 0.84f);
                    shell.position = -new Vector3(floor.bounds.center.x, floor.bounds.max.y, floor.bounds.center.z);
                    foreach (var r in shell.GetComponentsInChildren<MeshRenderer>()) r.shadowCastingMode = ShadowCastingMode.Off;

                    var decorParent = new GameObject("Decor").transform;
                    decorParent.SetParent(room.transform, false);
                    string[] names = { "sek1", "sek2", "sek3", "sek4", "bed1", "bed2", "tumba_fur" };
                    Vector3[] targets =
                    {
                        new Vector3(-2.0f, 0f, 5.5f), new Vector3(-0.96f, 0f, 5.5f), new Vector3(0.08f, 0f, 5.5f),
                        new Vector3(1.46f, 0f, 5.5f), new Vector3(0.0f, 0f, -5.05f), new Vector3(-5.05f, 0f, 0.0f),
                        new Vector3(-5.42f, 0f, -3.65f)
                    };
                    for (int i = 0; i < names.Length; i++)
                    {
                        var mr = Copy(names[i], decorParent, new Color(0.58f, 0.39f, 0.25f));
                        mr.transform.localScale *= 0.38f;
                        if (i == 6) mr.transform.rotation = Quaternion.Euler(0f, 90f, 0f);
                        mr.transform.position = Vector3.zero;
                        var b = mr.bounds;
                        mr.transform.position = targets[i] - new Vector3(b.center.x, b.min.y, b.center.z);
                        decor.Add(mr.transform);
                    }
                }
                finally { EditorSceneManager.ClosePreviewScene(src); }

                // Chair2 + SitAnchor with the P2 scale and local anchor (placed at runtime from the reset environment).
                var chairRoot = new GameObject("Chair");
                chairRoot.transform.SetParent(room.transform, false);
                var chair = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(SimulationSceneBuilder.ChairPrefabPath), scene);
                chair.transform.SetParent(chairRoot.transform, false);
                chair.transform.localScale = Vector3.one * SimulationSceneBuilder.ChairScale;
                ToUrp(chair.transform, "SimChair2", new Color(0.45f, 0.32f, 0.22f));
                var anchor = new GameObject("SitAnchor");
                anchor.transform.SetParent(chairRoot.transform, false);
                anchor.transform.localPosition = SimulationSceneBuilder.SitAnchorLocalPos;
                anchor.transform.localRotation = Quaternion.identity;

                var table = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(SimulationSceneBuilder.TablePrefabPath), scene);
                table.name = "Table";
                table.transform.SetParent(room.transform, false);
                table.transform.localScale *= 0.78f;
                ToUrp(table.transform, "SimTable1", new Color(0.58f, 0.39f, 0.25f));
                table.SetActive(false);

                // VRM: Animator Controller = null, Animator disabled, pose written only by VRMPoseRenderer.
                var vrm = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(SimulationSceneBuilder.VrmPath), scene);
                vrm.name = "LiveVRM";
                var anim = vrm.GetComponent<Animator>();
                anim.runtimeAnimatorController = null;
                anim.applyRootMotion = false;
                anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                anim.enabled = false;
                var pr = vrm.AddComponent<VRMPoseRenderer>();
                pr.target = anim;

                var camGo = new GameObject("Main Camera");
                camGo.tag = "MainCamera";
                var cam = camGo.AddComponent<Camera>();
                cam.clearFlags = CameraClearFlags.Skybox; cam.nearClipPlane = 0.1f; cam.farClipPlane = 60f; cam.fieldOfView = 50f;
                var rig = camGo.AddComponent<SimulationCameraRig>();
                rig.targetCamera = cam; rig.pivot = new Vector3(0f, 0.85f, 0f); rig.distance = 4f; rig.yawDeg = 32f; rig.pitchDeg = 20f;
                rig.Apply();

                var hudGo = new GameObject("InteractiveHud");
                var hud = hudGo.AddComponent<InteractiveHud>();

                var dirCtl = new GameObject("InteractiveDirector").AddComponent<InteractiveDirector>();
                dirCtl.poseRenderer = pr;
                dirCtl.chairRoot = chairRoot.transform;
                dirCtl.sitAnchor = anchor.transform;
                dirCtl.tableRoot = table.transform;
                dirCtl.decorRoots = decor.ToArray();
                dirCtl.cameraRig = rig;
                dirCtl.hud = hud;
                dirCtl.useMockServer = false;
                dirCtl.source = InteractiveDirector.Source.Keyboard;

                AssetDatabase.SaveAssets();
                EditorSceneManager.SaveScene(scene, ScenePath);
                log.AppendFormat(CI, "Built {0} | VRM=1 (controller=null, enabled=false) | ChairScale={1:F7} | decor={2}", ScenePath, SimulationSceneBuilder.ChairScale, decor.Count);
            }
            finally
            {
                if (prevActive.IsValid()) SceneManager.SetActiveScene(prevActive);
                EditorSceneManager.CloseScene(scene, true);
            }
            return log.ToString();
        }

        public static string Audit(string outputRelPath = "results/p5/interactive/unity/scene_audit.json")
        {
            var prevActive = SceneManager.GetActiveScene();
            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Additive);
            try
            {
                var roots = scene.GetRootGameObjects();
                var animators = roots.SelectMany(r => r.GetComponentsInChildren<Animator>(true)).ToArray();
                var forbidden = roots.SelectMany(r => r.GetComponentsInChildren<Component>(true))
                    .Where(c => c != null && new[] { "TeacherController", "EpisodeRunner", "StateRecorder", "ActionSequenceGenerator", "SequencePlayer" }.Contains(c.GetType().Name))
                    .Select(c => c.gameObject.name + ":" + c.GetType().Name).ToArray();
                int withCtl = animators.Count(a => a.runtimeAnimatorController != null);
                int enabled = animators.Count(a => a.enabled);
                int renderers = roots.SelectMany(r => r.GetComponentsInChildren<VRMPoseRenderer>(true)).Count();
                int directors = roots.SelectMany(r => r.GetComponentsInChildren<InteractiveDirector>(true)).Count();
                bool pass = withCtl == 0 && enabled == 0 && forbidden.Length == 0 && renderers == 1 && directors == 1 && animators.Length == 1;
                string json = "{\n"
                    + "  \"scene\": \"" + ScenePath + "\",\n"
                    + "  \"audited_at\": \"" + DateTimeOffset.Now.ToString("yyyy-MM-ddTHH:mm:sszzz", CI) + "\",\n"
                    + "  \"pass\": " + (pass ? "true" : "false") + ",\n"
                    + "  \"animator_count\": " + animators.Length + ",\n"
                    + "  \"animators_with_controller\": " + withCtl + ",\n"
                    + "  \"enabled_animators\": " + enabled + ",\n"
                    + "  \"vrm_pose_renderer_count\": " + renderers + ",\n"
                    + "  \"interactive_director_count\": " + directors + ",\n"
                    + "  \"forbidden_components\": [" + string.Join(", ", forbidden.Select(x => "\"" + x + "\"")) + "]\n}\n";
                string outPath = SimulationEpisodeData.ResolvePath(outputRelPath);
                Directory.CreateDirectory(Path.GetDirectoryName(outPath));
                File.WriteAllText(outPath, json, new UTF8Encoding(false));
                return string.Format(CI, "Audit pass={0} animators={1} withController={2} enabled={3} forbidden={4} -> {5}", pass, animators.Length, withCtl, enabled, forbidden.Length, outPath);
            }
            finally
            {
                if (prevActive.IsValid()) SceneManager.SetActiveScene(prevActive);
                EditorSceneManager.CloseScene(scene, true);
            }
        }
    }
}
