"""P5-M8 tests: test-split guards, test configs and test layouts. No test data is opened here.

    C:/Users/user/miniforge3/envs/lcwm/python.exe python/tools/test_p5_test_prep.py
"""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(HERE))
import evaluate_p5 as E  # noqa: E402
import p5_focus_runtime as FR  # noqa: E402
import p5_long_analysis as PLA  # noqa: E402
import p5_test_layouts as TL  # noqa: E402

CFG_DIR = "python/configs"
RULES = ("protocol_id", "sample_rate_hz", "context", "reactivity", "train_reference", "longterm", "sit", "efficiency")
TEST_NPZ = "data/processed/p2_cmu_v1/test.npz"
TRAIN_P2 = "data/processed/p2_cmu_v1/train.npz"   # common Teacher reference of both test configs (P5-M10, e558)


class Fake:
    """Predictor stand-in: FocusC-like (layouts set) or 5-channel (layouts None)."""

    def __init__(self, focus):
        self.layouts = object() if focus else None
        self.seen = None

    def split_env(self, split, env):
        self.seen = split
        return env


class T(unittest.TestCase):
    def test_split_guard(self):
        val = E.load_cfg(f"{CFG_DIR}/eval_p5focus_val.json")
        self.assertEqual(E.split_name(val), "val")
        with self.assertRaises(KeyError):                       # val configs have no test split
            E.split_name(E.load_cfg(f"{CFG_DIR}/eval_p5focus_val.json", "test", True))
        for name in ("eval_p5_test_p2norm.json", "eval_p5_test_focusnorm.json"):
            c = E.load_cfg(f"{CFG_DIR}/{name}")
            with self.assertRaises(RuntimeError):               # test needs --allow-test
                E.split_name(c)
            with self.assertRaises(RuntimeError):
                E.Ctx(c)                                        # refused before any data is loaded
            self.assertEqual(E.split_name(E.load_cfg(f"{CFG_DIR}/{name}", allow_test=True)), "test")
        with self.assertRaises(SystemExit):
            PLA.main(["--split", "test", "--out", str(ROOT / "results/_never_written")])
        self.assertFalse((ROOT / "results/_never_written").exists())

    def test_test_configs_copy_val_rules(self):
        pairs = (("eval_p5_test_p2norm.json", "eval_p5cap_val.json"), ("eval_p5_test_focusnorm.json", "eval_p5focus_val.json"))
        for t, v in pairs:
            ct = json.loads((ROOT / CFG_DIR / t).read_text(encoding="utf-8"))
            cv = json.loads((ROOT / CFG_DIR / v).read_text(encoding="utf-8"))
            for k in RULES + ("normalization", "preprocess_metadata"):
                self.assertEqual(ct[k], cv[k], f"{t}:{k}")
            self.assertEqual(ct["splits"], {"train": TRAIN_P2, "test": TEST_NPZ}, f"{t}:splits")
            self.assertEqual(ct["eval_split"], "test")
            self.assertTrue(all(o.startswith(("results/test_final/", "results/eval_windows/p5_reactivity_test_"))
                                for o in ct["outputs"].values()))
        acc_t = json.loads((ROOT / CFG_DIR / "eval_p5_test_focusnorm_accuracy.json").read_text(encoding="utf-8"))
        acc_v = json.loads((ROOT / CFG_DIR / "eval_p5_focus_v1.json").read_text(encoding="utf-8"))
        acc_p2 = json.loads((ROOT / CFG_DIR / "eval_p2_cmu_v1.json").read_text(encoding="utf-8"))
        for k in ("protocol_id", "normalization", "preprocess_metadata", "context", "horizons", "window", "chair_threshold"):
            self.assertEqual(acc_t[k], acc_v[k], k)
        self.assertEqual(acc_t["window"], acc_p2["window"])
        self.assertEqual(acc_t["horizons"], acc_p2["horizons"])
        self.assertEqual(acc_t["splits"], {"test": acc_p2["splits"]["test"]})

    def test_layouts_file(self):
        c = json.loads((ROOT / CFG_DIR / "eval_p5_test_focusnorm.json").read_text(encoding="utf-8"))
        lay = FR.Layouts(c["layouts"])
        self.assertEqual(lay.sha256, c["layouts_sha256"])
        self.assertEqual(lay.dataset, "p5_focus_v1")
        d = lay.doc
        self.assertEqual((d["source_dataset"], d["split"], d["target_chair_excluded"]), ("p2_cmu_v1", "test", True))
        self.assertEqual(sorted(d["layouts"]), [f"p2_cmu_v1_{s}" for s in range(7200, 7230)])
        for v in d["layouts"].values():
            self.assertEqual(len(v["obstacles"]), 8)
        self.assertEqual(d["rule_check"]["train_val_layouts_rederived"], 270)
        self.assertEqual(TL.main(["--check"]), 0)              # rebuild == file (and 270 train/val re-derived equal)

    def test_apply_eval_layouts(self):
        val_cfg = E.load_cfg(f"{CFG_DIR}/eval_p5focus_val.json")
        for focus in (False, True):                             # val configs: predictor untouched
            p = Fake(focus)
            self.assertIs(E.apply_eval_layouts(p, val_cfg).layouts, p.layouts)
        test_cfg = E.load_cfg(f"{CFG_DIR}/eval_p5_test_focusnorm.json")
        p = Fake(False)
        self.assertIsNone(E.apply_eval_layouts(p, test_cfg).layouts)   # 5-channel models ignore layouts
        p = E.apply_eval_layouts(Fake(True), test_cfg)
        self.assertEqual(p.layouts.sha256, test_cfg["layouts_sha256"])
        split = {"episode_ids": np.array(["p2_cmu_v1_7200", "p2_cmu_v1_7201"])}
        p.split_env(split, None)
        self.assertEqual(list(p.seen["layout_ids"]), ["p2_cmu_v1_7200", "p2_cmu_v1_7201"])
        bad = dict(test_cfg, layouts_sha256="0" * 64)
        with self.assertRaises(RuntimeError):
            E.apply_eval_layouts(Fake(True), bad)
        nolink = dict(test_cfg)
        nolink.pop("layout_link")
        q = E.apply_eval_layouts(Fake(True), nolink)
        with self.assertRaises(ValueError):
            q.split_env(split, None)

    def test_long_analysis_split_paths(self):
        try:
            PLA.set_dataset("p2_cmu_v1", "test")
            self.assertEqual(PLA.VAL, ROOT / TEST_NPZ)
            self.assertEqual(PLA.WINDOWS_VAL, ROOT / "results/eval_windows/p2_cmu_v1_test.json")
            with self.assertRaises(ValueError):
                PLA.set_dataset("p5_focus_v1", "test")
            PLA.set_dataset("p2_cmu_v1")
            self.assertEqual(PLA.VAL, ROOT / "data/processed/p2_cmu_v1/val.npz")
            self.assertEqual(PLA.WINDOWS_VAL, ROOT / "results/eval_windows/p2_cmu_v1_val.json")
        finally:
            PLA.set_dataset("p2_cmu_v1")


if __name__ == "__main__":
    unittest.main()
