"""P5-M6 tests: FocusC (21-channel) through the evaluation adapters, the live server engine and the long analysis,
and the 5-channel path left unchanged.

    C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_p5_focus_runtime.py

CPU, 1 thread. Synthetic FocusC = a randomly initialized model_p5_focus.FocusC (seed 0) saved to a temporary
checkpoint with the p5_focus_v1 normalization and layouts (no training, no GPU). Reads train/val NPZ, the layouts
file, the p2_cmu_v1 seed 8288 raw context and checkpoints/p5t1_C_full_s0 (5-channel reference). No test split.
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
import dataset as ds  # noqa: E402
import evaluate_p5_adapters as A  # noqa: E402
import model_p5 as M5  # noqa: E402
import model_p5_focus as MF  # noqa: E402
import p5_focus_runtime as FR  # noqa: E402
import p5_long_analysis as PLA  # noqa: E402
import realtime_p5 as RT  # noqa: E402
import rollout_p5 as R5  # noqa: E402

FOCUS_NORM = REPO / "data/normalization/p5_focus_v1.json"
FOCUS_VAL = REPO / "data/processed/p5_focus_v1/val.npz"
LAYOUTS = "data/metadata/p5_focus_v1_layouts.json"
C = 8
REF_5CH = REPO / "checkpoints/p5t1_C_full_s0/best.pt"


def make_focus_ckpt(path, seed=0):
    torch.manual_seed(seed)
    norm = M5.load_norm_torch(FOCUS_NORM)
    model = MF.build_model("C", norm, M5.default_config("C"))
    cfg = {"dataset": "p5_focus_v1", "layouts": LAYOUTS, "env_mode": "focus21",
           "splits": {"train": "data/processed/p5_focus_v1/train.npz", "val": "data/processed/p5_focus_v1/val.npz"}}
    # device info holds a TorchVersion like the real train_p5 checkpoints (refused by weights_only=True loading)
    M5.save_checkpoint(path, model, norm, kind="C", train_config={"config": cfg, "device": {"torch": torch.__version__}},
                       extra={"synthetic": "P5-M6 test"})
    return model


class FocusBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.ck = Path(cls.tmp.name) / "p5m6_synth_focus" / "best.pt"
        make_focus_ckpt(cls.ck)
        cls.val = ds.load_split(FOCUS_VAL, FOCUS_NORM)
        cls.anchor = ds.normalize_env(cls.val["env"], cls.val["norm"])
        cls.sn = ds.normalize_states(cls.val["states"], cls.val["norm"]).astype(np.float32)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def episode(self, e, t0=0, H=40):
        so, ao = self.val["ep_state_offsets"], self.val["ep_action_offsets"]
        ctx = self.sn[so[e] + t0:so[e] + t0 + C][None]
        act = self.val["actions"][ao[e] + t0:ao[e] + t0 + C - 1 + H].astype(np.float32)[None]
        return ctx, act


class TestFocusAdapter(FocusBase):
    def setUp(self):
        self.pred = A.load_predictor(f"p5:{self.ck}", "cpu")

    def test_detects_focus_and_records_layouts(self):
        self.assertIsInstance(self.pred.model, MF.FocusC)
        info = self.pred.info()
        self.assertEqual(info["env_mode"], "focus21")
        self.assertEqual(info["layouts_sha256"], FR.sha256_file(REPO / LAYOUTS))

    def test_split_env_packs_layout_with_same_anchors(self):
        env = self.pred.split_env(self.val, self.anchor)
        self.assertEqual(env.shape, (len(self.val["episode_ids"]), 9 + 6 * 8))
        self.assertTrue(np.array_equal(env[:, :5], self.anchor))
        lay = json.loads((REPO / LAYOUTS).read_text(encoding="utf-8"))["layouts"]
        for e in (0, 29, 30, 51):   # val_existing and val_focus episodes
            self.assertTrue(np.allclose(env[e, 5:9], lay[str(self.val["layout_ids"][e])]["bounds"], atol=0))

    def test_split_env_refuses_other_normalization(self):
        other = ds.load_split(REPO / "data/processed/p2_cmu_v1/val.npz", REPO / "data/normalization/p2_cmu_v1.json")
        with self.assertRaises(ValueError):
            self.pred.split_env(other, ds.normalize_env(other["env"], other["norm"]))

    def test_predict_equals_rollout_p5(self):
        env = self.pred.split_env(self.val, self.anchor)
        ctx, act = self.episode(31, 0, 40)
        y = self.pred.predict(ctx, act, env[31][None], 40)
        with torch.inference_mode():
            ref = R5.rollout(self.pred.model, torch.from_numpy(ctx), torch.from_numpy(act), torch.from_numpy(env[31][None]))["states"]
            ref = self.pred._prob(ref).numpy()
        self.assertTrue(np.array_equal(y[0], ref[0]))

    def test_ranges_follow_predicted_pose_not_gt(self):
        """Every rollout step's 16 ranges are computed from the carry's predicted pos/yaw."""
        env = torch.from_numpy(self.pred.split_env(self.val, self.anchor)[31][None])
        ctx, act = self.episode(31, 0, 20)
        seen = []
        orig = MF.ranges

        def spy(c, pos, yaw, angles=None):
            seen.append((pos.clone(), yaw.clone()))
            return orig(c, pos, yaw, angles)

        model = self.pred.model
        with torch.inference_mode():
            carry = R5.warmup(model, torch.from_numpy(ctx), torch.from_numpy(act[:, :C]), env)
            poses = []
            MF.ranges = spy
            try:
                for k in range(C, act.shape[1]):
                    poses.append((carry["pos"].clone(), carry["yaw"].clone()))
                    _, _, carry = R5.step(model, carry, torch.from_numpy(act[:, k]), env)
            finally:
                MF.ranges = orig
        self.assertEqual(len(seen), len(poses))
        for (p, y), (sp, sy) in zip(poses, seen):
            self.assertTrue(torch.equal(p, sp) and torch.equal(y, sy))
        gt_pos = torch.from_numpy(self.sn[self.val["ep_state_offsets"][31] + C + 5][None])
        self.assertFalse(torch.equal(seen[5][0], model.pose_of(gt_pos[:, None])[0][:, 0]))

    def test_no_future_gt_and_layout_matters(self):
        env = self.pred.split_env(self.val, self.anchor)
        ctx, act = self.episode(40, 0, 60)
        y = self.pred.predict(ctx, act, env[40][None], 60)
        moved = env[40][None].copy()
        moved[0, 9:] = 0.0          # drop every obstacle (keep walls)
        moved[0, 5:9] = [-30, -30, 30, 30]
        y2 = self.pred.predict(ctx, act, moved, 60)
        self.assertTrue(np.isfinite(y).all())
        self.assertFalse(np.array_equal(y, y2), "layout should reach the model")

    def test_bench_env(self):
        g = torch.Generator().manual_seed(0)
        e = self.pred.bench_env(torch.randn(1, 5, generator=g))
        self.assertEqual(tuple(e.shape), (1, 57))
        c = self.pred.warmup(torch.randn(1, C, 113), torch.zeros(1, C, 5), e)
        self.assertEqual(self.pred.rollout_from(c, torch.zeros(1, 3, 5)).shape, (1, 3, 113))


class TestFiveChannelUnchanged(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_adapter_env_is_identity(self):
        pred = A.load_predictor(f"p5:{REF_5CH}", "cpu")
        env = np.zeros((3, 5), np.float32)
        self.assertIs(pred.split_env({}, env), env)
        t = torch.ones(1, 5)
        self.assertIs(pred.bench_env(t), t)
        self.assertNotIn("env_mode", pred.info())
        for p in (A.HoldPredictor("cpu"),):
            self.assertIs(p.split_env({}, env), env)

    def test_engine_5ch_env_and_reset_unchanged(self):
        eng = RT.Engine()
        self.assertFalse(eng.focus)
        self.assertEqual(eng.norm_path, RT.NORM)
        self.assertTrue(torch.equal(eng.c, torch.from_numpy(eng.ctx.env_norm)[None]))
        r = RT.Session(eng).handle(b'{"op":"reset","seq":0}')
        self.assertEqual(set(r["environment"]), {"chair_prefab", "sit_anchor_position", "sit_anchor_rotation"})
        self.assertNotIn("env_mode", r["info"])


class TestFocusEngine(FocusBase):
    def test_server_equals_offline_rollout(self):
        eng = RT.Engine("p5m6_synth_focus", ckpt_path=self.ck)
        self.assertTrue(eng.focus)
        self.assertEqual(eng.norm_path, FR.rpath(eng.norm_path))
        sess = RT.Session(eng)
        r = sess.handle(b'{"op":"reset","seq":0}')
        self.assertTrue(r["ok"])
        self.assertEqual(r["environment"]["layout"]["layout_id"], "p2_cmu_v1_8288")
        self.assertEqual(r["info"]["env_mode"], "focus21")
        # offline reference from the p5_focus_v1 train split (same recording, packed by split_env)
        tr = ds.load_split(REPO / "data/processed/p5_focus_v1/train.npz", FOCUS_NORM)
        e = list(tr["seeds"]).index(RT.DEFAULT_SEED)
        env = torch.from_numpy(FR.Layouts(LAYOUTS).split_env(tr)[e][None])
        self.assertTrue(torch.equal(eng.c, env))
        so, ao = tr["ep_state_offsets"], tr["ep_action_offsets"]
        ctx = torch.from_numpy(ds.normalize_states(tr["states"][so[e]:so[e] + C], tr["norm"]).astype(np.float32))[None]
        acts = [[0.9, 0, 0, 0, 0]] * 20 + [[0.9, 1, 0, 0, 0]] * 15 + [[0, 0, 0, 0, 0]] * 10
        full = np.concatenate([tr["actions"][ao[e]:ao[e] + C - 1], np.array(acts, np.float32)]).astype(np.float32)
        with torch.inference_mode():
            ref = R5.rollout(eng.model, ctx, torch.from_numpy(full)[None], env)["states"]
            ref = M5.denormalize(ref, eng.norm, binary="prob")[0].double().numpy()
        for k, a in enumerate(acts):
            out = sess.handle(json.dumps({"op": "step", "seq": k + 1, "action": a}).encode())
            self.assertTrue(out["ok"], out)
            self.assertEqual(out["state"]["root_position"], RT.f32(ref[k, :3]))
            self.assertEqual(out["state"]["muscles"], eng.state_dict_from(ref[k], k + 8)["muscles"])

    def test_long_analysis_env(self):
        run = PLA.Run("p5m6_synth_focus", ckpt_root=Path(self.tmp.name))
        self.assertTrue(run.focus)
        env = run.env_all(self.val)
        self.assertTrue(np.array_equal(env, FR.Layouts(LAYOUTS).split_env(self.val)))
        p2 = ds.load_split(REPO / "data/processed/p2_cmu_v1/val.npz", REPO / "data/normalization/p2_cmu_v1.json")
        env2 = run.env_all(p2)        # p2 val episodes mapped to their p5_focus_v1 layouts, focus statistics
        self.assertTrue(np.array_equal(env2, env[:30]))


if __name__ == "__main__":
    unittest.main()
