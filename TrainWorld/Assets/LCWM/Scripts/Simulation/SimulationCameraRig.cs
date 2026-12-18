using UnityEngine;

namespace LCWM.Simulation
{
    /// <summary>
    /// Free-viewpoint orbit camera and deterministic framing helper for SimulationScene.
    /// Keeps the camera inside the P2 indoor room (+/- 5.4 m X/Z, ceiling 3.4 m).
    /// </summary>
    public class SimulationCameraRig : MonoBehaviour
    {
        public Camera targetCamera;
        public Vector3 pivot = new Vector3(0f, 0.95f, 0f);
        public float distance = 3.4f;
        public float yawDeg = 35f;
        public float pitchDeg = 18f;
        public float fov = 50f;

        void Awake()
        {
            if (targetCamera == null) targetCamera = GetComponent<Camera>();
            if (targetCamera == null) targetCamera = Camera.main;
        }

        public void Apply()
        {
            if (targetCamera == null) targetCamera = GetComponent<Camera>();
            if (targetCamera == null) return;

            pitchDeg = Mathf.Clamp(pitchDeg, 4f, 82f);
            distance = Mathf.Clamp(distance, 1.2f, 9.0f);
            Quaternion rot = Quaternion.Euler(pitchDeg, yawDeg, 0f);
            Vector3 desired = pivot - rot * Vector3.forward * distance;

            // Clamp softly inside the indoor studio walls so camera never clips outside the room
            desired.x = Mathf.Clamp(desired.x, -5.2f, 5.1f);
            desired.z = Mathf.Clamp(desired.z, -5.2f, 5.2f);
            desired.y = Mathf.Clamp(desired.y, 0.35f, 3.35f);

            targetCamera.transform.position = desired;
            targetCamera.transform.LookAt(pivot);
            targetCamera.fieldOfView = fov;
        }

        /// <summary>Frames a set of world points with room-safe camera placement.</summary>
        public void FramePoints(Vector3[] points, float yawOverrideDeg, float pitchOverrideDeg, float minDist = 2.6f, float marginScale = 1.45f, float lookHeight = 0.85f)
        {
            if (points == null || points.Length == 0) return;
            var b = new Bounds(points[0], Vector3.zero);
            for (int i = 1; i < points.Length; i++) b.Encapsulate(points[i]);

            pivot = new Vector3(b.center.x, lookHeight, b.center.z);
            float radius = Mathf.Max(b.extents.x, b.extents.z, 0.55f);
            float halfFovRad = Mathf.Deg2Rad * (fov * 0.5f);
            float needed = (radius * marginScale) / Mathf.Tan(halfFovRad) + 0.9f;

            yawDeg = yawOverrideDeg;
            pitchDeg = pitchOverrideDeg;
            distance = Mathf.Clamp(Mathf.Max(minDist, needed), 2.2f, 6.8f);
            Apply();
        }

        void LateUpdate()
        {
            if (!Application.isPlaying) return;
#if ENABLE_INPUT_SYSTEM
            var m = UnityEngine.InputSystem.Mouse.current;
            if (m != null)
            {
                if (m.rightButton.isPressed)
                {
                    var d = m.delta.ReadValue();
                    yawDeg += d.x * 0.25f;
                    pitchDeg -= d.y * 0.25f;
                    Apply();
                }
                float scroll = m.scroll.ReadValue().y;
                if (Mathf.Abs(scroll) > 0.01f)
                {
                    distance -= scroll * 0.002f;
                    Apply();
                }
            }
#endif
        }
    }
}
