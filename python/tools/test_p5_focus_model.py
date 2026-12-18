"""CPU regression for python/model_p5_focus.py (P5-M5, 5 anchor + 16 range channels). lcwm env, torch.

    CUDA_VISIBLE_DEVICES= C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_p5_focus_model.py

Reads data/processed/p2_cmu_v1/val.npz and data/normalization/p2_cmu_v1.json only (no test split, no GPU,
no training). Layouts are synthetic, built from the U4-measured room bounds and Table1 half extents.
Covers: sensor geometry (hand cases + brute-force ray march), predicted-pose sensor update, no future-GT
dependence (NaN future), branch independence, save/reload, 5-channel path intact, loss/backward finite.
"""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))
import dataset as ds  # noqa: E402
import model_p5 as M5  # noqa: E402
import model_p5_focus as F5  # noqa: E402
import rollout_p5 as R5  # noqa: E402

NORM = REPO / "data" / "normalization" / "p2_cmu_v1.json"
PROC = REPO / "data" / "processed" / "p2_cmu_v1"
CFG = json.loads((REPO / "data" / "metadata" / "p5_focus_v1_m5_config.json").read_text(encoding="utf-8"))
BOUNDS = CFG["existing"]["room_bounds"]
TABLE_HALF = CFG["existing"]["table_half_extents"]
C, H = 8, 8


def env_of(layouts, anchor=None):
    anchor = torch.zeros(len(layouts), 5) if anchor is None else anchor
    return F5.pack_env(anchor, layouts)


def march(layout, x, z, theta, step=1e-3, max_d=5.0):
    """Reference: first distance along the ray that leaves the room or enters an obstacle."""
    xmin, zmin, xmax, zmax = layout["bounds"]

    def blocked(px, pz):
        if not (xmin <= px <= xmax and zmin <= pz <= zmax):
            return True
        for cx, cz, hx, hz, ang in layout["obstacles"]:
            rx, rz = px - cx, pz - cz
            lx = math.cos(ang) * rx - math.sin(ang) * rz
            lz = math.sin(ang) * rx + math.cos(ang) * rz
            if abs(lx) <= hx and abs(lz) <= hz:
                return True
        return False

    dx, dz = math.sin(theta), math.cos(theta)
    t = 0.0
    while t <= max_d:
        if blocked(x + t * dx, z + t * dz):
            return t
        t += step
    return max_d


def random_layout(rng, n_obs):
    obs = []
    for _ in range(n_obs):
        obs.append([float(rng.uniform(-4.5, 4.5)), float(rng.uniform(-4.5, 4.5)), float(rng.uniform(0.15, 1.0)),
                    float(rng.uniform(0.15, 1.0)), float(rng.uniform(-math.pi, math.pi))])
    return {"bounds": list(BOUNDS), "obstacles": obs}


class TestGeometry(unittest.TestCase):
    def r(self, layout, x, z, yaw):
        env = env_of([layout])
        return F5.ranges(env, torch.tensor([[x, 0., z]]), torch.tensor([yaw]))[0] * 5.0

    def test_empty_room_axes_clockwise(self):
        lay = {"bounds": [-2., -3., 4., 1.], "obstacles": []}
        d = self.r(lay, 0., 0., 0.)
        # index 0 = forward (+Z), 4 = right (+X), 8 = back (-Z), 12 = left (-X); clockwise from above.
        torch.testing.assert_close(d[[0, 4, 8, 12]], torch.tensor([1., 4., 3., 2.]), atol=1e-5, rtol=0)
        d2 = self.r(lay, 0., 0., math.pi / 2)  # facing +X: forward=+X, right=-Z
        torch.testing.assert_close(d2[[0, 4, 8, 12]], torch.tensor([4., 3., 2., 1.]), atol=1e-5, rtol=0)
        torch.testing.assert_close(d[2], torch.tensor(math.sqrt(2.)), atol=1e-5, rtol=0)  # 45 deg to corner (1,1)

    def test_clamp_outside_inside(self):
        lay = {"bounds": [-20., -20., 20., 20.], "obstacles": [[0., 3., 0.5, 0.5, 0.]]}
        d = self.r(lay, 0., 0., 0.)
        self.assertAlmostEqual(float(d[0]), 2.5, places=5)
        self.assertAlmostEqual(float(d[8]), 5.0, places=5)  # clamped at 5 m
        self.assertTrue(torch.all(self.r(lay, 0., 3.2, 1.0) == 0))  # inside solid
        self.assertTrue(torch.all(self.r(lay, 25., 0., 0.3) == 0))  # outside room

    def test_rotated_obstacle_sign(self):
        # Long thin box rotated +90 deg (Unity Euler Y): local X (half 2.0) maps to world -Z.
        lay = {"bounds": [-20., -20., 20., 20.], "obstacles": [[3., 0., 2.0, 0.1, math.pi / 2]]}
        d = self.r(lay, 0., 0., math.pi / 2)  # facing +X toward the box
        self.assertAlmostEqual(float(d[0]), 2.9, places=4)
        d = self.r(lay, 3., -4., 0.)  # below it, facing +Z: box spans z in [-2, 2]
        self.assertAlmostEqual(float(d[0]), 2.0, places=4)

    def test_padding_and_batch(self):
        a = {"bounds": list(BOUNDS), "obstacles": [[1., 1., 0.4, 0.3, 0.2]]}
        b = {"bounds": list(BOUNDS), "obstacles": [[1., 1., 0.4, 0.3, 0.2], [-2., 2., 0.5, 0.5, 0.]]}
        env = env_of([a, b])
        self.assertEqual(env.shape, (2, 9 + 12))
        solo = env_of([a])
        pos, yaw = torch.tensor([[0., 0., 0.]]), torch.tensor([0.3])
        torch.testing.assert_close(F5.ranges(env[:1], pos, yaw), F5.ranges(solo, pos, yaw))

    def test_brute_force_march(self):
        rng = np.random.default_rng(0)
        lays, poses, yaws = [], [], []
        for i in range(24):
            lay = random_layout(rng, int(rng.integers(0, 6)))
            lay["obstacles"].append([0.3, -0.5, TABLE_HALF[0], TABLE_HALF[1], float(rng.uniform(-3, 3))])
            lays.append(lay)
            poses.append([float(rng.uniform(-5.6, 5.6)), 0., float(rng.uniform(-5.6, 5.6))])
            yaws.append(float(rng.uniform(-math.pi, math.pi)))
        env = env_of(lays)
        got = F5.ranges(env, torch.tensor(poses), torch.tensor(yaws)) * 5.0
        worst = 0.0
        for i, lay in enumerate(lays):
            for k in range(16):
                ref = march(lay, poses[i][0], poses[i][2], yaws[i] + k * math.pi / 8)
                worst = max(worst, abs(ref - float(got[i, k])))
        print(f"\n[ray march max abs err m] {worst:.5f}")
        self.assertLess(worst, 2e-3)

    def test_gradient_finite_on_axis(self):
        lay = {"bounds": list(BOUNDS), "obstacles": [[1., 2., 0.5, 0.5, 0.]]}
        pad = {"bounds": list(BOUNDS), "obstacles": [[1., 2., 0.5, 0.5, 0.], [-3., 0., 0.4, 0.4, 0.]]}
        env = env_of([lay, pad])[:1]  # keep a zero-padded obstacle slot
        for yaw0 in (0., math.pi / 2, math.pi, -math.pi / 2):
            pos = torch.tensor([[0.5, 0., 0.]], requires_grad=True)
            yaw = torch.tensor([yaw0], requires_grad=True)
            out = F5.ranges(env, pos, yaw)
            self.assertTrue(torch.isfinite(out).all())
            out.sum().backward()
            self.assertTrue(torch.isfinite(pos.grad).all() and torch.isfinite(yaw.grad).all())

    def test_pack_env_validation(self):
        ok = {"bounds": list(BOUNDS), "obstacles": []}
        with self.assertRaises(ValueError):
            F5.pack_env(torch.zeros(2, 5), [ok])
        with self.assertRaises(ValueError):
            F5.pack_env(torch.zeros(1, 5), [{"bounds": [1., 0., 0., 1.], "obstacles": []}])
        with self.assertRaises(ValueError):
            F5.pack_env(torch.zeros(1, 5), [{"bounds": list(BOUNDS), "obstacles": [[0., 0., 0., 1., 0.]]}])
        with self.assertRaises(ValueError):
            F5.pack_env(torch.full((1, 5), float("nan")), [ok])
        with self.assertRaises(ValueError):
            F5.ranges(torch.zeros(1, 10), torch.zeros(1, 3), torch.zeros(1))


class TestModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(4)
        cls.norm = M5.load_norm_torch(NORM)
        cls.split = ds.load_split(PROC / "val.npz", NORM)
        cls.val = ds.WindowDataset(cls.split, context=C, horizon=H)
        rng = np.random.default_rng(3)
        idx = rng.choice(len(cls.val), 6, replace=False)
        items = [cls.val[i] for i in idx]
        cls.batch = {k: torch.tensor(np.stack([it[k] for it in items])) for k in ("states", "actions", "env")}
        lays = [random_layout(rng, 3) for _ in idx]
        cls.env = F5.pack_env(cls.batch["env"], lays)  # anchor already normalized by WindowDataset

    def make(self, seed=0):
        torch.manual_seed(seed)
        return F5.build_model("C", self.norm, M5.default_config("C")).eval()

    def test_budget_and_config(self):
        m = self.make()
        n = M5.check_param_budget(m)
        print(f"\n[param_count FocusC] {n}")
        self.assertEqual(m.config["env_dim"], 21)
        self.assertEqual(m.gru.input_size, 32 + 5 + 21 + M5.REL_DIM)
        with self.assertRaises(ValueError):
            F5.build_model("B", self.norm)
        base = M5.build_model("C", self.norm)  # 5-channel path unchanged
        self.assertEqual(base.config["env_dim"], 5)
        self.assertEqual(n - M5.count_parameters(base), 16 * 3 * 128)

    def test_sensor_uses_predicted_pose(self):
        m = self.make()
        s, a = self.batch["states"], self.batch["actions"]
        ctx, act, _ = R5.split_window(s, a, C, H)
        seen = []
        orig = F5.ranges

        def spy(env, pos, yaw, angles=None):
            seen.append((pos.detach().clone(), yaw.detach().clone()))
            return orig(env, pos, yaw, angles)

        F5.ranges = spy
        try:
            with torch.no_grad():
                carry = R5.warmup(m, ctx, act[:, :C], self.env)
                n0 = len(seen)
                poses = [(carry["pos"].clone(), carry["yaw"].clone())]
                cc = dict(carry)
                for k in range(C, act.shape[1]):
                    _, _, cc = R5.step(m, cc, act[:, k], self.env)
                    poses.append((cc["pos"].clone(), cc["yaw"].clone()))
        finally:
            F5.ranges = orig
        gpos, gyaw = m.pose_of(ctx)
        for t in range(C):  # context steps read GT pose
            torch.testing.assert_close(seen[t][0], gpos[:, t])
            torch.testing.assert_close(seen[t][1], gyaw[:, t])
        for j in range(n0, len(seen)):  # afterwards: the carry's predicted pose
            torch.testing.assert_close(seen[j][0], poses[j - n0][0])
            torch.testing.assert_close(seen[j][1], poses[j - n0][1])
        self.assertEqual(len(seen) - n0, act.shape[1] - C)

    def test_future_nan_and_branches(self):
        m = self.make()
        s, a = self.batch["states"], self.batch["actions"]
        ctx, act, _ = R5.split_window(s, a, C, H)
        poisoned = s.clone()
        poisoned[:, C:] = float("nan")
        with torch.no_grad():
            out = R5.rollout(m, ctx, act, self.env)
            out2 = R5.rollout(m, poisoned[:, :C], act, self.env)
        self.assertTrue(torch.isfinite(out["states"]).all())
        torch.testing.assert_close(out["states"], out2["states"], rtol=0, atol=0)
        with torch.no_grad():
            carry = R5.warmup(m, ctx, act[:, :C], self.env)
            keep = {k: v.clone() for k, v in carry.items()}
            fut = act[:, C:]
            alt = fut.clone()
            alt[..., 0] = 1.0 - alt[..., 0]
            b1, b2 = R5.branch_rollout(m, carry, [fut, alt], self.env)
            solo = R5.rollout_from(m, carry, fut, self.env)
        for k in keep:
            torch.testing.assert_close(carry[k], keep[k], rtol=0, atol=0)
        torch.testing.assert_close(b1["states"], solo["states"], rtol=0, atol=0)
        self.assertGreater(float((b1["states"] - b2["states"]).abs().max()), 0.0)

    def test_env_static_layout_matters(self):
        m = self.make()
        s, a = self.batch["states"], self.batch["actions"]
        ctx, act, _ = R5.split_window(s, a, C, H)
        empty = F5.pack_env(self.batch["env"], [{"bounds": list(BOUNDS), "obstacles": []}] * len(s))
        with torch.no_grad():
            o1 = R5.rollout(m, ctx, act, self.env)["states"]
            o2 = R5.rollout(m, ctx, act, empty)["states"]
        self.assertGreater(float((o1 - o2).abs().max()), 0.0)

    def test_loss_backward_finite(self):
        m = self.make().train()
        cfg = M5.default_loss_config("C")
        batch = dict(self.batch, env=self.env)
        total, logs = M5.compute_loss(m, batch, self.norm, cfg)
        total.backward()
        self.assertTrue(math.isfinite(logs["total"]))
        for name, p in m.named_parameters():
            self.assertTrue(torch.isfinite(p.grad).all(), name)

    def test_save_reload(self):
        m = self.make(seed=5)
        s, a = self.batch["states"], self.batch["actions"]
        ctx, act, _ = R5.split_window(s, a, C, H)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "focus.pt"
            F5.save_checkpoint(p, m, self.norm, loss_config=M5.default_loss_config("C"), epoch=1,
                               metrics={"val": 1.0}, train_config={"lr": 1e-3})
            m2, norm2, ck = F5.load_checkpoint(p)
            self.assertEqual(ck["model_class"], "FocusC")
            self.assertEqual(ck["model_config"]["sensor_version"], 1)
            m2.eval()
            with torch.no_grad():
                o1 = R5.rollout(m, ctx, act, self.env)["states"]
                o2 = R5.rollout(m2, ctx, act, self.env)["states"]
            torch.testing.assert_close(o1, o2, rtol=0, atol=0)
            pb = Path(d) / "base.pt"
            M5.save_checkpoint(pb, M5.build_model("C", self.norm), self.norm)
            with self.assertRaises(ValueError):
                F5.load_checkpoint(pb)
            self.assertIs(type(F5.load_any_checkpoint(pb)[0]), M5.LatentDeltaModel)
            self.assertIs(type(F5.load_any_checkpoint(p)[0]), F5.FocusC)

    def test_load_checkpoint_real_train_config(self):
        # P5-M8: real train_p5 checkpoints keep a TorchVersion in train_config; weights_only=True refused them.
        m = self.make(seed=6)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "focus_tv.pt"
            F5.save_checkpoint(p, m, self.norm, loss_config=M5.default_loss_config("C"), epoch=1,
                               metrics={"val": 1.0}, train_config={"lr": 1e-3, "torch": torch.__version__})
            with self.assertRaises(Exception):
                torch.load(p, map_location="cpu", weights_only=True)
            m2, _, ck = F5.load_checkpoint(p)
            self.assertEqual(ck["model_class"], "FocusC")
            for k, v in m.state_dict().items():
                self.assertTrue(torch.equal(v, m2.state_dict()[k]), k)
            self.assertIs(type(F5.load_any_checkpoint(p)[0]), F5.FocusC)

    def test_split_env(self):
        rng = np.random.default_rng(1)
        n = len(self.split["ep_state_offsets"]) - 1
        split = dict(self.split, layout_ids=np.array([f"L{i % 3}" for i in range(n)]))
        doc = {"dataset": self.split["norm"]["raw"]["dataset"], "target_chair_excluded": True,
               "layouts": {f"L{i}": random_layout(rng, i + 1) for i in range(3)}}
        env = F5.split_env(split, doc)
        self.assertEqual(env.shape, (n, 9 + 6 * 3))
        torch.testing.assert_close(env[:, :5], torch.tensor(ds.normalize_env(self.split["env"], self.split["norm"])))
        with self.assertRaises(ValueError):
            F5.split_env(split, dict(doc, target_chair_excluded=False))


if __name__ == "__main__":
    unittest.main()
