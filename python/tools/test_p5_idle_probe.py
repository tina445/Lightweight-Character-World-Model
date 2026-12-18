"""Unit tests for python/tools/p5_idle_probe.py (P5-M4, CPU 1 thread, no socket, train.npz only).

    C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_p5_idle_probe.py
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))
sys.path.insert(0, str(REPO / "python" / "tools"))

import dataset as ds  # noqa: E402
import p5_idle_probe as IP  # noqa: E402
import realtime_p5 as RT  # noqa: E402


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.split = ds.load_split(RT.TRAIN_NPZ, RT.NORM)
        cls.meta = json.loads(RT.PREPROCESS_META.read_text(encoding="utf-8"))
        cls.eng = RT.Engine(checkpoint=RT.DEFAULT_CHECKPOINT, seed=RT.DEFAULT_SEED, threads=1)

    def test_fixed_probes_are_train_only(self):
        probes = IP.resolve_fixed_probes(self.split, self.meta)
        self.assertEqual(len(probes), len(IP.FIXED_PROBES))
        train_seeds = set(int(s) for s in self.split["seeds"])
        for p in probes:
            self.assertEqual(p["split"], "train")
            self.assertIn(p["seed"], train_seeds)
            self.assertGreaterEqual(p["seed"], 8100)
            self.assertLessEqual(p["seed"], 8339)
        self.assertEqual(probes[0]["seed"], 8288)
        self.assertEqual(probes[0]["t0"], 0)
        cats = {p["category"] for p in probes}
        self.assertIn("sit_approach_idle", cats)
        self.assertIn("sit_approach_moving", cats)
        self.assertIn("non_sit_idle_far", cats)

    def test_carry_matches_realtime_engine_bit_exact(self):
        probes = IP.resolve_fixed_probes(self.split, self.meta)
        carry, _, _, _ = IP.build_carry(self.eng, self.split, probes[0]["episode_index"], t0=0)
        ref = self.eng.new_carry()
        for k in ref:
            self.assertTrue(torch.equal(carry[k], ref[k]), k)

    def test_checkpoint_guard_rejects_paths_and_incomplete(self):
        for bad in ("../x", "C:/x", "a.pt", "nonexistent_run_xyz"):
            with self.assertRaises(SystemExit):
                IP.ensure_completed_checkpoint(bad)
        with tempfile.TemporaryDirectory() as td:
            orig = RT.CKPT_DIR
            try:
                RT.CKPT_DIR = Path(td)
                run_dir = Path(td) / "active_run"
                run_dir.mkdir()
                (run_dir / "best.pt").write_bytes(b"x")
                with self.assertRaises(SystemExit):
                    IP.ensure_completed_checkpoint("active_run", allow_incomplete=False)
                # Once last.pt + summary.json exist, guard passes
                (run_dir / "last.pt").write_bytes(b"x")
                (run_dir / "summary.json").write_text("{}", encoding="utf-8")
                self.assertEqual(IP.ensure_completed_checkpoint("active_run"), run_dir / "best.pt")
            finally:
                RT.CKPT_DIR = orig

    def test_train_distributions_no_test_no_raw(self):
        td = IP.train_distributions(self.split, self.meta)
        self.assertEqual(td["split"], "train")
        self.assertFalse(td["test_used"])
        self.assertFalse(td["val_used"])
        self.assertFalse(td["raw_traversed"])
        self.assertEqual(td["n_episodes"], 240)
        self.assertEqual(td["seed_range"], [8100, 8339])
        self.assertEqual(td["sit_to_stand_action_gap"]["n"], 80)
        self.assertEqual(td["sit_to_stand_action_gap"]["min"], 61)
        self.assertEqual(td["sit_to_stand_action_gap"]["max"], 115)
        self.assertEqual(td["sit_to_stand_in_53_to_60_count"], 0)
        self.assertEqual(td["sit_to_first_occupied_state_delays"], [27])
        self.assertEqual(td["stand_to_first_unoccupied_state_delays"], [11])

    def test_display_path_relative_and_outside_out(self):
        # P5-M8: main() printed relative_to(ROOT) and exited 1 after saving for a relative or outside --out.
        import os
        cwd = os.getcwd()
        try:
            os.chdir(IP.ROOT / "python")
            self.assertEqual(IP.display_path(Path("../results/x/a.json")), "results/x/a.json")
            os.chdir(IP.ROOT)
            self.assertEqual(IP.display_path(Path("results/x/a.json")), "results/x/a.json")
        finally:
            os.chdir(cwd)
        self.assertEqual(IP.display_path(IP.ROOT / "results/p5/idle_probe/a.json"), "results/p5/idle_probe/a.json")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "a.json"
            self.assertEqual(IP.display_path(out), out.resolve().as_posix())

    def test_short_probe_and_sit_controls_seed_8288(self):
        probes = IP.resolve_fixed_probes(self.split, self.meta)
        p8288 = probes[0]
        carry, env_t, ref_raw, env_raw = IP.build_carry(self.eng, self.split, p8288["episode_index"], t0=0)
        raws, lat = IP.run_steps(self.eng, carry, env_t, [[0.0, 0.0, 0.0, 0.0, 0.0]] * 30)
        s = IP.summarize_idle_probe(raws, lat, ref_raw, env_raw, p8288)
        self.assertTrue(s["all_finite"])
        self.assertEqual(s["steps"], 30)
        self.assertEqual(s["spontaneous_onset_count"], 0)
        sc = IP.run_sit_controls(self.eng, self.split, p8288)
        self.assertEqual(sc["controls"]["no_stand"]["first_occ_seq"], 74)
        self.assertEqual(sc["controls"]["no_stand"]["first_release_seq"], 135)
        self.assertEqual(sc["controls"]["early_stand_53"]["first_release_seq"], 127)
        self.assertEqual(sc["controls"]["normal_stand_62"]["first_release_seq"], 118)


if __name__ == "__main__":
    unittest.main()
