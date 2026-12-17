// LCWM — builds Assets/LCWM/Scenes/SimulationScene.unity (P4-U1).
// Strictly separated from TeacherScene: uses the same VRM and P2 indoor studio environment,
// with zero TeacherController / Teacher Animator Controller / movement-rule dependencies.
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
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace LCWM.EditorTools
{
    public static class SimulationSceneBuilder
    {
        public const string ScenePath = "Assets/LCWM/Scenes/SimulationScene.unity";
        public const string RoomSourceScene = "Assets/Furniture_ges1/scene.unity";
        public const string ChairPrefabPath = "Assets/Tables and Chairs/Prefabs/Chair2.prefab";
        public const string TablePrefabPath = "Assets/Tables and Chairs/Prefabs/Table1.prefab";
        public const string VrmPath = "Assets/Character/character.vrm";
        public const string MatDir = "Assets/LCWM/Materials/SimRoom";

        // Exact P2 Chair2 scale and SitAnchor local offset measured from TeacherScene (read-only verified).
        public const float ChairScale = 0.6660716f;
        public static readonly Vector3 SitAnchorLocalPos = new Vector3(-0.01532478f, 0.4807191f, 0.1232217f);
        static readonly string[] DecorNames = { "sek1", "sek2", "sek3", "sek4", "bed1", "bed2", "tumba_fur" };
        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        [MenuItem("LCWM/Simulation/Build SimulationScene")]
        public static void BuildSceneMenu()
        {
            Debug.Log("[LCWM-P4] " + BuildScene());
        }

        [MenuItem("LCWM/Simulation/Audit SimulationScene (Animator Non-Use)")]
        public static void AuditSceneMenu()
        {
            Debug.Log("[LCWM-P4] " + AuditScene());
        }

        static Material GetOrCreateUrpMat(Material src, string fallbackName, Color fallbackColor)
        {
            Directory.CreateDirectory(MatDir);
            string rawName = src != null && !string.IsNullOrEmpty(src.name) ? src.name : fallbackName;
            string safe = string.Concat(rawName.Select(c => char.IsLetterOrDigit(c) || c == '_' || c == '-' ? c : '_'));
            string assetPath = MatDir + "/" + safe + ".mat";

            var existing = AssetDatabase.LoadAssetAtPath<Material>(assetPath);
            if (existing != null) return existing;

            var shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null) throw new InvalidOperationException("URP Lit shader not found.");

            var mat = new Material(shader) { name = safe };
            mat.SetFloat("_Smoothness", 0.2f);
            if (src != null && src.mainTexture != null)
            {
                mat.mainTexture = src.mainTexture;
                mat.mainTextureScale = src.mainTextureScale;
                mat.mainTextureOffset = src.mainTextureOffset;
                if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", src.mainTexture);
                if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            }
            else
            {
                mat.color = fallbackColor;
                if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", fallbackColor);
            }
            AssetDatabase.CreateAsset(mat, assetPath);
            return mat;
        }

        static void ConvertRenderersToSavedUrp(Transform root, string prefix, Color fallback)
        {
            int idx = 0;
            foreach (var r in root.GetComponentsInChildren<MeshRenderer>(true))
            {
                var orig = r.sharedMaterials;
                var next = new Material[orig.Length];
                for (int i = 0; i < orig.Length; i++)
                    next[i] = GetOrCreateUrpMat(orig[i], prefix + "_" + (idx++), fallback);
                r.sharedMaterials = next;
            }
        }

        public static string BuildScene()
        {
            var log = new StringBuilder();
            Directory.CreateDirectory("Assets/LCWM/Scenes");
            Directory.CreateDirectory(MatDir);

            var prevActive = SceneManager.GetActiveScene();
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            SceneManager.SetActiveScene(scene);

            try
            {
                // 1. Lighting (matching P2 CmuRoom)
                var dirGo = new GameObject("Directional Light");
                var dirLight = dirGo.AddComponent<Light>();
                dirLight.type = LightType.Directional;
                dirLight.intensity = 0.78f;
                dirLight.shadows = LightShadows.Soft;
                dirGo.transform.rotation = Quaternion.Euler(50f, -30f, 0f);

                var roomRoot = new GameObject("P2IndoorRoom");
                var fillGo = new GameObject("WindowFillLight");
                fillGo.transform.SetParent(roomRoot.transform, false);
                fillGo.transform.position = new Vector3(3f, 3f, 0f);
                var fill = fillGo.AddComponent<Light>();
                fill.type = LightType.Point;
                fill.range = 12f;
                fill.intensity = 3f;
                fill.color = new Color(1f, 0.91f, 0.8f);

                // 2. Copy P2 studio meshes from Assets/Furniture_ges1/scene.unity (read-only) with saved URP materials
                var decorList = new List<Transform>();
                var srcScene = EditorSceneManager.OpenPreviewScene(RoomSourceScene);
                try
                {
                    var allSrc = srcScene.GetRootGameObjects()
                        .SelectMany(g => g.GetComponentsInChildren<MeshRenderer>())
                        .ToArray();

                    MeshRenderer CopyPiece(string id, Transform parent, Color fallbackColor)
                    {
                        var src = allSrc.First(r => r.name == id);
                        var go = new GameObject(id);
                        go.transform.SetPositionAndRotation(src.transform.position, src.transform.rotation);
                        go.transform.localScale = src.transform.lossyScale;
                        go.transform.SetParent(parent, true);
                        go.AddComponent<MeshFilter>().sharedMesh = src.GetComponent<MeshFilter>().sharedMesh;
                        var mr = go.AddComponent<MeshRenderer>();
                        mr.sharedMaterials = src.sharedMaterials
                            .Select((m, i) => GetOrCreateUrpMat(m, id + "_" + i, fallbackColor))
                            .ToArray();
                        return mr;
                    }

                    var shell = new GameObject("Interior").transform;
                    shell.SetParent(roomRoot.transform, false);
                    var floor = CopyPiece("Plane001", shell, new Color(0.55f, 0.45f, 0.35f));
                    CopyPiece("Box066", shell, new Color(0.85f, 0.82f, 0.78f));
                    CopyPiece("Box065", shell, new Color(0.85f, 0.82f, 0.78f));
                    CopyPiece("Plane002", shell, new Color(0.85f, 0.82f, 0.78f));
                    CopyPiece("background", shell, new Color(0.75f, 0.82f, 0.90f));
                    var ceiling = CopyPiece("Cube (1)", shell, new Color(0.97f, 0.95f, 0.90f));
                    ceiling.sharedMaterial = GetOrCreateUrpMat(null, "SimCeilingWhite", new Color(0.97f, 0.95f, 0.90f));

                    shell.localScale = new Vector3(0.515f, 0.44f, 0.84f);
                    shell.position = -new Vector3(floor.bounds.center.x, floor.bounds.max.y, floor.bounds.center.z);
                    foreach (var r in shell.GetComponentsInChildren<MeshRenderer>())
                        r.shadowCastingMode = ShadowCastingMode.Off;

                    var decorParent = new GameObject("Decor").transform;
                    decorParent.SetParent(roomRoot.transform, false);
                    Vector3[] defaultTargets =
                    {
                        new Vector3(-2.0f, 0f, 5.5f),
                        new Vector3(-0.96f, 0f, 5.5f),
                        new Vector3(0.08f, 0f, 5.5f),
                        new Vector3(1.46f, 0f, 5.5f),
                        new Vector3(0.0f, 0f, -5.05f),
                        new Vector3(-5.05f, 0f, 0.0f),
                        new Vector3(-5.42f, 0f, -3.65f)
                    };
                    for (int i = 0; i < DecorNames.Length; i++)
                    {
                        var mr = CopyPiece(DecorNames[i], decorParent, new Color(0.58f, 0.39f, 0.25f));
                        mr.transform.localScale *= 0.38f;
                        if (i == 6) mr.transform.rotation = Quaternion.Euler(0f, 90f, 0f);
                        mr.transform.position = Vector3.zero;
                        var b = mr.bounds;
                        mr.transform.position = defaultTargets[i] - new Vector3(b.center.x, b.min.y, b.center.z);
                        decorList.Add(mr.transform);
                    }
                }
                finally
                {
                    EditorSceneManager.ClosePreviewScene(srcScene);
                }

                // 3. Chair2 + SitAnchor (exact P2 scale & offset)
                var chairPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(ChairPrefabPath);
                var chairRoot = new GameObject("Chair");
                chairRoot.transform.SetParent(roomRoot.transform, false);
                var chairInst = (GameObject)PrefabUtility.InstantiatePrefab(chairPrefab, scene);
                chairInst.transform.SetParent(chairRoot.transform, false);
                chairInst.transform.localScale = Vector3.one * ChairScale;
                ConvertRenderersToSavedUrp(chairInst.transform, "SimChair2", new Color(0.45f, 0.32f, 0.22f));

                var anchorGo = new GameObject("SitAnchor");
                anchorGo.transform.SetParent(chairRoot.transform, false);
                anchorGo.transform.localPosition = SitAnchorLocalPos;
                anchorGo.transform.localRotation = Quaternion.identity;
                chairRoot.transform.SetPositionAndRotation(new Vector3(0f, 0f, 2.5f), Quaternion.Euler(0f, 180f, 0f));

                // 4. Table1 (P2 scale 0.78)
                var tablePrefab = AssetDatabase.LoadAssetAtPath<GameObject>(TablePrefabPath);
                var tableInst = (GameObject)PrefabUtility.InstantiatePrefab(tablePrefab, scene);
                tableInst.name = "Table";
                tableInst.transform.SetParent(roomRoot.transform, false);
                tableInst.transform.localScale *= 0.78f;
                ConvertRenderersToSavedUrp(tableInst.transform, "SimTable1", new Color(0.58f, 0.39f, 0.25f));
                tableInst.transform.position = new Vector3(0f, 0f, 0.8f);
                tableInst.transform.position -= Vector3.up * tableInst.GetComponentsInChildren<Renderer>().Min(r => r.bounds.min.y);
                tableInst.SetActive(false); // activated when episode layout places it

                // 5. Primary Prediction VRM (Animator Controller = null, Animator disabled, VRMPoseRenderer + SequencePlayer)
                var vrmPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(VrmPath);
                var predVrm = (GameObject)PrefabUtility.InstantiatePrefab(vrmPrefab, scene);
                predVrm.name = "PredictionVRM";
                var predAnim = predVrm.GetComponent<Animator>();
                predAnim.runtimeAnimatorController = null;
                predAnim.applyRootMotion = false;
                predAnim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                predAnim.enabled = false;
                var predRenderer = predVrm.AddComponent<VRMPoseRenderer>();
                predRenderer.target = predAnim;
                var seqPlayer = predVrm.AddComponent<SequencePlayer>();
                seqPlayer.poseRenderer = predRenderer;
                seqPlayer.playOnStart = false;
                seqPlayer.enabled = false;

                // 6. Comparison GroundTruth VRM (Animator Controller = null, Animator disabled, VRMPoseRenderer)
                var gtVrm = (GameObject)PrefabUtility.InstantiatePrefab(vrmPrefab, scene);
                gtVrm.name = "GroundTruthVRM";
                gtVrm.transform.position = new Vector3(-1.35f, 0f, 0f);
                var gtAnim = gtVrm.GetComponent<Animator>();
                gtAnim.runtimeAnimatorController = null;
                gtAnim.applyRootMotion = false;
                gtAnim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                gtAnim.enabled = false;
                var gtRenderer = gtVrm.AddComponent<VRMPoseRenderer>();
                gtRenderer.target = gtAnim;
                gtVrm.SetActive(false);

                // 7. Camera + Rig
                var camGo = new GameObject("Main Camera");
                camGo.tag = "MainCamera";
                var cam = camGo.AddComponent<Camera>();
                cam.clearFlags = CameraClearFlags.Skybox;
                cam.nearClipPlane = 0.1f;
                cam.farClipPlane = 60f;
                cam.fieldOfView = 50f;
                var rig = camGo.AddComponent<SimulationCameraRig>();
                rig.targetCamera = cam;
                rig.pivot = new Vector3(0f, 0.95f, 0.5f);
                rig.distance = 3.6f;
                rig.yawDeg = 32f;
                rig.pitchDeg = 18f;
                rig.Apply();

                // 8. HUD
                var hudGo = new GameObject("SimulationHud");
                var hud = hudGo.AddComponent<SimulationHud>();
                hud.EnsureBuilt(cam);

                // 9. SimulationDirector
                var dirCtrlGo = new GameObject("SimulationDirector");
                var director = dirCtrlGo.AddComponent<SimulationDirector>();
                director.predictionRenderer = predRenderer;
                director.sequencePlayer = seqPlayer;
                director.groundTruthRenderer = gtRenderer;
                director.chairRoot = chairRoot.transform;
                director.sitAnchor = anchorGo.transform;
                director.tableRoot = tableInst.transform;
                director.decorRoots = decorList.ToArray();
                director.cameraRig = rig;
                director.hud = hud;
                director.mode = SimulationDirector.SimMode.Comparison;
                director.comparisonStyle = SimulationDirector.ComparisonStyle.Overlay;
                director.playbackJsonPath = "results/prediction_sequences/p4/playback/p2_cmu_v1_7202/pred_C.json";
                director.comparisonGtPath = "results/prediction_sequences/p4/comparison/sit_stand__p2_cmu_v1_7202__s052/gt.json";
                director.comparisonPredPath = "results/prediction_sequences/p4/comparison/sit_stand__p2_cmu_v1_7202__s052/pred_C.json";
                director.imaginationBranchPaths = new[]
                {
                    "results/prediction_sequences/p4/imagination/p2_cmu_v1_7202__s052/C/stop.json",
                    "results/prediction_sequences/p4/imagination/p2_cmu_v1_7202__s052/C/straight.json",
                    "results/prediction_sequences/p4/imagination/p2_cmu_v1_7202__s052/C/run.json",
                    "results/prediction_sequences/p4/imagination/p2_cmu_v1_7202__s052/C/turn_left.json",
                    "results/prediction_sequences/p4/imagination/p2_cmu_v1_7202__s052/C/turn_right.json",
                    "results/prediction_sequences/p4/imagination/p2_cmu_v1_7202__s052/C/sit.json"
                };
                director.imaginationBranchLabels = new[] { "정지(stop)", "직진(walk)", "달리기(run)", "좌회전(L)", "우회전(R)", "착석(sit)" };
                director.autoLoadOnStart = true;
                director.playOnStart = true;
                director.EnsureNoAnimators();

                AssetDatabase.SaveAssets();
                EditorSceneManager.SaveScene(scene, ScenePath);
                log.AppendFormat(CI, "Built {0} | VRMs=2 (controller=null, enabled=false) | ChairScale={1:F7} | Decor={2}",
                    ScenePath, ChairScale, decorList.Count);
            }
            finally
            {
                if (prevActive.IsValid()) SceneManager.SetActiveScene(prevActive);
                EditorSceneManager.CloseScene(scene, true);
            }

            return log.ToString();
        }

        public static string AuditScene(string outputRelPath = "results/roundtrip/p4_sim/scene_audit.json")
        {
            var prevActive = SceneManager.GetActiveScene();
            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Additive);
            SceneManager.SetActiveScene(scene);

            var sb = new StringBuilder();
            bool pass = true;
            try
            {
                var roots = scene.GetRootGameObjects();
                var animators = roots.SelectMany(r => r.GetComponentsInChildren<Animator>(true)).ToArray();
                var poseRenderers = roots.SelectMany(r => r.GetComponentsInChildren<VRMPoseRenderer>(true)).ToArray();
                var seqPlayers = roots.SelectMany(r => r.GetComponentsInChildren<SequencePlayer>(true)).ToArray();
                var directors = roots.SelectMany(r => r.GetComponentsInChildren<SimulationDirector>(true)).ToArray();
                var forbidden = roots.SelectMany(r => r.GetComponentsInChildren<Component>(true))
                    .Where(c => c != null && (
                        c.GetType().Name == "TeacherController" ||
                        c.GetType().Name == "EpisodeRunner" ||
                        c.GetType().Name == "StateRecorder" ||
                        c.GetType().Name == "ActionSequenceGenerator"))
                    .Select(c => c.gameObject.name + ":" + c.GetType().Name)
                    .ToArray();

                int withController = animators.Count(a => a.runtimeAnimatorController != null);
                int enabledAnimators = animators.Count(a => a.enabled);
                if (withController > 0 || enabledAnimators > 0 || forbidden.Length > 0 || poseRenderers.Length < 2 || directors.Length != 1)
                    pass = false;

                sb.Append("{\n");
                sb.Append("  \"scene\": \"").Append(ScenePath).Append("\",\n");
                sb.Append("  \"audited_at\": \"").Append(DateTimeOffset.Now.ToString("yyyy-MM-ddTHH:mm:sszzz", CI)).Append("\",\n");
                sb.Append("  \"pass\": ").Append(pass ? "true" : "false").Append(",\n");
                sb.Append("  \"animator_count\": ").Append(animators.Length).Append(",\n");
                sb.Append("  \"animators_with_controller\": ").Append(withController).Append(",\n");
                sb.Append("  \"enabled_animators\": ").Append(enabledAnimators).Append(",\n");
                sb.Append("  \"vrm_pose_renderer_count\": ").Append(poseRenderers.Length).Append(",\n");
                sb.Append("  \"sequence_player_count\": ").Append(seqPlayers.Length).Append(",\n");
                sb.Append("  \"simulation_director_count\": ").Append(directors.Length).Append(",\n");
                sb.Append("  \"forbidden_teacher_components\": [").Append(string.Join(", ", forbidden.Select(x => "\"" + x + "\""))).Append("],\n");
                sb.Append("  \"animators\": [\n");
                for (int i = 0; i < animators.Length; i++)
                {
                    var a = animators[i];
                    sb.Append("    {\"object\": \"").Append(a.gameObject.name)
                      .Append("\", \"enabled\": ").Append(a.enabled ? "true" : "false")
                      .Append(", \"applyRootMotion\": ").Append(a.applyRootMotion ? "true" : "false")
                      .Append(", \"controller\": ").Append(a.runtimeAnimatorController == null ? "null" : "\"" + a.runtimeAnimatorController.name + "\"")
                      .Append(", \"isHuman\": ").Append(a.avatar != null && a.avatar.isHuman ? "true" : "false")
                      .Append(", \"humanScale\": ").Append(a.humanScale.ToString("G9", CI))
                      .Append("}").Append(i < animators.Length - 1 ? ",\n" : "\n");
                }
                sb.Append("  ]\n}\n");

                string outPath = SimulationEpisodeData.ResolvePath(outputRelPath);
                Directory.CreateDirectory(Path.GetDirectoryName(outPath));
                File.WriteAllText(outPath, sb.ToString(), new UTF8Encoding(false));
                return string.Format(CI, "Audit pass={0} animators={1} withController={2} enabled={3} forbidden={4} -> {5}",
                    pass, animators.Length, withController, enabledAnimators, forbidden.Length, outPath);
            }
            finally
            {
                if (prevActive.IsValid()) SceneManager.SetActiveScene(prevActive);
                EditorSceneManager.CloseScene(scene, true);
            }
        }
    }
}
