"""Tests for python/model.py and python/rollout.py (P3-M1). lcwm env, torch.

    C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_model.py

Uses data/processed/p2_cmu_v1/{train,val}.npz and data/normalization/p2_cmu_v1.json read-only.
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
import model as M  # noqa: E402
import rollout as ro  # noqa: E402

NORM = REPO / "data" / "normalization" / "p2_cmu_v1.json"
PROC = REPO / "data" / "processed" / "p2_cmu_v1"
C, H = 8, 8
CUDA = torch.cuda.is_available()


def batch_from(dset, idx, device="cpu"):
    items = [dset[i] for i in idx]
    return {"states": torch.tensor(np.stack([it["states"] for it in items]), device=device),
            "actions": torch.tensor(np.stack([it["actions"] for it in items]), device=device),
            "env": torch.tensor(np.stack([it["env"] for it in items]), device=device)}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.norm = M.load_norm_torch(NORM)
        cls.val = ds.WindowDataset(ds.load_split(PROC / "val.npz", NORM), context=C, horizon=H)
        cls.rng = np.random.default_rng(0)

    def make(self, seed=0, device="cpu"):
        torch.manual_seed(seed)
        return M.build_model(self.norm).to(device)

    def vbatch(self, n=16, device="cpu"):
        idx = np.random.default_rng(1).choice(len(self.val), n, replace=False)
        return batch_from(self.val, idx, device)


class TestShapes(Base):
    def test_param_budget_and_shapes(self):
        m = self.make()
        n = M.check_param_budget(m)
        print(f"\n[param_count] {n}")
        self.assertLessEqual(n, 500_000)
        # analytic count for PROJECT_SPEC 0.7 layout
        enc = 113 * 128 + 128 + 128 * 64 + 64 + 64 * 32 + 32
        gru = 3 * (42 * 128 + 128 * 128 + 2 * 128)
        proj = 128 * 32 + 32
        dec = 32 * 64 + 64 + 64 * 128 + 128 + 128 * 112 + 112 + 128 * 1 + 1
        self.assertEqual(n, enc + gru + proj + dec)
        b = self.vbatch(4)
        z = m.encode(b["states"])
        self.assertEqual(tuple(z.shape), (4, C + H + 1, 32))
        self.assertEqual(tuple(m.decode(z).shape), (4, C + H + 1, 113))
        ctx, act, tgt = ro.split_window(b["states"], b["actions"], C, H)
        out = ro.rollout(m, ctx, act, b["env"])
        self.assertEqual(tuple(out["states"].shape), (4, H, 113))
        self.assertEqual(tuple(out["z"].shape), (4, H, 32))
        self.assertEqual(tuple(out["h"].shape), (4, 128))
        self.assertEqual(tuple(tgt.shape), (4, H, 113))
        self.assertTrue(torch.all(out["states"][..., self.norm["constant_mask"]] == 0))

    def test_binary_head_separate(self):
        m = self.make()
        self.assertEqual(m.head_bin.out_features, 1)
        self.assertEqual(m.head_cont.out_features, 112)
        self.assertEqual(self.norm["binary_idx"], [112])


class TestNoFutureGT(Base):
    def test_future_states_nan_or_random_do_not_change_rollout(self):
        m = self.make().eval()
        b = self.vbatch(16)
        with torch.no_grad():
            ref = ro.rollout(m, *ro.split_window(b["states"], b["actions"], C, H)[:2], b["env"])["states"]
            for fill in ("nan", "rand"):
                s = b["states"].clone()
                s[:, C:] = float("nan") if fill == "nan" else torch.randn_like(s[:, C:]) * 100
                out = ro.rollout(m, *ro.split_window(s, b["actions"], C, H)[:2], b["env"])["states"]
                self.assertTrue(torch.isfinite(out).all(), fill)
                self.assertTrue(torch.equal(out, ref), fill)

    def test_encoder_reads_only_context_frames(self):
        """The only GT-state read in rollout is Encoder on the C context frames (forward hook)."""
        m = self.make().eval()
        b = self.vbatch(8)
        seen = []
        h = m.encoder.register_forward_hook(lambda mod, inp, out: seen.append(inp[0].detach().clone()))
        with torch.no_grad():
            ro.rollout(m, *ro.split_window(b["states"], b["actions"], C, H)[:2], b["env"])
        h.remove()
        self.assertEqual(len(seen), C)                      # encoder read exactly the C context frames
        for t, x in enumerate(seen):
            self.assertTrue(torch.equal(x, b["states"][:, t]))

    def test_actions_do_matter(self):
        m = self.make().eval()
        b = self.vbatch(8)
        ctx, act, _ = ro.split_window(b["states"], b["actions"], C, H)
        with torch.no_grad():
            a2 = act.clone()
            a2[:, C:, 0] = 1 - a2[:, C:, 0]
            o1 = ro.rollout(m, ctx, act, b["env"])["states"]
            o2 = ro.rollout(m, ctx, a2, b["env"])["states"]
        self.assertTrue(torch.equal(o1[:, 0], o2[:, 0]))   # first prediction uses context actions only
        self.assertFalse(torch.equal(o1[:, 1:], o2[:, 1:]))


class TestBoundaries(Base):
    def test_windows_stay_inside_one_episode(self):
        for name in ("train", "val"):
            split = ds.load_split(PROC / f"{name}.npz", NORM)
            d = ds.WindowDataset(split, context=C, horizon=H)
            so, ao = split["ep_state_offsets"], split["ep_action_offsets"]
            n_ep = len(so) - 1
            starts = np.array([i for _, i in d.index])
            eps = np.array([e for e, _ in d.index])
            n_act = (ao[1:] - ao[:-1])[eps]
            self.assertTrue(np.all(starts >= 0))
            self.assertTrue(np.all(starts + C + H <= n_act), name)
            self.assertTrue(np.all((so[1:] - so[:-1]) == (ao[1:] - ao[:-1]) + 1))
            # window count = sum over episodes of (n_actions - L + 1)
            self.assertEqual(len(d), int(np.sum(np.maximum(ao[1:] - ao[:-1] - (C + H) + 1, 0))))
            # spot check: last window of each episode equals the episode's tail slice
            norm_s = ds.normalize_states(split["states"], split["norm"])
            for e in range(n_ep):
                k = int(np.flatnonzero(eps == e)[-1])
                it = d[k]
                self.assertTrue(np.array_equal(it["states"], norm_s[int(so[e + 1]) - (C + H + 1):int(so[e + 1])]))
                self.assertTrue(np.array_equal(it["actions"], split["actions"][int(ao[e + 1]) - (C + H):int(ao[e + 1])]))

    def test_batch_samples_independent(self):
        """Each window is rolled out with its own h: changing one sample never changes another."""
        m = self.make().eval()
        b = self.vbatch(6)
        ctx, act, _ = ro.split_window(b["states"], b["actions"], C, H)
        with torch.no_grad():
            ref = ro.rollout(m, ctx, act, b["env"])["states"]
            ctx2, act2, env2 = ctx.clone(), act.clone(), b["env"].clone()
            ctx2[3] = torch.randn_like(ctx2[3])
            act2[3] = torch.rand_like(act2[3])
            env2[3] = torch.randn_like(env2[3])
            out = ro.rollout(m, ctx2, act2, env2)["states"]
            single = ro.rollout(m, ctx[2:3], act[2:3], b["env"][2:3])["states"]
        keep = [i for i in range(6) if i != 3]
        self.assertTrue(torch.allclose(out[keep], ref[keep], atol=1e-6))
        self.assertTrue(torch.allclose(single[0], ref[2], atol=1e-5))


class TestBranch(Base):
    def test_branches_independent(self):
        m = self.make().eval()
        b = self.vbatch(4)
        ctx, act, _ = ro.split_window(b["states"], b["actions"], C, H)
        with torch.no_grad():
            z, h = ro.warmup(m, ctx, act[:, :C], b["env"])
            z0, h0 = z.clone(), h.clone()
            fwd = torch.zeros(4, 30, 5); fwd[..., 0] = 1
            left = torch.zeros(4, 30, 5); left[..., 1] = -1
            idle = torch.zeros(4, 30, 5)
            outs = ro.branch_rollout(m, z, h, [fwd, left, idle, fwd], b["env"])
            self.assertTrue(torch.equal(z, z0) and torch.equal(h, h0))       # source untouched
            self.assertTrue(torch.equal(outs[0]["states"], outs[3]["states"]))
            self.assertFalse(torch.equal(outs[0]["states"], outs[1]["states"]))
            solo = ro.rollout_from(m, z0.clone(), h0.clone(), left, b["env"])
            self.assertTrue(torch.equal(solo["states"], outs[1]["states"]))
            clones = ro.clone_latent(z, h, 2)
            clones[0][0].add_(1.0); clones[0][1].mul_(0)
            self.assertTrue(torch.equal(clones[1][0], z0) and torch.equal(clones[1][1], h0))
            self.assertTrue(torch.equal(z, z0) and torch.equal(h, h0))
            self.assertNotEqual(clones[0][0].data_ptr(), clones[1][0].data_ptr())


class TestNormalization(Base):
    def test_roundtrip(self):
        split = ds.load_split(PROC / "val.npz", NORM)
        raw = torch.tensor(split["states"][:500])
        x = M.normalize(raw, self.norm)
        back = M.denormalize(x, self.norm, binary="keep")
        self.assertLess((back - raw).abs().max().item(), 1e-5)
        self.assertTrue(np.allclose(x.numpy(), ds.normalize_states(split["states"][:500], split["norm"]), atol=1e-6))
        # decoder logit -> probability / hard 0-1 in recorded units
        y = x.clone(); y[:, 112] = torch.where(raw[:, 112] > 0.5, 20.0, -20.0)
        self.assertTrue(torch.equal(M.denormalize(y, self.norm, binary="hard")[:, 112], raw[:, 112]))
        self.assertLess((M.denormalize(y, self.norm, binary="prob")[:, 112] - raw[:, 112]).abs().max().item(), 1e-6)
        # constant channels decode to the train mean
        cm = self.norm["constant_mask"]
        zeros = torch.zeros(1, 113)
        self.assertTrue(torch.allclose(M.denormalize(zeros, self.norm, "keep")[0, cm], self.norm["state_mean"][cm]))


class TestLoss(Base):
    def test_constant_channels_not_in_loss(self):
        cfg = M.default_loss_config("C")
        b = self.vbatch(4)
        pred = b["states"].clone()
        l0, _ = M.state_loss(pred, b["states"], self.norm, cfg)
        pred[..., self.norm["constant_mask"]] += 5.0
        l1, _ = M.state_loss(pred, b["states"], self.norm, cfg)
        self.assertEqual(l0.item(), l1.item())
        pred[..., 20] += 1.0  # muscles channel, non-constant ('Spine Twist' area)
        self.assertFalse(self.norm["constant_mask"][20].item())
        l2, _ = M.state_loss(pred, b["states"], self.norm, cfg)
        self.assertGreater(l2.item(), l1.item())

    def test_chordal_rotation_loss(self):
        cfg = dict(M.default_loss_config("C"), rot_loss="chordal", w_binary=0.0)
        b = self.vbatch(4)
        s = b["states"]
        _, parts = M.state_loss(s, s, self.norm, cfg)
        self.assertLess(parts["body_rotation_6d"].item(), 1e-8)
        R = M.rot6d_to_matrix(M.denormalize(s, self.norm, "keep")[..., 11:17])
        eye = torch.eye(3).expand_as(R @ R.transpose(-1, -2))
        self.assertLess((R @ R.transpose(-1, -2) - eye).abs().max().item(), 1e-4)

    def test_terms_and_weights(self):
        m = self.make()
        b = self.vbatch(8)
        _, lb = M.compute_loss(m, b, self.norm, M.default_loss_config("B"))
        _, lc = M.compute_loss(m, b, self.norm, M.default_loss_config("C"))
        self.assertNotIn("multi", lb)
        self.assertIn("multi", lc)
        self.assertAlmostEqual(lc["recon"], lb["recon"], places=5)
        self.assertAlmostEqual(lc["single"], lb["single"], places=5)
        self.assertAlmostEqual(lc["total"], lc["recon"] + lc["single"] + lc["multi"], places=4)
        cfg = dict(M.default_loss_config("C"), w_latent=0.5)
        _, ll = M.compute_loss(m, b, self.norm, cfg)
        self.assertIn("latent", ll)


class TestDevices(Base):
    def run_on(self, device):
        m = self.make(device=device)
        b = self.vbatch(8, device)
        loss, logs = M.compute_loss(m, b, self.norm, M.default_loss_config("C"))
        loss.backward()
        self.assertTrue(math.isfinite(logs["total"]))
        self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all() for p in m.parameters()))
        with torch.no_grad():
            out = ro.rollout(m, *ro.split_window(b["states"], b["actions"], C, H)[:2], b["env"])["states"]
        return logs["total"], out.cpu()

    def test_cpu(self):
        self.run_on("cpu")

    @unittest.skipUnless(CUDA, "CUDA not available")
    def test_cuda_matches_cpu(self):
        lc, oc = self.run_on("cpu")
        lg, og = self.run_on("cuda")
        print(f"\n[device] cuda={torch.cuda.get_device_name(0)} loss cpu={lc:.6f} cuda={lg:.6f} max|diff| rollout={(oc - og).abs().max().item():.2e}")
        self.assertAlmostEqual(lc, lg, places=3)
        self.assertLess((oc - og).abs().max().item(), 1e-3)


class TestCheckpoint(Base):
    def test_save_load(self):
        m = self.make().eval()
        b = self.vbatch(4)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "ck.pt"
            M.save_checkpoint(p, m, self.norm, kind="C", loss_config=M.default_loss_config("C"), epoch=0)
            m2, norm2, ck = M.load_checkpoint(p)
        self.assertEqual(ck["kind"], "C")
        self.assertEqual(ck["param_count"], M.count_parameters(m))
        with torch.no_grad():
            a = ro.rollout(m, *ro.split_window(b["states"], b["actions"], C, H)[:2], b["env"])["states"]
            c = ro.rollout(m2.eval(), *ro.split_window(b["states"], b["actions"], C, H)[:2], b["env"])["states"]
        self.assertTrue(torch.equal(a, c))


class TestOverfit(Base):
    """One fixed batch of 64 train windows, Adam 1e-3, 300 steps (implementation check only)."""

    def overfit(self, kind, steps=300):
        dev = "cuda" if CUDA else "cpu"
        train = ds.WindowDataset(ds.load_split(PROC / "train.npz", NORM), context=C, horizon=H)
        idx = np.random.default_rng(42).choice(len(train), 64, replace=False)
        b = batch_from(train, idx, dev)
        norm = M.norm_to(self.norm, dev)
        m = self.make(seed=0, device=dev)
        opt = torch.optim.Adam(m.parameters(), lr=1e-3)
        cfg = M.default_loss_config(kind)
        hist = []
        for _ in range(steps):
            loss, logs = M.compute_loss(m, b, norm, cfg)
            opt.zero_grad(); loss.backward(); opt.step()
            hist.append(logs)
        first, last = hist[0], hist[-1]
        keys = [k for k in ("total", "recon", "single", "multi") if k in first]
        print(f"\n[overfit {kind}] device={dev} steps={steps} seed=0 batch_seed=42 " +
              " ".join(f"{k}:{first[k]:.4f}->{last[k]:.4f}" for k in keys))
        return first, last, keys

    def test_overfit_B(self):
        first, last, keys = self.overfit("B")
        for k in keys:
            self.assertLess(last[k], 0.5 * first[k], k)

    def test_overfit_C(self):
        first, last, keys = self.overfit("C")
        for k in keys:
            self.assertLess(last[k], 0.5 * first[k], k)


if __name__ == "__main__":
    unittest.main()
