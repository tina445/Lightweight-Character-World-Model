using System;
using System.Collections.Generic;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace LCWM
{
    /// <summary>
    /// Runs one recorded episode in Play mode at a fixed 30 Hz step (Time.captureDeltaTime = 1/30, so every rendered
    /// frame is exactly one step regardless of wall-clock speed).
    /// Source = Script: plays the authored segment list. Source = Keyboard: W forward, A/D turn, Shift run, Space sit,
    /// E stand, Enter stops (manual recording by a person).
    /// </summary>
    [DefaultExecutionOrder(-100)]
    public class EpisodeRunner : MonoBehaviour
    {
        public enum Source { Script, Keyboard }

        [Serializable]
        public struct Segment
        {
            public int steps;
            public ActionData action;
            [Tooltip("sit/stand are sent only on the first step of the segment (impulse).")]
            public bool impulseOnFirstStepOnly;
        }

        public TeacherController teacher;
        public StateRecorder recorder;
        public Transform chairRoot;
        public Source source = Source.Script;
        public string episodeId = "";
        public string generatorType = "manual";
        public string generatorNote = "authored action script";
        public Vector3 startPosition;
        public float startYaw;
        public Vector3 chairPosition;
        public float chairYaw;
        public bool autoStart = true;
        public int maxSteps = 1800;
        public List<Segment> segments = new List<Segment>();

        public bool Finished { get; private set; }
        public string SavedPath { get; private set; }

        readonly List<ActionData> _plan = new List<ActionData>();
        int _step = -1;
        bool _running;

        void Start()
        {
            if (autoStart) StartEpisode();
        }

        public void StartEpisode()
        {
            Time.captureDeltaTime = 1f / 30f;
            _plan.Clear();
            foreach (var s in segments)
                for (int i = 0; i < s.steps; i++)
                {
                    var a = s.action;
                    if (s.impulseOnFirstStepOnly && i > 0) { a.sit = false; a.stand = false; }
                    _plan.Add(a);
                }
            teacher.ResetEpisode(startPosition, startYaw, chairRoot, chairPosition, chairYaw);
            if (string.IsNullOrEmpty(episodeId)) episodeId = "ep_" + DateTime.Now.ToString("yyyyMMdd_HHmmss");
            recorder.Begin(episodeId, generatorType, generatorNote);
            _step = -1; // this frame produces states[0]
            _running = true;
            Finished = false;
        }

        void Update()
        {
            if (!_running) return;
            if (_step >= 0)
            {
                bool stop = source == Source.Script ? _step >= _plan.Count : _step >= maxSteps || KeyStop();
                if (stop) { Finish(); return; }
                teacher.Apply(source == Source.Script ? _plan[_step] : ReadKeyboard());
            }
            _step++;
        }

        void Finish()
        {
            _running = false;
            SavedPath = recorder.End(ActionSemantics.Json(teacher));
            Finished = true;
            Debug.Log("[LCWM-REC] saved " + SavedPath + " states=" + recorder.StateCount);
        }

        bool KeyStop()
        {
#if ENABLE_INPUT_SYSTEM
            return Keyboard.current != null && Keyboard.current.enterKey.wasPressedThisFrame;
#else
            return false;
#endif
        }

        ActionData ReadKeyboard()
        {
            var a = new ActionData();
#if ENABLE_INPUT_SYSTEM
            var k = Keyboard.current;
            if (k == null) return a;
            a.moveForward = k.wKey.isPressed ? 1f : 0f;
            a.turn = (k.dKey.isPressed ? 1f : 0f) - (k.aKey.isPressed ? 1f : 0f);
            a.run = k.leftShiftKey.isPressed;
            a.sit = k.spaceKey.wasPressedThisFrame;
            a.stand = k.eKey.wasPressedThisFrame;
#endif
            return a;
        }
    }

    /// <summary>meta.action_semantics written with every episode (values measured in P1-C1, see state_contract.md).</summary>
    public static class ActionSemantics
    {
        public static string Json(TeacherController t)
        {
            var ci = System.Globalization.CultureInfo.InvariantCulture;
            return string.Format(ci,
                "{{\"sit\": \"impulse\", \"stand\": \"impulse\", \"actions_recorded\": \"accepted\", \"raw_action\": \"debug.raw_action\", " +
                "\"move_forward_range\": [0, 1], \"turn_range\": [-1, 1], \"run\": \"binary\", " +
                "\"turn_rate_deg_s\": {{\"walk\": {0}, \"run\": {1}}}, \"speed_blend\": {{\"walk\": {2}, \"run\": {3}, \"damp_s\": {4}}}, " +
                "\"sit_accept\": {{\"max_distance_m\": {5}, \"max_angle_deg\": {6}, \"align_steps\": {7}}}, " +
                "\"chair_occupied\": {{\"from_sitting_down_s\": {8}, \"until_standing_up_s\": {9}}}, " +
                "\"cross_fade_s\": {{\"sit\": {10}, \"stand\": {11}}}}}",
                t.turnRateWalk, t.turnRateRun, t.walkBlend, t.runBlend, t.speedDamp, t.sitMaxDistance, t.sitMaxAngle, t.sitAlignSteps,
                t.occupyFromSittingDown, t.releaseInStandingUp, t.sitCrossFade, t.standCrossFade);
        }
    }
}
