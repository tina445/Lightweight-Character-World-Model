"""P6-M2 checks for python/export_p5.py (e5 video cases, p2 val only). CPU, one thread.

  * structure: per case gt.json and pred_e5.json with 128 states (8 + 120), 6 branches with 69 states (8 + 1 + 60),
    T+1, environment and source episode id copied, e5 label (not P3 "C"), split val, future_gt_input false.
  * same start: comparison and imagination share start frame, the 8 context states (= raw GT frames) and state 8.
  * no future GT: overwriting every state after the context in the input NPZ leaves every prediction byte-identical.
  * test refused before anything is opened; an existing output folder is refused.
  * regeneration into another temporary folder is byte-identical (every file and the manifest).
  * test never touched: no file under the outputs names a test path or a 72xx episode.
  * contract format: tools/validate_recording.py on every exported file (Teacher-only chair rules ignored, as test_export).
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))
sys.path.insert(0, str(REPO / "python" / "tools"))
import export as ex  # noqa: E402
import export_p5 as xp  # noqa: E402
import validate_recording as vr  # noqa: E402

TEACHER_ONLY_PREFIXES = ("chair_occupied ", "sit=1 accepted while chair_occupied", "stand=1 accepted while chair_occupied")


def files_of(d):
    return sorted(p for p in Path(d).rglob("*.json") if p.name != "manifest.json")


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


class ExportP5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="lcwm_p6e5_")
        cls.a = Path(cls.tmp.name) / "a"
        cls.b = Path(cls.tmp.name) / "b"
        cls.man = xp.run(cls.a)
        xp.run(cls.b)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_structure(self):
        m = self.man
        self.assertEqual([c["case"] for c in m["cases"]], ["straight_run", "turn_left", "sit_stand"])
        self.assertEqual([(c["episode_id"], c["start"]) for c in m["cases"]],
                         [("p2_cmu_v1_8400", 20), ("p2_cmu_v1_8404", 26), ("p2_cmu_v1_8402", 61)])
        self.assertEqual(m["model"]["checkpoint_sha256"], xp.EXPECTED_SHA["ckpt"])
        self.assertEqual(m["inputs"]["normalization_sha256"], xp.EXPECTED_SHA["norm"])
        self.assertEqual(len(m["files"]), 3 * (2 + 6))
        for c in m["cases"]:
            gt = load(self.a / c["comparison_folder"] / "gt.json")
            pr = load(self.a / c["comparison_folder"] / "pred_e5.json")
            raw = load(REPO / "data/raw/p2_cmu_v1" / f"{c['episode_id']}.json")
            self.assertEqual(len(gt["states"]), 128)
            self.assertEqual(len(pr["states"]), 128)
            self.assertEqual(gt["environment"], raw["environment"])
            self.assertEqual(pr["environment"], raw["environment"])
            self.assertFalse(gt["meta"]["generated_by_model"])
            p = pr["meta"]["prediction"]
            self.assertTrue(pr["meta"]["generated_by_model"])
            self.assertEqual(p["model"], xp.MODEL_LABEL)
            self.assertNotEqual(p["model"], "C")
            self.assertEqual(p["split"], "val")
            self.assertFalse(p["future_gt_input"])
            self.assertEqual(p["source_episode_id"], c["episode_id"])
            self.assertEqual(p["action_source"], "gt_actions")
            # comparison uses the recorded actions
            rec =np.array([[raw["actions"][c["start"] + k][kk] for kk in ex.ACTION_KEYS] for k in range(127)], np.float32)
            got = np.array([[x[kk] for kk in ex.ACTION_KEYS] for x in pr["actions"]], np.float32)
            np.testing.assert_array_equal(rec, got)
            for n in xp.BRANCHES:
                d = load(self.a / c["imagination_folder"] / f"{n}.json")
                self.assertEqual(len(d["states"]), 69)
                self.assertEqual(len(d["actions"]), 68)
                self.assertEqual(d["meta"]["prediction"]["branch"], n)
                self.assertEqual(d["meta"]["prediction"]["model"], xp.MODEL_LABEL)
                self.assertEqual([s["debug"]["source"] for s in d["states"]], ["gt"] * 8 + ["model"] * 61)
                b = np.array([[x[kk] for kk in ex.ACTION_KEYS] for x in d["actions"][8:]], np.float32)
                np.testing.assert_array_equal(b, xp.branch_actions()[n])
            for f in files_of(self.a / c["comparison_folder"]) + files_of(self.a / c["imagination_folder"]):
                d = load(f)
                self.assertEqual(len(d["states"]), len(d["actions"]) + 1, f)   # contract T+1

    def test_same_context_and_state8(self):
        for c in self.man["cases"]:
            pr = load(self.a / c["comparison_folder"] / "pred_e5.json")
            gt = load(self.a / c["comparison_folder"] / "gt.json")
            ctx = pr["states"][:8]
            self.assertEqual(ctx, gt["states"][:8])
            s8 = pr["states"][8]
            ca = pr["actions"][:8]
            for n in xp.BRANCHES:
                d = load(self.a / c["imagination_folder"] / f"{n}.json")
                self.assertEqual(d["states"][:8], ctx, n)
                self.assertEqual(d["actions"][:8], ca, n)
                self.assertEqual(d["states"][8], s8, n)        # shared s_hat_8 = comparison state 8
                self.assertEqual(d["meta"]["prediction"]["source_start_state"], c["start"])

    def test_no_future_gt(self):
        """Overwrite every state after each case context in the NPZ copy: predictions must not change by a byte."""
        with tempfile.TemporaryDirectory() as td:
            P = dict(xp.PATHS)
            data = ex.TestData(P["npz"], P["norm"], P["preprocess_meta"], P["raw_dir"])
            wins = xp.case_windows(data)
            for w in wins:
                data.raw(w["episode"])                 # cache (and check) raw files before the NPZ copy is altered
            st, so = data.split["states"], data.split["ep_state_offsets"]
            rng = np.random.default_rng(0)
            for w in wins:
                lo, hi = int(so[w["episode"]]) + w["start"] + xp.CONTEXT, int(so[w["episode"] + 1])
                st[lo:hi] = rng.normal(size=(hi - lo, st.shape[1])).astype(np.float32) * 10
            xp.build(Path(td), data=data)
            n = 0
            for f in self.man["files"]:
                if f["role"] != "prediction":
                    continue
                ref, got = load(self.a / f["path"]), load(Path(td) / f["path"])
                self.assertEqual(ref["states"], got["states"], f["path"])
                n += 1
            self.assertEqual(n, 3 * 7)

    def test_regeneration_identical(self):
        fa = sorted(p.relative_to(self.a).as_posix() for p in self.a.rglob("*.json"))
        fb = sorted(p.relative_to(self.b).as_posix() for p in self.b.rglob("*.json"))
        self.assertEqual(fa, fb)
        self.assertIn("manifest.json", fa)
        self.assertEqual([p for p in fa if (self.a / p).read_bytes() != (self.b / p).read_bytes()], [])

    def test_refusals(self):
        with tempfile.TemporaryDirectory() as td:
            for bad in ({"npz": "data/processed/p2_cmu_v1/test.npz"}, {"raw_dir": "data/raw/p5_focus_v1"}):
                out = Path(td) / "x"
                with self.assertRaises(SystemExit):
                    xp.run(out, paths=bad)
                self.assertFalse(out.exists())
                self.assertFalse(out.with_name("x.partial").exists())
        with self.assertRaises(SystemExit):
            xp.run(self.a)                             # existing output folder is never overwritten

    def test_no_test_reference(self):
        for p in self.a.rglob("*.json"):
            t = p.read_text(encoding="utf-8")
            self.assertNotIn("test.npz", t, p)
            self.assertNotIn("p2_cmu_v1_72", t, p)

    def test_validator_format(self):
        with tempfile.TemporaryDirectory() as td:
            rp = Path(td) / "r.json"
            with contextlib.redirect_stdout(io.StringIO()):
                vr.main([*map(str, files_of(self.a)), "--json", str(rp), "--max-per-rule", "100000"])
            rep = json.loads(rp.read_text(encoding="utf-8"))
        self.assertEqual(len(rep["files"]), len(files_of(self.a)))
        for r in rep["files"]:
            name = Path(r["file"]).name
            fails = r["failures"]
            if name.startswith("gt"):
                self.assertEqual(r["result"], "PASS", f"{r['file']}: {fails}")
                continue
            other = [x for x in fails if not (x["rule"] == "R5" and x["msg"].startswith(TEACHER_ONLY_PREFIXES))]
            self.assertEqual(other, [], f"{r['file']}: format failures {other}")
            self.assertNotIn("R8", r["failed_rules"])


if __name__ == "__main__":
    unittest.main()
