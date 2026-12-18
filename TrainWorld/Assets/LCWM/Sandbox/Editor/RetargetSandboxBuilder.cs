// LCWM P1-T2b sandbox (temporary): builds a minimal test scene + controller to check Mixamo -> VRM playback.
// Menu: LCWM/Sandbox/Build Retarget Test Scene
using System.Linq;
using LCWM.Sandbox;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace LCWM.EditorTools
{
    public static class RetargetSandboxBuilder
    {
        const string Dir = "Assets/LCWM/Sandbox";
        const string ControllerPath = Dir + "/RetargetTest.controller";
        const string ScenePath = Dir + "/RetargetTest.unity";

        static AnimationClip Clip(string file)
        {
            return AssetDatabase.LoadAllAssetsAtPath("Assets/Character/Y Bot@" + file + ".fbx")
                .OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview__"));
        }

        [MenuItem("LCWM/Sandbox/Build Retarget Test Scene")]
        public static void Build()
        {
            AssetDatabase.DeleteAsset(ControllerPath);
            var ctrl = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
            ctrl.AddParameter("Stand", AnimatorControllerParameterType.Trigger);
            var sm = ctrl.layers[0].stateMachine;
            AnimatorState Add(string name, string file, float speed, Vector3 pos)
            {
                var s = sm.AddState(name, pos);
                s.motion = Clip(file);
                s.speed = speed;
                s.writeDefaultValues = true;
                return s;
            }
            var idle = Add("Idle", "Standing Idle", 1f, new Vector3(300, 0));
            Add("Walk", "Walking", 1f, new Vector3(300, 80));
            Add("Run", "Running", 1f, new Vector3(300, 160));
            Add("LeftTurn", "Left Turn", 1f, new Vector3(300, 240));
            Add("RightTurn", "Right Turn", 1f, new Vector3(300, 320));
            Add("StandToSit", "Stand To Sit", 1f, new Vector3(600, 0));
            var sitIdle = Add("SittingIdle", "Sitting Idle", 1f, new Vector3(600, 80));
            var standUp = Add("StandUp", "Stand To Sit", -1f, new Vector3(600, 160));
            sm.defaultState = idle;
            // Transition used for reverse-playback check C: offset=1 so the reversed clip starts from its end.
            var tr = sitIdle.AddTransition(standUp);
            tr.hasExitTime = false;
            tr.hasFixedDuration = true;
            tr.duration = 0.25f;
            tr.offset = 1f;
            tr.AddCondition(AnimatorConditionMode.If, 0, "Stand");
            // Same transition with offset=0, for comparison.
            ctrl.AddParameter("Stand0", AnimatorControllerParameterType.Trigger);
            var tr0 = sitIdle.AddTransition(standUp);
            tr0.hasExitTime = false;
            tr0.hasFixedDuration = true;
            tr0.duration = 0.25f;
            tr0.offset = 0f;
            tr0.AddCondition(AnimatorConditionMode.If, 0, "Stand0");
            EditorUtility.SetDirty(ctrl);
            AssetDatabase.SaveAssets();

            // Additive: never discard whatever scene the user has open (it may hold unsaved changes).
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            UnityEngine.SceneManagement.SceneManager.SetActiveScene(scene);
            var offset = new Vector3(-8f, 0f, 0f); // away from objects in other open scenes
            var lightGo = new GameObject("Sandbox Light");
            var light = lightGo.AddComponent<Light>();
            light.type = LightType.Directional;
            lightGo.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.name = "Floor";
            floor.transform.position = offset;
            floor.transform.localScale = new Vector3(4, 1, 4);

            var vrmPrefab = AssetDatabase.LoadMainAssetAtPath("Assets/Character/character.vrm") as GameObject;
            var vrm = (GameObject)PrefabUtility.InstantiatePrefab(vrmPrefab);
            vrm.transform.position = offset;
            var anim = vrm.GetComponent<Animator>();
            anim.runtimeAnimatorController = ctrl;
            anim.applyRootMotion = true;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            var probe = vrm.AddComponent<RetargetPlaybackProbe>();

            var camGo = new GameObject("CaptureCamera");
            var cam = camGo.AddComponent<Camera>();
            cam.enabled = false; // rendered manually by the probe
            probe.captureCamera = cam;

            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[LCWM] Sandbox built: " + ScenePath + ", " + ControllerPath);
        }
    }
}
