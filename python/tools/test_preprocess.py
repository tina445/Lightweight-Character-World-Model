"""Regression tests for python/preprocess.py and python/dataset.py (lcwm env, numpy).

    C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest python/tools/test_preprocess.py

Uses copies of data/raw/p1t7_v3 (temporary test data only) in a temp folder with a temp
manifest, so data/raw is never written. Splits for the tests: train 7101-7108,
val 7109-7110, test 7111-7112.
"""
import copy
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))
import preprocess as pp  # noqa: E402
import dataset as ds  # noqa: E402

SRC = REPO / "data" / "raw" / "p1t7_v3"
MANIFEST = REPO / "results" / "roundtrip" / "p1t7" / "manifest.json"
SPLITS = {"train": [7101, 7108], "val": [7109, 7110], "test": [7111, 7112]}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


@unittest.skipUnless(SRC.is_dir() and MANIFEST.is_file(), "p1t7_v3 test data not present")
class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lcwm_pp_"))
        self.raw = self.tmp / "raw"
        shutil.copytree(SRC, self.raw)
        self.manifest = json.loads(MANIFEST.read_text(encoding="utf-8-sig"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def edit(self, eid, fn, update_manifest=True):
        p = self.raw / f"{eid}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        fn(d)
        p.write_text(json.dumps(d), encoding="utf-8")
        if update_manifest:
            for t in self.manifest["trials"]:
                if t["episode_id"] == eid and t["reason"] == "accepted":
                    t["sha256"] = sha(p)
                    t["states"] = len(d["states"])

    def run_pp(self, out="out", **over):
        (self.tmp / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        o = self.tmp / out
        cfg = {"dataset": "t", "batch_dir": str(self.raw), "manifest": str(self.tmp / "manifest.json"),
               "splits": SPLITS, "require_complete": True, "test_must_be_heldout": False,
               "require_coverage": False, "processed_dir": str(o / "processed"),
               "normalization_path": str(o / "norm.json"), "metadata_path": str(o / "meta.json")}
        cfg.update(over)
        (self.tmp / "cfg.json").write_text(json.dumps(cfg), encoding="utf-8")
        import contextlib
        import io
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = pp.main(["--config", str(self.tmp / "cfg.json")])
        self.last_err = err.getvalue()
        return code, o

    def npz(self, o, s):
        z = np.load(o / "processed" / f"{s}.npz")
        return {k: z[k] for k in z.files}


class Rotation(unittest.TestCase):
    def test_random_quat_6d_roundtrip(self):
        rng = np.random.default_rng(0)
        q = rng.normal(size=(2000, 4))
        q /= np.linalg.norm(q, axis=1, keepdims=True)
        back = pp.sixd_to_quat(pp.quat_to_6d(q))
        self.assertLess(pp.quat_angle_deg(q, back).max(), 1e-4)

    def test_yaw_roundtrip_and_convention(self):
        yaw = np.linspace(-np.pi + 1e-3, np.pi - 1e-3, 721)
        self.assertLess(np.abs(pp.quat_yaw(pp.yaw_to_quat(yaw)) - yaw).max(), 1e-9)
        # +90 deg about +Y maps forward +Z to +X in Unity (left-handed)
        self.assertAlmostEqual(float(pp.quat_yaw(np.array([0, np.sin(np.pi / 4), 0, np.cos(np.pi / 4)]))), np.pi / 2)


class Pipeline(Base):
    def test_alignment_boundaries_and_roundtrip(self):
        code, o = self.run_pp()
        self.assertEqual(code, 0, self.last_err)
        meta = json.loads((o / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["state_dim"], 113)
        self.assertEqual(len(meta["state_channels"]), 113)
        for s in ("train", "val", "test"):
            z = self.npz(o, s)
            so, ao = z["ep_state_offsets"], z["ep_action_offsets"]
            self.assertTrue(np.array_equal(np.diff(so), np.diff(ao) + 1))          # T+1 per episode
            self.assertTrue(np.array_equal(z["trans_next_state_idx"], z["trans_state_idx"] + 1))
            e = z["trans_episode"]
            self.assertTrue(np.all(z["trans_state_idx"] >= so[e]))
            self.assertTrue(np.all(z["trans_next_state_idx"] <= so[e + 1] - 1))  # never crosses
            self.assertTrue(np.all(z["trans_action_idx"] - ao[e] == z["trans_state_idx"] - so[e]))
            self.assertEqual(len(z["trans_state_idx"]), int(ao[-1]))
            self.assertTrue(np.all(np.isfinite(z["states"])))
        rt = meta["roundtrip_max_error"]
        self.assertLess(rt["float32_body_rotation_deg"], 1e-3)
        self.assertLess(rt["float32_root_rotation_deg"], 1e-3)
        self.assertEqual(rt["other_max_abs"], 0.0)

    def test_window_dataset_stays_in_episode(self):
        code, o = self.run_pp()
        split = ds.load_split(o / "processed" / "train.npz", o / "norm.json")
        w = ds.WindowDataset(split, 8, 8)
        n_act = np.diff(split["ep_action_offsets"])
        self.assertEqual(len(w), int(np.sum(np.maximum(0, n_act - 16 + 1))))
        for k in range(0, len(w), 37):
            it = w[k]
            self.assertEqual(it["states"].shape, (17, 113))
            self.assertEqual(it["actions"].shape, (16, 5))
            self.assertLessEqual(it["start"] + 16, n_act[it["episode"]])
        raw = ds.denormalize_states(w[0]["states"], split["norm"])
        s0 = split["ep_state_offsets"][w[0]["episode"]]
        self.assertLess(np.abs(raw - split["states"][s0:s0 + 17]).max(), 1e-4)

    def test_constant_and_binary_channels(self):
        code, o = self.run_pp()
        n = json.loads((o / "norm.json").read_text(encoding="utf-8"))
        names = n["state"]["names"]
        self.assertIn("root_position.y", n["state"]["constant_channels"])
        i = names.index("root_position.y")
        self.assertEqual(n["state"]["std"][i], 1.0)
        j = names.index("chair_occupied.value")
        self.assertEqual((n["state"]["mean"][j], n["state"]["std"][j]), (0.0, 1.0))
        self.assertTrue(all(np.isfinite(n["state"]["std"])) and min(n["state"]["std"]) > 0)


class NoLeak(Base):
    def test_eval_values_do_not_change_train_stats(self):
        code, a = self.run_pp("a")
        for eid in ("p1t7_v3_7109", "p1t7_v3_7111"):
            def bump(d):
                for s in d["states"]:
                    s["muscles"] = [m * 0.5 + 0.1 for m in s["muscles"]]
                d["environment"]["sit_anchor_position"][0] += 1.0
            self.edit(eid, bump)
        code, b = self.run_pp("b")
        self.assertEqual(code, 0, self.last_err)
        self.assertEqual(json.loads((a / "norm.json").read_text())["state"], json.loads((b / "norm.json").read_text())["state"])
        self.assertEqual(json.loads((a / "norm.json").read_text())["env"], json.loads((b / "norm.json").read_text())["env"])
        ta, tb = self.npz(a, "train"), self.npz(b, "train")
        for k in ta:
            self.assertTrue(np.array_equal(ta[k], tb[k]), k)
        self.assertFalse(np.array_equal(self.npz(a, "val")["states"], self.npz(b, "val")["states"]))

    def test_debug_fields_never_used(self):
        code, a = self.run_pp("a")
        for p in sorted(self.raw.glob("*.json")):
            def scramble(d):
                for s in d["states"]:
                    s["debug"]["hips_world_position"] = [9.0, 9.0, 9.0]
                    s["debug"]["teacher_state"] = "Locomotion"
                for x in d["actions"]:
                    x["debug"]["raw_action"] = {"moveForward": 1, "turn": -1, "run": 1, "sit": 0, "stand": 0}
            self.edit(p.stem, scramble)
        code, b = self.run_pp("b")
        self.assertEqual(code, 0, self.last_err)
        for s in ("train", "val", "test"):
            za, zb = self.npz(a, s), self.npz(b, s)
            for k in ("states", "actions", "env", "trans_state_idx", "trans_next_state_idx"):
                self.assertTrue(np.array_equal(za[k], zb[k]), (s, k))

    def test_encoding_is_per_frame_no_future(self):
        d = json.loads((SRC / "p1t7_v3_7103.json").read_text(encoding="utf-8"))
        full = pp.encode_states(d["states"])
        future = copy.deepcopy(d["states"])
        for s in future[100:]:
            s["muscles"] = [0.0] * len(s["muscles"])
            s["root_position"] = [5.0, 0.0, 5.0]
        self.assertTrue(np.array_equal(full[:100], pp.encode_states(future)[:100]))


class Refusals(Base):
    def assertRefused(self, needle, **over):
        code, o = self.run_pp(**over)
        self.assertEqual(code, 1)
        self.assertIn(needle, self.last_err)
        self.assertFalse((o / "processed").exists())

    def test_manifest_sha_mismatch(self):
        self.edit("p1t7_v3_7102", lambda d: d["states"][5]["muscles"].__setitem__(0, 0.123), update_manifest=False)
        self.assertRefused("sha256 differs from manifest")

    def test_missing_file(self):
        (self.raw / "p1t7_v3_7104.json").unlink()
        self.assertRefused("has no file")
        self.assertIn("seed(s) missing", self.last_err)

    def test_duplicate(self):
        shutil.copy(self.raw / "p1t7_v3_7101.json", self.raw / "p1t7_v3_7101_copy.json")
        self.assertRefused("duplicate episode_id")
        self.assertIn("duplicate file sha256", self.last_err)

    def test_foreign_file_not_in_manifest(self):
        shutil.copy(REPO / "data" / "raw" / "p1t6b_seat05.json", self.raw / "p1t6b_seat05.json")
        self.assertRefused("not accepted in manifest")

    def test_skip_listed_preliminary(self):
        shutil.copy(REPO / "data" / "raw" / "p1t6b_seat05.json", self.raw / "p1t6b_seat05.json")
        code, o = self.run_pp(skip_episode_ids={"p1t6b_seat05": "preliminary"})
        self.assertEqual(code, 0, self.last_err)
        meta = json.loads((o / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual([s["episode_id"] for s in meta["skipped_files"]], ["p1t6b_seat05"])
        self.assertNotIn("p1t6b_seat05", sum((meta["splits"][s]["episodes"] for s in meta["splits"]), []))

    def test_skip_cannot_hide_accepted(self):
        self.assertRefused("accepted in the final manifest", skip_episode_ids={"p1t7_v3_7101": "x"})

    def test_exclusion_list(self):
        ex = self.tmp / "excl.json"
        ex.write_text(json.dumps({"excluded": {"p1t7_v3_7105": {"category": "diagnostic", "reason": "t"}}}), encoding="utf-8")
        self.assertRefused("exclusion list status", exclusions=str(ex))

    def test_ineligible_source(self):
        self.edit("p1t7_v3_7106", lambda d: d["meta"]["motion_source"].__setitem__("dataset", "mixamo"))
        self.assertRefused("not training-eligible")

    def test_non_finite(self):
        self.edit("p1t7_v3_7107", lambda d: d["states"][3]["muscles"].__setitem__(2, float("nan")))
        self.assertRefused("p1t7_v3_7107")

    def test_heldout_seed_in_train(self):
        hp = self.tmp / "heldout.json"
        hp.write_text(json.dumps({"reserved_seed_range": {"first": 7101, "last": 7101}}), encoding="utf-8")
        self.assertRefused("held-out reserved seed 7101 in train", heldout_plan=str(hp))

    def test_test_must_be_heldout(self):
        self.assertRefused("outside held-out range", test_must_be_heldout=True)

    def test_seed_outside_splits(self):
        self.assertRefused("in no split range", splits={"train": [7101, 7107], "val": [7109, 7110], "test": [7111, 7112]},
                           require_complete=False)

    def test_coverage_required(self):
        self.assertRefused("missing behaviour", require_coverage=True)


if __name__ == "__main__":
    unittest.main()
