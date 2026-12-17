using System;
using UnityEngine;

namespace LCWM
{
    /// <summary>One recorded state (docs/state_contract.md §2, representation "humanpose").</summary>
    [Serializable]
    public class CharacterState
    {
        public int t;
        public double time;
        public Vector3 rootPosition;
        public Quaternion rootRotation;
        public Vector3 rootVelocity;
        public Vector3 bodyPosition;
        public Quaternion bodyRotation;
        public float[] muscles;
        public int chairOccupied;
        // debug (not model input)
        public string teacherState, clip;
        public float clipTime;
        public int clipFrame;
        public Vector3 hipsWorldPosition;
    }

    /// <summary>HumanPoseHandler wrapper bound to one avatar root. Reads and writes HumanPose.</summary>
    public sealed class HumanoidPoseAdapter : IDisposable
    {
        readonly HumanPoseHandler _handler;
        readonly Transform _root;
        HumanPose _pose;

        readonly Animator _anim;

        public HumanoidPoseAdapter(Animator animator)
        {
            _anim = animator;
            _root = animator.transform;
            _handler = new HumanPoseHandler(animator.avatar, _root);
            _pose = new HumanPose();
        }

        public Transform Root => _root;

        /// <summary>
        /// Body in the root Transform's local frame, divided by humanScale (P1-C1 measurement: GetHumanPose returns the
        /// body in world space / humanScale, while SetHumanPose takes it relative to the root; this keeps Read and
        /// Write symmetric: Write(Read()) with the same root reproduces the pose exactly).
        /// </summary>
        public void Read(out Vector3 bodyPosition, out Quaternion bodyRotation, float[] muscles)
        {
            _handler.GetHumanPose(ref _pose);
            float hs = _anim.humanScale;
            var inv = Quaternion.Inverse(_root.rotation);
            bodyPosition = inv * (_pose.bodyPosition - _root.position / hs);
            bodyRotation = inv * _pose.bodyRotation;
            Array.Copy(_pose.muscles, muscles, Math.Min(muscles.Length, _pose.muscles.Length));
        }

        public void Write(Vector3 bodyPosition, Quaternion bodyRotation, float[] muscles)
        {
            if (_pose.muscles == null || _pose.muscles.Length != HumanTrait.MuscleCount) _pose.muscles = new float[HumanTrait.MuscleCount];
            _pose.bodyPosition = bodyPosition;
            _pose.bodyRotation = bodyRotation;
            Array.Copy(muscles, _pose.muscles, Math.Min(muscles.Length, _pose.muscles.Length));
            _handler.SetHumanPose(ref _pose);
        }

        public void Dispose() { _handler.Dispose(); }
    }
}
