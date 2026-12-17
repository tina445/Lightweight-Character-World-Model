// LCWM P1-T2b sandbox (temporary): plays the retargeted Mixamo states on the VRM and logs root/hips/normalizedTime.
// Not part of the teacher pipeline. Delete or keep after P1-T3 (see DEVELOPMENT_LOG).
using System.Collections;
using System.IO;
using UnityEngine;

namespace LCWM.Sandbox
{
    [RequireComponent(typeof(Animator))]
    public class RetargetPlaybackProbe : MonoBehaviour
    {
        public Camera captureCamera;
        public bool captureImages = true;

        Animator _anim;
        Transform _hips;
        string _captureDir;
        int _captureIndex;

        IEnumerator Start()
        {
            _anim = GetComponent<Animator>();
            _hips = _anim.GetBoneTransform(HumanBodyBones.Hips);
            _captureDir = Path.GetFullPath(Path.Combine(Application.dataPath, "..", "..", "results", "roundtrip", "p1t2b_sandbox"));
            if (captureImages) Directory.CreateDirectory(_captureDir);
            Debug.Log($"[LCWM-PROBE] start avatar={_anim.avatar?.name} isHuman={_anim.isHuman} applyRootMotion={_anim.applyRootMotion} humanScale={_anim.humanScale:F4} captureDir={_captureDir}");
            yield return null;

            yield return Segment("Idle", 1.5f);
            yield return Segment("Walk", 2.0f);
            yield return Segment("Run", 2.0f);
            yield return Segment("LeftTurn", 1.1667f);
            yield return Segment("RightTurn", 1.1667f);
            yield return Segment("Idle", 0.5f);
            yield return SegmentUntilDone("StandToSit", 1f, false);
            yield return Segment("SittingIdle", 1.5f);

            // Reverse playback check A: Play() without normalizedTime (default start).
            _anim.Play("StandUp", 0);
            yield return null;
            var a = _anim.GetCurrentAnimatorStateInfo(0);
            Debug.Log($"[LCWM-PROBE] StandUp via Play(state) default: first-frame normalizedTime={a.normalizedTime:F4} speed*mult={a.speed * a.speedMultiplier:F2}");
            yield return new WaitForSeconds(0.5f);
            a = _anim.GetCurrentAnimatorStateInfo(0);
            Debug.Log($"[LCWM-PROBE] StandUp via Play(state) default: after 0.5s normalizedTime={a.normalizedTime:F4} hipsY={_hips.position.y:F3}");

            yield return Segment("SittingIdle", 0.5f);
            // Reverse playback check B: Play(state, layer, 1f).
            yield return SegmentUntilDone("StandUp", -1f, true);
            yield return Segment("Idle", 1.0f);

            // Reverse playback check C: transition with offset (SittingIdle -> StandUp, trigger "Stand").
            yield return SegmentUntilDone("StandToSit", 1f, false);
            _anim.Play("SittingIdle", 0, 0f);
            yield return new WaitForSeconds(0.5f);
            _anim.SetTrigger("Stand");
            float t0 = Time.time;
            bool logged = false;
            while (Time.time - t0 < 3f)
            {
                var info = _anim.GetCurrentAnimatorStateInfo(0);
                var next = _anim.GetNextAnimatorStateInfo(0);
                if (!logged && _anim.IsInTransition(0) && next.IsName("StandUp"))
                {
                    Debug.Log($"[LCWM-PROBE] StandUp via transition(offset): next normalizedTime at transition start={next.normalizedTime:F4}");
                    logged = true;
                }
                if (info.IsName("StandUp") && !_anim.IsInTransition(0) && info.normalizedTime <= 0f) break;
                yield return null;
            }
            var end = _anim.GetCurrentAnimatorStateInfo(0);
            Debug.Log($"[LCWM-PROBE] StandUp via transition: end state StandUp={end.IsName("StandUp")} normalizedTime={end.normalizedTime:F4} hipsY={_hips.position.y:F3}");

            // Detailed reverse traces: hips height over time for each way of entering StandUp.
            yield return ReverseTrace("Play_nt0", () => _anim.Play("StandUp", 0, 0f));
            yield return ReverseTrace("Play_nt1", () => _anim.Play("StandUp", 0, 1f));
            yield return ReverseTrace("Trans_offset0", () => _anim.SetTrigger("Stand0"));
            yield return ReverseTrace("Trans_offset1", () => _anim.SetTrigger("Stand"));
            Debug.Log("[LCWM-PROBE] done");
        }

        IEnumerator ReverseTrace(string label, System.Action enter)
        {
            _anim.Play("StandToSit", 0, 0f);
            yield return new WaitForSeconds(2.4f);
            _anim.Play("SittingIdle", 0, 0f);
            yield return new WaitForSeconds(0.6f);
            Vector3 p0 = transform.position;
            enter();
            var sb = new System.Text.StringBuilder();
            float t0 = Time.time, next = 0f;
            while (Time.time - t0 < 2.8f)
            {
                yield return null;
                float t = Time.time - t0;
                if (t >= next)
                {
                    var i = _anim.GetCurrentAnimatorStateInfo(0);
                    string st = i.IsName("StandUp") ? "StandUp" : i.IsName("SittingIdle") ? "SitIdle" : "other";
                    sb.Append($" t={t:F2}:{st} nt={i.normalizedTime:F3} hipsY={_hips.position.y - transform.position.y:F3} dz={(transform.position - p0).z:F3};");
                    next += 0.2f;
                }
            }
            Debug.Log($"[LCWM-PROBE] REV {label}:{sb}");
            _anim.Play("Idle", 0, 0f);
            yield return new WaitForSeconds(0.3f);
        }

        IEnumerator Segment(string state, float seconds)
        {
            _anim.CrossFadeInFixedTime(state, 0.15f, 0);
            yield return Measure(state, seconds, null);
        }

        IEnumerator SegmentUntilDone(string state, float dir, bool startAtEnd)
        {
            if (startAtEnd) _anim.Play(state, 0, 1f); else _anim.Play(state, 0, 0f);
            yield return null;
            var first = _anim.GetCurrentAnimatorStateInfo(0);
            Debug.Log($"[LCWM-PROBE] {state} entry: normalizedTime={first.normalizedTime:F4} speed={first.speed * first.speedMultiplier:F2} startAtEnd={startAtEnd}");
            yield return Measure(state, 5f, () =>
            {
                var i = _anim.GetCurrentAnimatorStateInfo(0);
                return dir > 0 ? i.normalizedTime >= 1f : i.normalizedTime <= 0f;
            });
        }

        IEnumerator Measure(string state, float maxSeconds, System.Func<bool> done)
        {
            Vector3 p0 = transform.position;
            float yaw0 = transform.eulerAngles.y;
            float hipsMin = float.MaxValue, hipsMax = float.MinValue;
            float t0 = Time.time;
            bool captured = false;
            float footMinY = float.MaxValue;
            var lf = _anim.GetBoneTransform(HumanBodyBones.LeftFoot);
            var rf = _anim.GetBoneTransform(HumanBodyBones.RightFoot);
            while (Time.time - t0 < maxSeconds)
            {
                yield return null;
                float hy = _hips.position.y - transform.position.y;
                hipsMin = Mathf.Min(hipsMin, hy); hipsMax = Mathf.Max(hipsMax, hy);
                footMinY = Mathf.Min(footMinY, Mathf.Min(lf.position.y, rf.position.y));
                if (!captured && Time.time - t0 >= maxSeconds * 0.5f && done == null) { Capture(state); captured = true; }
                if (done != null && done()) break;
            }
            if (done != null) Capture(state);
            float dt = Time.time - t0;
            Vector3 d = transform.position - p0;
            var info = _anim.GetCurrentAnimatorStateInfo(0);
            Debug.Log($"[LCWM-PROBE] {state}: dt={dt:F3}s rootDelta=({d.x:F3},{d.y:F3},{d.z:F3}) horizSpeed={new Vector2(d.x, d.z).magnitude / Mathf.Max(dt, 1e-4f):F3}m/s " +
                      $"dYaw={Mathf.DeltaAngle(yaw0, transform.eulerAngles.y):F1}deg hipsY(rel root)=[{hipsMin:F3},{hipsMax:F3}] footMinY={footMinY:F3} rootY={transform.position.y:F3} " +
                      $"state={(info.IsName(state) ? state : "other")} normalizedTime={info.normalizedTime:F3}");
        }

        void Capture(string label)
        {
            if (!captureImages || captureCamera == null) return;
            // Follow the character.
            var target = transform.position + Vector3.up * 0.9f;
            captureCamera.transform.position = target + transform.right * 2.2f + transform.forward * 1.2f + Vector3.up * 0.3f;
            captureCamera.transform.LookAt(target);
            var rt = new RenderTexture(640, 480, 24);
            captureCamera.targetTexture = rt;
            captureCamera.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(640, 480, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, 640, 480), 0, 0);
            tex.Apply();
            captureCamera.targetTexture = null;
            RenderTexture.active = null;
            string file = Path.Combine(_captureDir, $"{_captureIndex++:D2}_{label}.png");
            File.WriteAllBytes(file, tex.EncodeToPNG());
            Destroy(tex);
            rt.Release();
            Destroy(rt);
            Debug.Log($"[LCWM-PROBE] captured {file}");
        }
    }
}
