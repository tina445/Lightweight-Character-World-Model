"""Tests for python/p5_long.py (P5-M3 loss variants). lcwm env, torch.

    C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_p5_long.py

Reads data/processed/p2_cmu_v1/{train,val}.npz and the normalization (no test split). No training.
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))
import dataset as ds  # noqa: E402
import model_p5 as M5  # noqa: E402
import p5_long as PL  # noqa: E402

NORM = REPO / "data" / "normalization" / "p2_cmu_v1.json"
PROC = REPO / "data" / "processed" / "p2_cmu_v1"


def batch_from(dset, idx):
    items = [dset[i] for i in idx]
    return {k: torch.tensor(np.stack([it[k] for it in items])) for k in ("states", "actions", "env")}


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(4)
        torch.manual_seed(0)
        cls.norm = M5.load_norm_torch(NORM)
        cls.split = ds.load_split(PROC / "val.npz", NORM)
        cls.w8 = ds.WindowDataset(cls.split, context=8, horizon=8)
        cls.w16 = ds.WindowDataset(cls.split, context=8, horizon=16)
        acts = [cls.w8[i]["actions"] for i in range(len(cls.w8))]
        cls.idx_tr = [i for i, a in enumerate(acts) if (a[:, 3] > 0.5).any() or (a[:, 4] > 0.5).any()][:16]
        cls.idx_none = [i for i, a in enumerate(acts) if not (a[:, 3:5] > 0.5).any()][:16]
        cls.model = M5.build_model("C", cls.norm)

    def logs_close(self, a, b, tol=1e-5):
        for k, v in b.items():
            self.assertAlmostEqual(a[k], v, delta=tol * max(1.0, abs(v)), msg=k)

    def test_mask(self):
        a = torch.zeros(2, 60, 5)
        a[0, 3, 3] = 1      # sit at k=3 -> 3..54
        a[1, 10, 4] = 1     # stand at k=10 -> 10..45
        m = PL.transition_mask(a)
        self.assertEqual(m[0].nonzero().flatten().tolist(), list(range(3, 3 + PL.SIT_STEPS)))
        self.assertEqual(m[1].nonzero().flatten().tolist(), list(range(10, 10 + PL.STAND_STEPS)))

    def test_w1_equals_compute_loss(self):
        b = batch_from(self.w8, self.idx_tr)
        cfg = PL.loss_config_sitw("C")
        cfg["sit_weight"]["w"] = 1.0
        _, l1 = PL.compute_loss(self.model, b, self.norm, cfg)
        _, l0 = M5.compute_loss(self.model, b, self.norm, M5.default_loss_config("C"))
        self.logs_close(l1, l0)

    def test_no_transition_equals_compute_loss(self):
        b = batch_from(self.w8, self.idx_none)
        _, l1 = PL.compute_loss(self.model, b, self.norm, PL.loss_config_sitw("C"))
        _, l0 = M5.compute_loss(self.model, b, self.norm, M5.default_loss_config("C"))
        self.logs_close(l1, l0)
        self.assertEqual(l1["sitw/frac_single"], 0.0)

    def test_weighted_differs_finite_grad(self):
        self.assertGreater(len(self.idx_tr), 0)
        for kind in ("A", "B", "C"):
            m = M5.build_model(kind, self.norm)
            b = batch_from(self.w8, self.idx_tr)
            tot, l1 = PL.compute_loss(m, b, self.norm, PL.loss_config_sitw(kind))
            _, l0 = M5.compute_loss(m, b, self.norm, M5.default_loss_config(kind))
            self.assertTrue(torch.isfinite(tot))
            self.assertGreater(l1["sitw/frac_single"], 0.0)
            self.assertNotAlmostEqual(l1["single"], l0["single"], places=7)
            tot.backward()
            self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all() for p in m.parameters()))

    def test_h16(self):
        cfg = PL.loss_config_h16("C")
        self.assertEqual(cfg["horizon"], 16)
        self.assertNotIn("sit_weight", cfg)
        b = batch_from(self.w16, list(range(8)))
        self.assertEqual(tuple(b["states"].shape[1:]), (25, 113))
        _, l1 = PL.compute_loss(self.model, b, self.norm, cfg)
        ref = dict(M5.default_loss_config("C"), horizon=16)
        _, l0 = M5.compute_loss(self.model, b, self.norm, ref)
        self.assertEqual(l1, l0)
        with self.assertRaises(ValueError):   # 8+8 windows are too short for horizon 16
            PL.compute_loss(self.model, batch_from(self.w8, [0]), self.norm, cfg)

    def test_h16_and_sitw_combinable(self):
        cfg = PL.loss_config_sitw("C")
        cfg["horizon"] = 16
        tot, logs = PL.compute_loss(self.model, batch_from(self.w16, list(range(8))), self.norm, cfg)
        self.assertTrue(torch.isfinite(tot))
        self.assertIn("sitw/frac_multi", logs)

    def test_weight_provenance(self):
        tr = ds.load_split(PROC / "train.npz", NORM)
        a, ao = tr["actions"], tr["ep_action_offsets"]
        flagged = 0
        for e in range(len(ao) - 1):
            m = PL.transition_mask(torch.tensor(a[ao[e]:ao[e + 1]][None]))
            flagged += int(m.sum())
        p = flagged / len(a)
        self.assertEqual(flagged, PL.SIT_W_PROVENANCE["flagged_steps"])
        self.assertEqual(len(a), PL.SIT_W_PROVENANCE["train_actions"])
        self.assertAlmostEqual((1 - p) / p, PL.SIT_W, places=2)

    def test_post_onset_drops_excludes_late_onset(self):
        import p5_long_analysis as PLA
        g = np.zeros(120, dtype=bool)
        g[26:117] = True
        p = np.zeros(120, dtype=np.float64)
        p[27:85] = 0.9   # 1-frame late onset at 27, genuine drop at 85
        pr = PLA.runs_of(p >= 0.5)
        self.assertEqual(pr, [(27, 85)])
        self.assertEqual(PLA.post_onset_drops(p, g, pr), [(85, 117)])
        # no predicted occupancy at all -> entire GT span is missed
        self.assertEqual(PLA.post_onset_drops(np.zeros(120), g, []), [(26, 117)])


if __name__ == "__main__":
    unittest.main()
