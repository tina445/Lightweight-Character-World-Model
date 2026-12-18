// LCWM P5-U2 — client-side input gate for live model control.
// The gate only decides WHICH action is sent. It never moves, rotates or re-poses the character and never overrides the
// predicted occupancy: every phase change below is read from the model's predicted state (chair_occupied, root).
//
// Rules (state_contract 0.1 §4 plus the P5-U2 brief):
//   ranges        moveForward in [0,1] (key W = 0.9), turn in [-1,1] (A = -1 left, D = +1 right, both = 0), run/sit/stand 0/1
//   forward = 0   -> run = 0, turn = 0 (no turning in place)
//   sit & stand   never both 1; a step that carries sit or stand carries no movement
//   sit           only in Free, only with a chair, only when the predicted root is within 0.7 m and 60 deg of the sit start
//                 pose (SittingDown end hips offset inverted from the anchor) and on the front side of the seat
//   during sit / seated / stand: movement, turn and run are 0; repeated E is dropped (not queued)
//   stand         only in Seated when current predicted occupancy is 1 AND at least 53 simulation action steps have
//                 elapsed since THIS gate's own accepted sit (state_contract 0.1: SittingIdle reached at t_sit + 53).
//                 E during the settling window (< 53 steps) or during spontaneous occupancy (no accepted sit) is
//                 dropped with an explicit reason and never queued.
using UnityEngine;

namespace LCWM.Interactive
{
    public sealed class InteractiveGate
    {
        public enum Phase { Free, SitPending, Seated, StandPending }

        // state_contract 0.1 §4
        public const float MoveForwardKey = 0.9f;
        public const float SitMaxDistance = 0.7f;
        public const float SitMaxAngle = 60f;
        public static readonly Vector2 SeatHipsOffset = new Vector2(-0.0061f, -0.3826f); // SittingDown end hips, start-root frame
        public const float SeatFacingYaw = 4.80f;                                          // SittingDown end body yaw, deg
        // Contract 0.1 / Teacher SittingDown->SittingIdle action-index gap: sit accepted at k_sit -> stand allowed at k >= k_sit + 53.
        public const int StandMinStepsAfterSit = 53;
        // Waiting windows, in steps, for the PREDICTED occupancy to follow an accepted impulse. Teacher: sit -> occupied at
        // +27 states, stand -> released at +11 states, StandingUp clip is 36 frames. Windows are generous; they only
        // decide when the gate stops blocking input and the outcome is logged as success or failure.
        public const int SitTimeoutSteps = 60;
        public const int StandSettleSteps = 36;
        public const int StandTimeoutSteps = 60;

        public struct Raw
        {
            public float moveForward, turn;
            public bool run, ePressed;
        }

        public struct Result
        {
            public ActionData action;
            public string reason;       // why something was dropped, "" if nothing was
            public bool sitAvailable;
            public float sitDistance, sitAngle;
            public bool frontSide;
        }

        public Phase Current { get; private set; } = Phase.Free;
        public int PhaseSteps { get; private set; }
        public bool HasChair { get; private set; }
        public Vector3 AnchorPosition { get; private set; }
        public float AnchorYaw { get; private set; }
        public string LastOutcome { get; private set; } = "";   // last sit/stand outcome text for the HUD and log
        public int AcceptedSitActionIndex { get; private set; } = -1; // simulation action index (seq) of this gate's accepted sit; -1 if none/reset
        public int SitAccepted, SitOccupied, SitFailed, StandAccepted, StandReleased, StandFailed;
        public int StandRejectedSettling, StandRejectedSpontaneous, SpontaneousOccupancies, OccupancyLostWithoutStand;

        public void Reset(LiveProtocol.Environment env, EpisodeFile.State s)
        {
            HasChair = env != null && !string.IsNullOrEmpty(env.chair_prefab);
            if (env != null && env.sit_anchor_position != null && env.sit_anchor_position.Length == 3)
            {
                AnchorPosition = EpisodeFile.V(env.sit_anchor_position);
                AnchorYaw = EpisodeFile.Q(env.sit_anchor_rotation).normalized.eulerAngles.y;
            }
            Current = s != null && s.chair_occupied == 1 ? Phase.Seated : Phase.Free;
            PhaseSteps = 0;
            AcceptedSitActionIndex = -1;
            _releaseStep = -1;
            LastOutcome = "";
        }

        public bool CanStandAt(EpisodeFile.State s, int nextActionIndex, out int stepsSinceSit)
        {
            stepsSinceSit = AcceptedSitActionIndex >= 0 ? (nextActionIndex - AcceptedSitActionIndex) : -1;
            return Current == Phase.Seated
                && s != null && s.chair_occupied == 1
                && AcceptedSitActionIndex >= 0
                && stepsSinceSit >= StandMinStepsAfterSit;
        }

        public void SitStart(out Vector3 pos, out float yaw)
        {
            yaw = AnchorYaw - SeatFacingYaw;
            var off = Quaternion.Euler(0f, yaw, 0f) * new Vector3(SeatHipsOffset.x, 0f, SeatHipsOffset.y);
            pos = new Vector3(AnchorPosition.x, 0f, AnchorPosition.z) - off;
        }

        public void SitCheck(EpisodeFile.State s, ref Result r)
        {
            r.sitAvailable = false; r.sitDistance = float.NaN; r.sitAngle = float.NaN; r.frontSide = false;
            if (!HasChair || s == null) return;
            SitStart(out var p, out var yaw);
            var root = EpisodeFile.V(s.root_position);
            var d = p - root; d.y = 0f;
            r.sitDistance = d.magnitude;
            float rootYaw = EpisodeFile.Q(s.root_rotation).normalized.eulerAngles.y;
            r.sitAngle = Mathf.Abs(Mathf.DeltaAngle(rootYaw, yaw));
            // Front side: the root must be in front of the seat (seated facing direction), not behind the backrest.
            var fwd = Quaternion.Euler(0f, AnchorYaw, 0f) * Vector3.forward;
            var rel = root - AnchorPosition; rel.y = 0f;
            r.frontSide = Vector3.Dot(rel, fwd) > 0f;
            r.sitAvailable = r.sitDistance <= SitMaxDistance && r.sitAngle <= SitMaxAngle && r.frontSide;
        }

        /// <summary>Builds the action for the next step from raw input, latest predicted state, and 1-based action index.</summary>
        public Result Evaluate(Raw raw, EpisodeFile.State s, int actionIndex)
        {
            var r = new Result { reason = "" };
            SitCheck(s, ref r);
            float fwd = Mathf.Clamp01(raw.moveForward);
            float turn = Mathf.Clamp(raw.turn, -1f, 1f);
            bool run = raw.run;
            var a = new ActionData();

            switch (Current)
            {
                case Phase.Free:
                    if (raw.ePressed)
                    {
                        if (!HasChair) r.reason = "sit dropped: no chair";
                        else if (!r.sitAvailable) r.reason = "sit dropped: " + (!r.frontSide ? "behind seat" : r.sitDistance > SitMaxDistance ? "distance" : "angle");
                        else
                        {
                            a.sit = true; // movement is zero on the sit step
                            Current = Phase.SitPending; PhaseSteps = 0; AcceptedSitActionIndex = actionIndex; SitAccepted++;
                            LastOutcome = "sit accepted";
                            r.action = a;
                            return r;
                        }
                    }
                    if (fwd <= 0f)
                    {
                        if (turn != 0f || run) r.reason = Append(r.reason, "turn/run dropped: no forward");
                        turn = 0f; run = false; fwd = 0f;
                    }
                    a.moveForward = fwd; a.turn = turn; a.run = run;
                    break;

                case Phase.SitPending:
                    if (raw.ePressed) r.reason = "E dropped: sitting down";
                    if (fwd > 0f || turn != 0f || run) r.reason = Append(r.reason, "move dropped: sitting down");
                    break;

                case Phase.Seated:
                    if (raw.ePressed)
                    {
                        if (s == null || s.chair_occupied != 1)
                        {
                            r.reason = "stand dropped: predicted chair_occupied != 1";
                        }
                        else if (AcceptedSitActionIndex < 0)
                        {
                            StandRejectedSpontaneous++;
                            r.reason = "stand dropped: spontaneous occupancy (no accepted sit)";
                        }
                        else
                        {
                            int delta = actionIndex - AcceptedSitActionIndex;
                            if (delta < StandMinStepsAfterSit)
                            {
                                StandRejectedSettling++;
                                r.reason = "stand dropped: sitting down transition (" + delta + "/" + StandMinStepsAfterSit + " steps since sit)";
                            }
                            else
                            {
                                a.stand = true;
                                Current = Phase.StandPending; PhaseSteps = 0; StandAccepted++;
                                LastOutcome = "stand accepted";
                            }
                        }
                    }
                    if (!a.stand && (fwd > 0f || turn != 0f || run)) r.reason = Append(r.reason, "move dropped: seated");
                    break;

                case Phase.StandPending:
                    if (raw.ePressed) r.reason = "E dropped: standing up";
                    if (fwd > 0f || turn != 0f || run) r.reason = Append(r.reason, "move dropped: standing up");
                    break;
            }
            r.action = a;
            return r;
        }

        /// <summary>Advances the phase from the predicted state that answered the step. Returns an outcome text or null.</summary>
        public string Observe(EpisodeFile.State s)
        {
            PhaseSteps++;
            int occ = s.chair_occupied;
            string outcome = null;
            switch (Current)
            {
                case Phase.Free:
                    if (occ == 1) { Current = Phase.Seated; PhaseSteps = 0; AcceptedSitActionIndex = -1; SpontaneousOccupancies++; outcome = "occupied without sit input"; }
                    break;
                case Phase.SitPending:
                    if (occ == 1) { Current = Phase.Seated; SitOccupied++; outcome = "sit occupied after " + PhaseSteps + " steps"; PhaseSteps = 0; }
                    else if (PhaseSteps >= SitTimeoutSteps) { Current = Phase.Free; AcceptedSitActionIndex = -1; SitFailed++; outcome = "sit FAILED: no occupancy in " + PhaseSteps + " steps"; PhaseSteps = 0; }
                    break;
                case Phase.Seated:
                    if (occ == 0) { Current = Phase.Free; AcceptedSitActionIndex = -1; OccupancyLostWithoutStand++; outcome = "occupancy lost without stand"; PhaseSteps = 0; }
                    break;
                case Phase.StandPending:
                    if (occ == 0 && _releaseStep < 0) { _releaseStep = PhaseSteps; StandReleased++; outcome = "stand released after " + PhaseSteps + " steps"; }
                    if (occ == 0 && PhaseSteps >= StandSettleSteps) { Current = Phase.Free; AcceptedSitActionIndex = -1; PhaseSteps = 0; _releaseStep = -1; }
                    else if (occ == 1 && PhaseSteps >= StandTimeoutSteps) { Current = Phase.Seated; StandFailed++; outcome = "stand FAILED: still occupied after " + PhaseSteps + " steps"; PhaseSteps = 0; _releaseStep = -1; }
                    break;
            }
            if (outcome != null) LastOutcome = outcome;
            return outcome;
        }
        int _releaseStep = -1;

        static string Append(string a, string b) { return string.IsNullOrEmpty(a) ? b : a + "; " + b; }
    }
}
