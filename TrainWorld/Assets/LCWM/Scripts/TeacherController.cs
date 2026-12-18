using System.Collections.Generic;
using UnityEngine;

namespace LCWM
{
    /// <summary>
    /// Teacher character driver. One rendered frame = one 30 Hz step (the recorder sets Time.captureDeltaTime = 1/30).
    /// Order per step: Apply(action) (any time before Update) → Update: gate the action, set Animator parameters and
    /// cross-fades → Animator evaluates → OnAnimatorMove: clip root motion + turn yaw + seat alignment → LateUpdate (UniVRM,
    /// then StateRecorder).
    ///
    /// Heading is driven by the turn input only (gait loops have their yaw baked into the pose). Clips: CMU via
    /// CmuClipConverter (Assets/LCWM/Animations/CMU).
    /// </summary>
    [DefaultExecutionOrder(-50)]
    [RequireComponent(typeof(Animator))]
    public class TeacherController : MonoBehaviour
    {
        public enum Phase { Locomotion, SittingDown, Seated, StandingUp }

        public const string StateLocomotion = "Locomotion";
        public const string StateSittingDown = "SittingDown";
        public const string StateSittingIdle = "SittingIdle";
        public const string StateStandingUp = "StandingUp";
        public const string ParamSpeed = "Speed";

        [Header("Locomotion")]
        [Tooltip("Blend-tree Speed value at moveForward = 1 (Idle 0, Walk 1, Run 2).")]
        public float walkBlend = 1f, runBlend = 2f;
        [Tooltip("Damping time of the Speed parameter (s).")]
        public float speedDamp = 0.1f;
        [Tooltip("Root yaw rate at |turn| = 1 (deg/s), walking and running.")]
        public float turnRateWalk = 90f, turnRateRun = 90f;

        [Header("Sitting")]
        public Transform sitAnchor;           // Hips target on the seat; forward = facing of the seated character
        [Tooltip("sit is accepted only if the aligned start pose is within this distance (m) ...")]
        public float sitMaxDistance = 0.7f;
        [Tooltip("... and this yaw difference (deg).")]
        public float sitMaxAngle = 60f;
        [Tooltip("Steps over which the seat alignment is interpolated (SittingDown frame where the hips reach the seat).")]
        public int sitAlignSteps = 26;
        [Tooltip("Hips XZ at the end of SittingDown, in the frame of the root at its start (measured by the scene builder).")]
        public Vector2 seatHipsOffset = new Vector2(0f, -0.34f);
        [Tooltip("Body yaw at the end of SittingDown relative to the root yaw at its start (deg, measured).")]
        public float seatFacingYaw = 0f;
        [Tooltip("Root XZ displacement from SittingDown start to contact frame k=26 in start-root frame (measured).")]
        public Vector2 seatContactRootOffset = new Vector2(0.0043f, -0.2005f);
        [Tooltip("Root yaw delta from SittingDown start to contact frame k=26 (deg, measured).")]
        public float seatContactYawDelta = 10.60f;
        [Tooltip("Root XZ displacement from SittingDown start to end frame k=52 in start-root frame (measured).")]
        public Vector2 seatEndRootOffset = new Vector2(-0.0159f, -0.3437f);
        [Tooltip("Root yaw delta from SittingDown start to end frame k=52 (deg, measured).")]
        public float seatEndYawDelta = 7.39f;
        public float sitCrossFade = 0.2f, standCrossFade = 0.2f;
        [Tooltip("SittingDown time (s) at which the hips reach the seat → chair_occupied = 1 (113_15 f68 = clip frame 26).")]
        public float occupyFromSittingDown = 26f / 30f;
        [Tooltip("StandingUp time (s) at which the hips leave the seat → chair_occupied = 0 (113_15 f146 = clip frame 10).")]
        public float releaseInStandingUp = 10f / 30f;

        [Header("Foot IK & Turn Coordination")]
        [Tooltip("Enable Teacher Foot IK grounding / stance-foot anti-slip and turn look-ahead.")]
        public bool enableTeacherIK = true;
        [Tooltip("Vertical offset from Animator Foot IK goal (feetBottomHeight) to VRM boot sole bottom (m: 0.1119 - 0.1031 = 0.0088).")]
        public float footIKToSoleOffset = 0.0088f;

        public bool chairEnabled = true;
        public float floorHeight = 0f;

        // ---- state ----
        public Phase CurrentPhase { get; private set; }
        public ActionData LastRawAction { get; private set; }
        public ActionData LastAcceptedAction { get; private set; }
        public bool ChairOccupied { get; private set; }
        public int StepIndex { get; private set; }
        /// <summary>Clip names that contributed (weight &gt; 0) to any evaluated step since the last reset.</summary>
        public readonly HashSet<string> UsedClips = new HashSet<string>();

        Animator _anim;
        ActionData _pending;
        bool _hasPending;
        float _speed;

        // seat alignment (see BeginSit)
        bool _aligning;
        int _alignStep;
        Vector3 _startPos, _targetContactPos, _targetEndPos;
        float _startYaw, _targetContactYaw, _targetEndYaw;

        // Teacher Foot IK & turn visual coordination state
        struct FootPlant
        {
            public bool planted;
            public Vector3 anchorXZ;
            public float weight;
            public float prevY;
            public bool hasPrev;
        }
        FootPlant _lFoot, _rFoot;
        float _turnVisual;

        public Animator Animator => _anim != null ? _anim : (_anim = GetComponent<Animator>());

        void Awake()
        {
            _anim = GetComponent<Animator>();
            _anim.applyRootMotion = true;
        }

        /// <summary>Queue the action for the next step.</summary>
        public void Apply(ActionData a)
        {
            _pending = a;
            _hasPending = true;
        }

        /// <summary>Place the character and chair and restart the Animator in Idle.</summary>
        public void ResetEpisode(Vector3 rootPosition, float rootYaw, Transform chairRoot, Vector3 chairPosition, float chairYaw)
        {
            transform.SetPositionAndRotation(new Vector3(rootPosition.x, floorHeight, rootPosition.z), Quaternion.Euler(0, rootYaw, 0));
            if (chairRoot != null)
            {
                chairRoot.gameObject.SetActive(chairEnabled);
                chairRoot.SetPositionAndRotation(chairPosition, Quaternion.Euler(0, chairYaw, 0));
            }
            Animator.Rebind();
            Animator.Play(StateLocomotion, 0, 0f);
            Animator.SetFloat(ParamSpeed, 0f);
            _speed = 0f;
            CurrentPhase = Phase.Locomotion;
            ChairOccupied = false;
            _aligning = false;
            _hasPending = false;
            _lFoot = default;
            _rFoot = default;
            _turnVisual = 0f;
            LastRawAction = LastAcceptedAction = default;
            StepIndex = 0;
            UsedClips.Clear();
        }

        void Update()
        {
            float dt = Time.deltaTime;
            var raw = _hasPending ? _pending : default;
            _hasPending = false;
            LastRawAction = raw;
            var acc = Gate(raw);
            LastAcceptedAction = acc;

            if (CurrentPhase == Phase.Locomotion)
            {
                if (acc.sit) BeginSit();
                else
                {
                    float target = acc.moveForward * (acc.run ? runBlend : walkBlend);
                    Animator.SetFloat(ParamSpeed, target, speedDamp, dt);
                }
            }
            else if (CurrentPhase == Phase.Seated && acc.stand)
            {
                Animator.CrossFadeInFixedTime(StateStandingUp, standCrossFade, 0, 0f);
                CurrentPhase = Phase.StandingUp;
            }
            if (CurrentPhase != Phase.Locomotion) Animator.SetFloat(ParamSpeed, 0f);
            StepIndex++;
        }

        /// <summary>Turns the raw input into the accepted input (what is recorded as actions[t]).</summary>
        public ActionData Gate(ActionData a)
        {
            var o = new ActionData
            {
                moveForward = Mathf.Clamp01(a.moveForward),
                turn = Mathf.Clamp(a.turn, -1f, 1f),
                run = a.run,
                sit = a.sit,
                stand = a.stand
            };
            if (o.sit && o.stand) { o.sit = false; o.stand = false; }                 // simultaneous sit/stand: both ignored
            if (o.moveForward <= 0f) { o.moveForward = 0f; o.run = false; o.turn = 0f; } // no run/turn without forward input
            if (!chairEnabled) { o.sit = false; o.stand = false; }
            if (CurrentPhase != Phase.Locomotion)
            {
                o.moveForward = 0f; o.turn = 0f; o.run = false;
                o.sit = false;
                if (CurrentPhase != Phase.Seated) o.stand = false;
            }
            else
            {
                o.stand = false;
                if (o.sit && !SitAllowed(out _, out _)) o.sit = false;
            }
            if (o.sit) { o.moveForward = 0f; o.turn = 0f; o.run = false; }
            return o;
        }

        /// <summary>Root pose that lands the hips on the anchor; checks range, front approach, seat support, and obstacles.</summary>
        public bool SitAllowed(out float distance, out float angle)
        {
            return SitAllowedDetailed(out distance, out angle, out _);
        }

        public bool SitAllowedDetailed(out float distance, out float angle, out string reason)
        {
            distance = float.PositiveInfinity; angle = 180f;
            if (!chairEnabled) { reason = "chair_disabled"; return false; }
            if (sitAnchor == null || !sitAnchor.gameObject.activeInHierarchy) { reason = "no_anchor"; return false; }

            TargetSitStart(out var p, out var yaw);
            var d = p - transform.position; d.y = 0f;
            distance = d.magnitude;
            angle = Mathf.Abs(Mathf.DeltaAngle(transform.eulerAngles.y, yaw));
            if (distance > sitMaxDistance) { reason = "distance"; return false; }
            if (angle > sitMaxAngle) { reason = "angle"; return false; }

            // 1) Seat support check: verify a chair collider actually supports SitAnchor at valid seat height.
            var chairRoot = sitAnchor.parent;
            var rayOrigin = new Vector3(sitAnchor.position.x, sitAnchor.position.y + 0.20f, sitAnchor.position.z);
            var downHits = Physics.RaycastAll(rayOrigin, Vector3.down, 0.55f);
            bool hasSeatSupport = false;
            for (int i = 0; i < downHits.Length; i++)
            {
                var h = downHits[i];
                if (chairRoot != null && !h.transform.IsChildOf(chairRoot)) continue;
                if (h.point.y >= floorHeight + 0.15f && h.point.y <= sitAnchor.position.y + 0.05f)
                {
                    hasSeatSupport = true;
                    break;
                }
            }
            if (!hasSeatSupport) { reason = "no_seat_support"; return false; }

            // 2) Front approach check: character must not initiate sitting from behind the chair backrest.
            var anchorFwd = sitAnchor.forward; anchorFwd.y = 0f;
            if (anchorFwd.sqrMagnitude > 1e-6f)
            {
                anchorFwd.Normalize();
                var fromAnchor = transform.position - sitAnchor.position; fromAnchor.y = 0f;
                if (Vector3.Dot(fromAnchor, anchorFwd) < -0.05f) { reason = "behind_chair"; return false; }
            }

            // 3) Obstacle check at waist/backrest height (y = floor + 0.55 m): catches Walls and Chair backrest, clears seat cushion.
            float checkY = floorHeight + 0.55f;
            var castStart = new Vector3(transform.position.x, checkY, transform.position.z);
            var castEnd = new Vector3(p.x, checkY, p.z);
            var castVec = castEnd - castStart;
            float castDist = castVec.magnitude;
            if (castDist > 0.02f)
            {
                var hits = Physics.SphereCastAll(castStart, 0.12f, castVec / castDist, castDist);
                for (int i = 0; i < hits.Length; i++)
                {
                    var ht = hits[i].transform;
                    if (ht.IsChildOf(transform)) continue;
                    reason = "obstacle:" + ht.name;
                    return false;
                }
            }

            reason = "ok";
            return true;
        }

        void TargetSitStart(out Vector3 pos, out float yaw)
        {
            float anchorYaw = YawOf(sitAnchor.rotation);
            yaw = anchorYaw - seatFacingYaw;
            var off = Quaternion.Euler(0, yaw, 0) * new Vector3(seatHipsOffset.x, 0, seatHipsOffset.y);
            pos = new Vector3(sitAnchor.position.x, floorHeight, sitAnchor.position.z) - off;
        }

        void BeginSit()
        {
            TargetSitStart(out var startTarget, out var startTargetYaw);
            _startPos = transform.position;
            _startYaw = transform.eulerAngles.y;

            // Exact contact (k=26) and end (k=52) root poses derived from MeasureSeat(), eliminating crossfade drift.
            var qStart = Quaternion.Euler(0, startTargetYaw, 0);
            _targetContactPos = startTarget + qStart * new Vector3(seatContactRootOffset.x, 0f, seatContactRootOffset.y);
            _targetContactPos.y = floorHeight;
            _targetContactYaw = startTargetYaw + seatContactYawDelta;

            _targetEndPos = startTarget + qStart * new Vector3(seatEndRootOffset.x, 0f, seatEndRootOffset.y);
            _targetEndPos.y = floorHeight;
            _targetEndYaw = startTargetYaw + seatEndYawDelta;

            _alignStep = 0;
            _aligning = true;
            _lFoot.planted = false; _rFoot.planted = false;
            _lFoot.weight = 0f; _rFoot.weight = 0f;
            Animator.SetFloat(ParamSpeed, 0f);
            Animator.CrossFadeInFixedTime(StateSittingDown, sitCrossFade, 0, 0f);
            CurrentPhase = Phase.SittingDown;
        }

        void OnAnimatorIK(int layerIndex)
        {
            if (!enableTeacherIK || layerIndex != 0) return;
            var a = Animator;
            float dt = Mathf.Max(1e-4f, Time.deltaTime);

            if (CurrentPhase == Phase.Locomotion)
            {
                var acc = LastAcceptedAction;
                float turnTarget = (acc.moveForward > 0.05f) ? acc.turn * (acc.run ? 1f : 0.7f) : 0f;
                _turnVisual = Mathf.MoveTowards(_turnVisual, turnTarget, dt * 2.5f);

                // Subtle turn look-ahead (organic upper-body/gaze coordination during turning, never locking neck).
                float absTurn = Mathf.Abs(_turnVisual);
                if (absTurn > 0.01f)
                {
                    var lookDir = Quaternion.Euler(0f, _turnVisual * 20f, 0f) * transform.forward;
                    var lookTarget = transform.position + lookDir * 2.5f + Vector3.up * 1.45f;
                    a.SetLookAtWeight(0.25f * absTurn, 0.15f * absTurn, 0.35f * absTurn, 0f, 0.5f);
                    a.SetLookAtPosition(lookTarget);
                }
                else
                {
                    a.SetLookAtWeight(0f);
                }

                // Stance-foot anti-slip + ground anti-penetration clamp
                ApplyLocomotionFootIK(a, AvatarIKGoal.LeftFoot, ref _lFoot, dt);
                ApplyLocomotionFootIK(a, AvatarIKGoal.RightFoot, ref _rFoot, dt);
            }
            else
            {
                _turnVisual = Mathf.MoveTowards(_turnVisual, 0f, dt * 5f);
                a.SetLookAtWeight(0f);
                _lFoot.planted = false; _rFoot.planted = false;
                // Gentle ground anti-penetration clamp during sitting/standing so boots stay cleanly on the floor.
                ApplyGroundClampOnly(a, AvatarIKGoal.LeftFoot);
                ApplyGroundClampOnly(a, AvatarIKGoal.RightFoot);
            }
        }

        void ApplyLocomotionFootIK(Animator a, AvatarIKGoal goal, ref FootPlant fp, float dt)
        {
            Vector3 raw = a.GetIKPosition(goal);
            float minFootY = floorHeight + footIKToSoleOffset;
            float soleY = raw.y - minFootY;
            float vy = fp.hasPrev ? (raw.y - fp.prevY) / dt : 0f;
            fp.prevY = raw.y;
            fp.hasPrev = true;

            bool shouldPlant = soleY <= 0.016f && vy <= 0.16f;

            if (shouldPlant)
            {
                if (!fp.planted)
                {
                    fp.planted = true;
                    fp.anchorXZ = new Vector3(raw.x, minFootY, raw.z);
                }
                else
                {
                    // Softly release if animated foot pulls beyond comfortable leg reach (~0.14 m) so knees stay natural.
                    Vector2 lag = new Vector2(raw.x - fp.anchorXZ.x, raw.z - fp.anchorXZ.z);
                    if (lag.magnitude > 0.14f)
                    {
                        Vector2 clamped = lag.normalized * 0.14f;
                        fp.anchorXZ.x = raw.x - clamped.x;
                        fp.anchorXZ.z = raw.z - clamped.y;
                    }
                }
                fp.weight = Mathf.MoveTowards(fp.weight, 0.90f, dt * 22f);
            }
            else
            {
                fp.planted = false;
                fp.weight = Mathf.MoveTowards(fp.weight, 0f, dt * 16f);
            }

            // Always clamp below-floor penetration even during lift/blend transitions.
            bool penetrating = soleY < 0f;
            if (fp.weight > 1e-3f || penetrating)
            {
                float targetY = Mathf.Max(raw.y, minFootY);
                Vector3 target = new Vector3(
                    Mathf.Lerp(raw.x, fp.anchorXZ.x, fp.weight),
                    targetY,
                    Mathf.Lerp(raw.z, fp.anchorXZ.z, fp.weight));
                float posW = penetrating ? 1f : fp.weight;
                a.SetIKPositionWeight(goal, posW);
                a.SetIKPosition(goal, target);
            }
            else
            {
                a.SetIKPositionWeight(goal, 0f);
            }
        }

        void ApplyGroundClampOnly(Animator a, AvatarIKGoal goal)
        {
            Vector3 raw = a.GetIKPosition(goal);
            float minFootY = floorHeight + footIKToSoleOffset;
            if (raw.y < minFootY)
            {
                a.SetIKPositionWeight(goal, 1f);
                a.SetIKPosition(goal, new Vector3(raw.x, minFootY, raw.z));
            }
            else
            {
                a.SetIKPositionWeight(goal, 0f);
            }
        }

        void OnAnimatorMove()
        {
            var a = Animator;
            float dt = Time.deltaTime;
            if (_aligning)
            {
                _alignStep++;
                int preSteps = Mathf.Max(1, sitAlignSteps);
                if (_alignStep <= preSteps)
                {
                    // Pre-contact phase (before hips reach the chair seat): C1 smoothstep interpolation from start
                    // pose onto the exact contact root pose, avoiding both teleport and crossfade root-motion drift.
                    float u = _alignStep / (float)preSteps;
                    float s = u * u * (3f - 2f * u);
                    var p = Vector3.Lerp(_startPos, _targetContactPos, s);
                    p.y = floorHeight;
                    float yaw = _startYaw + Mathf.DeltaAngle(_startYaw, _targetContactYaw) * s;
                    transform.SetPositionAndRotation(p, Quaternion.Euler(0, yaw, 0));
                }
                else
                {
                    // Post-contact settling phase (hips on seat): follow natural clip root motion with a tiny capped
                    // closed-loop trim (<= 2 mm/step) toward the exact seated root target so SittingIdle lands centered
                    // without visible sideways sliding.
                    var p = transform.position + a.deltaPosition;
                    p.y = floorHeight;
                    var err = _targetEndPos - p; err.y = 0f;
                    float remSteps = Mathf.Max(1f, 52f - _alignStep + 1f);
                    var trim = Vector3.ClampMagnitude(err / remSteps, 0.004f);
                    p += trim;
                    float yaw = transform.eulerAngles.y + YawOf(a.deltaRotation);
                    float yawErr = Mathf.DeltaAngle(yaw, _targetEndYaw);
                    yaw += Mathf.Clamp(yawErr / remSteps, -0.5f, 0.5f);
                    transform.SetPositionAndRotation(p, Quaternion.Euler(0, yaw, 0));
                }
            }
            else
            {
                var p = transform.position + a.deltaPosition;
                p.y = floorHeight;
                float yaw = transform.eulerAngles.y + YawOf(a.deltaRotation);
                if (CurrentPhase == Phase.Locomotion)
                {
                    var acc = LastAcceptedAction;
                    yaw += acc.turn * (acc.run ? turnRateRun : turnRateWalk) * dt;
                }
                transform.SetPositionAndRotation(p, Quaternion.Euler(0, yaw, 0));
            }
            UpdatePhaseFromAnimator();
        }

        void UpdatePhaseFromAnimator()
        {
            var cur = Animator.GetCurrentAnimatorStateInfo(0);
            var next = Animator.GetNextAnimatorStateInfo(0);
            bool inTransition = Animator.IsInTransition(0);
            foreach (var ci in Animator.GetCurrentAnimatorClipInfo(0)) if (ci.weight > 0f) UsedClips.Add(ci.clip.name);
            if (inTransition) foreach (var ci in Animator.GetNextAnimatorClipInfo(0)) if (ci.weight > 0f) UsedClips.Add(ci.clip.name);

            // Half-step tolerance (0.5 / 30 s) eliminates float32 1-ulp fragility at exact 26/30 s and 10/30 s boundaries.
            const float halfStep = 0.5f / 30f;
            if (CurrentPhase == Phase.SittingDown)
            {
                float t = StateTime(StateSittingDown, cur, next, inTransition);
                if (t >= occupyFromSittingDown - halfStep) ChairOccupied = true;
                bool idleReached = cur.IsName(StateSittingIdle) || (inTransition && next.IsName(StateSittingIdle));
                if (idleReached) { CurrentPhase = Phase.Seated; _aligning = false; ChairOccupied = true; }
            }
            else if (CurrentPhase == Phase.StandingUp)
            {
                float t = StateTime(StateStandingUp, cur, next, inTransition);
                if (t >= releaseInStandingUp - halfStep) ChairOccupied = false;
                bool back = cur.IsName(StateLocomotion) || (inTransition && next.IsName(StateLocomotion) && !cur.IsName(StateSittingIdle));
                if (back) { CurrentPhase = Phase.Locomotion; ChairOccupied = false; }
            }
        }

        /// <summary>Seconds into the given state (current or next), or -1 if it is not playing.</summary>
        float StateTime(string state, AnimatorStateInfo cur, AnimatorStateInfo next, bool inTransition)
        {
            if (inTransition && next.IsName(state)) return next.normalizedTime * next.length;
            if (cur.IsName(state)) return cur.normalizedTime * cur.length;
            return -1f;
        }

        /// <summary>Dominant playing state name, its clip and its time (for debug labels).</summary>
        public const float RunCycleOffset = 0.5f;

        public void DominantClip(out string state, out string clip, out float time)
        {
            var a = Animator;
            bool tr = a.IsInTransition(0);
            var info = a.GetCurrentAnimatorStateInfo(0);
            var clips = a.GetCurrentAnimatorClipInfo(0);
            if (tr && a.GetAnimatorTransitionInfo(0).normalizedTime >= 0.5f)
            {
                info = a.GetNextAnimatorStateInfo(0);
                clips = a.GetNextAnimatorClipInfo(0);
            }
            state = info.IsName(StateLocomotion) ? StateLocomotion : info.IsName(StateSittingDown) ? StateSittingDown :
                    info.IsName(StateSittingIdle) ? StateSittingIdle : info.IsName(StateStandingUp) ? StateStandingUp : "Unknown";
            AnimationClip dominant = null;
            float weight = -1f;
            foreach (var candidate in clips)
            {
                if (candidate.weight <= weight) continue;
                weight = candidate.weight;
                dominant = candidate.clip;
            }
            clip = dominant == null ? "" : dominant.name;
            time = 0f;
            if (dominant == null) return;

            // Synchronized blend-tree children share normalized state time, not state duration.
            float phase = info.normalizedTime;
            if (state == StateLocomotion && clip == "Run") phase += RunCycleOffset;
            phase = dominant.isLooping ? Mathf.Repeat(phase, 1f) : Mathf.Clamp01(phase);
            time = phase * dominant.length;
        }

        public static float YawOf(Quaternion q)
        {
            var f = q * Vector3.forward; f.y = 0;
            return f.sqrMagnitude < 1e-12f ? 0f : Mathf.Atan2(f.x, f.z) * Mathf.Rad2Deg;
        }
    }
}
