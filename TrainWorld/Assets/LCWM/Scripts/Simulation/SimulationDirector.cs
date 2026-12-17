using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

namespace LCWM.Simulation
{
    /// <summary>
    /// Controls SimulationScene modes: Playback, Comparison (Overlay / SideBySide), and Imagination.
    /// Completely independent of TeacherController, Teacher Animator Controller, and movement rules:
    /// all poses are applied exclusively via VRMPoseRenderer (HumanoidPoseAdapter / SetHumanPose).
    /// </summary>
    public class SimulationDirector : MonoBehaviour
    {
        public enum SimMode { Playback, Comparison, Imagination }
        public enum ComparisonStyle { Overlay, SideBySide }

        [Header("Mode")]
        public SimMode mode = SimMode.Playback;
        public ComparisonStyle comparisonStyle = ComparisonStyle.Overlay;
        public float sideBySideOffset = 1.35f;
        public int contextLength = 8;
        public int[] imaginationMarkerOffsets = { 15, 30, 60 }; // +0.5s, +1.0s, +2.0s at 30 Hz

        [Header("Scene References (Animator-Controller-Free)")]
        public VRMPoseRenderer predictionRenderer;
        public SequencePlayer sequencePlayer;
        public VRMPoseRenderer groundTruthRenderer;
        public Transform chairRoot;
        public Transform sitAnchor;
        public Transform tableRoot;
        public Transform[] decorRoots;
        public SimulationCameraRig cameraRig;
        public SimulationHud hud;

        [Header("JSON Paths (Relative to Repo Root or Absolute)")]
        public string playbackJsonPath = "";
        public string comparisonGtPath = "";
        public string comparisonPredPath = "";
        public string[] imaginationBranchPaths = Array.Empty<string>();
        public string[] imaginationBranchLabels = Array.Empty<string>();
        public bool autoLoadOnStart = false;
        public bool playOnStart = false;
        public bool loopPlayback = true;

        // Visual palette
        public static readonly Color ColorGt = new Color(0.16f, 0.56f, 0.96f, 1f);
        public static readonly Color ColorPredC = new Color(0.96f, 0.44f, 0.14f, 1f);
        public static readonly Color ColorPredB = new Color(0.86f, 0.24f, 0.52f, 1f);
        public static readonly Color[] BranchColors =
        {
            new Color(0.55f, 0.62f, 0.72f, 1f), // Stop / Idle (slate)
            new Color(0.18f, 0.76f, 0.42f, 1f), // Walk (green)
            new Color(0.96f, 0.36f, 0.16f, 1f), // Run (orange-red)
            new Color(0.20f, 0.62f, 0.98f, 1f), // Turn Left (blue)
            new Color(0.74f, 0.36f, 0.96f, 1f), // Turn Right (purple)
            new Color(0.95f, 0.76f, 0.16f, 1f), // Sit (gold)
        };

        public SimulationEpisodeData PrimaryData { get; private set; }
        public SimulationEpisodeData GroundTruthData { get; private set; }
        public int CurrentFrame { get; private set; }
        public bool IsPlaying { get; set; }

        Transform _dynamicRoot;
        GameObject _predBadge;
        GameObject _gtBadge;
        GameObject _sideChairCopy;
        LineRenderer _predRing;
        LineRenderer _gtRing;
        string _displayModelOverride;
        float _acc;
        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        Transform DynamicRoot
        {
            get
            {
                if (_dynamicRoot == null)
                {
                    var existing = transform.Find("DynamicVisuals");
                    if (existing != null) _dynamicRoot = existing;
                    else
                    {
                        var go = new GameObject("DynamicVisuals");
                        go.transform.SetParent(transform, false);
                        _dynamicRoot = go.transform;
                    }
                }
                return _dynamicRoot;
            }
        }

        void Start()
        {
            EnsureNoAnimators();
            if (hud != null) hud.EnsureBuilt(cameraRig != null ? cameraRig.targetCamera : Camera.main);
            if (!autoLoadOnStart) return;

            if (mode == SimMode.Playback && !string.IsNullOrEmpty(playbackJsonPath))
            {
                SetupPlayback(playbackJsonPath);
                if (cameraRig != null && PrimaryData != null && PrimaryData.FrameCount > 0)
                    cameraRig.FramePoints(CollectRootPositions(PrimaryData.Episode), 36f, 22f, 3.2f, 1.55f, 1.05f);
            }
            else if (mode == SimMode.Comparison && !string.IsNullOrEmpty(comparisonGtPath) && !string.IsNullOrEmpty(comparisonPredPath))
            {
                SetupComparison(comparisonGtPath, comparisonPredPath, comparisonStyle, null, contextLength);
                if (cameraRig != null && GroundTruthData != null && GroundTruthData.FrameCount > 0)
                    cameraRig.FramePoints(CollectRootPositions(GroundTruthData.Episode), 34f, 20f, 3.3f, 1.75f, 1.05f);
            }
            else if (mode == SimMode.Imagination && imaginationBranchPaths != null && imaginationBranchPaths.Length > 0)
                SetupImagination(imaginationBranchPaths, imaginationBranchLabels, null, contextLength, imaginationMarkerOffsets);

            IsPlaying = playOnStart;
        }

        public bool EnsureNoAnimators()
        {
            bool ok = true;
            if (predictionRenderer != null)
                ok &= SimulationVrmVisual.EnforceNoAnimatorController(predictionRenderer.gameObject, out _);
            if (groundTruthRenderer != null)
                ok &= SimulationVrmVisual.EnforceNoAnimatorController(groundTruthRenderer.gameObject, out _);
            if (sequencePlayer != null) sequencePlayer.enabled = false; // driven deterministically by SimulationDirector or SequencePlayer
            return ok;
        }

        public void ClearDynamicVisuals()
        {
            var dr = DynamicRoot;
            for (int i = dr.childCount - 1; i >= 0; i--)
                DestroyImmediate(dr.GetChild(i).gameObject);
            _sideChairCopy = null;
            _predRing = null;
            _gtRing = null;
            _predBadge = null;
            _gtBadge = null;
            if (hud != null) hud.ClearWorldBadges();
        }

        public void ApplyEnvironment(SimulationEpisodeData ep)
        {
            if (ep == null) return;

            // Optional room decor/table from P2 manifest when source episode matches
            bool matchedManifest = P2ManifestLookup.TryGetLayout(ep.SourceEpisodeId, out var layout);
            if (matchedManifest && layout != null)
            {
                if (tableRoot != null)
                {
                    tableRoot.gameObject.SetActive(true);
                    tableRoot.SetPositionAndRotation(layout.table, Quaternion.Euler(0f, layout.tableYaw, 0f));
                }
                if (decorRoots != null && layout.decor != null)
                {
                    int n = Mathf.Min(decorRoots.Length, layout.decor.Length);
                    for (int i = 0; i < n; i++)
                    {
                        var r = decorRoots[i];
                        if (r == null) continue;
                        var mr = r.GetComponentInChildren<Renderer>();
                        if (mr == null) continue;
                        r.position = Vector3.zero;
                        var b = mr.bounds;
                        var target = layout.decor[i];
                        r.position = new Vector3(target.center.x - b.center.x, target.min.y - b.min.y, target.center.z - b.center.z);
                    }
                }
            }
            else if (tableRoot != null)
            {
                tableRoot.gameObject.SetActive(false);
            }

            if (chairRoot != null && sitAnchor != null)
            {
                chairRoot.gameObject.SetActive(ep.HasChair);
                if (ep.HasChair)
                {
                    // Place chairRoot so that sitAnchor's world pose matches environment.sit_anchor_position/rotation.
                    Quaternion anchorWorldRot = ep.SitAnchorRotation.normalized;
                    Quaternion chairWorldRot = anchorWorldRot * Quaternion.Inverse(sitAnchor.localRotation);
                    Vector3 anchorOffsetWorld = chairWorldRot * sitAnchor.localPosition;
                    Vector3 chairPos = ep.SitAnchorPosition - anchorOffsetWorld;
                    chairPos.y = 0f;
                    chairRoot.SetPositionAndRotation(chairPos, chairWorldRot);
                }
            }
        }

        public void SetupPlayback(string jsonPath, string displayModelOverride = null)
        {
            mode = SimMode.Playback;
            playbackJsonPath = jsonPath;
            _displayModelOverride = displayModelOverride;
            ClearDynamicVisuals();
            EnsureNoAnimators();

            PrimaryData = SimulationEpisodeData.Load(jsonPath);
            GroundTruthData = null;
            ApplyEnvironment(PrimaryData);

            // Reuse SequencePlayer directly for Playback loading
            if (sequencePlayer != null)
            {
                sequencePlayer.poseRenderer = predictionRenderer;
                sequencePlayer.playOnStart = false;
                sequencePlayer.loop = loopPlayback;
                sequencePlayer.Load(PrimaryData.FilePath);
            }

            if (predictionRenderer != null)
            {
                predictionRenderer.gameObject.SetActive(true);
                SimulationVrmVisual.CacheOriginalMaterials(predictionRenderer.gameObject);
                SimulationVrmVisual.RestoreOriginalMaterials(predictionRenderer.gameObject);
            }
            if (groundTruthRenderer != null)
                groundTruthRenderer.gameObject.SetActive(false);

            var cam = cameraRig != null ? cameraRig.targetCamera : Camera.main;
            if (hud != null) hud.EnsureBuilt(cam);

            Color accent = AccentFor(PrimaryData, displayModelOverride);
            if (predictionRenderer != null)
                _predRing = SimulationVrmVisual.CreateFloorRing(DynamicRoot, "PlaybackRing", accent);

            // Trajectory trail for entire sequence
            var pts = CollectRootPositions(PrimaryData.Episode);
            SimulationVrmVisual.CreateTrajectoryLine(DynamicRoot, "PlaybackPath", pts, accent, 0.035f, 0.025f);

            string badgeLabel = SourceBadgeFor(PrimaryData, displayModelOverride);
            if (hud != null)
                _predBadge = hud.CreateWorldBadge(badgeLabel, Vector3.up * 1.65f, accent, cam);

            SeekFrame(0);
        }

        public void SetupComparison(
            string gtJsonPath,
            string predJsonPath,
            ComparisonStyle style,
            string displayModelOverride = null,
            int ctxLen = 8)
        {
            mode = SimMode.Comparison;
            comparisonGtPath = gtJsonPath;
            comparisonPredPath = predJsonPath;
            comparisonStyle = style;
            contextLength = ctxLen;
            _displayModelOverride = displayModelOverride;
            ClearDynamicVisuals();
            EnsureNoAnimators();

            GroundTruthData = SimulationEpisodeData.Load(gtJsonPath);
            PrimaryData = SimulationEpisodeData.Load(predJsonPath);
            ApplyEnvironment(GroundTruthData);

            if (predictionRenderer != null)
            {
                predictionRenderer.gameObject.SetActive(true);
                SimulationVrmVisual.CacheOriginalMaterials(predictionRenderer.gameObject);
                SimulationVrmVisual.RestoreOriginalMaterials(predictionRenderer.gameObject);
            }
            if (groundTruthRenderer != null)
            {
                groundTruthRenderer.gameObject.SetActive(true);
                SimulationVrmVisual.CacheOriginalMaterials(groundTruthRenderer.gameObject);
                if (style == ComparisonStyle.Overlay)
                    SimulationVrmVisual.ApplyTranslucentTint(groundTruthRenderer.gameObject, new Color(0.25f, 0.68f, 1.0f, 1f), 0.45f, false);
                else
                    SimulationVrmVisual.RestoreOriginalMaterials(groundTruthRenderer.gameObject);
            }

            // Side-by-side chair duplicate so seated comparisons align cleanly on both sides
            Vector3 sideShift = SideShiftVector();
            if (style == ComparisonStyle.SideBySide && chairRoot != null && chairRoot.gameObject.activeSelf)
            {
                _sideChairCopy = Instantiate(chairRoot.gameObject, DynamicRoot);
                _sideChairCopy.name = "ComparisonPredChair";
                _sideChairCopy.transform.position = chairRoot.position + sideShift;
                _sideChairCopy.transform.rotation = chairRoot.rotation;
            }

            var cam = cameraRig != null ? cameraRig.targetCamera : Camera.main;
            if (hud != null) hud.EnsureBuilt(cam);

            Color predColor = AccentFor(PrimaryData, displayModelOverride);
            _gtRing = SimulationVrmVisual.CreateFloorRing(DynamicRoot, "GtRing", ColorGt);
            _predRing = SimulationVrmVisual.CreateFloorRing(DynamicRoot, "PredRing", predColor);

            // Ground paths for both GT and Pred
            var gtPts = CollectRootPositions(GroundTruthData.Episode);
            var predPts = CollectRootPositions(PrimaryData.Episode, style == ComparisonStyle.SideBySide ? sideShift : Vector3.zero);
            SimulationVrmVisual.CreateTrajectoryLine(DynamicRoot, "GtPath", gtPts, ColorGt, 0.036f, 0.022f);
            SimulationVrmVisual.CreateTrajectoryLine(DynamicRoot, "PredPath", predPts, predColor, 0.036f, 0.032f);

            if (hud != null)
            {
                _gtBadge = hud.CreateWorldBadge("Teacher GT", Vector3.up * 1.65f, ColorGt, cam);
                _predBadge = hud.CreateWorldBadge(SourceBadgeFor(PrimaryData, displayModelOverride), Vector3.up * 1.65f, predColor, cam);
            }

            SeekFrame(0);
        }

        public void SetupImagination(
            string[] branchPaths,
            string[] branchLabels,
            string displayModelOverride = null,
            int ctxLen = 8,
            int[] markerOffsets = null)
        {
            mode = SimMode.Imagination;
            imaginationBranchPaths = branchPaths ?? Array.Empty<string>();
            imaginationBranchLabels = branchLabels ?? Array.Empty<string>();
            contextLength = ctxLen;
            if (markerOffsets != null && markerOffsets.Length > 0) imaginationMarkerOffsets = markerOffsets;
            _displayModelOverride = displayModelOverride;
            ClearDynamicVisuals();
            EnsureNoAnimators();

            if (imaginationBranchPaths.Length == 0) return;

            var branches = new List<SimulationEpisodeData>();
            for (int i = 0; i < imaginationBranchPaths.Length; i++)
                branches.Add(SimulationEpisodeData.Load(imaginationBranchPaths[i]));

            PrimaryData = branches[0];
            GroundTruthData = null;
            ApplyEnvironment(PrimaryData);
            if (tableRoot != null) tableRoot.gameObject.SetActive(false); // keep interactive chair; hide non-interactive table so counterfactual branches stay unobstructed

            if (groundTruthRenderer != null) groundTruthRenderer.gameObject.SetActive(false);
            if (predictionRenderer != null)
            {
                predictionRenderer.gameObject.SetActive(true);
                SimulationVrmVisual.CacheOriginalMaterials(predictionRenderer.gameObject);
                SimulationVrmVisual.RestoreOriginalMaterials(predictionRenderer.gameObject);
            }

            var cam = cameraRig != null ? cameraRig.targetCamera : Camera.main;
            if (hud != null) hud.EnsureBuilt(cam);

            int startIdx = PrimaryData.BranchPointStateIndex >= 0
                ? Mathf.Clamp(PrimaryData.BranchPointStateIndex, 0, Mathf.Max(0, PrimaryData.FrameCount - 1))
                : Mathf.Clamp(contextLength - 1, 0, Mathf.Max(0, PrimaryData.FrameCount - 1));
            var allFramePts = new List<Vector3>();
            var legendParts = new List<string>();

            // Build trajectory LineRenderers and 0.5s / 1.0s / 2.0s baked pose clones for each branch
            float[] alphas = { 0.42f, 0.62f, 0.84f };
            for (int b = 0; b < branches.Count; b++)
            {
                var br = branches[b];
                Color col = BranchColors[b % BranchColors.Length];
                string bLabel = (b < imaginationBranchLabels.Length && !string.IsNullOrEmpty(imaginationBranchLabels[b]))
                    ? imaginationBranchLabels[b]
                    : (!string.IsNullOrEmpty(br.BranchLabel) ? br.BranchLabel : ("Branch " + (b + 1)));

                string hex = ColorUtility.ToHtmlStringRGB(col);
                legendParts.Add("<color=#" + hex + ">■</color> " + bLabel);

                // Path from startIdx onward
                var pts = new List<Vector3>();
                for (int t = startIdx; t < br.FrameCount; t++)
                {
                    var p = EpisodeFile.V(br.Episode.states[t].root_position);
                    pts.Add(p);
                    allFramePts.Add(p);
                }
                SimulationVrmVisual.CreateTrajectoryLine(DynamicRoot, "BranchPath_" + bLabel, pts.ToArray(), col, 0.048f, 0.028f + b * 0.002f);

                // Pose clones at +0.5s (+15), +1.0s (+30), +2.0s (+60)
                for (int m = 0; m < imaginationMarkerOffsets.Length; m++)
                {
                    int off = imaginationMarkerOffsets[m];
                    int frameIdx = Mathf.Clamp(startIdx + off, 0, br.FrameCount - 1);
                    var st = br.Episode.states[frameIdx];
                    predictionRenderer.Show(st);

                    float alpha = alphas[Mathf.Min(m, alphas.Length - 1)];
                    var clone = SimulationVrmVisual.CreateBakedPoseClone(
                        predictionRenderer.gameObject,
                        DynamicRoot,
                        string.Format(CI, "Ghost_{0}_{1}f", bLabel, off),
                        col,
                        alpha,
                        false);

                    Vector3 rPos = EpisodeFile.V(st.root_position);
                    SimulationVrmVisual.CreateMarkerDot(DynamicRoot, "Dot_" + bLabel + "_" + off, rPos, col, 0.11f);
                    allFramePts.Add(rPos);

                    // Label the final 2.0s clone for each branch (avoid visual clutter)
                    if (m == imaginationMarkerOffsets.Length - 1 && hud != null)
                    {
                        float sec = off / (float)br.SampleRateHz;
                        hud.CreateWorldBadge(string.Format(CI, "{0} (+{1:0.#}s)", bLabel, sec),
                            rPos + Vector3.up * 1.62f, col, cam, 0.0023f);
                    }
                }
            }

            // Restore primary VRM to initial branching state (t = startIdx)
            if (predictionRenderer != null && PrimaryData.FrameCount > 0)
            {
                predictionRenderer.Show(PrimaryData.Episode.states[startIdx]);
                Vector3 initPos = EpisodeFile.V(PrimaryData.Episode.states[startIdx].root_position);
                SimulationVrmVisual.CreateFloorRing(DynamicRoot, "InitialRing", Color.white, 0.44f, 0.03f).transform.position = initPos;
                if (hud != null)
                    hud.CreateWorldBadge("초기 상태 (t=" + startIdx + ")", initPos + Vector3.up * 1.66f, new Color(0.18f, 0.22f, 0.28f, 1f), cam, 0.0024f);
            }

            CurrentFrame = startIdx;
            if (hud != null)
            {
                Color accent = AccentFor(PrimaryData, displayModelOverride);
                string srcTitle = PrimaryData.GeneratedByModel
                    ? ("Imagination (미래 분기) | " + SourceBadgeFor(PrimaryData, displayModelOverride))
                    : "Imagination (경로 검증) | Teacher GT";
                string sub = string.Format(CI, "Source: {0} | 분기 {1}개 (t={2}→+{3}/+{4}/+{5}f = 0.5/1/2s) | Animator Controller: None",
                    PrimaryData.SourceEpisodeId != "" ? PrimaryData.SourceEpisodeId : PrimaryData.EpisodeId,
                    branches.Count, startIdx,
                    imaginationMarkerOffsets[0], imaginationMarkerOffsets[Mathf.Min(1, imaginationMarkerOffsets.Length - 1)],
                    imaginationMarkerOffsets[imaginationMarkerOffsets.Length - 1]);
                hud.SetHeader(srcTitle, sub, string.Join("   ", legendParts), accent);
            }

            if (cameraRig != null && allFramePts.Count > 0)
                cameraRig.FramePoints(allFramePts.ToArray(), 35f, 34f, 4.4f, 1.65f, 0.96f);
            if (hud != null && cameraRig != null)
                hud.BillboardAll(cameraRig.targetCamera);
        }

        public void SeekFrame(int frame)
        {
            if (PrimaryData == null || PrimaryData.FrameCount == 0) return;
            int maxFrames = PrimaryData.FrameCount;
            if (mode == SimMode.Comparison && GroundTruthData != null && GroundTruthData.FrameCount > 0)
                maxFrames = Mathf.Min(maxFrames, GroundTruthData.FrameCount);

            CurrentFrame = Mathf.Clamp(frame, 0, maxFrames - 1);
            var stPred = PrimaryData.Episode.states[CurrentFrame];
            var cam = cameraRig != null ? cameraRig.targetCamera : Camera.main;

            if (mode == SimMode.Playback)
            {
                if (sequencePlayer != null && sequencePlayer.Episode != null)
                    sequencePlayer.Seek(CurrentFrame);
                else if (predictionRenderer != null)
                    predictionRenderer.Show(stPred);

                Vector3 p = EpisodeFile.V(stPred.root_position);
                if (_predRing != null) _predRing.transform.position = p;
                if (hud != null)
                {
                    hud.UpdateWorldBadge(_predBadge, p + Vector3.up * 1.62f, cam);
                    string phase = PrimaryData.GeneratedByModel
                        ? (CurrentFrame < contextLength ? "Context (GT)" : string.Format(CI, "Rollout h=+{0}", CurrentFrame - contextLength + 1))
                        : "Teacher GT Replay";
                    Color accent = AccentFor(PrimaryData, _displayModelOverride);
                    hud.SetHeader(
                        "Playback | " + SourceBadgeFor(PrimaryData, _displayModelOverride),
                        string.Format(CI, "{0} | Frame {1}/{2} ({3:F2}s) | {4} | Animator Controller: None",
                            PrimaryData.EpisodeId, CurrentFrame, maxFrames - 1, stPred.time, phase),
                        string.Format(CI, "Root: ({0:F2}, {1:F2}) m | Chair Occupied: {2} | Renderer: VRMPoseRenderer (HumanPose)",
                            p.x, p.z, stPred.chair_occupied),
                        accent);
                }
            }
            else if (mode == SimMode.Comparison && GroundTruthData != null)
            {
                var stGt = GroundTruthData.Episode.states[CurrentFrame];
                groundTruthRenderer.Show(stGt);
                predictionRenderer.Show(stPred);

                Vector3 gtPos = EpisodeFile.V(stGt.root_position);
                Vector3 predPosRaw = EpisodeFile.V(stPred.root_position);
                Vector3 shift = comparisonStyle == ComparisonStyle.SideBySide ? SideShiftVector() : Vector3.zero;
                if (shift.sqrMagnitude > 1e-6f)
                    predictionRenderer.target.transform.position = predPosRaw + shift;

                Vector3 predDisplayPos = predPosRaw + shift;
                if (_gtRing != null) _gtRing.transform.position = gtPos;
                if (_predRing != null) _predRing.transform.position = predDisplayPos;

                float rootErr = Vector3.Distance(gtPos, predPosRaw);
                float yawErr = Quaternion.Angle(EpisodeFile.Q(stGt.root_rotation).normalized, EpisodeFile.Q(stPred.root_rotation).normalized);

                if (hud != null)
                {
                    hud.UpdateWorldBadge(_gtBadge, gtPos + Vector3.up * 1.58f, cam);
                    hud.UpdateWorldBadge(_predBadge, predDisplayPos + Vector3.up * (comparisonStyle == ComparisonStyle.Overlay ? 1.76f : 1.58f), cam);

                    string phase = CurrentFrame < contextLength
                        ? string.Format(CI, "Context (GT {0}/{1})", CurrentFrame + 1, contextLength)
                        : string.Format(CI, "Autoregressive Rollout h=+{0} ({1:F2}s)", CurrentFrame - contextLength + 1, (CurrentFrame - contextLength + 1) / (float)PrimaryData.SampleRateHz);
                    string styleStr = comparisonStyle == ComparisonStyle.Overlay ? "반투명 겹침" : "나란히 비교";
                    Color accent = AccentFor(PrimaryData, _displayModelOverride);

                    hud.SetHeader(
                        string.Format(CI, "Comparison ({0}) | Teacher GT vs {1}", styleStr, SourceBadgeFor(PrimaryData, _displayModelOverride)),
                        string.Format(CI, "{0} | Frame {1}/{2} | {3} | Animator Controller: None",
                            PrimaryData.EpisodeId, CurrentFrame, maxFrames - 1, phase),
                        string.Format(CI, "Root Err: {0:F3} m | Yaw Err: {1:F1}° | Chair Occupied GT={2} / Pred={3} | <color=#298FF5>■ Teacher GT</color>  <color=#{4}>■ {5}</color>",
                            rootErr, yawErr, stGt.chair_occupied, stPred.chair_occupied,
                            ColorUtility.ToHtmlStringRGB(accent), SourceBadgeFor(PrimaryData, _displayModelOverride)),
                        accent);
                }
            }
        }

        Vector3 SideShiftVector()
        {
            if (cameraRig != null && cameraRig.targetCamera != null)
            {
                Vector3 right = cameraRig.targetCamera.transform.right;
                right.y = 0f;
                if (right.sqrMagnitude > 1e-4f) return right.normalized * sideBySideOffset;
            }
            return Vector3.right * sideBySideOffset;
        }

        static Vector3[] CollectRootPositions(EpisodeFile ep, Vector3 offset = default)
        {
            if (ep == null || ep.states == null) return Array.Empty<Vector3>();
            var pts = new Vector3[ep.states.Length];
            for (int i = 0; i < ep.states.Length; i++)
                pts[i] = EpisodeFile.V(ep.states[i].root_position) + offset;
            return pts;
        }

        static Color AccentFor(SimulationEpisodeData d, string overrideModel)
        {
            if (d == null || !d.GeneratedByModel) return ColorGt;
            string m = !string.IsNullOrEmpty(overrideModel) ? overrideModel : d.ModelLabel;
            if (m != null && (m == "B" || m.IndexOf("Model B", StringComparison.OrdinalIgnoreCase) >= 0 || m.IndexOf("p3t1_B", StringComparison.OrdinalIgnoreCase) >= 0))
                return ColorPredB;
            return ColorPredC;
        }

        static string SourceBadgeFor(SimulationEpisodeData d, string overrideModel)
        {
            if (d == null) return "";
            if (!d.GeneratedByModel) return "Teacher GT";
            if (!string.IsNullOrEmpty(overrideModel)) return "모델 예측 (" + overrideModel + ")";
            return d.DisplaySourceTag();
        }

        void Update()
        {
            if (!Application.isPlaying) return;
#if ENABLE_INPUT_SYSTEM
            var k = UnityEngine.InputSystem.Keyboard.current;
            if (k != null)
            {
                if (k.spaceKey.wasPressedThisFrame) IsPlaying = !IsPlaying;
                if (k.rightArrowKey.wasPressedThisFrame) { IsPlaying = false; SeekFrame(CurrentFrame + 1); }
                if (k.leftArrowKey.wasPressedThisFrame) { IsPlaying = false; SeekFrame(CurrentFrame - 1); }
                if (k.homeKey.wasPressedThisFrame) SeekFrame(0);
            }
#endif
            if (hud != null && cameraRig != null) hud.BillboardAll(cameraRig.targetCamera);
            if (!IsPlaying || PrimaryData == null || mode == SimMode.Imagination) return;

            float dt = 1f / Mathf.Max(1, PrimaryData.SampleRateHz);
            _acc += Time.deltaTime;
            while (_acc >= dt)
            {
                _acc -= dt;
                int maxFrames = PrimaryData.FrameCount;
                if (mode == SimMode.Comparison && GroundTruthData != null)
                    maxFrames = Mathf.Min(maxFrames, GroundTruthData.FrameCount);
                int next = CurrentFrame + 1;
                if (next >= maxFrames)
                {
                    if (!loopPlayback) { IsPlaying = false; return; }
                    next = 0;
                }
                SeekFrame(next);
            }
        }
    }
}
