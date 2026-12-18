"""Tests for python/evaluate.py and python/evaluate_efficiency.py (P3-E1).

    C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/evaluate_tests.py
Uses the real val split and the fixed window manifest (run `evaluate.py windows` first). No training.
"""
import copy
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate as ev  # noqa: E402  (sets PATH for MKL before numpy)
import numpy as np  # noqa: E402
from preprocess import quat_to_matrix, yaw_to_quat  # noqa: E402

CFG = ev.load_config("python/configs/eval_p2_cmu_v1.json")


class Geometry(unittest.TestCase):
    def test_yaw_wrap(self):
        d = ev.wrap_deg(np.radians(179.0) - np.radians(-179.0))
        self.assertAlmostEqual(float(d), 2.0, places=9)

    def test_yaw_matrix_matches_preprocess(self):
        y = np.array([0.3, -2.0, 3.1])
        np.testing.assert_allclose(ev.yaw_matrix(y), quat_to_matrix(yaw_to_quat(y)), atol=1e-12)

    def test_geodesic(self):
        r = quat_to_matrix(np.array([math.sin(math.radians(15)), 0, 0, math.cos(math.radians(15))]))
        self.assertAlmostEqual(float(ev.geodesic_deg(np.eye(3), r)), 30.0, places=6)

    def test_pelvis_world(self):
        L = ev.Layout(ev.load_split(ev.rpath(CFG["splits"]["val"]), ev.rpath(CFG["normalization"]))["norm"]["raw"],
                      0.5)
        x = np.zeros(L.dim)
        x[L.root_pos] = [1.0, 0.0, 2.0]
        x[L.root_yaw] = [1.0, 0.0]          # yaw +90 deg
        x[L.body_pos] = [1.0, 2.0, 0.0]     # root-local / human_scale
        x[L.body_6d] = [1, 0, 0, 0, 1, 0]   # identity
        p, r = ev.pelvis_world(x, L)
        np.testing.assert_allclose(p, [1.0, 1.0, 1.5], atol=1e-12)  # R_y(90)·(0.5,1,0) = (0,1,-0.5)
        self.assertAlmostEqual(float(ev.geodesic_deg(r, ev.yaw_matrix(np.array(math.pi / 2)))), 0.0, places=6)


class Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.split = ev.load_split(ev.rpath(CFG["splits"]["val"]), ev.rpath(CFG["normalization"]))
        cls.man = ev.load_manifest(CFG, "val")

    def test_window_rules(self):
        C = CFG["context"]
        lens = ev.episode_lengths(self.split)
        for w in self.man["windows"]:
            self.assertEqual(w["t0"] % CFG["window"]["stride"], 0)
            self.assertEqual(w["max_h"], min(max(CFG["horizons"]), lens[w["episode"]] - w["t0"] - C))
            self.assertGreaterEqual(w["max_h"], 1)
        for h in CFG["horizons"]:
            ph = self.man["per_horizon"][str(h)]
            self.assertEqual(ph["n_episodes_excluded"], int((lens < C + h).sum()))
            self.assertEqual(ph["n_windows"], sum(w["max_h"] >= h for w in self.man["windows"]))

    def test_manifest_mismatch_detected(self):
        bad = copy.deepcopy(CFG)
        bad["window"]["stride"] = 7
        with self.assertRaises(RuntimeError):
            ev.load_manifest(bad, "val")

    def test_predictor_gets_context_only(self):
        C = CFG["context"]
        s_norm = ev.normalize_states(self.split["states"], self.split["norm"])
        acts = self.split["actions"]
        so, ao = self.split["ep_state_offsets"], self.split["ep_action_offsets"]
        seen = []

        def spy(ctx, act, env, H, **kw):
            self.assertEqual(kw, {})                       # no oracle input for a normal predictor
            self.assertEqual(ctx.shape[1:], (C, s_norm.shape[1]))
            self.assertEqual(act.shape[1:], (C - 1 + H, 5))
            seen.append((ctx, act, H))
            return np.repeat(ctx[:, -1:], H, axis=1)

        ev.evaluate_predictor(spy, CFG, "val")
        # every context row equals some manifest window's GT context, and its actions end inside the episode
        by_h = {}
        for w in self.man["windows"]:
            by_h.setdefault(w["max_h"], []).append(w)
        k = 0
        for H, g in sorted(by_h.items()):
            for b in range(0, len(g), 256):
                ctx, act, HH = seen[k]
                k += 1
                self.assertEqual(HH, H)
                for i, w in enumerate(g[b:b + 256]):
                    s0, a0 = int(so[w["episode"]]) + w["t0"], int(ao[w["episode"]]) + w["t0"]
                    np.testing.assert_array_equal(ctx[i], s_norm[s0:s0 + C])
                    np.testing.assert_array_equal(act[i], acts[a0:a0 + C - 1 + H])
                    self.assertLessEqual(a0 + C - 1 + H, int(ao[w["episode"] + 1]))
        self.assertEqual(k, len(seen))

    def test_gt_oracle_zero(self):
        d = ev.evaluate_predictor(ev.gt_predictor, CFG, "val")
        for r in d["per_horizon"]:
            for m in ("root_pos_err_m", "yaw_err_deg", "muscle_mae", "muscle_mae_active", "pelvis_pos_err_m"):
                self.assertEqual(r[f"{m}_mean"], 0.0, m)
            self.assertLess(r["pelvis_rot_err_deg_mean"], 1e-3)   # arccos near 1 in float64
            self.assertEqual(r["chair_acc"], 1.0)

    def test_hold_h1_matches_manual(self):
        d = ev.evaluate_predictor(ev.hold_predictor, CFG, "val")
        C = CFG["context"]
        st = self.split["states"].astype(np.float64)
        so = self.split["ep_state_offsets"]
        e = []
        for w in self.man["windows"]:
            s0 = int(so[w["episode"]]) + w["t0"]
            e.append(np.linalg.norm(st[s0 + C, 0:3] - st[s0 + C - 1, 0:3]))
        self.assertAlmostEqual(d["per_horizon"][0]["root_pos_err_m_mean"], float(np.mean(e)), places=5)

    def test_bad_shape_rejected(self):
        with self.assertRaises(ValueError):
            ev.evaluate_predictor(lambda c, a, e, H: c[:, -1:], CFG, "val")


class Efficiency(unittest.TestCase):
    """Tool test on a stand-in torch module (not model B/C; its numbers are not results)."""

    def test_tools(self):
        import torch
        import evaluate_efficiency as ef

        class StandIn(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.enc = torch.nn.Sequential(torch.nn.Linear(113, 128), torch.nn.ReLU(), torch.nn.Linear(128, 32))
                self.gru = torch.nn.GRUCell(42, 128)
                self.proj = torch.nn.Linear(128, 32)
                self.dec = torch.nn.Sequential(torch.nn.Linear(32, 128), torch.nn.ReLU(), torch.nn.Linear(128, 113))

        m = StandIn()
        n = ef.count_parameters(m)
        self.assertEqual(n["total"], sum(p.numel() for p in m.parameters()))
        self.assertEqual(sum(n["by_module"].values()), n["total"])
        self.assertGreaterEqual(ef.weight_bytes(m)["state_dict_bytes"], n["total"] * 4)

        def make_inputs(dev, b):
            return {"s": torch.randn(b, 8, 113, device=dev), "a": torch.randn(b, 70, 5, device=dev),
                    "c": torch.randn(b, 5, device=dev), "h": torch.zeros(b, 128, device=dev)}

        def step(model, x):
            z = model.proj(x["h"])
            h = model.gru(torch.cat([z, x["a"][:, 0], x["c"]], -1), x["h"])
            return model.dec(model.proj(h))

        def rollout(model, x, frames):
            h = x["h"]
            for t in range(8):
                h = model.gru(torch.cat([model.enc(x["s"][:, t]), x["a"][:, t], x["c"]], -1), h)
            outs = []
            for t in range(frames):
                z = model.proj(h)
                outs.append(model.dec(z))
                h = model.gru(torch.cat([z, x["a"][:, 7 + t], x["c"]], -1), h)
            return torch.stack(outs, 1)

        r = ef.benchmark_inference(m, step, rollout, make_inputs, warmup=3, iters=5)
        for dev, v in r["devices"].items():
            if "skipped" in v:
                continue
            for k in ("single_step", "rollout_60"):
                self.assertTrue(math.isfinite(v[k]["mean_ms"]) and v[k]["mean_ms"] > 0, (dev, k))
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        with ef.TrainingMeter(dev) as tm:
            mm = copy.deepcopy(m).to(dev)
            opt = torch.optim.Adam(mm.parameters(), 1e-3)
            loss = mm.dec(mm.enc(torch.randn(64, 113, device=dev))).pow(2).mean()
            loss.backward()
            opt.step()
        self.assertGreater(tm.result["train_time_s"], 0)
        if dev == "cuda":
            self.assertGreater(tm.result["peak_vram_allocated_mib"], 0)


if __name__ == "__main__":
    unittest.main()
