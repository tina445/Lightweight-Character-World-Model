"""Tests for python/realtime_p5.py (P5-M2, protocol p5-live-1) over real TCP sockets on 127.0.0.1.

    C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_realtime_p5.py

The server runs in-process on an ephemeral port (not 18765). Reads the train NPZ / raw context episode and
checkpoints/p5t1_C_full_s0/best.pt only. No test split, no training.
Optional: LCWM_LIVE_REPORT=<path> writes the 300-step equivalence/latency record as JSON.
"""
import json
import math
import os
import socket
import sys
import threading
import time
import unittest
from pathlib import Path

import numpy as np
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))
import dataset as ds  # noqa: E402
import model_p5 as M5  # noqa: E402
import preprocess as pp  # noqa: E402
import realtime_p5 as RT  # noqa: E402
import rollout_p5 as R5  # noqa: E402


def scripted_actions(n):
    """Deterministic mixed script: idle, walk, right/left turns, run, stop, sit/stand impulses with idle around."""
    out = []
    for k in range(n):
        p = k % 150
        if p < 6:
            a = [0, 0, 0, 0, 0]
        elif p < 30:
            a = [0.9, 0, 0, 0, 0]
        elif p < 50:
            a = [0.9, 1.0, 0, 0, 0]
        elif p < 70:
            a = [0.9, -0.6, 0, 0, 0]
        elif p < 90:
            a = [1.0, 0, 1, 0, 0]
        elif p < 95:
            a = [0, 0, 0, 0, 0]
        elif p == 95:
            a = [0, 0, 0, 1, 0]
        elif p < 140:
            a = [0, 0, 0, 0, 0]
        elif p == 140:
            a = [0, 0, 0, 0, 1]
        else:
            a = [0, 0, 0, 0, 0]
        out.append([float(x) for x in a])
    return out


class Client:
    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.f = self.sock.makefile("rb")

    def send_raw(self, b):
        self.sock.sendall(b)
        line = self.f.readline()
        return json.loads(line.decode("utf-8")) if line else None

    def req(self, obj):
        return self.send_raw((json.dumps(obj) + "\n").encode("utf-8"))

    def close(self):
        self.f.close()
        self.sock.close()


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eng = RT.Engine(threads=1)
        cls.srv = RT.LiveServer(cls.eng, port=0, idle_timeout=2.0, quiet=True)
        cls.port = cls.srv.server_address[1]
        cls.th = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.th.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def offline(self, actions):
        """rollout_p5.rollout from the recorded s0..s7 with [a0..a6] + live actions -> raw [N,113] (chair prob)."""
        ctx = self.eng.ctx
        acts = np.concatenate([ctx.actions, np.asarray(actions, np.float32)], 0)
        with torch.inference_mode():
            out = R5.rollout(self.eng.model, torch.from_numpy(ctx.states_norm)[None], torch.from_numpy(acts)[None],
                             torch.from_numpy(ctx.env_norm)[None])["states"][0]
        return M5.denormalize(out, self.eng.norm, binary="prob").double().numpy()

    def run_session(self, c, actions):
        r = c.req({"op": "reset", "seq": 0})
        self.assertTrue(r["ok"], r)
        states, ms = [], []
        for k, a in enumerate(actions, 1):
            r = c.req({"op": "step", "seq": k, "action": a})
            self.assertTrue(r["ok"], r)
            self.assertEqual(r["seq"], k)
            states.append(r["state"])
            ms.append(r["inference_ms"])
        return states, ms

    def test_reset(self):
        c = Client(self.port)
        r = c.req({"op": "reset", "seq": 0})
        c.close()
        self.assertTrue(r["ok"])
        self.assertEqual(set(r["state"]), set(RT.STATE_KEYS))
        self.assertNotIn("debug", r["state"])
        self.assertEqual(r["state"]["t"], 7)
        self.assertEqual(set(r["environment"]), {"chair_prefab", "sit_anchor_position", "sit_anchor_rotation"})
        doc = json.loads((RT.RAW_DIR / f"{self.eng.ctx.episode_id}.json").read_text(encoding="utf-8"))
        for k in RT.STATE_KEYS:
            self.assertEqual(r["state"][k], doc["states"][7][k], k)
        self.assertEqual(r["environment"]["sit_anchor_position"], doc["environment"]["sit_anchor_position"])
        self.assertEqual(r["info"]["seed"], RT.DEFAULT_SEED)
        self.assertEqual(r["info"]["protocol"], "p5-live-1")
        ck = r["info"]["checkpoint"]
        self.assertIsInstance(ck, dict)
        self.assertEqual(set(ck), {"run_id", "kind", "epoch", "param_count", "sha256", "hidden_dim"})
        self.assertEqual(ck["run_id"], RT.DEFAULT_CHECKPOINT)
        self.assertEqual(ck["kind"], "C")
        self.assertIsInstance(ck["epoch"], int)
        self.assertEqual(ck["param_count"], 130676)
        self.assertEqual(ck["hidden_dim"], 128)
        self.assertEqual(len(ck["sha256"]), 64)
        self.assertEqual(r["state"]["chair_occupied"], 0)

    def test_300_steps_equal_offline(self):
        acts = scripted_actions(300)
        c = Client(self.port)
        states, ms = self.run_session(c, acts)
        c.close()
        ref = self.offline(acts)
        groups = self.eng.groups
        d = pp.decode_states(ref, groups)
        err = {}
        for k in ("root_position", "root_velocity", "body_position", "muscles", "root_rotation", "body_rotation"):
            live = np.array([s[k] for s in states], np.float64)
            err[k] = float(np.abs(live - np.asarray(d[k])).max())
        occ_live = np.array([s["chair_occupied"] for s in states])
        self.assertTrue(np.array_equal(occ_live, d["chair_occupied"]))
        for k, v in err.items():
            self.assertLess(v, 1e-5, k)       # float32 rounding of the JSON values only
        self.assertEqual([s["t"] for s in states], list(range(8, 308)))
        for s in states:
            for k in ("root_position", "root_velocity", "body_position", "muscles", "root_rotation", "body_rotation"):
                self.assertTrue(all(math.isfinite(x) for x in s[k]))
            self.assertAlmostEqual(sum(x * x for x in s["root_rotation"]), 1.0, places=5)
            self.assertAlmostEqual(sum(x * x for x in s["body_rotation"]), 1.0, places=5)
            self.assertEqual(len(s["muscles"]), 95)
            self.assertIn(s["chair_occupied"], (0, 1))
        p = np.array([s["root_position"] for s in states])
        v = np.array([s["root_velocity"] for s in states])
        p_prev = np.vstack([self.eng.ctx.s7["root_position"], p[:-1]])
        self.assertLess(float(np.abs((p - p_prev) * 30 - v).max()), 1e-3)   # contract rule 6 (abs 1e-3 m/s)
        rep = os.environ.get("LCWM_LIVE_REPORT")
        if rep:
            Path(rep).parent.mkdir(parents=True, exist_ok=True)
            Path(rep).write_text(json.dumps({
                "protocol": RT.PROTOCOL, "info": self.eng.info, "steps": len(states), "max_abs_err_vs_offline": err,
                "chair_occupied_equal": True, "occupied_steps": int(occ_live.sum()),
                "inference_ms": {"mean": float(np.mean(ms)), "p50": float(np.median(ms)), "p95": float(np.percentile(ms, 95)),
                                 "max": float(np.max(ms))},
                "torch_threads": torch.get_num_threads(), "script": "tools/test_realtime_p5.scripted_actions(300)",
            }, indent=1), encoding="utf-8")

    def test_independent_connections(self):
        a1 = scripted_actions(40)
        a2 = [[0.9, -1.0, 1.0, 0, 0]] * 40
        c1, c2 = Client(self.port), Client(self.port)
        for c in (c1, c2):
            self.assertTrue(c.req({"op": "reset", "seq": 0})["ok"])
        s1, s2 = [], []
        for k in range(40):     # interleaved
            s1.append(c1.req({"op": "step", "seq": k + 1, "action": a1[k]})["state"])
            s2.append(c2.req({"op": "step", "seq": k + 1, "action": a2[k]})["state"])
        c1.close()
        c2.close()
        for st, acts in ((s1, a1), (s2, a2)):
            ref = pp.decode_states(self.offline(acts), self.eng.groups)["root_position"]
            self.assertLess(float(np.abs(np.array([s["root_position"] for s in st]) - ref).max()), 1e-5)

    def test_reconnect_and_reset_restart(self):
        acts = scripted_actions(20)
        c = Client(self.port)
        first, _ = self.run_session(c, acts)
        c.close()                                   # drop mid-session
        c = Client(self.port)
        self.assertFalse(c.req({"op": "step", "seq": 1, "action": acts[0]})["ok"])   # new connection has no state
        again, _ = self.run_session(c, acts)        # reset restarts the same fixed context
        third, _ = self.run_session(c, acts)        # reset on the same connection
        c.close()
        self.assertEqual(first, again)
        self.assertEqual(first, third)

    def test_bad_inputs(self):
        c = Client(self.port)
        bad = [
            b"not json\n",
            b"[1,2]\n",
            b'{"op":"step","seq":1,"action":[0.9,0,0,0,0]}\n',              # no reset
            b'{"op":"reset","seq":1}\n',                                     # reset seq must be 0
            b'{"op":"fly","seq":0}\n',
            b'{"op":"reset"}\n',
            b'{"op":"reset","seq":0,"path":"x"}\n',                          # unknown field (no paths)
            b'\xff\xfe\n',
        ]
        for b in bad:
            r = c.send_raw(b)
            self.assertFalse(r["ok"], b)
            self.assertIn("error", r)
        step_bad = [
            [0.9, 0, 0, 0], [0.9, 0, 0, 0, 0, 0], [1.5, 0, 0, 0, 0], [0.5, -1.2, 0, 0, 0], [0.5, 0, 0.5, 0, 0],
            [0, 0.5, 0, 0, 0], [0, 0, 1, 0, 0], [0, 0, 0, 1, 1], [0.9, 0, 0, 1, 0], ["0.9", 0, 0, 0, 0],
            [True, 0, 0, 0, 0], None,
        ]
        for a in step_bad:
            self.assertTrue(c.req({"op": "reset", "seq": 0})["ok"])
            r = c.req({"op": "step", "seq": 1, "action": a})
            self.assertFalse(r["ok"], a)
            self.assertEqual(r["seq"], 1)
            r = c.req({"op": "step", "seq": 2, "action": [0.9, 0, 0, 0, 0]})   # after an error only reset works
            self.assertFalse(r["ok"])
        for raw in (b'{"op":"step","seq":1,"action":[NaN,0,0,0,0]}\n', b'{"op":"step","seq":1,"action":[Infinity,0,0,0,0]}\n',
                    b'{"op":"step","seq":1,"action":[1e999,0,0,0,0]}\n'):
            self.assertTrue(c.req({"op": "reset", "seq": 0})["ok"])
            self.assertFalse(c.send_raw(raw)["ok"], raw)
        self.assertTrue(c.req({"op": "reset", "seq": 0})["ok"])                  # seq order
        self.assertTrue(c.req({"op": "step", "seq": 1, "action": [0.9, 0, 0, 0, 0]})["ok"])
        r = c.req({"op": "step", "seq": 3, "action": [0.9, 0, 0, 0, 0]})
        self.assertFalse(r["ok"])
        self.assertIn("seq must be 2", r["error"])
        self.assertTrue(c.req({"op": "ping", "seq": 5})["ok"])
        self.assertTrue(c.req({"op": "reset", "seq": 0})["ok"])                  # recover
        self.assertTrue(c.req({"op": "step", "seq": 1, "action": [0.9, 0, 0, 0, 0]})["ok"])
        r = c.send_raw(b"{" + b" " * (RT.MAX_LINE + 10) + b"}\n")                 # oversized line closes
        self.assertFalse(r["ok"])
        self.assertEqual(c.f.readline(), b"")
        c.close()

    def test_idle_timeout_closes(self):
        c = Client(self.port)
        self.assertTrue(c.req({"op": "reset", "seq": 0})["ok"])
        time.sleep(2.6)
        self.assertEqual(c.f.readline(), b"")
        c.close()

    def test_engine_rejects_paths(self):
        for bad in ("../x", "C:/x", "a.pt", "p5t1_A_full_s0"):
            with self.assertRaises(SystemExit):
                RT.Engine(checkpoint=bad)

    def test_expanded_c_checkpoints_compatible(self):
        """Completed expanded-C checkpoints (>500k included) load, expose info.checkpoint object, and match offline rollout."""
        candidates = [
            ("p5cap_C_H256_probe1_s0", 256, 308852),
            ("p5cap_C_H384_probe1_s0", 384, 585332),
            ("p5cap_C_H512_probe1_s0", 512, 960116),
            ("p5cap_C_H128h16_probe1_s0", 128, 130676),
            ("p5cap_C_H128sitw_probe1_s0", 128, 130676),
        ]
        present = [c for c in candidates if (RT.CKPT_DIR / c[0] / "best.pt").is_file()]
        if not present:
            self.skipTest("no completed p5cap_C_*_probe1_s0 checkpoints present")
        acts = scripted_actions(30)
        for rid, hdim, nparams in present:
            eng = RT.Engine(checkpoint=rid, threads=1)
            srv = RT.LiveServer(eng, port=0, idle_timeout=5.0, quiet=True)
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                c = Client(srv.server_address[1])
                r0 = c.req({"op": "reset", "seq": 0})
                self.assertTrue(r0["ok"], r0)
                ck = r0["info"]["checkpoint"]
                self.assertIsInstance(ck, dict)
                self.assertEqual(set(ck), {"run_id", "kind", "epoch", "param_count", "sha256", "hidden_dim"})
                self.assertEqual(ck["run_id"], rid)
                self.assertEqual(ck["kind"], "C")
                self.assertEqual(ck["hidden_dim"], hdim)
                self.assertEqual(ck["param_count"], nparams)
                states = []
                for k, a in enumerate(acts, 1):
                    rk = c.req({"op": "step", "seq": k, "action": a})
                    self.assertTrue(rk["ok"], rk)
                    states.append(rk["state"])
                c.close()
                ctx = eng.ctx
                all_a = np.concatenate([ctx.actions, np.asarray(acts, np.float32)], 0)
                with torch.inference_mode():
                    out = R5.rollout(eng.model, torch.from_numpy(ctx.states_norm)[None],
                                     torch.from_numpy(all_a)[None], torch.from_numpy(ctx.env_norm)[None])["states"][0]
                ref = M5.denormalize(out, eng.norm, binary="prob").double().numpy()
                d = pp.decode_states(ref, eng.groups)
                for k in ("root_position", "root_velocity", "body_position", "muscles", "root_rotation", "body_rotation"):
                    live = np.array([s[k] for s in states], np.float64)
                    self.assertLess(float(np.abs(live - np.asarray(d[k])).max()), 1e-5, f"{rid}:{k}")
                self.assertTrue(np.array_equal(np.array([s["chair_occupied"] for s in states]), d["chair_occupied"]), rid)
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
