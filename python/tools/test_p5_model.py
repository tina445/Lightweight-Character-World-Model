"""Tests for python/model_p5.py and python/rollout_p5.py (P5-M1). lcwm env, torch.

    C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_p5_model.py

Reads data/processed/p2_cmu_v1/val.npz and data/normalization/p2_cmu_v1.json only (no test split).
No epoch training: the overfit test runs a fixed number of steps on one batch of 64 windows.
"""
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
import rollout_p5 as R5  # noqa: E402

NORM = REPO / "data" / "normalization" / "p2_cmu_v1.json"
PROC = REPO / "data" / "processed" / "p2_cmu_v1"
C, H = 8, 8
KINDS = ("A", "B", "C")


def batch_from(dset, idx):
    items = [dset[i] for i in idx]
    return {k: torch.tensor(np.stack([it[k] for it in items])) for k in ("states", "actions", "env")}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(4)
        cls.norm = M5.load_norm_torch(NORM)
        cls.split = ds.load_split(PROC / "val.npz", NORM)
        cls.val = ds.WindowDataset(cls.split, context=C, horizon=H)

    def make(self, kind, seed=0):
        torch.manual_seed(seed)
        return M5.build_model(kind, self.norm).eval()

    def vbatch(self, n=16, seed=1):
        idx = np.random.default_rng(seed).choice(len(self.val), n, replace=False)
        return batch_from(self.val, idx)


class TestBudgetAndLoss(Base):
    def test_param_budget(self):
        for k in KINDS:
            n = M5.check_param_budget(self.make(k))
            print(f"\n[param_count {k}] {n}")
            self.assertLessEqual(n, 500_000)
        self.assertEqual(M5.count_parameters(self.make("B")), M5.count_parameters(self.make("C")))

    def test_latent_and_hidden_sizes(self):
        a, b = self.make("A"), self.make("B")
        self.assertEqual(a.gru.hidden_size, 128)
        self.assertEqual(a.gru.input_size, 113 + 5 + 5 + 4)        # A: state itself, no compression
        self.assertEqual(b.gru.hidden_size, 128)
        self.assertEqual(b.proj.out_features, 32)                     # B/C latent 32
        self.assertFalse(hasattr(a, "encoder"))

    def test_recon_only_bc_and_logs(self):
        b = self.vbatch(8)
        for k in KINDS:
            cfg = M5.default_loss_config(k)
            cfg["w_recon"] = 1.0                                       # forced off for A anyway
            tot, logs = M5.compute_loss(self.make(k), b, self.norm, cfg)
            self.assertTrue(torch.is_tensor(tot) and tot.dim() == 0)
            self.assertIsInstance(logs["total"], float)
            self.assertEqual("recon" in logs, k != "A")
            self.assertEqual("multi" in logs, k == "C")
            for key in ("single/chair_occupied", "single/delta_pos", "single/delta_yaw"):
                self.assertIn(key, logs)
            self.assertTrue(math.isfinite(logs["total"]))

    def test_constant_channels_excluded_and_pinned(self):
        cm = self.norm["constant_mask"]
        b = self.vbatch(8)
        for k in KINDS:
            m = self.make(k)
            with torch.no_grad():
                out = R5.rollout(m, b["states"][:, :C], b["actions"][:, :C + H - 1], b["env"])["states"]
            body_const = cm.clone()
            body_const[:8] = False                                     # root channels follow accumulation
            self.assertTrue(torch.all(out[..., body_const] == 0))
            # root_position.y held from the last GT context state
            y_gt = b["states"][:, C - 1, 1]
            self.assertTrue(torch.allclose(out[..., 1], y_gt[:, None].expand_as(out[..., 1]), atol=1e-6))

    def test_chair_bce_logit(self):
        m = self.make("A")
        with torch.no_grad():
            m.head_bin.bias.fill_(5.0)
            s1, _, x1, *_ = m.step(*self._carry_args(m))
        self.assertGreater(float(s1[0, 112]), 1.0)                    # logit, not probability
        self.assertTrue(0.99 < float(x1[0, 112]) <= 1.0)              # A feeds back a probability
        p = M5.denormalize(s1, self.norm, binary="prob")
        self.assertTrue(0.0 <= float(p[0, 112]) <= 1.0)

    def _carry_args(self, m):
        b = self.vbatch(2)
        s = b["states"][:, 0]
        pos, yaw = m.pose_of(s)
        return m.input_from_gt(s), M5.init_hidden(m, 2, s.device), b["actions"][:, 0], b["env"], pos, yaw


class TestAccumulation(Base):
    def test_gt_delta_roundtrip_on_val(self):
        so = self.split["ep_state_offsets"]
        for e in range(0, len(so) - 1, 7):
            s = torch.tensor(self.split["states"][so[e]:so[e + 1]])
            sn = M5.normalize(s, self.norm)[None]
            d = M5.gt_deltas(sn, self.norm)[0].double()
            m = self.make("B")
            pos, yaw = [t.double() for t in m.pose_of(sn[0, :1])]
            pos, yaw = pos[0], yaw[0]
            p_ref, y_ref = [t.double() for t in m.pose_of(sn[0])]
            for t in range(d.shape[0]):
                pos, yaw, dw = M5.accumulate(pos, yaw, d[t])
            self.assertLess(float((pos - p_ref[-1]).abs().max()), 1e-4)
            self.assertLess(abs(float(M5.wrap_angle(yaw - y_ref[-1]))), 1e-4)

    def test_stationary_and_spin_across_pi(self):
        pos, yaw = torch.tensor([1.0, 0.0, -2.0], dtype=torch.float64), torch.tensor(3.0, dtype=torch.float64)
        p0, y0 = pos.clone(), yaw.clone()
        for _ in range(300):
            pos, yaw, _ = M5.accumulate(pos, yaw, torch.zeros(3, dtype=torch.float64))
        self.assertTrue(torch.equal(pos, p0) and torch.equal(yaw, y0))   # stop: no drift at all
        # spin in place +0.05 rad/step for 2 full turns, crossing +-pi several times
        n, step = int(round(4 * math.pi / 0.05)), 0.05
        yaws = [yaw]
        for _ in range(n):
            pos, yaw, _ = M5.accumulate(pos, yaw, torch.tensor([0.0, 0.0, step], dtype=torch.float64))
            yaws.append(yaw)
        self.assertTrue(torch.equal(pos, p0))
        yaws = torch.stack(yaws)
        st = torch.zeros(len(yaws), 113, dtype=torch.float64)
        st[:, 0], st[:, 2], st[:, 6], st[:, 7] = 1.0, -2.0, torch.sin(yaws), torch.cos(yaws)
        norm64 = {"state_mean": torch.zeros(113, dtype=torch.float64), "state_std": torch.ones(113, dtype=torch.float64)}
        d = M5.gt_deltas(st[None], norm64)[0]
        self.assertLess(float((d[:, 2] - step).abs().max()), 1e-9)       # no 2*pi jump at the boundary
        self.assertLess(float(d[:, :2].abs().max()), 1e-12)
        # then spin back: returns to the start yaw (round trip)
        for _ in range(n):
            pos, yaw, _ = M5.accumulate(pos, yaw, torch.tensor([0.0, 0.0, -step], dtype=torch.float64))
        self.assertLess(abs(float(M5.wrap_angle(yaw - y0))), 1e-9)

    def test_frame_convention(self):
        # yaw +90 deg (facing +X in Unity): local forward (dz) moves +X, local right (dx) moves -Z
        y = torch.tensor(math.pi / 2)
        p, _, _ = M5.accumulate(torch.zeros(3), y, torch.tensor([0.0, 1.0, 0.0]))
        self.assertTrue(torch.allclose(p, torch.tensor([1.0, 0.0, 0.0]), atol=1e-6))
        p, _, _ = M5.accumulate(torch.zeros(3), y, torch.tensor([1.0, 0.0, 0.0]))
        self.assertTrue(torch.allclose(p, torch.tensor([0.0, 0.0, -1.0]), atol=1e-6))
        # matches preprocess yaw = atan2(fwd.x, fwd.z): GT walking forward has dz > 0, |dx| small
        so = self.split["ep_state_offsets"]
        sn = M5.normalize(torch.tensor(self.split["states"][so[0]:so[1]]), self.norm)[None]
        a = torch.tensor(self.split["actions"][self.split["ep_action_offsets"][0]:self.split["ep_action_offsets"][1]])
        d = M5.gt_deltas(sn, self.norm)[0]
        moving = a[:, 0] > 0.5
        if bool(moving.any()):
            self.assertGreater(float(d[moving, 1].mean()), 0.0)
            self.assertGreater(float(d[moving, 1].mean()), 3 * float(d[moving, 0].abs().mean()))

    def test_compose_with_gt_delta_reproduces_root(self):
        b = self.vbatch(8)
        s = b["states"]
        m = self.make("C")
        gtd = M5.gt_deltas(s, m)
        pos, yaw = m.pose_of(s)
        for t in range(s.shape[1] - 1):
            out, _, _ = m.compose(s[:, t + 1].clone(), pos[:, t], yaw[:, t], gtd[:, t])
            # position, yaw sin/cos exact up to float; velocity = displacement * 30 (contract tolerance)
            self.assertLess(float((out[:, [0, 2, 6, 7]] - s[:, t + 1, [0, 2, 6, 7]]).abs().max()), 1e-3)
            v_rec = s[:, t + 1, 3:6] * m.state_std[3:6] + m.state_mean[3:6]
            v_out = out[:, 3:6] * m.state_std[3:6] + m.state_mean[3:6]
            self.assertLess(float((v_out - v_rec).abs().max()), 2e-3)

    def test_delta_loss_wraps_yaw(self):
        m = self.make("B")
        pred = torch.tensor([[[0.0, 0.0, math.pi - 0.01]]])
        tgt = torch.tensor([[[0.0, 0.0, -math.pi + 0.01]]])
        l, parts = M5.delta_loss(pred, tgt, m)
        self.assertAlmostEqual(float(parts["yaw"]), (0.02 / 0.05) ** 2, places=4)


class TestNoLeakAndBranches(Base):
    def test_future_gt_replacement_invariance(self):
        b = self.vbatch(16)
        s, a, c = b["states"], b["actions"], b["env"]
        poisoned = s.clone()
        poisoned[:, C:] = float("nan")
        for k in KINDS:
            m = self.make(k)
            with torch.no_grad():
                o1 = R5.rollout(m, s[:, :C], a[:, :C + H - 1], c)
                o2 = R5.rollout(m, poisoned[:, :C], a[:, :C + H - 1], c)
                long1 = R5.rollout_from(m, R5.warmup(m, s[:, :C], a[:, :C], c), a[:, C:], c)
            self.assertTrue(torch.equal(o1["states"], o2["states"]), k)
            self.assertTrue(torch.isfinite(o1["states"]).all(), k)
            self.assertTrue(torch.isfinite(long1["states"]).all(), k)
            # teacher forcing at step t only reads s_0..s_t
            tf1, _ = R5.teacher_forced(m, s[:, :-1], a, c)
            tf2, _ = R5.teacher_forced(m, poisoned[:, :-1], a, c)
            self.assertTrue(torch.equal(tf1[:, :C], tf2[:, :C]), k)

    def test_branch_isolation(self):
        b = self.vbatch(4)
        s, a, c = b["states"], b["actions"], b["env"]
        K = 30
        base = torch.zeros(4, K, 5)
        fwd = base.clone(); fwd[..., 0] = 0.9
        run = fwd.clone(); run[..., 2] = 1
        left = fwd.clone(); left[..., 1] = -1
        right = fwd.clone(); right[..., 1] = 1
        branches = [base, fwd, run, left, right]
        for k in KINDS:
            m = self.make(k)
            with torch.no_grad():
                carry = R5.warmup(m, s[:, :C], a[:, :C], c)
                snap = {kk: v.clone() for kk, v in carry.items()}
                outs = R5.branch_rollout(m, carry, branches, c)
                for kk in carry:
                    self.assertTrue(torch.equal(carry[kk], snap[kk]), (k, kk))   # source untouched
                for br, o in zip(branches, outs):                            # each equals a solo run
                    solo = R5.rollout_from(m, R5.clone_carry(snap, 1)[0], br, c)
                    self.assertTrue(torch.equal(solo["states"], o["states"]), k)
                # mutating one branch's carry does not affect another's
                outs[0]["carry"]["h"].add_(100.0)
                outs[0]["carry"]["pos"].add_(100.0)
                again = R5.rollout_from(m, R5.clone_carry(snap, 1)[0], branches[1], c)
                self.assertTrue(torch.equal(again["states"], outs[1]["states"]), k)
                cl = R5.clone_carry(snap, 3)
                self.assertEqual(len(cl), 3)
                self.assertNotEqual(cl[0]["h"].data_ptr(), cl[1]["h"].data_ptr())

    def test_action_dependency(self):
        b = self.vbatch(4)
        s, a, c = b["states"], b["actions"], b["env"]
        for k in KINDS:
            m = self.make(k)
            carry = R5.warmup(m, s[:, :C], a[:, :C], c)
            act = torch.zeros(4, 1, 5, requires_grad=True)
            out = R5.rollout_from(m, carry, act, c)
            out["delta"].abs().sum().backward()
            g = act.grad[:, 0]
            # the motion head receives the action directly: nonzero gradient on every action channel
            self.assertTrue(bool((g.abs().sum(0) > 0).all()), (k, g))
            with torch.no_grad():
                d0 = R5.rollout_from(m, carry, torch.zeros(4, 5, 5), c)["delta"]
                f = torch.zeros(4, 5, 5); f[..., 0] = 1.0
                d1 = R5.rollout_from(m, carry, f, c)["delta"]
            self.assertFalse(torch.equal(d0, d1), k)

    def test_debug_free_inputs(self):
        # rollout signatures take only states (context), actions and env; window items carry no debug
        it = self.val[0]
        self.assertEqual(set(it), {"states", "actions", "env", "episode", "start"})


class TestTrainability(Base):
    def test_single_batch_overfit(self):
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        b = {k: v.to(dev) for k, v in self.vbatch(64, seed=3).items()}
        norm = M5.norm_to(self.norm, dev)
        for k in KINDS:
            torch.manual_seed(0)
            m = M5.build_model(k, norm).to(dev).train()
            cfg = M5.default_loss_config(k)
            opt = torch.optim.Adam(m.parameters(), lr=1e-3)
            first = None
            for i in range(300):
                tot, logs = M5.compute_loss(m, b, norm, cfg)
                opt.zero_grad()
                tot.backward()
                opt.step()
                first = first if first is not None else logs
            print(f"\n[overfit {k}] total {first['total']:.4f} -> {logs['total']:.4f}; "
                  f"single/delta_pos {first['single/delta_pos']:.3f} -> {logs['single/delta_pos']:.3f}; "
                  f"single/delta_yaw {first['single/delta_yaw']:.3f} -> {logs['single/delta_yaw']:.3f}")
            self.assertLess(logs["total"], 0.3 * first["total"], k)
            self.assertLess(logs["single/delta_pos"], 0.3 * first["single/delta_pos"], k)


class TestCheckpoint(Base):
    def test_save_load_same_output(self):
        b = self.vbatch(4)
        with tempfile.TemporaryDirectory() as d:
            for k in KINDS:
                m = self.make(k)
                p = Path(d) / f"{k}.pt"
                M5.save_checkpoint(p, m, self.norm, kind=k, loss_config=M5.default_loss_config(k))
                m2, norm2, ck = M5.load_checkpoint(p, map_location="cpu")
                self.assertEqual((ck["kind"], m2.kind, ck["format"]), (k, k, "lcwm-ckpt-p5-1"))
                with torch.no_grad():
                    o1 = R5.rollout(m, b["states"][:, :C], b["actions"][:, :C + H - 1], b["env"])["states"]
                    o2 = R5.rollout(m2.eval(), b["states"][:, :C], b["actions"][:, :C + H - 1], b["env"])["states"]
                self.assertTrue(torch.equal(o1, o2), k)


if __name__ == "__main__":
    unittest.main()
