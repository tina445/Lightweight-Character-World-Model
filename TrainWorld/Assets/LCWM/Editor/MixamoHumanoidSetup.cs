// LCWM P1-T0 / P1-T2a / P1-T2b: reproducible import settings for the teacher character assets.
// Menu:
//   LCWM/Setup/Configure VRM Importer       -> character.vrm: RenderPipeline = UniversalRenderPipeline (persists ScriptedImporter in .meta)
//   LCWM/Setup/Configure Mixamo Humanoid    -> Y Bot FBX: Humanoid rig (T-Pose avatar shared) + clip import settings
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace LCWM.EditorTools
{
    public static class MixamoHumanoidSetup
    {
        public const string CharacterDir = "Assets/Character";
        public const string VrmPath = CharacterDir + "/character.vrm";
        public const string TPosePath = CharacterDir + "/Y Bot@T-Pose.fbx";

        // Per-clip import settings (P1-T2b). Decided from P1-T1 measurements, see DEVELOPMENT_LOG.
        struct ClipSetting
        {
            public string file;
            public bool loopTime;
            public bool bakeRotation;     // Root Transform Rotation: Bake Into Pose
            public bool rotationOriginal; // Based Upon: Original (true) / Body Orientation (false)
            public bool bakeY;            // Root Transform Position (Y): Bake Into Pose
            public bool yOriginal;        // Based Upon: Original (true) / Center of Mass (false)
            public bool bakeXZ;           // Root Transform Position (XZ): Bake Into Pose
            public bool xzOriginal;       // Based Upon: Original (true) / Center of Mass (false)
        }

        // Policy (A): clip root motion drives the character (Animator.applyRootMotion = true).
        //  - Rotation: baked for straight locomotion / idles / sitting so the body does not drift in yaw;
        //    NOT baked for Left/Right Turn so the turn becomes root rotation.
        //  - Y: baked, based on Original, so feet stay on the floor and the root does not bob or sink.
        //  - XZ: not baked for moving clips (Walking/Running/Turns/Stand To Sit) so translation goes to root motion
        //    (unbaked XZ keeps the body centre over the root). Standing Idle / Sitting Idle are baked "Based Upon
        //    Center of Mass" so the body centre also stays over the root -> no XZ jump at Walk<->Idle or
        //    Stand To Sit<->Sitting Idle. (Measured: Sitting Idle authored body z=+0.124 vs Stand To Sit end -0.336.)
        //  - Stand To Sit Y is baked (Original) so the root stays on the floor while the hips go down.
        static readonly ClipSetting[] Clips =
        {
            new ClipSetting { file = "Y Bot@T-Pose.fbx",        loopTime = false, bakeRotation = true,  rotationOriginal = true, bakeY = true, yOriginal = true, bakeXZ = true,  xzOriginal = true },
            new ClipSetting { file = "Y Bot@Standing Idle.fbx", loopTime = true,  bakeRotation = true,  rotationOriginal = true, bakeY = true, yOriginal = true, bakeXZ = true,  xzOriginal = false },
            new ClipSetting { file = "Y Bot@Walking.fbx",       loopTime = true,  bakeRotation = true,  rotationOriginal = true, bakeY = true, yOriginal = true, bakeXZ = false, xzOriginal = true },
            new ClipSetting { file = "Y Bot@Running.fbx",       loopTime = true,  bakeRotation = true,  rotationOriginal = true, bakeY = true, yOriginal = true, bakeXZ = false, xzOriginal = true },
            new ClipSetting { file = "Y Bot@Left Turn.fbx",     loopTime = true,  bakeRotation = false, rotationOriginal = true, bakeY = true, yOriginal = true, bakeXZ = false, xzOriginal = true },
            new ClipSetting { file = "Y Bot@Right Turn.fbx",    loopTime = true,  bakeRotation = false, rotationOriginal = true, bakeY = true, yOriginal = true, bakeXZ = false, xzOriginal = true },
            new ClipSetting { file = "Y Bot@Stand To Sit.fbx",  loopTime = false, bakeRotation = true,  rotationOriginal = true, bakeY = true,  yOriginal = true, bakeXZ = false, xzOriginal = true },
            new ClipSetting { file = "Y Bot@Sitting Idle.fbx",  loopTime = true,  bakeRotation = true,  rotationOriginal = true, bakeY = true, yOriginal = true, bakeXZ = true,  xzOriginal = false },
        };

        [MenuItem("LCWM/Setup/Configure VRM Importer")]
        public static void ConfigureVrmImporter()
        {
            var importer = AssetImporter.GetAtPath(VrmPath);
            if (importer == null) { Debug.LogError("[LCWM] VRM importer not found: " + VrmPath); return; }
            // UniVRM10.VrmScriptedImporter is accessed through SerializedObject to avoid an assembly reference.
            var so = new SerializedObject(importer);
            var rp = so.FindProperty("RenderPipeline");
            if (rp == null) { Debug.LogError("[LCWM] RenderPipeline property not found on " + importer.GetType().FullName); return; }
            int idx = System.Array.IndexOf(rp.enumNames, "UniversalRenderPipeline");
            if (idx < 0) { Debug.LogError("[LCWM] UniversalRenderPipeline enum not found"); return; }
            rp.enumValueIndex = idx;
            so.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(importer);
            importer.SaveAndReimport();
            Debug.Log("[LCWM] VRM importer configured: " + importer.GetType().FullName + " RenderPipeline=UniversalRenderPipeline");
        }

        [MenuItem("LCWM/Setup/Configure Mixamo Humanoid")]
        public static void ConfigureMixamoHumanoid()
        {
            // 1. T-Pose: Humanoid, create avatar from this model.
            var tpose = (ModelImporter)AssetImporter.GetAtPath(TPosePath);
            if (tpose == null) { Debug.LogError("[LCWM] T-Pose FBX not found: " + TPosePath); return; }
            tpose.animationType = ModelImporterAnimationType.Human;
            tpose.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            tpose.sourceAvatar = null;
            ApplyClipSettings(tpose, Clips.First(c => c.file == Path.GetFileName(TPosePath)));
            tpose.SaveAndReimport();

            var srcAvatar = AssetDatabase.LoadAllAssetsAtPath(TPosePath).OfType<Avatar>().FirstOrDefault();
            if (srcAvatar == null || !srcAvatar.isValid || !srcAvatar.isHuman)
            {
                Debug.LogError("[LCWM] T-Pose avatar invalid: " + (srcAvatar == null ? "null" : $"isHuman={srcAvatar.isHuman} isValid={srcAvatar.isValid}"));
                return;
            }

            // 2. Other clips: Humanoid, copy avatar from T-Pose.
            foreach (var setting in Clips)
            {
                string path = CharacterDir + "/" + setting.file;
                if (path == TPosePath) continue;
                var mi = (ModelImporter)AssetImporter.GetAtPath(path);
                if (mi == null) { Debug.LogError("[LCWM] FBX not found: " + path); continue; }
                mi.animationType = ModelImporterAnimationType.Human;
                mi.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
                mi.sourceAvatar = srcAvatar;
                ApplyClipSettings(mi, setting);
                mi.SaveAndReimport();
            }

            // 3. Report.
            foreach (var setting in Clips)
            {
                string path = CharacterDir + "/" + setting.file;
                var av = AssetDatabase.LoadAllAssetsAtPath(path).OfType<Avatar>().FirstOrDefault();
                var mi = (ModelImporter)AssetImporter.GetAtPath(path);
                Debug.Log($"[LCWM] {setting.file}: animationType={mi.animationType} avatarSetup={mi.avatarSetup} " +
                          $"avatar={(av == null ? "(shared from T-Pose)" : av.name + " isHuman=" + av.isHuman + " isValid=" + av.isValid)}");
            }
        }

        static void ApplyClipSettings(ModelImporter mi, ClipSetting s)
        {
            var clips = mi.clipAnimations;
            if (clips == null || clips.Length == 0) clips = mi.defaultClipAnimations;
            foreach (var c in clips)
            {
                c.loopTime = s.loopTime;
                c.loopPose = false;
                c.lockRootRotation = s.bakeRotation;
                c.keepOriginalOrientation = s.rotationOriginal;
                c.lockRootHeightY = s.bakeY;
                c.keepOriginalPositionY = s.yOriginal;
                c.heightFromFeet = false;
                c.lockRootPositionXZ = s.bakeXZ;
                c.keepOriginalPositionXZ = s.xzOriginal;
            }
            mi.clipAnimations = clips;
        }
    }
}
