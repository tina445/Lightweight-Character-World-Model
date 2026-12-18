// LCWM — CMU (gbionics/cmu-fbx, Generic 30 Hz import) → Humanoid pose sampling.
// The CMU FBX files carry frame rate 0, so a Humanoid import resamples them to 1 Hz.
// We import them as Generic (resample off, compression off) to keep the original 30 Hz keys,
// build a Humanoid Avatar from the Daz/BVH bone names at runtime, and read HumanPose per frame
// with HumanPoseHandler. Everything happens in a preview scene so no open scene is touched.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace LCWM.EditorTools
{
    public static class CmuRetarget
    {
        public const string SourceDir = "Assets/LCWM/Sandbox/CMU/";
        public const string VrmPath = "Assets/Character/character.vrm";
        public const float SampleRate = 30f;

        // CMU (Daz/BVH naming) → Unity HumanBodyBones name.
        public static readonly string[] Map =
        {
            "Hips:hip", "LeftUpperLeg:lThigh", "RightUpperLeg:rThigh", "LeftLowerLeg:lShin", "RightLowerLeg:rShin",
            "LeftFoot:lFoot", "RightFoot:rFoot", "Spine:abdomen", "Chest:chest", "Neck:neck", "Head:head",
            "LeftShoulder:lCollar", "RightShoulder:rCollar", "LeftUpperArm:lShldr", "RightUpperArm:rShldr",
            "LeftLowerArm:lForeArm", "RightLowerArm:rForeArm", "LeftHand:lHand", "RightHand:rHand"
        };

        public static AnimationClip LoadSourceClip(string id)
        {
            return AssetDatabase.LoadAllAssetsAtPath(SourceDir + id + ".fbx").OfType<AnimationClip>()
                .FirstOrDefault(c => !c.name.StartsWith("__preview"));
        }

        /// <summary>Number of original 30 Hz frames (union of all curve keys must cover 0..n-1).</summary>
        public static int FrameCount(AnimationClip clip)
        {
            return Mathf.RoundToInt(clip.length * SampleRate) + 1;
        }

        /// <summary>Frames (0-based) that no curve has a key on. Empty means every 30 Hz frame is an original key.</summary>
        public static List<int> MissingKeyFrames(AnimationClip clip)
        {
            int n = FrameCount(clip);
            var has = new bool[n + 2];
            foreach (var b in AnimationUtility.GetCurveBindings(clip))
                foreach (var k in AnimationUtility.GetEditorCurve(clip, b).keys)
                {
                    int f = Mathf.RoundToInt(k.time * SampleRate);
                    if (f >= 0 && f < has.Length) has[f] = true;
                }
            var miss = new List<int>();
            for (int f = 0; f < n; f++) if (!has[f]) miss.Add(f);
            return miss;
        }

        public static Avatar BuildAvatar(GameObject root)
        {
            var all = root.GetComponentsInChildren<Transform>(true);
            var hd = new HumanDescription
            {
                human = Map.Select(m =>
                {
                    var p = m.Split(':');
                    var hb = new HumanBone { humanName = HumanName(p[0]), boneName = p[1] };
                    hb.limit.useDefaultValues = true;
                    return hb;
                }).ToArray(),
                skeleton = all.Select(t => new SkeletonBone
                {
                    name = t.name, position = t.localPosition, rotation = t.localRotation, scale = t.localScale
                }).ToArray(),
                upperArmTwist = 0.5f, lowerArmTwist = 0.5f, upperLegTwist = 0.5f, lowerLegTwist = 0.5f,
                armStretch = 0.05f, legStretch = 0.05f, feetSpacing = 0f, hasTranslationDoF = false
            };
            var av = AvatarBuilder.BuildHumanAvatar(root, hd);
            av.name = root.name + "_CmuAvatar";
            return av;
        }

        // HumanTrait.BoneName uses spaced names ("Left Upper Leg"); HumanDescription expects those.
        static string HumanName(string enumName)
        {
            var e = (HumanBodyBones)Enum.Parse(typeof(HumanBodyBones), enumName);
            return HumanTrait.BoneName[(int)e];
        }

        /// <summary>Preview scene + CMU instance + avatar. Dispose closes the preview scene.</summary>
        public sealed class Session : IDisposable
        {
            public Scene Scene;
            public GameObject Cmu;
            public Avatar Avatar;
            public HumanPoseHandler Handler;
            public AnimationClip Clip;
            public int Frames;

            public Session(string id)
            {
                Scene = EditorSceneManager.NewPreviewScene();
                var src = AssetDatabase.LoadAssetAtPath<GameObject>(SourceDir + id + ".fbx");
                Cmu = (GameObject)UnityEngine.Object.Instantiate(src);
                Cmu.name = id;
                SceneManager.MoveGameObjectToScene(Cmu, Scene);
                // Keep the root's imported rotation (Z-up → Y-up) and scale; only pin it at the origin,
                // because HumanPose.bodyPosition depends on the root's world position.
                Cmu.transform.position = Vector3.zero;
                var anim = Cmu.GetComponent<Animator>();
                if (anim != null) UnityEngine.Object.DestroyImmediate(anim);
                Avatar = BuildAvatar(Cmu);
                if (!Avatar.isValid || !Avatar.isHuman) throw new Exception("CMU avatar invalid for " + id);
                Handler = new HumanPoseHandler(Avatar, Cmu.transform);
                Clip = LoadSourceClip(id);
                Frames = FrameCount(Clip);
            }

            public HumanPose Sample(int frame)
            {
                Clip.SampleAnimation(Cmu, frame / SampleRate);
                var pose = new HumanPose();
                Handler.GetHumanPose(ref pose);
                return pose;
            }

            public HumanPose[] SampleAll()
            {
                var poses = new HumanPose[Frames];
                for (int i = 0; i < Frames; i++) poses[i] = Sample(i);
                return poses;
            }

            public void Dispose()
            {
                Handler?.Dispose();
                if (Avatar != null) UnityEngine.Object.DestroyImmediate(Avatar);
                EditorSceneManager.ClosePreviewScene(Scene);
            }
        }

        /// <summary>The VRM in its own preview scene, for measuring poses at VRM scale.</summary>
        public sealed class VrmSession : IDisposable
        {
            public Scene Scene;
            public GameObject Vrm;
            public Animator Animator;
            public HumanPoseHandler Handler;

            public VrmSession()
            {
                Scene = EditorSceneManager.NewPreviewScene();
                var src = AssetDatabase.LoadAssetAtPath<GameObject>(VrmPath);
                Vrm = (GameObject)UnityEngine.Object.Instantiate(src);
                SceneManager.MoveGameObjectToScene(Vrm, Scene);
                Vrm.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                Animator = Vrm.GetComponent<Animator>();
                Handler = new HumanPoseHandler(Animator.avatar, Vrm.transform);
            }

            public Transform Bone(HumanBodyBones b) { return Animator.GetBoneTransform(b); }

            public void Apply(HumanPose pose) { Handler.SetHumanPose(ref pose); }

            public void Dispose()
            {
                Handler?.Dispose();
                EditorSceneManager.ClosePreviewScene(Scene);
            }
        }

        public static float MuscleStep(HumanPose a, HumanPose b)
        {
            double s = 0;
            for (int i = 0; i < a.muscles.Length; i++) { double d = a.muscles[i] - b.muscles[i]; s += d * d; }
            return (float)Math.Sqrt(s);
        }

        /// <summary>Heading in degrees (Unity yaw, + = clockwise seen from above) of a body rotation.</summary>
        public static float Yaw(Quaternion q)
        {
            var f = q * Vector3.forward; f.y = 0;
            return Mathf.Atan2(f.x, f.z) * Mathf.Rad2Deg;
        }
    }
}
