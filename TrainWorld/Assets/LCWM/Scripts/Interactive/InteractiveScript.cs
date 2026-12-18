// LCWM P5-U2 — scripted ("auto") input source. It produces the same raw key values a person would (W = 0.9, A/D = -1/+1,
// Shift, E presses, R reset) and feeds them through the same InteractiveGate path as the keyboard. Only the reference
// path ("ref_path") replays the recorded train action values (e.g. moveForward 0.9095) instead of key values.
// The steering used to approach the chair reads the predicted state only and outputs key inputs; it moves nothing.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using LCWM.Simulation;
using UnityEngine;

namespace LCWM.Interactive
{
    public sealed class InteractiveScript
    {
        public const string RefEpisode = "data/raw/p2_cmu_v1/p2_cmu_v1_8288.json"; // train (8100-8339), server default context
        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        sealed class Cmd
        {
            public InteractiveGate.Raw raw;     // input for the next step
            public bool e;
            public Func<bool> until;            // wait: idle input until true (or timeout)
            public int maxSteps = int.MaxValue;
            public double maxSeconds = double.MaxValue;
            public Action run;                  // immediate action
            public string label;
        }

        readonly InteractiveDirector _d;
        IEnumerator<Cmd> _it;
        Cmd _cur;
        int _curSteps;
        double _curStart;
        bool _done;
        readonly List<string> _notes = new List<string>();
        public string ResultText => string.Join(" | ", _notes);

        InteractiveScript(InteractiveDirector d, IEnumerator<Cmd> it) { _d = d; _it = it; }

        public static InteractiveScript Create(string name, InteractiveDirector d)
        {
            var s = new InteractiveScript(d, null);
            IEnumerator<Cmd> it;
            switch (name)
            {
                case "full": it = s.Full(); break;
                case "ref_path": it = s.RefPath(); break;
                case "keys_sit": it = s.KeysSit(); break;
                case "keys_stand100": it = s.KeysStandAt(100); break;
                case "keys_stand101": it = s.KeysStandAt(101); break;
                case "keys_stand110": it = s.KeysStandAt(110); break;
                case "ref_nostand": it = s.RefStandAt(-1); break;
                case "ref_stand100": it = s.RefStandAt(100); break;
                case "ref_stand101": it = s.RefStandAt(101); break;
                case "ref_stand105": it = s.RefStandAt(105); break;
                case "ref_stand110": it = s.RefStandAt(110); break;
                case "sit_hold150": it = s.SitHold150(); break;
                case "drift_idle": it = s.DriftIdle(); break;
                case "drift_walk": it = s.DriftWalk(); break;
                case "bounds_wall_return": it = s.BoundsWallReturn(); break;
                case "bounds_table_hit": it = s.BoundsTableHit(); break;
                default: throw new ArgumentException("unknown script " + name);
            }
            s._it = it;
            return s;
        }

        void Note(string text) { _notes.Add(text); _d.Event("script", text); }

        // ---------------- driver ----------------
        public void Tick(ref InteractiveGate.Raw raw, ref bool ePress)
        {
            if (_done) return;
            for (int guard = 0; guard < 64; guard++)
            {
                if (_cur == null && !Advance()) return;
                if (_cur.run != null) { _cur.run(); _cur = null; continue; }
                if (_cur.until != null)
                {
                    bool timeout = _curSteps >= _cur.maxSteps || Time.realtimeSinceStartupAsDouble - _curStart >= _cur.maxSeconds;
                    if (_cur.until() || timeout)
                    {
                        if (timeout && !_cur.until()) Note("TIMEOUT waiting: " + _cur.label);
                        _cur = null; continue;
                    }
                }
                raw = _cur.raw;
                if (_cur.e && !_ePressedForCur) { ePress = true; _ePressedForCur = true; }
                return;
            }
        }
        bool _ePressedForCur;

        public void OnStepSent(InteractiveGate.Result g)
        {
            if (_cur == null) return;
            _curSteps++;
            if (_cur.until == null) _cur = null; // an input command lasts exactly one step
        }

        bool Advance()
        {
            if (!_it.MoveNext()) { _done = true; _d.Finish("script end"); return false; }
            _cur = _it.Current; _curSteps = 0; _curStart = Time.realtimeSinceStartupAsDouble; _ePressedForCur = false;
            return true;
        }

        // ---------------- building blocks ----------------
        static Cmd In(float fwd, float turn, bool run, bool e = false)
        {
            return new Cmd { raw = new InteractiveGate.Raw { moveForward = fwd, turn = turn, run = run }, e = e };
        }
        static Cmd Do(Action a) { return new Cmd { run = a }; }
        static Cmd Wait(string label, Func<bool> until, int maxSteps, double maxSeconds = 30)
        {
            return new Cmd { until = until, maxSteps = maxSteps, maxSeconds = maxSeconds, label = label };
        }
        IEnumerable<Cmd> Hold(int n, float fwd, float turn, bool run)
        {
            for (int i = 0; i < n; i++) yield return In(fwd, turn, run);
        }
        Cmd Shot(string label) { return Do(() => _d.Screenshot(label)); }
        Cmd AwaitReady(string label) { return Wait(label, () => _d.Ready, int.MaxValue, 20); }
        const float W = InteractiveGate.MoveForwardKey;

        /// <summary>Steers with W + A/D toward the chair front until the gate reports the sit as available.</summary>
        IEnumerable<Cmd> Approach(int maxSteps, Action<bool> done)
        {
            int steps = 0, stage = 0, stageSteps = 0, attempts = 1;
            float side = 0f;
            while (steps < maxSteps)
            {
                var s = _d.CurrentState;
                var r = new InteractiveGate.Result();
                _d.Gate.SitCheck(s, ref r);
                if (r.sitAvailable) { Note(string.Format(CI, "approach: sit available after {0} steps (attempt {1}, {2:F2} m, {3:F0} deg)", steps, attempts, r.sitDistance, r.sitAngle)); done(true); yield break; }
                _d.Gate.SitStart(out var target, out var targetYaw);
                var fwdSeat = Quaternion.Euler(0f, targetYaw, 0f) * Vector3.forward;
                var right = Quaternion.Euler(0f, targetYaw, 0f) * Vector3.right;
                var root = EpisodeFile.V(s.root_position); root.y = 0f;
                if (side == 0f) side = Vector3.Dot(root - target, right) >= 0f ? 1f : -1f;
                // stage 0: waypoint beside the sit start; stage 1: pursue a point beyond the target along the seated facing
                Vector3 goal = stage == 0 ? target + right * side * 1.3f + fwdSeat * 0.3f : target + fwdSeat * 0.8f;
                var to = goal - root;
                if (stage == 0 && to.magnitude < 0.4f) { stage = 1; stageSteps = 0; continue; }
                if (stage == 1 && (to.magnitude < 0.3f || stageSteps > 120)) { stage = 0; stageSteps = 0; attempts++; if (attempts > 6) break; continue; }
                float desired = Mathf.Atan2(to.x, to.z) * Mathf.Rad2Deg;
                float yaw = EpisodeFile.Q(s.root_rotation).normalized.eulerAngles.y;
                float err = Mathf.DeltaAngle(yaw, desired);
                float turn = Mathf.Abs(err) < 8f ? 0f : Mathf.Sign(err); // key-like: A or D or nothing
                yield return In(W, turn, false);
                steps++; stageSteps++;
            }
            Note("approach FAILED: sit not available within " + maxSteps + " steps");
            done(false);
        }

        IEnumerable<Cmd> SitStand(string tag, int seatedHold)
        {
            yield return In(0, 0, false, true); // E (sit)
            yield return In(0, 0, false, true); // E again while sitting down: must be dropped by the gate
            yield return Wait(tag + " seated", () => _d.Gate.Current == InteractiveGate.Phase.Seated || _d.Gate.Current == InteractiveGate.Phase.Free, 90);
            if (_d.Gate.Current != InteractiveGate.Phase.Seated) { Note(tag + ": sit did not reach occupancy"); yield break; }
            Note(tag + ": seated (" + _d.Gate.LastOutcome + ")");
            yield return Shot(tag + "_seated");
            foreach (var c in Hold(30, W, 1f, false)) yield return c; // W+D while seated: must be dropped
            foreach (var c in Hold(seatedHold, 0, 0, false)) yield return c;
            yield return In(0, 0, false, true); // E (stand)
            yield return Wait(tag + " stood", () => _d.Gate.Current == InteractiveGate.Phase.Free || _d.Gate.Current == InteractiveGate.Phase.Seated, 120);
            Note(tag + ": after stand phase " + _d.Gate.Current + " (" + _d.Gate.LastOutcome + ")");
            yield return Shot(tag + "_stood");
        }

        // ---------------- scripts ----------------
        IEnumerator<Cmd> Full()
        {
            yield return AwaitReady("first reset");
            yield return Shot("reset");
            foreach (var c in Hold(30, 0, 0, false)) yield return c;
            foreach (var c in Hold(90, W, 0, false)) yield return c;
            yield return Shot("walk");
            foreach (var c in Hold(45, 0, 0, false)) yield return c;
            yield return Shot("stop");
            foreach (var c in Hold(30, 0, -1f, false)) yield return c;  // A without W: turn must be dropped
            foreach (var c in Hold(60, W, -1f, false)) yield return c;
            yield return Shot("left");
            foreach (var c in Hold(60, W, 1f, false)) yield return c;
            yield return Shot("right");
            foreach (var c in Hold(60, W, 0, true)) yield return c;
            yield return Shot("run");
            foreach (var c in Hold(45, 0, 0, false)) yield return c;
            yield return In(0, 0, false, true); // E far from the chair: must be dropped
            bool ok = false;
            foreach (var c in Approach(900, v => ok = v)) yield return c;
            yield return Shot("approach");
            if (ok) foreach (var c in SitStand("sit1", 60)) yield return c;
            foreach (var c in Hold(30, 0, 0, false)) yield return c;
            yield return Do(() => _d.RequestReset("script R"));
            yield return AwaitReady("reset");
            foreach (var c in Hold(15, 0, 0, false)) yield return c;
            yield return Shot("after_reset");
            yield return Do(() => _d.DropConnection("script reconnect test"));
            yield return Wait("drop seen", () => !_d.Ready, int.MaxValue, 5);
            yield return AwaitReady("reconnect");
            foreach (var c in Hold(30, W, 0, false)) yield return c;
            yield return Shot("after_reconnect");
            foreach (var c in Hold(30, 0, 0, false)) yield return c;
        }

        IEnumerator<Cmd> RefPath()
        {
            var ep = JsonUtility.FromJson<EpisodeFile>(File.ReadAllText(SimulationEpisodeData.ResolvePath(RefEpisode)));
            Note("ref_path " + Path.GetFileName(RefEpisode) + " actions " + ep.actions.Length + " (seq k = a_(k+6))");
            yield return AwaitReady("first reset");
            yield return Shot("ref_reset");
            for (int k = 1; k + 6 < ep.actions.Length; k++)
            {
                var a = ep.actions[k + 6];
                yield return In(a.moveForward, a.turn, a.run != 0, a.sit != 0 || a.stand != 0);
                if (a.sit != 0) yield return Do(() => Note("ref sit at seq " + k));
                if (a.stand != 0) yield return Do(() => Note("ref stand at seq " + k));
                if (k == 47 || k == 120 || k == 190) yield return Shot("ref_seq" + k);
            }
            yield return Shot("ref_end");
        }

        IEnumerator<Cmd> KeysSit()
        {
            yield return AwaitReady("first reset");
            yield return Shot("keys_reset");
            foreach (var c in Hold(6, 0, 0, false)) yield return c;
            foreach (var c in Hold(21, W, 0, false)) yield return c;
            foreach (var c in Hold(20, W, 1f, false)) yield return c;
            var r = new InteractiveGate.Result();
            _d.Gate.SitCheck(_d.CurrentState, ref r);
            Note(string.Format(CI, "keys_sit: at seq 47 sit available={0} ({1:F2} m, {2:F0} deg)", r.sitAvailable, r.sitDistance, r.sitAngle));
            bool ok = r.sitAvailable;
            if (!ok) foreach (var c in Approach(600, v => ok = v)) yield return c;
            if (ok) foreach (var c in SitStand("keys", 79)) yield return c; // stand about seq 158 like the reference
            foreach (var c in Hold(30, 0, 0, false)) yield return c;
        }

        IEnumerator<Cmd> KeysStandAt(int standSeq)
        {
            string tag = standSeq > 0 ? "k" + standSeq : "knostand";
            yield return AwaitReady("first reset");
            yield return Shot(tag + "_reset");
            foreach (var c in Hold(6, 0, 0, false)) yield return c;
            foreach (var c in Hold(21, W, 0, false)) yield return c;
            foreach (var c in Hold(20, W, 1f, false)) yield return c;
            var r = new InteractiveGate.Result();
            _d.Gate.SitCheck(_d.CurrentState, ref r);
            Note(string.Format(CI, "{0}: seq {1} sit available={2} ({3:F2} m, {4:F0} deg)", tag, _d.CurrentSeq, r.sitAvailable, r.sitDistance, r.sitAngle));
            if (!r.sitAvailable) { Note(tag + ": sit not available at seq 47"); yield break; }
            yield return In(0, 0, false, true); // seq 48: E (sit)
            yield return Wait(tag + " seated", () => _d.Gate.Current == InteractiveGate.Phase.Seated || _d.Gate.Current == InteractiveGate.Phase.Free, 90);
            if (_d.Gate.Current != InteractiveGate.Phase.Seated) { Note(tag + ": sit did not reach occupancy"); yield break; }
            Note(tag + ": seated at seq " + _d.CurrentSeq + " (" + _d.Gate.LastOutcome + ")");
            yield return Shot(tag + "_seated");
            if (standSeq > 0)
            {
                while (_d.CurrentSeq < standSeq - 1) yield return In(0, 0, false, false);
                Note(string.Format(CI, "{0}: before E at seq {1} phase={2} occ={3} sitSeq={4}", tag, _d.CurrentSeq, _d.Gate.Current, _d.CurrentState != null ? _d.CurrentState.chair_occupied : -1, _d.Gate.AcceptedSitActionIndex));
                yield return In(0, 0, false, true); // seq == standSeq: single E impulse
            }
            while (_d.CurrentSeq < 200)
            {
                yield return In(0, 0, false, false);
                if (standSeq > 0 && _d.CurrentSeq == standSeq + 10) yield return Shot(tag + "_plus10");
                if (standSeq > 0 && _d.CurrentSeq == standSeq + 36) yield return Shot(tag + "_plus36");
            }
            yield return Shot(tag + "_end");
            Note(string.Format(CI, "{0}: end seq {1} phase={2} occ={3} outcome={4}", tag, _d.CurrentSeq, _d.Gate.Current, _d.CurrentState != null ? _d.CurrentState.chair_occupied : -1, _d.Gate.LastOutcome));
        }

        IEnumerator<Cmd> RefStandAt(int standSeq)
        {
            string tag = standSeq > 0 ? "r" + standSeq : "rnostand";
            var ep = JsonUtility.FromJson<EpisodeFile>(File.ReadAllText(SimulationEpisodeData.ResolvePath(RefEpisode)));
            Note(tag + " " + Path.GetFileName(RefEpisode) + (standSeq > 0 ? " (seq 1..48 ref, seq " + standSeq + " E)" : " (seq 1..48 ref, no stand control)"));
            yield return AwaitReady("first reset");
            yield return Shot(tag + "_reset");
            for (int k = 1; k <= 48 && k + 6 < ep.actions.Length; k++)
            {
                var a = ep.actions[k + 6];
                yield return In(a.moveForward, a.turn, a.run != 0, a.sit != 0 || a.stand != 0);
            }
            yield return Wait(tag + " seated", () => _d.Gate.Current == InteractiveGate.Phase.Seated || _d.Gate.Current == InteractiveGate.Phase.Free, 90);
            if (_d.Gate.Current != InteractiveGate.Phase.Seated) { Note(tag + ": sit did not reach occupancy"); yield break; }
            Note(tag + ": seated at seq " + _d.CurrentSeq + " (" + _d.Gate.LastOutcome + ")");
            yield return Shot(tag + "_seated");
            if (standSeq > 0)
            {
                while (_d.CurrentSeq < standSeq - 1) yield return In(0, 0, false, false);
                Note(string.Format(CI, "{0}: before E at seq {1} phase={2} occ={3} sitSeq={4}", tag, _d.CurrentSeq, _d.Gate.Current, _d.CurrentState != null ? _d.CurrentState.chair_occupied : -1, _d.Gate.AcceptedSitActionIndex));
                yield return In(0, 0, false, true); // seq == standSeq: single E impulse
            }
            while (_d.CurrentSeq < 200)
            {
                yield return In(0, 0, false, false);
                if (standSeq > 0 && _d.CurrentSeq == standSeq + 10) yield return Shot(tag + "_plus10");
                if (standSeq > 0 && _d.CurrentSeq == standSeq + 36) yield return Shot(tag + "_plus36");
                if (standSeq < 0 && _d.CurrentSeq == 135) yield return Shot(tag + "_seq135");
            }
            yield return Shot(tag + "_end");
            Note(string.Format(CI, "{0}: end seq {1} phase={2} occ={3} outcome={4}", tag, _d.CurrentSeq, _d.Gate.Current, _d.CurrentState != null ? _d.CurrentState.chair_occupied : -1, _d.Gate.LastOutcome));
        }

        IEnumerator<Cmd> SitHold150()
        {
            yield return AwaitReady("first reset");
            yield return Shot("hold_reset");
            foreach (var c in Hold(6, 0, 0, false)) yield return c;
            foreach (var c in Hold(21, W, 0, false)) yield return c;
            foreach (var c in Hold(20, W, 1f, false)) yield return c;
            var r = new InteractiveGate.Result();
            _d.Gate.SitCheck(_d.CurrentState, ref r);
            Note(string.Format(CI, "sit_hold150: at seq 47 sit available={0} ({1:F2} m, {2:F0} deg)", r.sitAvailable, r.sitDistance, r.sitAngle));
            bool ok = r.sitAvailable;
            if (!ok) foreach (var c in Approach(600, v => ok = v)) yield return c;
            if (!ok) { Note("sit_hold150: approach failed"); yield break; }
            yield return In(0, 0, false, true); // E (sit)
            yield return Wait("sit_hold150 seated", () => _d.Gate.Current == InteractiveGate.Phase.Seated || _d.Gate.Current == InteractiveGate.Phase.Free, 90);
            if (_d.Gate.Current != InteractiveGate.Phase.Seated) { Note("sit_hold150: sit did not reach occupancy"); yield break; }
            Note("sit_hold150: seated (" + _d.Gate.LastOutcome + "), starting 150-step zero-input hold");
            yield return Shot("hold_0");
            for (int k = 1; k <= 150; k++)
            {
                yield return In(0, 0, false, false);
                if (k == 50 || k == 100 || k == 150) yield return Shot("hold_" + k);
            }
            var phaseBeforeE = _d.Gate.Current;
            var occBeforeE = _d.CurrentState != null ? _d.CurrentState.chair_occupied : -1;
            Note(string.Format(CI, "sit_hold150: after 150 idle steps phase={0} occ={1}; pressing E now", phaseBeforeE, occBeforeE));
            yield return In(0, 0, false, true); // E after 150-step hold: test whether early release turns E into re-sit or drop
            foreach (var c in Hold(45, 0, 0, false)) yield return c;
            yield return Shot("hold_after_e");
            Note(string.Format(CI, "sit_hold150: end phase={0} occ={1} outcome={2}", _d.Gate.Current, _d.CurrentState != null ? _d.CurrentState.chair_occupied : -1, _d.Gate.LastOutcome));
        }

        IEnumerator<Cmd> DriftIdle()
        {
            yield return AwaitReady("first reset");
            yield return Shot("idle_0s");
            for (int i = 1; i <= 3; i++)
            {
                foreach (var c in Hold(300, 0, 0, false)) yield return c;
                yield return Shot("idle_" + (i * 10) + "s");
            }
        }

        IEnumerator<Cmd> DriftWalk()
        {
            yield return AwaitReady("first reset");
            for (int loop = 0; loop < 8; loop++)
            {
                foreach (var c in Hold(90, W, 0, false)) yield return c;
                foreach (var c in Hold(45, W, 1f, false)) yield return c;
                foreach (var c in Hold(45, W, 0, true)) yield return c;
                foreach (var c in Hold(45, W, -1f, false)) yield return c;
                if (loop % 2 == 1) yield return Shot("walk_loop" + loop);
            }
            foreach (var c in Hold(90, 0, 0, false)) yield return c;
            yield return Shot("walk_end");
        }

        IEnumerator<Cmd> BoundsWallReturn()
        {
            yield return AwaitReady("first reset");
            yield return Shot("bwr_reset");
            // 1. Run toward north wall / decor (continuous swept clamping)
            foreach (var c in Hold(90, W, 0, true)) yield return c;
            Note(string.Format(CI, "bwr_wall: seq {0} div={1:F3} m hit={2}", _d.CurrentSeq, _d.Bounds.LastCumDivergenceM, _d.Bounds.LastHitObstacle));
            yield return Shot("bwr_wall");
            // 2. Turn around ~180 deg and walk back into the room (return behavior + accumulated offset)
            foreach (var c in Hold(65, W, 1f, false)) yield return c;
            foreach (var c in Hold(60, W, 0, false)) yield return c;
            Note(string.Format(CI, "bwr_return: seq {0} div={1:F3} m maxDiv={2:F3} m chairMis={3:F3} m", _d.CurrentSeq, _d.Bounds.LastCumDivergenceM, _d.Bounds.MaxCumDivergenceM, _d.Bounds.MaxChairMismatchM));
            yield return Shot("bwr_return");
            // 3. Toggle bounds OFF -> verify immediate snap back to raw model pose (0 m divergence)
            yield return Do(() => _d.SetRoomBounds(false, "script B off"));
            foreach (var c in Hold(10, 0, 0, false)) yield return c;
            Note(string.Format(CI, "bwr_off: seq {0} div={1:F4} m", _d.CurrentSeq, _d.Bounds.LastCumDivergenceM));
            yield return Shot("bwr_off");
            // 4. Toggle bounds ON + R reset -> verify offset clears to 0 m and clean motion resumes
            yield return Do(() => _d.SetRoomBounds(true, "script B on"));
            yield return Do(() => _d.RequestReset("script R"));
            yield return AwaitReady("after R reset");
            foreach (var c in Hold(20, W, 0, false)) yield return c;
            Note(string.Format(CI, "bwr_after_reset: seq {0} div={1:F4} m", _d.CurrentSeq, _d.Bounds.LastCumDivergenceM));
            yield return Shot("bwr_after_reset");
        }

        IEnumerator<Cmd> BoundsTableHit()
        {
            yield return AwaitReady("first reset");
            yield return Shot("btbl_reset");
            // Turn right toward the P2 Table in seed 8288 and walk straight into it, then turn back
            foreach (var c in Hold(28, W, 1f, false)) yield return c;
            foreach (var c in Hold(65, W, 0, false)) yield return c;
            Note(string.Format(CI, "btbl_hit: seq {0} div={1:F3} m hit={2} clamped={3}", _d.CurrentSeq, _d.Bounds.LastCumDivergenceM, _d.Bounds.LastHitObstacle, _d.Bounds.ClampedSteps));
            yield return Shot("btbl_hit");
            foreach (var c in Hold(55, W, -1f, false)) yield return c;
            foreach (var c in Hold(30, W, 0, false)) yield return c;
            Note(string.Format(CI, "btbl_back: seq {0} div={1:F3} m maxDiv={2:F3} m", _d.CurrentSeq, _d.Bounds.LastCumDivergenceM, _d.Bounds.MaxCumDivergenceM));
            yield return Shot("btbl_back");
        }
    }
}
