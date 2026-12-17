"""Tests for python/export.py (P4-X1). lcwm env, torch, CPU.

    C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_export.py

Exports twice into temporary folders (results/ is not touched) and checks:
  * format: every exported file passes python/tools/validate_recording.py (schema 0.1). The only allowed
    failures are, in model-generated files, the R5 chair state-machine checks (check_chair_transitions): they test
    that the Teacher controller changed chair_occupied only after an accepted sit/stand. That is a property of the
    Teacher's recorder, not of the file format; a prediction that breaks it is a model error and is listed in the
    test output and in python/README.md, never hidden. GT files must pass every rule.
  * denormalization round trip: recorded JSON -> vector -> normalize -> denormalize -> JSON fields, and
    exported prediction JSON fields == the predictor's denormalized output (float32 precision).
  * determinism: two runs with the same inputs and command give byte-identical files.
  * no future GT: replacing every state after the context in the input data leaves each prediction byte-identical.
"""
import contextlib
import copy
import io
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
import export as ex  # noqa: E402
import model as M  # noqa: E402
import preprocess as pp  # noqa: E402
import validate_recording as vr  # noqa: E402

CMD = "python/export.py (test_export)"
# validate_recording.check_chair_transitions: Teacher state-machine consistency of chair_occupied.
TEACHER_ONLY_PREFIXES = ("chair_occupied ", "sit=1 accepted while chair_occupied", "stand=1 accepted while chair_occupied")


def files_of(d):
    return sorted(p for p in Path(d).rglob("*.json") if p.name != "manifest.json")


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="lcwm_p4x1_")
        cls.a = Path(cls.tmp.name) / "a"
        cls.b = Path(cls.tmp.name) / "b"
        cls.man = ex.run_export(cls.a, command=CMD)
        ex.run_export(cls.b, command=CMD)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts_and_structure(self):
        m = self.man
        self.assertGreaterEqual(len(m["comparison"]["windows"]), 6)
        self.assertEqual({w["category"] for w in m["comparison"]["windows"]},
                         {"straight", "stop", "run", "turn_left", "turn_right", "sit_stand"})
        self.assertGreaterEqual(len(m["imagination"]["starts"]), 2)
        self.assertGreaterEqual(len(m["playback"]["episodes"]), 1)
        for f in m["files"]:
            d = json.loads((self.a / f["path"]).read_text(encoding="utf-8"))
            meta = d["meta"]
            if f["role"] == "prediction":
                p = meta["prediction"]
                self.assertTrue(meta["generated_by_model"])
                self.assertEqual(meta["generator"]["type"], "model")
                self.assertFalse(p["future_gt_input"])
                for k in ("model", "checkpoint_sha256", "test_npz_sha256", "normalization_sha256", "source_episode_id",
                          "source_start_state", "action_sequence", "command"):
                    self.assertIn(k, p)
                self.assertEqual(p["checkpoint_sha256"], m["models"][p["model"]]["checkpoint_sha256"])
                n_pred = len(d["states"]) - ex.CONTEXT
                self.assertEqual(p["predicted_state_index_range"], [ex.CONTEXT, ex.CONTEXT + n_pred - 1])
                self.assertEqual([s["debug"]["source"] for s in d["states"]], ["gt"] * ex.CONTEXT + ["model"] * n_pred)
                if f["mode"] == "comparison":
                    self.assertEqual(n_pred, ex.CMP_HORIZON)
                if f["mode"] == "imagination":
                    self.assertEqual(n_pred, ex.BRANCH_STEPS + 1)
                    self.assertEqual([x["state_index"] for x in p["horizon_markers"]], [8 + 15, 8 + 30, 8 + 60])
            else:
                self.assertFalse(meta["generated_by_model"])

    def test_validator_format(self):
        files = files_of(self.a)
        with tempfile.TemporaryDirectory() as td:
            rp = Path(td) / "r.json"
            with contextlib.redirect_stdout(io.StringIO()):
                vr.main([*map(str, files), "--json", str(rp), "--max-per-rule", "100000"])
            rep = json.loads(rp.read_text(encoding="utf-8"))
        self.assertEqual(len(rep["files"]), len(files))
        teacher_only = []
        for r in rep["files"]:
            name = Path(r["file"]).resolve().relative_to(self.a.resolve()).as_posix()
            is_pred = not Path(name).name.startswith("gt")
            fails = r["failures"]
            if not is_pred:
                self.assertEqual(r["result"], "PASS", f"{name}: {fails}")
                continue
            other = [x for x in fails if not (x["rule"] == "R5" and x["msg"].startswith(TEACHER_ONLY_PREFIXES))]
            self.assertEqual(other, [], f"{name}: format failures {other}")
            self.assertNotIn("R8", r["failed_rules"])
            if fails:
                teacher_only.append((name, len(fails)))
        print(f"\n[validator] {len(files)} files; model files failing only the Teacher chair state-machine check "
              f"(R5 check_chair_transitions, excluded): {len(teacher_only)}")
        for n, k in teacher_only:
            print(f"  {n}: {k}")

    def test_denormalize_roundtrip_recorded(self):
        data = ex.TestData(ex.DEFAULTS["npz"], ex.DEFAULTS["norm"], ex.DEFAULTS["preprocess_meta"], ex.DEFAULTS["raw_dir"])
        norm_t = M.load_norm_torch(ex.rpath(ex.DEFAULTS["norm"]))
        worst = {"pos": 0.0, "rot_deg": 0.0, "mus": 0.0}
        for e in range(len(data.ids)):
            doc = data.raw(e)[0]
            xn = ds.normalize_states(pp.encode_states(doc["states"]), data.norm)
            back = M.denormalize(torch.from_numpy(xn), norm_t, binary="keep").numpy()
            dec = pp.decode_states(back, data.groups)
            st = doc["states"]
            for k in ("root_position", "body_position"):
                worst["pos"] = max(worst["pos"], float(np.max(np.abs(dec[k] - np.array([s[k] for s in st])))))
            worst["mus"] = max(worst["mus"], float(np.max(np.abs(dec["muscles"] - np.array([s["muscles"] for s in st])))))
            for k in ("root_rotation", "body_rotation"):
                worst["rot_deg"] = max(worst["rot_deg"], float(np.max(pp.quat_angle_deg(dec[k], np.array([s[k] for s in st])))))
            self.assertTrue(np.array_equal(dec["chair_occupied"], [s["chair_occupied"] for s in st]))
        print(f"\n[roundtrip recorded, 30 test episodes] max abs pos {worst['pos']:.3g} m, muscles {worst['mus']:.3g}, "
              f"rotation {worst['rot_deg']:.3g} deg")
        self.assertLess(worst["pos"], 1e-4)
        self.assertLess(worst["mus"], 1e-4)
        self.assertLess(worst["rot_deg"], 0.05)

    def test_exported_values_match_predictor(self):
        data = ex.TestData(ex.DEFAULTS["npz"], ex.DEFAULTS["norm"], ex.DEFAULTS["preprocess_meta"], ex.DEFAULTS["raw_dir"])
        pr = ex.Predictor("C", ex.DEFAULTS["ckpt"]["C"], ex.DEFAULTS["norm"])
        f = next(x for x in self.man["files"] if x["mode"] == "comparison" and x["role"] == "prediction" and x["model"] == "C")
        d = json.loads((self.a / f["path"]).read_text(encoding="utf-8"))
        e = data.ids.index(f["source_episode_id"])
        i = f["source_start_state"]
        s, a, c = data.episode(e)
        y = pr.rollout(ds.normalize_states(s[i:i + 8], data.norm), a[i:i + 8 + ex.CMP_HORIZON - 1], ds.normalize_env(c, data.norm))
        x, prob = pr.denormalize(y)
        dec = pp.decode_states(x, data.groups)
        st = d["states"][8:]
        for k in ("root_position", "body_position", "muscles"):
            self.assertLess(float(np.max(np.abs(dec[k] - np.array([q[k] for q in st])))), 1e-5, k)
        for k in ("root_rotation", "body_rotation"):
            self.assertLess(float(np.max(pp.quat_angle_deg(dec[k], np.array([q[k] for q in st])))), 0.01, k)
        self.assertTrue(np.array_equal(dec["chair_occupied"], [q["chair_occupied"] for q in st]))
        mv = np.array([q["debug"]["model_root_velocity"] for q in st])
        self.assertLess(float(np.max(np.abs(mv - dec["root_velocity"]))), 1e-5)
        # re-encoding the written JSON and decoding again gives the same fields (written form is a fixed point)
        dec2 = pp.decode_states(pp.encode_states(st), data.groups)
        self.assertLess(float(np.max(pp.quat_angle_deg(dec2["body_rotation"], np.array([q["body_rotation"] for q in st])))), 0.01)

    def test_deterministic(self):
        fa = sorted(p.relative_to(self.a).as_posix() for p in self.a.rglob("*.json"))
        fb = sorted(p.relative_to(self.b).as_posix() for p in self.b.rglob("*.json"))
        self.assertEqual(fa, fb)
        diff = [p for p in fa if (self.a / p).read_bytes() != (self.b / p).read_bytes()]
        self.assertEqual(diff, [])

    def test_no_future_gt(self):
        """Overwrite every state after each window's context with noise: predictions must not change by a byte."""
        for mode in ("comparison", "imagination", "playback"):
            with tempfile.TemporaryDirectory() as td:
                data = ex.TestData(ex.DEFAULTS["npz"], ex.DEFAULTS["norm"], ex.DEFAULTS["preprocess_meta"], ex.DEFAULTS["raw_dir"])
                preds = {"C": ex.Predictor("C", ex.DEFAULTS["ckpt"]["C"], ex.DEFAULTS["norm"])}
                exp = ex.Exporter(data, preds, td, CMD, {})
                for e in range(len(data.ids)):
                    data.raw(e)  # cache (and check) the raw files before the NPZ copy is altered
                if mode == "comparison":
                    wins = [(w["episode"], w["start"]) for w in exp.select_comparison()]
                elif mode == "imagination":
                    wins = [(e, ex.event_index("sit_stand", data.episode(e)[1]) - 8) for e in data.by_sequence("WalkApproachSitStand")[:2]]
                else:
                    wins = [(data.by_sequence(q)[0], 0) for q in ("IdleWalkRunStop", "WalkRightWalkStop", "WalkApproachSitStand", "WalkLeftWalkStop")]
                st = data.split["states"]
                so = data.split["ep_state_offsets"]
                rng = np.random.default_rng(0)
                for e, i in wins:
                    lo, hi = int(so[e]) + i + ex.CONTEXT, int(so[e + 1])
                    st[lo:hi] = rng.normal(size=(hi - lo, st.shape[1])).astype(np.float32) * 10
                getattr(exp, mode)()
                n = 0
                for f in exp.files:
                    if f["role"] != "prediction":
                        continue
                    ref = json.loads((self.a / f["path"]).read_text(encoding="utf-8"))
                    got = json.loads((Path(td) / f["path"]).read_text(encoding="utf-8"))
                    self.assertEqual(copy.deepcopy(ref["states"]), got["states"], f["path"])
                    n += 1
                self.assertGreater(n, 0)


if __name__ == "__main__":
    unittest.main()
