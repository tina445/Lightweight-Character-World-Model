using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text.RegularExpressions;
using UnityEngine;

namespace LCWM.Simulation
{
    /// <summary>
    /// Extended metadata and environment wrapper around LCWM.EpisodeFile.
    /// Reads both Phase 2 GT JSON (data/raw/p2_cmu_v1/) and Phase 4 model prediction JSON
    /// (results/prediction_sequences/p4/) without modifying the state contract or EpisodeFile.
    /// </summary>
    public sealed class SimulationEpisodeData
    {
        [Serializable]
        class EnvWrapper
        {
            public Env environment;
            public MetaExtra meta;
        }

        [Serializable]
        class Env
        {
            public string chair_prefab;
            public float[] sit_anchor_position;
            public float[] sit_anchor_rotation;
        }

        [Serializable]
        class MetaExtra
        {
            public string episode_id;
            public bool chair_enabled;
            public string model;
            public string model_kind;
            public string model_name;
            public bool generated_by_model;
            public string checkpoint_sha256;
            public int start_frame;
            public int context_length;
            public int context_frames;
            public string branch;
            public string branch_name;
            public string window_id;
            public int[] horizon_indices;
        }

        public string FilePath { get; private set; }
        public EpisodeFile Episode { get; private set; }
        public bool HasChair { get; private set; }
        public Vector3 SitAnchorPosition { get; private set; }
        public Quaternion SitAnchorRotation { get; private set; } = Quaternion.identity;

        public bool GeneratedByModel { get; private set; }
        public string ModelLabel { get; private set; } = "";
        public string CheckpointSha256 { get; private set; } = "";
        public string EpisodeId { get; private set; } = "";
        public string SourceEpisodeId { get; private set; } = "";
        public string BranchLabel { get; private set; } = "";
        public int ContextLength { get; private set; } = 8;
        public int BranchPointStateIndex { get; private set; } = -1;
        public int StartFrame { get; private set; } = 0;
        public int[] HorizonIndices { get; private set; }

        public int FrameCount => Episode != null && Episode.states != null ? Episode.states.Length : 0;
        public int SampleRateHz => Episode != null && Episode.meta != null && Episode.meta.sample_rate_hz > 0
            ? Episode.meta.sample_rate_hz : 30;

        public static string ResolvePath(string relativeOrAbsolute)
        {
            if (string.IsNullOrEmpty(relativeOrAbsolute)) return "";
            if (Path.IsPathRooted(relativeOrAbsolute)) return relativeOrAbsolute;
            return Path.GetFullPath(Path.Combine(Application.dataPath, "..", "..", relativeOrAbsolute));
        }

        public static SimulationEpisodeData Load(string relativeOrAbsolute)
        {
            string fullPath = ResolvePath(relativeOrAbsolute);
            if (!File.Exists(fullPath))
                throw new FileNotFoundException("Episode JSON not found: " + fullPath, fullPath);

            string raw = File.ReadAllText(fullPath);
            var ep = JsonUtility.FromJson<EpisodeFile>(raw);
            var extra = JsonUtility.FromJson<EnvWrapper>(raw);

            var data = new SimulationEpisodeData
            {
                FilePath = fullPath,
                Episode = ep,
                EpisodeId = ep != null && ep.meta != null && !string.IsNullOrEmpty(ep.meta.episode_id)
                    ? ep.meta.episode_id
                    : Path.GetFileNameWithoutExtension(fullPath)
            };

            if (extra != null && extra.environment != null)
            {
                data.HasChair = !string.IsNullOrEmpty(extra.environment.chair_prefab)
                    && extra.environment.sit_anchor_position != null
                    && extra.environment.sit_anchor_position.Length == 3;
                if (extra.environment.sit_anchor_position != null && extra.environment.sit_anchor_position.Length == 3)
                    data.SitAnchorPosition = EpisodeFile.V(extra.environment.sit_anchor_position);
                if (extra.environment.sit_anchor_rotation != null && extra.environment.sit_anchor_rotation.Length == 4)
                    data.SitAnchorRotation = EpisodeFile.Q(extra.environment.sit_anchor_rotation).normalized;
            }

            // Extract header substring (before "states") for forgiving metadata parsing across GT & P4-X1 schemas.
            int statesIdx = raw.IndexOf("\"states\"", StringComparison.Ordinal);
            string header = statesIdx > 0 ? raw.Substring(0, Math.Min(statesIdx, 32768)) : raw.Substring(0, Math.Min(raw.Length, 16384));

            if (extra != null && extra.meta != null)
            {
                data.GeneratedByModel = extra.meta.generated_by_model;
                data.ModelLabel = FirstNonEmpty(extra.meta.model, extra.meta.model_kind, extra.meta.model_name);
                data.CheckpointSha256 = extra.meta.checkpoint_sha256 ?? "";
                data.BranchLabel = FirstNonEmpty(extra.meta.branch_name, extra.meta.branch);
                data.StartFrame = extra.meta.start_frame;
                if (extra.meta.context_length > 0) data.ContextLength = extra.meta.context_length;
                else if (extra.meta.context_frames > 0) data.ContextLength = extra.meta.context_frames;
                if (extra.meta.horizon_indices != null && extra.meta.horizon_indices.Length > 0)
                    data.HorizonIndices = extra.meta.horizon_indices;
            }

            // Regex fallback for nested meta fields (e.g., meta.prediction.model or top-level generated_by_model)
            if (!data.GeneratedByModel)
                data.GeneratedByModel = Regex.IsMatch(header, "\"generated_by_model\"\\s*:\\s*true", RegexOptions.IgnoreCase);

            if (string.IsNullOrEmpty(data.ModelLabel))
            {
                string m = MatchString(header, "\"(?:model|model_kind|model_name)\"\\s*:\\s*\"([^\"]+)\"");
                if (!string.IsNullOrEmpty(m)) data.ModelLabel = m;
            }
            if (string.IsNullOrEmpty(data.CheckpointSha256))
                data.CheckpointSha256 = MatchString(header, "\"checkpoint_sha256\"\\s*:\\s*\"([^\"]+)\"");

            if (string.IsNullOrEmpty(data.BranchLabel))
                data.BranchLabel = MatchString(header, "\"(?:branch_name|branch_id|branch|action_name)\"\\s*:\\s*\"([^\"]+)\"");

            int ctxFromRegex = MatchInt(header, "\"(?:context_length|context_frames|context_len)\"\\s*:\\s*(\\d+)");
            if (ctxFromRegex > 0) data.ContextLength = ctxFromRegex;

            int bpFromRegex = MatchInt(header, "\"branch_point_state_index\"\\s*:\\s*(\\d+)");
            if (bpFromRegex >= 0) data.BranchPointStateIndex = bpFromRegex;

            int sfFromRegex = MatchInt(header, "\"start_frame\"\\s*:\\s*(\\d+)");
            if (sfFromRegex > 0 && data.StartFrame == 0) data.StartFrame = sfFromRegex;

            // Source episode ID (e.g., p2_cmu_v1_7200) for optional room layout lookup in manifest.json
            var srcMatch = Regex.Match(data.EpisodeId + " " + header + " " + Path.GetFileName(fullPath), @"p2_cmu_v1_\d+");
            if (srcMatch.Success) data.SourceEpisodeId = srcMatch.Value;

            if (string.IsNullOrEmpty(data.ModelLabel))
                data.ModelLabel = data.GeneratedByModel ? "Model" : "Teacher GT";

            return data;
        }

        static string FirstNonEmpty(params string[] vals)
        {
            foreach (var v in vals)
                if (!string.IsNullOrEmpty(v)) return v;
            return "";
        }

        static string MatchString(string text, string pattern)
        {
            var m = Regex.Match(text, pattern);
            return m.Success && m.Groups.Count > 1 ? m.Groups[1].Value : "";
        }

        static int MatchInt(string text, string pattern)
        {
            var m = Regex.Match(text, pattern);
            if (m.Success && m.Groups.Count > 1 && int.TryParse(m.Groups[1].Value, NumberStyles.Integer, CultureInfo.InvariantCulture, out int v))
                return v;
            return -1;
        }

        public string DisplaySourceTag()
        {
            if (!GeneratedByModel) return "Teacher GT";
            string m = ModelLabel;
            if (m == "C" || m.Equals("model_c", StringComparison.OrdinalIgnoreCase) || m.IndexOf("p3t1_C", StringComparison.OrdinalIgnoreCase) >= 0)
                return "모델 예측 (Model C)";
            if (m == "B" || m.Equals("model_b", StringComparison.OrdinalIgnoreCase) || m.IndexOf("p3t1_B", StringComparison.OrdinalIgnoreCase) >= 0)
                return "모델 예측 (Model B)";
            return "모델 예측 (" + m + ")";
        }

        public string ShortModelName()
        {
            if (!GeneratedByModel) return "GT";
            string m = ModelLabel;
            if (m == "C" || m.Equals("model_c", StringComparison.OrdinalIgnoreCase) || m.IndexOf("p3t1_C", StringComparison.OrdinalIgnoreCase) >= 0)
                return "Model C";
            if (m == "B" || m.Equals("model_b", StringComparison.OrdinalIgnoreCase) || m.IndexOf("p3t1_B", StringComparison.OrdinalIgnoreCase) >= 0)
                return "Model B";
            return m;
        }
    }

    /// <summary>
    /// Optional read-only lookup of P2 studio furniture layouts (results/roundtrip/p2_cmu_v1/manifest.json)
    /// so SimulationScene can mirror the exact room layout recorded for each test episode.
    /// </summary>
    public static class P2ManifestLookup
    {
        [Serializable]
        public class TrialLayout
        {
            public string episode_id;
            public string sequence;
            public string reason;
            public int seed;
            public Vector3 start;
            public Vector3 chair;
            public Vector3 table;
            public float yaw;
            public float chairYaw;
            public float tableYaw;
            public Bounds[] decor;
        }

        [Serializable]
        class ManifestRoot
        {
            public List<TrialLayout> trials;
        }

        static Dictionary<string, TrialLayout> _cache;

        public static bool TryGetLayout(string sourceEpisodeId, out TrialLayout layout)
        {
            layout = null;
            if (string.IsNullOrEmpty(sourceEpisodeId)) return false;
            EnsureLoaded();
            return _cache != null && _cache.TryGetValue(sourceEpisodeId, out layout);
        }

        static void EnsureLoaded()
        {
            if (_cache != null) return;
            _cache = new Dictionary<string, TrialLayout>(StringComparer.Ordinal);
            string path = SimulationEpisodeData.ResolvePath("results/roundtrip/p2_cmu_v1/manifest.json");
            if (!File.Exists(path)) return;
            try
            {
                var root = JsonUtility.FromJson<ManifestRoot>(File.ReadAllText(path));
                if (root == null || root.trials == null) return;
                foreach (var t in root.trials)
                {
                    if (t != null && t.reason == "accepted" && !string.IsNullOrEmpty(t.episode_id))
                        _cache[t.episode_id] = t;
                }
            }
            catch (Exception ex)
            {
                Debug.LogWarning("[LCWM-Sim] Failed to read p2_cmu_v1/manifest.json: " + ex.Message);
            }
        }
    }
}
