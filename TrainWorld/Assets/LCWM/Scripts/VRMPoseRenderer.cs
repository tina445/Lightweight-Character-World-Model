using System;
using System.IO;
using UnityEngine;

namespace LCWM
{
    /// <summary>Episode JSON (state_contract.md §2) as read back by Unity. Unknown fields are ignored.</summary>
    [Serializable]
    public class EpisodeFile
    {
        [Serializable] public class Meta { public string episode_id; public float human_scale; public int muscle_count; public string[] muscle_names; public int sample_rate_hz; }
        [Serializable] public class StateDebug { public string teacher_state, clip; public int clip_frame; public float[] hips_world_position; }
        [Serializable] public class State
        {
            public int t; public double time;
            public float[] root_position, root_rotation, root_velocity, body_position, body_rotation, muscles;
            public int chair_occupied;
            public StateDebug debug;
        }
        [Serializable] public class Action { public int t; public float moveForward, turn; public int run, sit, stand; }

        public string schema_version, representation;
        public Meta meta;
        public State[] states;
        public Action[] actions;

        public static EpisodeFile Load(string path) { return JsonUtility.FromJson<EpisodeFile>(File.ReadAllText(path)); }

        public static Vector3 V(float[] a) { return new Vector3(a[0], a[1], a[2]); }
        public static Quaternion Q(float[] a) { return new Quaternion(a[0], a[1], a[2], a[3]); }
    }

    /// <summary>
    /// Shows a recorded state on a VRM without any Animator Controller: the root Transform is set first, then the pose
    /// with HumanPoseHandler.SetHumanPose.
    /// </summary>
    public class VRMPoseRenderer : MonoBehaviour
    {
        public Animator target;
        HumanoidPoseAdapter _adapter;

        void EnsureAdapter()
        {
            if (_adapter != null) return;
            if (target == null) target = GetComponent<Animator>();
            target.runtimeAnimatorController = null;
            target.applyRootMotion = false;
            target.enabled = false; // nothing but this renderer writes the pose
            _adapter = new HumanoidPoseAdapter(target);
        }

        public void Show(EpisodeFile.State s)
        {
            EnsureAdapter();
            target.transform.SetPositionAndRotation(EpisodeFile.V(s.root_position), EpisodeFile.Q(s.root_rotation).normalized);
            _adapter.Write(EpisodeFile.V(s.body_position), EpisodeFile.Q(s.body_rotation).normalized, s.muscles);
        }

        void OnDestroy() { _adapter?.Dispose(); }
    }
}
