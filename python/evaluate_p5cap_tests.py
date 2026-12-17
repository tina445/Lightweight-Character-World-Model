"""P5-T2 capacity/variant path tests (unittest). Repo root, lcwm env:

    C:/Users/user/miniforge3/envs/lcwm/python.exe python/evaluate_p5cap_tests.py -v

Checks that the default limit and default path are unchanged, that each variant differs from the base only by its
declared override, the 1,100,000 cap, save/reload + finite GT-free rollout for H256/384/512, that the p5cap
evaluation config equals p5e1-v1 except outputs, and a 1-epoch train smoke of an expanded variant in a temp folder.
"""
import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluate_p5 as E  # noqa: E402  (PATH fix)
import numpy as np  # noqa: E402
import torch  # noqa: E402

import evaluate_p5_adapters as A  # noqa: E402
import train_p5  # noqa: E402
import train_p5_capacity as TC  # noqa: E402

ROOT = HERE.parent
DEV = "cuda" if torch.cuda.is_available() else "cpu"
EXPECTED = {"H256": 308_852, "H384": 585_332, "H512": 960_116}


class Config(unittest.TestCase):
    def setUp(self):
        self.cap = TC.load(TC.CAP_CONFIG)
        self.base = TC.load(self.cap["base_config"])

    def test_default_limit_unchanged(self):
        M5, _ = A.p5_modules()
        self.assertEqual(M5.PARAM_LIMIT, 500_000)
        norm = M5.load_norm_torch(ROOT / self.base["normalization"])
        with self.assertRaises(ValueError):
            M5.check_param_budget(M5.build_model("C", norm, {"hidden_dim": 384}))
        self.assertNotIn("param_limit", self.base)
        self.assertNotIn("loss_override", self.base)

    def test_variants_change_only_declared_keys(self):
        for v in self.cap["variants"]:
            if v == "H128sitw" and not self.cap["variants"][v].get("loss_override"):
                with self.assertRaises(SystemExit):
                    TC.resolve(self.cap, v, "full")
                continue
            cfg, rid = TC.resolve(self.cap, v, "full")
            self.assertTrue(rid.startswith("p5cap_C_"), rid)
            declared = {k for k in self.cap["variants"][v] if not k.startswith("_")}
            ignore = {"_note", "param_limit", "run_prefix", "outputs", "p5cap"} | declared
            for k in set(cfg) | set(self.base):
                if k in ignore:
                    continue
                self.assertEqual(cfg.get(k), self.base.get(k), f"{v}: {k} differs from base")
            self.assertEqual(cfg["param_limit"], 1_100_000)
            for k in ("history_csv", "merged_history_csv", "runs_dir"):
                self.assertIn("results/p5cap", cfg["outputs"][k])

    def test_limit_above_cap_refused(self):
        cap = copy.deepcopy(self.cap)
        cap["param_limit"] = 1_200_000
        cfg, _ = TC.resolve(cap, "H256", "full")
        tmp = Path(tempfile.mkdtemp(prefix="p5cap_lim_"))
        try:
            p = tmp / "c.json"
            cfg["outputs"] = {"checkpoints_dir": str(tmp / "ck"), "history_csv": str(tmp / "h" / "{run_id}.csv"),
                              "merged_history_csv": str(tmp / "h.csv"), "runs_dir": str(tmp / "r")}
            p.write_text(json.dumps(cfg), encoding="utf-8")
            with self.assertRaises(SystemExit):
                train_p5.main(["--config", str(p), "--kind", "C", "--stage", "overfit", "--run-id", "lim", "--device", "cpu"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_eval_config_same_protocol(self):
        a = E.load_cfg("python/configs/eval_p5_val.json")
        b = E.load_cfg("python/configs/eval_p5cap_val.json")
        for k in set(a) | set(b):
            if k in ("outputs", "_note", "_path"):
                continue
            self.assertEqual(a[k], b[k], k)
        self.assertEqual(a["outputs"]["probes"], b["outputs"]["probes"])
        E.load_probes(b)


class SaveReload(unittest.TestCase):
    def test_sizes_save_reload_finite(self):
        M5, R5 = A.p5_modules()
        cx = E.Ctx(E.load_cfg("python/configs/eval_p5cap_val.json"))
        norm = M5.load_norm_torch(ROOT / "data/normalization/p2_cmu_v1.json")
        tmp = Path(tempfile.mkdtemp(prefix="p5cap_sr_"))
        try:
            for name, n in EXPECTED.items():
                H = int(name[1:])
                torch.manual_seed(0)
                m = M5.build_model("C", norm, {"hidden_dim": H})
                self.assertEqual(M5.count_parameters(m), n)
                self.assertEqual(m.latent_dim, 32)
                self.assertEqual(M5.check_param_budget(m, 1_100_000), n)
                p = tmp / name / "best.pt"
                M5.save_checkpoint(p, m, norm, kind="C", loss_config=M5.default_loss_config("C"))
                pr = A.load_predictor(f"p5:{p}", "cpu")
                self.assertEqual(pr.model.hidden_dim, H)
                for (k1, t1), (k2, t2) in zip(m.state_dict().items(), pr.model.state_dict().items()):
                    self.assertTrue(torch.equal(t1, t2.cpu()), k1)
                C = cx.C
                ctx = cx.s_norm[None, 0:C]
                act = cx.acts[None, 0:C - 1 + 60]
                y = pr.predict(ctx, act, cx.env[None, 0], 60)
                self.assertTrue(np.isfinite(y).all())
                with torch.inference_mode():
                    r = R5.rollout(m.eval(), torch.from_numpy(ctx), torch.from_numpy(act), torch.from_numpy(cx.env[None, 0]))["states"]
                np.testing.assert_array_equal(y[..., :112], r.numpy()[..., :112])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TrainSmoke(unittest.TestCase):
    def test_h512_one_epoch_small(self):
        cap = TC.load(TC.CAP_CONFIG)
        cfg, _ = TC.resolve(cap, "H512", "full")
        tmp = Path(tempfile.mkdtemp(prefix="p5cap_smoke_"))
        try:
            cfg["outputs"] = {"checkpoints_dir": str(tmp / "ck"), "history_csv": str(tmp / "h" / "{run_id}.csv"),
                              "merged_history_csv": str(tmp / "h.csv"), "runs_dir": str(tmp / "r")}
            cfg["stages"]["small"]["episode_fraction"] = 0.05
            p = tmp / "c.json"
            p.write_text(json.dumps(cfg), encoding="utf-8")
            s = train_p5.main(["--config", str(p), "--kind", "C", "--stage", "small", "--max-epochs", "1",
                               "--run-id", "smoke_H512", "--device", DEV])
            self.assertEqual(s["param_count"], EXPECTED["H512"])
            conf = json.loads((tmp / "ck" / "smoke_H512" / "config.json").read_text(encoding="utf-8"))
            self.assertTrue(conf["exceeds_default_500k"])
            self.assertEqual(conf["param_limit"], 1_100_000)
            self.assertTrue(np.isfinite(s["best_val_own_total"]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
