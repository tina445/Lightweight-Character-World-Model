using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace LCWM.Simulation
{
    /// <summary>
    /// Minimal research HUD + world-space labels for SimulationScene.
    /// Uses ScreenSpaceCamera Canvas (and WorldSpace Canvases) with Windows Malgun Gothic OS font
    /// so Korean labels ("모델 예측", "Teacher GT") render reliably in both Play mode and Camera.Render() captures.
    /// </summary>
    public class SimulationHud : MonoBehaviour
    {
        public Canvas screenCanvas;
        public Text titleText;
        public Text subtitleText;
        public Text detailText;
        public Image accentBar;

        static Font _koreanFont;
        readonly List<GameObject> _worldBadges = new List<GameObject>();

        public static Font KoreanFont
        {
            get
            {
                if (_koreanFont != null) return _koreanFont;
                try
                {
                    _koreanFont = Font.CreateDynamicFontFromOSFont(
                        new[] { "Malgun Gothic Bold", "Malgun Gothic", "Gulim", "Arial" }, 24);
                }
                catch
                {
                    _koreanFont = null;
                }
                if (_koreanFont == null)
                    _koreanFont = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
                return _koreanFont;
            }
        }

        public void EnsureBuilt(Camera cam)
        {
            if (screenCanvas != null && titleText != null && subtitleText != null && detailText != null)
            {
                screenCanvas.worldCamera = cam;
                if (titleText.font == null) titleText.font = KoreanFont;
                if (subtitleText.font == null) subtitleText.font = KoreanFont;
                if (detailText.font == null) detailText.font = KoreanFont;
                return;
            }

            // Clean old children if rebuilding
            for (int i = transform.childCount - 1; i >= 0; i--)
                DestroyImmediate(transform.GetChild(i).gameObject);

            var canvasGo = new GameObject("SimHudCanvas");
            canvasGo.transform.SetParent(transform, false);
            screenCanvas = canvasGo.AddComponent<Canvas>();
            screenCanvas.renderMode = RenderMode.ScreenSpaceCamera;
            screenCanvas.worldCamera = cam;
            screenCanvas.planeDistance = 0.6f;
            screenCanvas.sortingOrder = 100;

            var scaler = canvasGo.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1280, 720);
            scaler.matchWidthOrHeight = 0.5f;

            // Top-left header card
            var panelGo = new GameObject("HeaderPanel");
            panelGo.transform.SetParent(canvasGo.transform, false);
            var panelImg = panelGo.AddComponent<Image>();
            panelImg.color = new Color(0.06f, 0.08f, 0.12f, 0.84f);
            var prt = panelGo.GetComponent<RectTransform>();
            prt.anchorMin = new Vector2(0f, 1f);
            prt.anchorMax = new Vector2(0f, 1f);
            prt.pivot = new Vector2(0f, 1f);
            prt.anchoredPosition = new Vector2(18f, -14f);
            prt.sizeDelta = new Vector2(900f, 110f);

            // Left color accent bar
            var barGo = new GameObject("AccentBar");
            barGo.transform.SetParent(panelGo.transform, false);
            accentBar = barGo.AddComponent<Image>();
            accentBar.color = new Color(0.95f, 0.45f, 0.18f, 1f);
            var brt = barGo.GetComponent<RectTransform>();
            brt.anchorMin = new Vector2(0f, 0f);
            brt.anchorMax = new Vector2(0f, 1f);
            brt.pivot = new Vector2(0f, 0.5f);
            brt.anchoredPosition = Vector2.zero;
            brt.sizeDelta = new Vector2(7f, 0f);

            titleText = CreateText(panelGo.transform, "Title", 21, FontStyle.Bold, Color.white,
                new Vector2(20f, -10f), new Vector2(868f, 30f));
            subtitleText = CreateText(panelGo.transform, "Subtitle", 15, FontStyle.Normal, new Color(0.84f, 0.90f, 0.96f, 1f),
                new Vector2(20f, -44f), new Vector2(868f, 24f));
            detailText = CreateText(panelGo.transform, "Detail", 14, FontStyle.Normal, new Color(0.96f, 0.90f, 0.76f, 1f),
                new Vector2(20f, -72f), new Vector2(868f, 28f));
        }

        static Text CreateText(Transform parent, string name, int size, FontStyle style, Color color, Vector2 pos, Vector2 sizeDelta)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            var t = go.AddComponent<Text>();
            t.font = KoreanFont;
            t.fontSize = size;
            t.fontStyle = style;
            t.color = color;
            t.alignment = TextAnchor.UpperLeft;
            t.horizontalOverflow = HorizontalWrapMode.Overflow;
            t.verticalOverflow = VerticalWrapMode.Overflow;
            t.supportRichText = true;
            var rt = go.GetComponent<RectTransform>();
            rt.anchorMin = new Vector2(0f, 1f);
            rt.anchorMax = new Vector2(0f, 1f);
            rt.pivot = new Vector2(0f, 1f);
            rt.anchoredPosition = pos;
            rt.sizeDelta = sizeDelta;
            return t;
        }

        public void SetHeader(string title, string subtitle, string detail, Color accent)
        {
            if (titleText != null) titleText.text = title ?? "";
            if (subtitleText != null) subtitleText.text = subtitle ?? "";
            if (detailText != null) detailText.text = detail ?? "";
            if (accentBar != null) accentBar.color = accent;
        }

        public void ClearWorldBadges()
        {
            foreach (var b in _worldBadges)
                if (b != null) DestroyImmediate(b);
            _worldBadges.Clear();
        }

        public GameObject CreateWorldBadge(string label, Vector3 worldPos, Color bgColor, Camera cam, float scale = 0.0024f)
        {
            var go = new GameObject("Badge_" + label);
            go.transform.SetParent(transform, false);
            go.transform.position = worldPos;

            var c = go.AddComponent<Canvas>();
            c.renderMode = RenderMode.WorldSpace;
            c.worldCamera = cam;
            c.sortingOrder = 50;

            var rt = go.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(280f, 44f);
            go.transform.localScale = Vector3.one * scale;

            var bg = new GameObject("Bg");
            bg.transform.SetParent(go.transform, false);
            var img = bg.AddComponent<Image>();
            img.color = new Color(bgColor.r, bgColor.g, bgColor.b, 0.88f);
            var brt = bg.GetComponent<RectTransform>();
            brt.anchorMin = Vector2.zero;
            brt.anchorMax = Vector2.one;
            brt.offsetMin = Vector2.zero;
            brt.offsetMax = Vector2.zero;

            var txtGo = new GameObject("Label");
            txtGo.transform.SetParent(bg.transform, false);
            var txt = txtGo.AddComponent<Text>();
            txt.font = KoreanFont;
            txt.fontSize = 22;
            txt.fontStyle = FontStyle.Bold;
            txt.color = Color.white;
            txt.alignment = TextAnchor.MiddleCenter;
            txt.horizontalOverflow = HorizontalWrapMode.Overflow;
            txt.text = label;
            var trt = txtGo.GetComponent<RectTransform>();
            trt.anchorMin = Vector2.zero;
            trt.anchorMax = Vector2.one;
            trt.offsetMin = new Vector2(8f, 2f);
            trt.offsetMax = new Vector2(-8f, -2f);

            FaceCamera(go.transform, cam);
            _worldBadges.Add(go);
            return go;
        }

        public void UpdateWorldBadge(GameObject badge, Vector3 worldPos, Camera cam)
        {
            if (badge == null) return;
            badge.transform.position = worldPos;
            FaceCamera(badge.transform, cam);
        }

        public void BillboardAll(Camera cam)
        {
            if (cam == null) return;
            foreach (var b in _worldBadges)
                if (b != null) FaceCamera(b.transform, cam);
        }

        static void FaceCamera(Transform t, Camera cam)
        {
            if (cam == null) return;
            t.rotation = Quaternion.LookRotation(t.position - cam.transform.position, Vector3.up);
        }
    }
}
