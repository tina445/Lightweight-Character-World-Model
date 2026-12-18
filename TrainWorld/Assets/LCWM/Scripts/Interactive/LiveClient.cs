// LCWM P5-U2 — asynchronous p5-live-1 client.
// A worker thread owns the socket: it connects (and reconnects), sends one request at a time, reads one LF-terminated
// line with a deadline, validates it with LiveProtocol.Parse and hands the result to the main thread through a queue.
// The main thread never blocks on the network.
using System;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.IO;
using System.Net.Sockets;
using System.Text;
using System.Threading;

namespace LCWM.Interactive
{
    public sealed class LiveClient : IDisposable
    {
        public enum Link { Stopped, Connecting, Connected }

        public sealed class Result
        {
            public int ConnectionId;
            public int Seq;
            public bool IsReset;
            public LiveProtocol.Response Response; // null when Problem is set
            public string Problem;                 // protocol/IO failure; the connection is closed after it
            public long SendTicks, RecvTicks;      // Stopwatch ticks
            public double RttMs => (RecvTicks - SendTicks) * 1000.0 / Stopwatch.Frequency;
        }

        public sealed class LinkEvent
        {
            public int ConnectionId;
            public bool Connected;
            public string Reason;
            public long Ticks;
        }

        class Request { public int Seq; public bool IsReset; public string Line; public int ConnectionId; }

        public string Host = LiveProtocol.Host;
        public int Port = LiveProtocol.Port;
        public int ConnectTimeoutMs = 1000;
        public int ResetTimeoutMs = 5000;
        public int StepTimeoutMs = 2000;
        public int RetryIntervalMs = 1000;

        readonly ConcurrentQueue<Result> _results = new ConcurrentQueue<Result>();
        readonly ConcurrentQueue<LinkEvent> _events = new ConcurrentQueue<LinkEvent>();
        readonly AutoResetEvent _wake = new AutoResetEvent(false);
        Request _pending;              // guarded by _lock
        readonly object _lock = new object();
        Thread _thread;
        volatile bool _stop;
        volatile int _inFlight;        // 1 while a request is queued or being served
        volatile Link _link = Link.Stopped;
        volatile int _connectionId;
        volatile string _lastReason = "";

        public Link State => _link;
        public bool InFlight => _inFlight != 0;
        public int ConnectionId => _connectionId;
        public string LastReason => _lastReason;
        public static double TicksToMs(long ticks) { return ticks * 1000.0 / Stopwatch.Frequency; }
        public static long Now => Stopwatch.GetTimestamp();

        public void Start()
        {
            if (_thread != null) return;
            _stop = false;
            _link = Link.Connecting;
            _thread = new Thread(Run) { IsBackground = true, Name = "LCWM-LiveClient" };
            _thread.Start();
        }

        /// <summary>Queues one request. Returns false if not connected or a request is already in flight.</summary>
        public bool TrySend(int seq, bool isReset, string line)
        {
            if (_link != Link.Connected || _inFlight != 0) return false;
            lock (_lock)
            {
                _pending = new Request { Seq = seq, IsReset = isReset, Line = line, ConnectionId = _connectionId };
                _inFlight = 1;
            }
            _wake.Set();
            return true;
        }

        public bool TryGetResult(out Result r) { return _results.TryDequeue(out r); }
        public bool TryGetEvent(out LinkEvent e) { return _events.TryDequeue(out e); }

        /// <summary>Drops the current connection (used for the reconnect test); the worker reconnects after RetryIntervalMs.</summary>
        public void Drop(string reason) { _dropRequested = reason ?? "drop requested"; _wake.Set(); }
        volatile string _dropRequested;

        void Run()
        {
            TcpClient client = null;
            NetworkStream stream = null;
            var buf = new byte[8192];
            var line = new MemoryStream();
            while (!_stop)
            {
                if (client == null)
                {
                    _link = Link.Connecting;
                    try
                    {
                        client = new TcpClient { NoDelay = true };
                        var t = client.ConnectAsync(Host, Port);
                        if (!t.Wait(ConnectTimeoutMs) || !client.Connected) throw new IOException("connect timeout");
                        stream = client.GetStream();
                        _connectionId++;
                        _dropRequested = null;
                        _link = Link.Connected;
                        _events.Enqueue(new LinkEvent { ConnectionId = _connectionId, Connected = true, Reason = "connected", Ticks = Now });
                    }
                    catch (Exception e)
                    {
                        Close(ref client, ref stream);
                        _lastReason = Unwrap(e);
                        Sleep(RetryIntervalMs);
                        continue;
                    }
                }

                _wake.WaitOne(50);
                if (_stop) break;
                if (_dropRequested != null)
                {
                    Fail(ref client, ref stream, _dropRequested, null);
                    Sleep(RetryIntervalMs);
                    continue;
                }

                Request req;
                lock (_lock) { req = _pending; _pending = null; }
                if (req == null)
                {
                    // Detect a server that closed the socket while idle.
                    try
                    {
                        if (client.Client.Poll(0, SelectMode.SelectRead) && client.Client.Available == 0)
                        { Fail(ref client, ref stream, "server closed connection", null); Sleep(RetryIntervalMs); }
                    }
                    catch (Exception e) { Fail(ref client, ref stream, Unwrap(e), null); Sleep(RetryIntervalMs); }
                    continue;
                }

                var res = new Result { ConnectionId = req.ConnectionId, Seq = req.Seq, IsReset = req.IsReset };
                try
                {
                    var bytes = Encoding.UTF8.GetBytes(req.Line);
                    res.SendTicks = Now;
                    stream.Write(bytes, 0, bytes.Length);
                    stream.Flush();
                    string text = ReadLine(stream, buf, line, req.IsReset ? ResetTimeoutMs : StepTimeoutMs, res.SendTicks);
                    res.RecvTicks = Now;
                    string problem;
                    res.Response = LiveProtocol.Parse(text, req.Seq, req.IsReset, out problem);
                    res.Problem = problem;
                }
                catch (Exception e)
                {
                    res.RecvTicks = Now;
                    res.Problem = Unwrap(e);
                }

                if (res.Problem != null)
                {
                    _results.Enqueue(res);
                    _inFlight = 0;
                    Fail(ref client, ref stream, res.Problem, res);
                    Sleep(RetryIntervalMs);
                    continue;
                }
                _results.Enqueue(res);
                _inFlight = 0;
            }
            Close(ref client, ref stream);
            _link = Link.Stopped;
        }

        string ReadLine(NetworkStream s, byte[] buf, MemoryStream line, int timeoutMs, long startTicks)
        {
            line.SetLength(0);
            while (true)
            {
                double left = timeoutMs - TicksToMs(Now - startTicks);
                if (left <= 0) throw new TimeoutException("response timeout " + timeoutMs + " ms");
                s.ReadTimeout = Math.Max(1, (int)left);
                int n;
                try { n = s.Read(buf, 0, buf.Length); }
                catch (IOException e) when (e.InnerException is SocketException se && se.SocketErrorCode == SocketError.TimedOut)
                { throw new TimeoutException("response timeout " + timeoutMs + " ms"); }
                if (n <= 0) throw new IOException("server closed connection");
                int nl = Array.IndexOf(buf, (byte)'\n', 0, n);
                if (nl >= 0)
                {
                    if (nl + 1 < n) throw new IOException("extra bytes after response line");
                    line.Write(buf, 0, nl);
                    return Encoding.UTF8.GetString(line.GetBuffer(), 0, (int)line.Length).TrimEnd('\r');
                }
                line.Write(buf, 0, n);
                if (line.Length > LiveProtocol.MaxLineBytes) throw new IOException("line too large");
            }
        }

        void Fail(ref TcpClient c, ref NetworkStream s, string reason, Result r)
        {
            lock (_lock) { _pending = null; _inFlight = 0; }
            Close(ref c, ref s);
            _lastReason = reason;
            _link = Link.Connecting;
            _events.Enqueue(new LinkEvent { ConnectionId = _connectionId, Connected = false, Reason = reason, Ticks = Now });
        }

        static void Close(ref TcpClient c, ref NetworkStream s)
        {
            try { s?.Dispose(); } catch { }
            try { c?.Close(); } catch { }
            s = null; c = null;
        }

        void Sleep(int ms)
        {
            int waited = 0;
            while (!_stop && waited < ms) { Thread.Sleep(20); waited += 20; }
        }

        static string Unwrap(Exception e)
        {
            while (e is AggregateException && e.InnerException != null) e = e.InnerException;
            return e.GetType().Name + ": " + e.Message;
        }

        public void Dispose()
        {
            _stop = true;
            _wake.Set();
            if (_thread != null && !_thread.Join(1500)) { /* background thread; exits with the domain */ }
            _thread = null;
            _link = Link.Stopped;
        }
    }
}
