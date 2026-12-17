using System.IO;
using UnityEngine;

namespace LCWM
{
    /// <summary>
    /// Plays an episode JSON at its sample rate on a VRMPoseRenderer (no Animator Controller).
    /// Keys (Play mode, minimal UI): Space pause/resume, Left/Right one frame, Home first frame.
    /// </summary>
    public class SequencePlayer : MonoBehaviour
    {
        public VRMPoseRenderer poseRenderer;
        [Tooltip("Path relative to the repository root, e.g. data/raw/ep_xxx.json")]
        public string episodePath = "";
        public bool playOnStart = true;
        public bool loop = true;

        public EpisodeFile Episode { get; private set; }
        public int Frame { get; private set; }
        public bool Paused { get; set; }
        float _acc;

        void Start()
        {
            if (!string.IsNullOrEmpty(episodePath)) Load(episodePath);
            Paused = !playOnStart;
        }

        public void Load(string relativeOrAbsolute)
        {
            var p = Path.IsPathRooted(relativeOrAbsolute) ? relativeOrAbsolute
                : Path.GetFullPath(Path.Combine(Application.dataPath, "../..", relativeOrAbsolute));
            Episode = EpisodeFile.Load(p);
            Seek(0);
        }

        public void Seek(int frame)
        {
            if (Episode == null || Episode.states.Length == 0) return;
            Frame = Mathf.Clamp(frame, 0, Episode.states.Length - 1);
            poseRenderer.Show(Episode.states[Frame]);
        }

        void Update()
        {
            if (Episode == null) return;
#if ENABLE_INPUT_SYSTEM
            var k = UnityEngine.InputSystem.Keyboard.current;
            if (k != null)
            {
                if (k.spaceKey.wasPressedThisFrame) Paused = !Paused;
                if (k.rightArrowKey.wasPressedThisFrame) { Paused = true; Seek(Frame + 1); }
                if (k.leftArrowKey.wasPressedThisFrame) { Paused = true; Seek(Frame - 1); }
                if (k.homeKey.wasPressedThisFrame) Seek(0);
            }
#endif
            if (Paused) return;
            float dt = 1f / Mathf.Max(1, Episode.meta.sample_rate_hz);
            _acc += Time.deltaTime;
            while (_acc >= dt)
            {
                _acc -= dt;
                int next = Frame + 1;
                if (next >= Episode.states.Length) { if (!loop) { Paused = true; return; } next = 0; }
                Seek(next);
            }
        }
    }
}
