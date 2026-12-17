// LCWM P5-U2 — MOCK p5-live-1 server for Unity-side development only.
// It is NOT a model and NOT a movement rule: it replays a recorded TRAIN episode state by state (from s7), ignoring the
// action values, so the client, gates, renderer, HUD, timing and reconnect paths can be exercised before the real
// model-dev server exists. Every session that uses it is logged as server="mock".
using System;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using UnityEngine;

namespace LCWM.Interactive
{
    public sealed class MockLiveServer : IDisposable
    {
        [Serializable] class Req { public string op; public int seq = -1; public float[] action; }
        [Serializable] class Env { public string chair_prefab; public float[] sit_anchor_position; public float[] sit_anchor_rotation; }
        [Serializable] class EnvWrap { public Env environment; }
        [Serializable] class WireState
        {
            public int t; public double time;
            public float[] root_position, root_rotation, root_velocity, body_position, body_rotation, muscles;
            public int chair_occupied;
        }

        public string EpisodePath { get; private set; }
        public int ContextIndex = 7;
        public volatile int DelayMs;          // artificial response delay
        public volatile bool HangNext;        // next request is never answered (timeout test)
        public int Port { get; private set; }
        public int ConnectionsServed => _connections;

        readonly EpisodeFile _ep;
        readonly string _envJson;
        readonly string _infoJson;
        TcpListener _listener;
        Thread _thread;
        volatile bool _stop;
        volatile int _connections;
        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        public MockLiveServer(string episodeFullPath)
        {
            EpisodePath = episodeFullPath;
            string raw = File.ReadAllText(episodeFullPath);
            _ep = JsonUtility.FromJson<EpisodeFile>(raw);
            var env = JsonUtility.FromJson<EnvWrap>(raw).environment;
            _envJson = JsonUtility.ToJson(env);
            string epId = _ep != null && _ep.meta != null && !string.IsNullOrEmpty(_ep.meta.episode_id)
                ? _ep.meta.episode_id : Path.GetFileNameWithoutExtension(episodeFullPath);
            int seed = 0;
            int lastUs = epId.LastIndexOf('_');
            if (lastUs >= 0) int.TryParse(epId.Substring(lastUs + 1), NumberStyles.Integer, CI, out seed);
            int hz = _ep != null && _ep.meta != null && _ep.meta.sample_rate_hz > 0 ? _ep.meta.sample_rate_hz : 30;
            float scale = _ep != null && _ep.meta != null && _ep.meta.human_scale > 0f ? _ep.meta.human_scale : 0.861705f;
            int muscles = _ep != null && _ep.meta != null && _ep.meta.muscle_count > 0 ? _ep.meta.muscle_count : LiveProtocol.MuscleCount;
            var info = new LiveProtocol.Info
            {
                protocol = LiveProtocol.ProtocolName,
                episode_id = epId,
                seed = seed,
                context_t = ContextIndex,
                checkpoint = new LiveProtocol.CheckpointInfo
                {
                    run_id = "mock_replay",
                    kind = "mock",
                    epoch = 0,
                    param_count = 0,
                    sha256 = "",
                    hidden_dim = 0
                },
                sample_rate_hz = hz,
                human_scale = scale,
                muscle_count = muscles,
                action_order = new[] { "moveForward", "turn", "run", "sit", "stand" }
            };
            _infoJson = JsonUtility.ToJson(info);
        }

        public void Start(int port)
        {
            Port = port;
            _listener = new TcpListener(IPAddress.Loopback, port);
            _listener.Start();
            _thread = new Thread(AcceptLoop) { IsBackground = true, Name = "LCWM-MockLiveServer" };
            _thread.Start();
        }

        void AcceptLoop()
        {
            while (!_stop)
            {
                TcpClient c;
                try { c = _listener.AcceptTcpClient(); }
                catch { break; }
                _connections++;
                var t = new Thread(() => Serve(c)) { IsBackground = true, Name = "LCWM-MockConn" };
                t.Start();
            }
        }

        void Serve(TcpClient c)
        {
            int index = -1, lastSeq = -1; // independent state per connection
            try
            {
                c.NoDelay = true;
                var s = c.GetStream();
                var reader = new StreamReader(s, new UTF8Encoding(false));
                while (!_stop)
                {
                    string line = reader.ReadLine();
                    if (line == null) break;
                    if (HangNext) { HangNext = false; continue; }
                    if (DelayMs > 0) Thread.Sleep(DelayMs);
                    string reply = Handle(line, ref index, ref lastSeq);
                    var bytes = Encoding.UTF8.GetBytes(reply + "\n");
                    s.Write(bytes, 0, bytes.Length);
                }
            }
            catch { }
            finally { try { c.Close(); } catch { } }
        }

        string Handle(string line, ref int index, ref int lastSeq)
        {
            Req r;
            if (line.Length > LiveProtocol.MaxLineBytes) return Err(-1, "request too large");
            try { r = JsonUtility.FromJson<Req>(line); } catch (Exception e) { return Err(-1, "bad json: " + e.Message); }
            if (r == null) return Err(-1, "bad json");
            if (r.op == "ping")
                return "{\"ok\":true,\"seq\":" + r.seq.ToString(CI) + ",\"protocol\":\"" + LiveProtocol.ProtocolName + "\"}";
            if (r.op == "reset")
            {
                if (r.seq != 0) return Err(r.seq, "reset seq must be 0");
                index = Mathf.Min(ContextIndex, _ep.states.Length - 1);
                lastSeq = 0;
                return Ok(0, _ep.states[index], true);
            }
            if (r.op == "step")
            {
                if (index < 0) { return Err(r.seq, "step before reset"); }
                if (r.seq != lastSeq + 1) { index = -1; return Err(r.seq, "seq out of order"); }
                if (r.action == null || r.action.Length != 5) { index = -1; return Err(r.seq, "action must have 5 values"); }
                foreach (var v in r.action) if (float.IsNaN(v) || float.IsInfinity(v)) { index = -1; return Err(r.seq, "action not finite"); }
                lastSeq = r.seq;
                index = Mathf.Min(index + 1, _ep.states.Length - 1);
                return Ok(r.seq, _ep.states[index], false);
            }
            return Err(r.seq, "unknown op");
        }

        string Ok(int seq, EpisodeFile.State st, bool withEnv)
        {
            var w = new WireState
            {
                t = st.t, time = st.time, root_position = st.root_position, root_rotation = st.root_rotation,
                root_velocity = st.root_velocity, body_position = st.body_position, body_rotation = st.body_rotation,
                muscles = st.muscles, chair_occupied = st.chair_occupied
            };
            var sb = new StringBuilder(4096);
            sb.Append("{\"ok\":true,\"seq\":").Append(seq.ToString(CI)).Append(",\"state\":").Append(JsonUtility.ToJson(w));
            if (withEnv) sb.Append(",\"environment\":").Append(_envJson).Append(",\"info\":").Append(_infoJson);
            sb.Append(",\"inference_ms\":0.0}");
            return sb.ToString();
        }

        static string Err(int seq, string msg)
        {
            return "{\"ok\":false,\"seq\":" + seq.ToString(CI) + ",\"error\":\"" + msg.Replace("\"", "'") + "\"}";
        }

        public void Dispose()
        {
            _stop = true;
            try { _listener?.Stop(); } catch { }
        }
    }
}
