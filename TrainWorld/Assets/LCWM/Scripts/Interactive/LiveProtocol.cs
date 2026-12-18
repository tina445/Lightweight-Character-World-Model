// LCWM P5-U2 — p5-live-1 wire format (Unity side).
// TCP 127.0.0.1:18765, UTF-8 JSON, one object per line terminated by LF, one request in flight per connection.
//   request : {"op":"reset","seq":0} | {"op":"step","seq":n,"action":[moveForward,turn,run,sit,stand]}
//   response: {"ok":true,"seq":n,"state":{...},"environment":{...},"inference_ms":x} | {"ok":false,"seq":n,"error":"..."}
// state/environment use the original JSON contract 0.1 fields, arrays and units (no debug, quaternions xyzw, occupancy 0/1).
using System;
using System.Globalization;
using System.Text;
using UnityEngine;

namespace LCWM.Interactive
{
    public static class LiveProtocol
    {
        public const string ProtocolName = "p5-live-1";
        public const string Host = "127.0.0.1";
        public const int Port = 18765;
        public const int MaxLineBytes = 64 * 1024;   // a state line is about 3 KB
        public const int MuscleCount = 95;           // state_contract 0.1
        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        [Serializable]
        public class Environment
        {
            public string chair_prefab;
            public float[] sit_anchor_position;
            public float[] sit_anchor_rotation;
        }

        [Serializable]
        public class CheckpointInfo
        {
            public string run_id, kind, sha256;
            public int epoch, param_count, hidden_dim;
        }

        [Serializable]
        public class Info  // optional, sent by the model-dev server on reset
        {
            public string protocol, episode_id;
            public CheckpointInfo checkpoint;
            public int seed, context_t, sample_rate_hz, muscle_count;
            public float human_scale;
            public string[] action_order;
        }

        [Serializable]
        class Raw
        {
            public bool ok;
            public int seq = -1;
            public string error;
            public double inference_ms = double.NaN;
            public EpisodeFile.State state;
            public Environment environment;
            public Info info;
        }

        public sealed class Response
        {
            public bool Ok;
            public int Seq;
            public string Error;
            public double InferenceMs;
            public EpisodeFile.State State;
            public Environment Environment; // null unless present
            public Info Info;               // null unless present
        }

        public static string ResetRequest(int seq)
        {
            return "{\"op\":\"reset\",\"seq\":" + seq.ToString(CI) + "}\n";
        }

        public static string StepRequest(int seq, ActionData a)
        {
            var sb = new StringBuilder(96);
            sb.Append("{\"op\":\"step\",\"seq\":").Append(seq.ToString(CI)).Append(",\"action\":[")
              .Append(a.moveForward.ToString("R", CI)).Append(',')
              .Append(a.turn.ToString("R", CI)).Append(',')
              .Append(a.run ? '1' : '0').Append(',')
              .Append(a.sit ? '1' : '0').Append(',')
              .Append(a.stand ? '1' : '0').Append("]}\n");
            return sb.ToString();
        }

        /// <summary>
        /// Parses and checks one response line. Returns null and sets <paramref name="problem"/> when the line breaks
        /// the protocol: size, JSON, non-finite numbers, sequence number, missing or wrongly sized fields.
        /// A well-formed {"ok":false} is returned (not a problem); the caller then resets.
        /// </summary>
        public static Response Parse(string line, int expectedSeq, bool requireEnvironment, out string problem)
        {
            problem = null;
            if (line == null) { problem = "empty line"; return null; }
            if (Encoding.UTF8.GetByteCount(line) > MaxLineBytes) { problem = "line too large"; return null; }
            // JSON has no NaN/Infinity literals; Python json.dumps emits them by default. Reject before parsing.
            if (line.IndexOf("NaN", StringComparison.Ordinal) >= 0 || line.IndexOf("Infinity", StringComparison.Ordinal) >= 0)
            { problem = "non-finite literal in response"; return null; }

            Raw raw;
            try { raw = JsonUtility.FromJson<Raw>(line); }
            catch (Exception e) { problem = "json: " + e.Message; return null; }
            if (raw == null) { problem = "json: null"; return null; }
            var r = new Response { Ok = raw.ok, Seq = raw.seq, Error = raw.error, InferenceMs = raw.inference_ms };
            if (!raw.ok)
            {
                // The server may send "seq": null on errors; an error is accepted whatever its seq, then the client resets.
                if (string.IsNullOrEmpty(r.Error)) r.Error = "(no error text)";
                r.Seq = expectedSeq;
                return r;
            }
            if (raw.seq != expectedSeq) { problem = "seq mismatch: expected " + expectedSeq + ", got " + raw.seq; return null; }

            var s = raw.state;
            if (s == null) { problem = "missing state"; return null; }
            if (!Check(s.root_position, 3, "root_position", ref problem)) return null;
            if (!Check(s.root_rotation, 4, "root_rotation", ref problem)) return null;
            if (!Check(s.root_velocity, 3, "root_velocity", ref problem)) return null;
            if (!Check(s.body_position, 3, "body_position", ref problem)) return null;
            if (!Check(s.body_rotation, 4, "body_rotation", ref problem)) return null;
            if (!Check(s.muscles, MuscleCount, "muscles", ref problem)) return null;
            if (s.chair_occupied != 0 && s.chair_occupied != 1) { problem = "chair_occupied not 0/1"; return null; }
            if (!IsFinite(s.time)) { problem = "time not finite"; return null; }
            if (!IsFinite(r.InferenceMs)) r.InferenceMs = double.NaN; // optional value; shown as "-" when absent

            r.State = s;
            if (raw.info != null && !string.IsNullOrEmpty(raw.info.episode_id)) r.Info = raw.info;
            var env = raw.environment;
            bool envPresent = env != null && env.sit_anchor_position != null && env.sit_anchor_position.Length > 0;
            if (envPresent)
            {
                if (!Check(env.sit_anchor_position, 3, "sit_anchor_position", ref problem)) return null;
                if (!Check(env.sit_anchor_rotation, 4, "sit_anchor_rotation", ref problem)) return null;
                r.Environment = env;
            }
            else if (requireEnvironment) { problem = "reset response without environment"; return null; }
            return r;
        }

        static bool Check(float[] a, int n, string name, ref string problem)
        {
            if (a == null || a.Length != n) { problem = name + " length " + (a == null ? "null" : a.Length.ToString(CI)) + " != " + n; return false; }
            for (int i = 0; i < a.Length; i++)
                if (!IsFinite(a[i])) { problem = name + "[" + i + "] not finite"; return false; }
            return true;
        }

        static bool IsFinite(double v) { return !double.IsNaN(v) && !double.IsInfinity(v); }
    }
}
