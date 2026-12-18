// LCWM P5-U2 — HUD for InteractiveScene: server link state, latency, key guide and sit availability.
using LCWM.Simulation;
using UnityEngine;
using UnityEngine.UI;

namespace LCWM.Interactive
{
    public class InteractiveHud : MonoBehaviour
    {
        Canvas _canvas;
        Text _status, _metrics, _keys, _sit;
        Image _statusBar, _sitBg;

        public static readonly Color Good = new Color(0.20f, 0.70f, 0.35f, 0.92f);
        public static readonly Color Warn = new Color(0.85f, 0.60f, 0.10f, 0.92f);
        public static readonly Color Bad = new Color(0.80f, 0.20f, 0.20f, 0.92f);
        public static readonly Color Neutral = new Color(0.06f, 0.08f, 0.12f, 0.82f);

        public void Build(Camera cam)
        {
            if (_canvas != null) return;
            var go = new GameObject("InteractiveHudCanvas");
            go.transform.SetParent(transform, false);
            _canvas = go.AddComponent<Canvas>();
            _canvas.renderMode = RenderMode.ScreenSpaceCamera;
            _canvas.worldCamera = cam;
            _canvas.planeDistance = 0.6f;
            _canvas.sortingOrder = 100;
            var scaler = go.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1280, 720);
            scaler.matchWidthOrHeight = 0.5f;

            _status = Panel(go.transform, "Status", new Vector2(0, 1), new Vector2(14, -12), new Vector2(510, 138), 16, out _statusBar);
            _metrics = Panel(go.transform, "Metrics", new Vector2(1, 1), new Vector2(-14, -12), new Vector2(360, 190), 15, out _);
            _keys = Panel(go.transform, "Keys", new Vector2(0, 0), new Vector2(14, 12), new Vector2(510, 132), 15, out _);
            _sit = Panel(go.transform, "Sit", new Vector2(1, 0), new Vector2(-14, 12), new Vector2(360, 96), 17, out _sitBg);
            _keys.text = "조작: W 전진(0.9)   A/D 회전(이동 중에만)   Shift 달리기\n"
                       + "E 착석/기립 (1회 입력)   R 초기화   B 경계 보정 토글(표시전용)   F12 캡처\n"
                       + "착석: 의자 앞 0.7 m, 60° 이내 · 기립: sit 후 53스텝 & 점유 1\n"
                       + "동작 중 E·이동 입력은 버림 (대기열 없음)";
        }

        static Text Panel(Transform parent, string name, Vector2 anchor, Vector2 pos, Vector2 size, int fontSize, out Image bg)
        {
            var p = new GameObject(name);
            p.transform.SetParent(parent, false);
            bg = p.AddComponent<Image>();
            bg.color = Neutral;
            var rt = p.GetComponent<RectTransform>();
            rt.anchorMin = anchor; rt.anchorMax = anchor; rt.pivot = anchor;
            rt.anchoredPosition = pos; rt.sizeDelta = size;
            var t = new GameObject("Text");
            t.transform.SetParent(p.transform, false);
            var text = t.AddComponent<Text>();
            text.font = SimulationHud.KoreanFont;
            text.fontSize = fontSize;
            text.color = Color.white;
            text.alignment = TextAnchor.UpperLeft;
            text.horizontalOverflow = HorizontalWrapMode.Wrap;
            text.verticalOverflow = VerticalWrapMode.Overflow;
            var trt = t.GetComponent<RectTransform>();
            trt.anchorMin = Vector2.zero; trt.anchorMax = Vector2.one;
            trt.offsetMin = new Vector2(10, 6); trt.offsetMax = new Vector2(-10, -6);
            return text;
        }

        public void SetStatus(string text, Color bar) { if (_status == null) return; _status.text = text; _statusBar.color = bar; }
        public void SetMetrics(string text) { if (_metrics != null) _metrics.text = text; }
        public void SetSit(string text, Color bg) { if (_sit == null) return; _sit.text = text; _sitBg.color = bg; }
    }
}
