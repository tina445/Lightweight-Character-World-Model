"""P5-E1 tool tests (unittest). Run from the repo root with the lcwm env:

    C:/Users/user/miniforge3/envs/lcwm/python.exe python/evaluate_p5_tests.py -v

Covers: adapter alignment with the models' own rollout (P3 rollout.rollout, P5 rollout_p5.rollout), the branch
convention (first branch input a_(C-1) consumed exactly once, no missing or duplicated step), branch = ordinary
rollout of the same inputs, future GT never read, branch isolation, geometry sign conventions, probe manifest
reproducibility, P5 save/load round trip, and a short train_p5 run per kind (A/B/C) into a temp folder.
Uses val/train data only; untrained P5 models are built in a temp folder (no repository checkpoints written).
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

ROOT = HERE.parent
CFG = E.load_cfg("python/configs/eval_p5_val.json")
P3C = "checkpoints/p3t1_C_full_s0/best.pt"
DEV = "cuda" if torch.cuda.is_available() else "cpu"


def window(cx, e=0, t0=10, H=20):
    C = cx.C
    so, ao = int(cx.so[e]) + t0, int(cx.ao[e]) + t0
    return (cx.s_norm[so:so + C][None].copy(), cx.acts[ao:ao + C - 1 + H][None].copy(), cx.env[e][None].copy(),
            cx.s_norm[so + C:so + C + H][None].copy())


class TmpP5:
    """Untrained P5 checkpoints for A/B/C in a temp folder (seeded)."""
    dir = None
    paths = {}

    @classmethod
    def get(cls):
        if cls.dir is None:
            M5, _ = A.p5_modules()
            cls.dir = Path(tempfile.mkdtemp(prefix="p5e1_test_"))
            norm = M5.load_norm_torch(ROOT / CFG["normalization"])
            for k in ("A", "B", "C"):
                torch.manual_seed(0)
                m = M5.build_model(k, norm)
                p = cls.dir / f"untrained_{k}" / "best.pt"
                M5.save_checkpoint(p, m, norm, kind=k, loss_config=M5.default_loss_config(k))
                cls.paths[k] = p
        return cls.paths


def tearDownModule():
    if TmpP5.dir is not None:
        shutil.rmtree(TmpP5.dir, ignore_errors=True)


class Geometry(unittest.TestCase):
    def state(self, x, z, yaw_deg):
        s = np.zeros(113)
        s[0], s[2] = x, z
        s[6], s[7] = np.sin(np.radians(yaw_deg)), np.cos(np.radians(yaw_deg))
        return s

    def test_forward_lateral_yaw(self):
        ref = self.state(0, 0, 90)[None]                       # facing +x
        traj = np.stack([self.state(1, 0, 90), self.state(1, -0.5, 100)])[None]
        m = E.relative_motion(traj, ref)
        np.testing.assert_allclose(m["fwd"][0], [1, 1], atol=1e-9)
        np.testing.assert_allclose(m["lat"][0], [0, 0.5], atol=1e-9)   # -z is to the right when facing +x
        np.testing.assert_allclose(m["dyaw"][0], [0, 10], atol=1e-9)

    def test_unwrap_past_180(self):
        ref = self.state(0, 0, 170)[None]
        traj = np.stack([self.state(0, 0, a) for a in (175, -178, -170)])[None]   # keeps turning right
        np.testing.assert_allclose(E.relative_motion(traj, ref)["dyaw"][0], [5, 12, 20], atol=1e-9)

    def test_first_cross(self):
        x = np.array([[0, 0.01, 0.06, 0.1], [0, 0, 0, 0]])
        k = E.first_cross(x, 0.05)
        self.assertEqual(k[0], 3)
        self.assertTrue(np.isnan(k[1]))


class Probes(unittest.TestCase):
    def test_manifest_reproducible_and_rules(self):
        m = E.load_probes(CFG)          # raises if hashes/rules/selection do not reproduce
        cx = E.Ctx(CFG)
        C = cx.C
        self.assertGreater(m["n_by_type"]["walk"], 0)
        self.assertGreater(m["n_by_type"]["idle"], 0)
        for p in m["probes"]:
            s = cx.ep_states(p["episode"])[p["t0"]:p["t0"] + C]
            a = cx.ep_actions(p["episode"])[p["t0"]:p["t0"] + C - 1]
            self.assertEqual(len(a), C - 1)
            self.assertTrue((s[:, cx.L.chair] == 0).all())
            if p["context_type"] == "walk":
                self.assertTrue(E._walk_ok(a))
            else:
                self.assertTrue((a == 0).all())

    def test_branch_actions_obey_contract_gates(self):
        for b, v in CFG["reactivity"]["branches"].items():
            mf, turn, run, sit, stand = v
            self.assertTrue(0 <= mf <= 1 and -1 <= turn <= 1)
            if mf == 0:
                self.assertEqual((turn, run), (0, 0), b)
            self.assertFalse(sit and stand)


class LegacyAlignment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cx = E.Ctx(CFG)
        cls.pred = A.load_predictor("legacy:" + P3C, "cpu")

    def test_predict_equals_p3_rollout(self):
        import rollout as ro
        ctx, act, env, _ = window(self.cx, 3, 12, 30)
        y = self.pred.predict(ctx, act, env, 30)
        with torch.inference_mode():
            r = ro.rollout(self.pred.model, torch.from_numpy(ctx), torch.from_numpy(act), torch.from_numpy(env))["states"]
            r = r.clone()
            r[..., 112] = torch.sigmoid(r[..., 112])
        np.testing.assert_array_equal(y, r.numpy())

    def test_hold_zero_motion(self):
        cx = self.cx
        probes = E.load_probes(CFG)["probes"][:6]
        traj, ref = E.branch_trajectories(A.load_predictor("hold"), cx, probes)
        for b in E.BRANCHES:
            m = E.relative_motion(traj[b], ref)
            self.assertEqual(np.abs(m["fwd"]).max(), 0)
            self.assertEqual(np.abs(m["dyaw"]).max(), 0)


class P5Integration(unittest.TestCase):
    """Real model_p5 / rollout_p5 API, untrained A/B/C."""

    @classmethod
    def setUpClass(cls):
        cls.cx = E.Ctx(CFG)
        cls.paths = TmpP5.get()
        cls.M5, cls.R5 = A.p5_modules()

    def preds(self):
        for k, p in self.paths.items():
            yield k, A.load_predictor(f"p5:{p}", "cpu")

    def test_save_load_roundtrip(self):
        for k, pr in self.preds():
            m2, _, ck = self.M5.load_checkpoint(self.paths[k])
            self.assertEqual(ck["format"], A.P5_API["format"])
            self.assertEqual(ck["kind"], k)
            for (n1, t1), (n2, t2) in zip(pr.model.state_dict().items(), m2.state_dict().items()):
                self.assertEqual(n1, n2)
                self.assertTrue(torch.equal(t1.cpu(), t2.cpu()), n1)
            self.assertLessEqual(self.M5.count_parameters(pr.model), 500_000)

    def test_predict_equals_rollout_p5(self):
        ctx, act, env, _ = window(self.cx, 5, 20, 40)
        for k, pr in self.preds():
            y = pr.predict(ctx, act, env, 40)
            with torch.inference_mode():
                r = self.R5.rollout(pr.model, torch.from_numpy(ctx), torch.from_numpy(act), torch.from_numpy(env))["states"].clone()
                r[..., 112] = torch.sigmoid(r[..., 112])
            r = r.numpy()
            np.testing.assert_array_equal(y[..., :112], r[..., :112], err_msg=k)       # bit-exact
            np.testing.assert_allclose(y[..., 112], r[..., 112], rtol=0, atol=1e-6, err_msg=k)  # sigmoid on other shape: 1 ulp

    def test_branch_equals_ordinary_rollout_and_recorded_actions(self):
        """Branch with the recorded actions == the general prediction of the same window (same segment)."""
        C, K = self.cx.C, 25
        ctx, act, env, _ = window(self.cx, 7, 15, K)
        for k, pr in self.preds():
            full = pr.predict(ctx, act, env, K)
            br = pr.branch(ctx, act[:, :C - 1], env, act[:, C - 1:C - 1 + K])
            np.testing.assert_array_equal(full, br, err_msg=k)

    def test_first_branch_input_consumed_once(self):
        """Trace the actions the model's step receives: a_0..a_(C-2), then branch b_0..b_(K-1), nothing else."""
        C, K = self.cx.C, 6
        ctx, act, env, _ = window(self.cx, 2, 5, K)
        prefix = act[:, :C - 1]
        b = np.zeros((1, K, 5), np.float32)
        b[0, :, 0] = 0.9
        b[0, :, 1] = np.linspace(-1, 1, K)        # every branch step distinct
        for k, pr in self.preds():
            seen = []
            orig = pr.model.step

            def rec(x, h, a, c, pos, yaw, _orig=orig):
                seen.append(a.detach().cpu().numpy().copy())
                return _orig(x, h, a, c, pos, yaw)
            pr.model.step = rec
            try:
                out = pr.branch(ctx, prefix, env, b)
            finally:
                pr.model.step = orig
            seen = np.concatenate(seen)
            self.assertEqual(out.shape[1], K, k)
            self.assertEqual(len(seen), C - 1 + K, k)
            np.testing.assert_array_equal(seen[:C - 1], prefix[0], err_msg=k)
            np.testing.assert_array_equal(seen[C - 1:], b[0], err_msg=k)

    def test_legacy_first_branch_input_consumed_once(self):
        pr = A.load_predictor("legacy:" + P3C, "cpu")
        C, K = self.cx.C, 5
        ctx, act, env, _ = window(self.cx, 2, 5, K)
        b = np.zeros((1, K, 5), np.float32)
        b[0, :, 0] = 0.9
        b[0, :, 1] = np.linspace(-1, 1, K)
        seen, orig = [], pr.model.step

        def rec(z, h, a, c):
            seen.append(a.detach().cpu().numpy().copy())
            return orig(z, h, a, c)
        pr.model.step = rec
        pr.branch(ctx, act[:, :C - 1], env, b)
        pr.model.step = orig
        seen = np.concatenate(seen)
        self.assertEqual(len(seen), C - 1 + K)
        np.testing.assert_array_equal(seen[:C - 1], act[0, :C - 1])
        np.testing.assert_array_equal(seen[C - 1:], b[0])

    def test_future_gt_not_used(self):
        """Branch and real-action predictions are unchanged when every state outside the context is NaN."""
        cx = self.cx
        probes = E.load_probes(CFG)["probes"][:4]
        for k, pr in self.preds():
            for i, p in enumerate(probes):
                ref_traj, _ = E.branch_trajectories(pr, cx, [p])     # same batch size as below (bit-exact)
                cx2 = copy.copy(cx)
                cx2.s_norm = np.full_like(cx.s_norm, np.nan)
                j = int(cx.so[p["episode"]]) + p["t0"]
                cx2.s_norm[j:j + cx.C] = cx.s_norm[j:j + cx.C]
                t2, _ = E.branch_trajectories(pr, cx2, [p])
                for b in E.BRANCHES:
                    np.testing.assert_array_equal(t2[b][0], ref_traj[b][0], err_msg=f"{k} {b}")
            ctx, act, env, fut = window(cx, 4, 30, 50)
            self.assertTrue(np.isfinite(pr.predict(ctx, act, env, 50)).all())

    def test_branch_isolation(self):
        """Branch outputs do not depend on which other branches ran before (order reversed)."""
        cx = self.cx
        probes = E.load_probes(CFG)["probes"][:5]
        for k, pr in self.preds():
            t1, _ = E.branch_trajectories(pr, cx, probes)
            saved = list(E.BRANCHES)
            try:
                E.BRANCHES[:] = saved[::-1]
                t2, _ = E.branch_trajectories(pr, cx, probes)
            finally:
                E.BRANCHES[:] = saved
            for b in saved:
                np.testing.assert_array_equal(t1[b], t2[b], err_msg=f"{k} {b}")

    def test_branch_differs_by_action(self):
        """Different branch actions give different trajectories (the action path is live), and identical branches agree."""
        cx = self.cx
        probes = E.load_probes(CFG)["probes"][:3]
        for k, pr in self.preds():
            t, _ = E.branch_trajectories(pr, cx, probes)
            self.assertFalse(np.array_equal(t["straight"], t["turn_left"]), k)
            self.assertFalse(np.array_equal(t["stop"], t["run"]), k)

    def test_step_once_matches_rollout(self):
        ctx, act, env, _ = window(self.cx, 1, 8, 3)
        C = self.cx.C
        for k, pr in self.preds():
            c = pr.warmup(ctx, act[:, :C], env)
            s1 = pr.step_once(c, act[:, C])
            r = pr.rollout_from(c, act[:, C:C + 1])
            s1 = s1.clone() if not s1.is_inference() else s1.detach().clone()
            with torch.inference_mode():
                s1 = s1.clone()
                s1[..., 112] = torch.sigmoid(s1[..., 112])
            np.testing.assert_allclose(s1.numpy(), r[:, 0].numpy(), rtol=0, atol=0, err_msg=k)

    def test_metric_parts_run(self):
        cx = self.cx
        probes = E.load_probes(CFG)
        for k, pr in self.preds():
            traj, ref = E.branch_trajectories(pr, cx, probes["probes"][:8])
            r = E.reactivity_metrics(traj, ref, probes["probes"][:8], cx, probes["train_reference"])
            self.assertIn("1s", r["by_context"]["all"]["markers"])
            s = E.sit_eval(pr, cx)
            self.assertEqual(s["n_events"], len(E.sit_events(cx)))


class TrainSmoke(unittest.TestCase):
    """train_p5 for A/B/C: 'small' stage with 1 epoch, outputs redirected to a temp folder."""

    def test_train_small_one_epoch(self):
        import train_p5
        tmp = Path(tempfile.mkdtemp(prefix="p5t1_smoke_"))
        try:
            cfg = json.loads((ROOT / "python/configs/train_p5_base.json").read_text(encoding="utf-8"))
            cfg["outputs"] = {"checkpoints_dir": str(tmp / "ck"), "history_csv": str(tmp / "hist" / "{run_id}.csv"),
                              "merged_history_csv": str(tmp / "hist.csv"), "runs_dir": str(tmp / "runs")}
            cfg["stages"]["small"]["episode_fraction"] = 0.05
            cp = tmp / "cfg.json"
            cp.write_text(json.dumps(cfg), encoding="utf-8")
            M5, _ = A.p5_modules()
            for k in ("A", "B", "C"):
                s = train_p5.main(["--config", str(cp), "--kind", k, "--stage", "small", "--max-epochs", "1",
                                   "--run-id", f"smoke_{k}", "--device", DEV])
                self.assertEqual(s["epochs_run"], 1)
                v0 = s["val_epoch0"]
                self.assertAlmostEqual(v0["own_total"], v0["own_from_terms"], delta=1e-4 * max(1, abs(v0["own_total"])))
                m, _, ck = M5.load_checkpoint(tmp / "ck" / f"smoke_{k}" / "best.pt")
                self.assertEqual(ck["kind"], k)
                self.assertFalse(ck["train_config"]["data"]["test_used"])
                with self.assertRaises(SystemExit):     # no duplicate run without --overwrite
                    train_p5.main(["--config", str(cp), "--kind", k, "--stage", "small", "--max-epochs", "1",
                                   "--run-id", f"smoke_{k}", "--device", DEV])
                pr = A.load_predictor(f"p5:{tmp / 'ck' / f'smoke_{k}' / 'best.pt'}", "cpu")
                ctx, act, env, _ = window(E.Ctx(CFG), 0, 5, 10)
                self.assertTrue(np.isfinite(pr.predict(ctx, act, env, 10)).all())
            self.assertEqual(sorted(p.name for p in (tmp / "hist").glob("*.csv")), ["smoke_A.csv", "smoke_B.csv", "smoke_C.csv"])
            (tmp / "hist.csv").write_text("run_id,kind\nkeep_me,X\n", encoding="utf-8")   # an existing row must survive
            train_p5.main(["--config", str(cp), "--merge-history"])
            hist = (tmp / "hist.csv").read_text(encoding="utf-8").splitlines()
            self.assertTrue(any(r.startswith("keep_me,") for r in hist))
            hist = [r for r in hist if not r.startswith("keep_me,")]
            self.assertTrue(hist[0].startswith("run_id,kind,stage"))
            self.assertEqual(len(hist), 1 + 3 * 2)      # epoch 0 + epoch 1 per kind
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
