"""Synthetic fixture & refusal regression tests for python/preprocess_p5_focus.py (lcwm env).

Run from the repository root:

    C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest python/tools/test_preprocess_p5_focus.py -v

All episode JSONs are generated synthetically inside a temporary directory; data/raw,
data/processed, data/normalization, and reserved/test seeds (7200..7299) are never touched.
"""
import contextlib
import hashlib
import io
import json
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))
import dataset as ds  # noqa: E402
import preprocess as pp  # noqa: E402
import preprocess_p5_focus as pf  # noqa: E402

NORM_REF = REPO / "data" / "normalization" / "p2_cmu_v1.json"
ALLOWLIST_REF = REPO / "data" / "metadata" / "motion_source_allowlist.json"
P2_MANIFEST_REF = REPO / "results" / "roundtrip" / "p2_cmu_v1" / "manifest.json"
CONFIG_TEMPLATE = REPO / "data" / "metadata" / "p5_focus_v1_config.json"


def _muscle_names():
    n = json.loads(NORM_REF.read_text(encoding="utf-8"))
    return [c.split(".", 1)[1] for c in n["state"]["names"] if c.startswith("muscles.")]


def _cmu_motion_source():
    al = json.loads(ALLOWLIST_REF.read_text(encoding="utf-8"))
    clips = []
    for clip_name in ("Idle", "Walk", "Run", "SittingDown", "SittingIdle", "StandingUp"):
        c = al["clips"][clip_name]
        s = al["sources"][c["source_clip_id"]]
        clips.append({
            "clip": clip_name,
            "source_clip_id": c["source_clip_id"],
            "source_file": s["source_file"],
            "source_sha256": s["sha256"],
            "source_frames": c["source_frames"],
            "source_frames_inclusive": c["source_frames_inclusive"],
            "loop_pose": c["loop_pose"],
        })
    return {
        "dataset": al["dataset"],
        "dataset_name": al["dataset_name"],
        "provider": al["provider"],
        "revision": al["revision"],
        "clips": clips,
        "unlisted_clips": [],
    }


def make_synthetic_episode(
    episode_id,
    seed,
    sequence,
    n_actions,
    muscle_names,
    motion_source,
    sit_step=None,
    stand_step=None,
    idle_only=False,
    chair_enabled=True,
    start_xy=(0.0, 0.0),
    chair_xy=(1.5, 1.5),
):
    """Build a contract 0.1-valid synthetic episode passing validate_recording --require-eligible."""
    rng = np.random.default_rng(seed * 97 + 13)
    dt = 1.0 / 30.0
    actions = []
    states = []
    px, pz = float(start_xy[0]), float(start_xy[1])
    yaw = float(rng.uniform(-1.0, 1.0))
    occupied = 0
    seated_window = False
    for t in range(n_actions + 1):
        if t == 0:
            vx = vz = 0.0
        else:
            prev_a = actions[-1]
            # Respect sit/stand occupancy delays (+27 / +11) for realism
            if sit_step is not None and t >= sit_step + 27:
                occupied = 1
            if stand_step is not None and t >= stand_step + 11:
                occupied = 0
            speed = prev_a["moveForward"] * (1.8 if prev_a["run"] else 1.0)
            dyaw = prev_a["turn"] * math.radians(82.7) * dt
            yaw += dyaw
            dx = math.sin(yaw) * speed * dt
            dz = math.cos(yaw) * speed * dt
            px = max(-4.8, min(4.8, px + dx))
            pz = max(-4.8, min(4.8, pz + dz))
            prev_p = states[-1]["root_position"]
            vx = (px - prev_p[0]) / dt
            vz = (pz - prev_p[2]) / dt

        # Build valid unit quaternions & muscles
        rq = [0.0, math.sin(yaw / 2.0), 0.0, math.cos(yaw / 2.0)]
        bp = [float(0.01 * math.sin(t * 0.1 + seed)), 0.92 - 0.25 * occupied, float(0.005 * math.cos(t * 0.1))]
        b_ang = 0.05 * math.sin(t * 0.07 + seed)
        bq = [math.sin(b_ang / 2.0), 0.0, 0.0, math.cos(b_ang / 2.0)]
        muscles = [0.0] * len(muscle_names)
        # Active joints get non-constant values; eye/finger indices stay 0 to test constant_channels
        for j in (0, 1, 2, 3, 21, 22, 29, 30, 39, 48):
            muscles[j] = float(0.25 * math.sin(0.15 * t + 0.3 * j + seed * 0.01))

        states.append({
            "t": t,
            "time": t * dt,
            "root_position": [px, 0.0, pz],
            "root_rotation": rq,
            "root_velocity": [vx, 0.0, vz],
            "body_position": bp,
            "body_rotation": bq,
            "muscles": muscles,
            "chair_occupied": occupied if chair_enabled else 0,
            "debug": {
                "teacher_state": "SittingIdle" if occupied else "Locomotion",
                "clip": "SittingIdle" if occupied else "Idle",
                "clip_time": 0.0,
                "clip_frame": 0,
                "source_frame": 94 if occupied else 122,
                "hips_world_position": [px, 0.85, pz],
            },
        })

        if t < n_actions:
            mv, trn, rn, st, sd = 0.0, 0.0, 0, 0, 0
            if not idle_only:
                if sit_step is not None and t == sit_step and chair_enabled:
                    st = 1
                    seated_window = True
                elif stand_step is not None and t == stand_step and chair_enabled:
                    sd = 1
                    seated_window = False
                elif seated_window:
                    pass
                elif sit_step is not None and stand_step is not None and t < sit_step:
                    mv = 0.8 if t < sit_step - 1 else 0.0
                    trn = 0.4 if (t % 20) < 10 and mv > 0 else (-0.4 if mv > 0 else 0.0)
                elif sit_step is None:
                    # Mix of walk, run, left/right turn, and idle stops
                    phase = t % 40
                    if phase < 12:
                        mv = 0.85
                        trn = 0.5 if (t // 40) % 2 == 0 else -0.5
                    elif phase < 22:
                        mv = 0.95
                        rn = 1
                    else:
                        mv = 0.0
            actions.append({
                "t": t,
                "moveForward": float(mv),
                "turn": float(trn),
                "run": int(rn),
                "sit": int(st),
                "stand": int(sd),
                "debug": {
                    "raw_action": {"moveForward": float(mv), "turn": float(trn), "run": int(rn), "sit": int(st), "stand": int(sd)}
                },
            })

    return {
        "schema_version": "0.1",
        "representation": "humanpose",
        "meta": {
            "episode_id": episode_id,
            "created_at": "2026-12-17T23:55:00+09:00",
            "scene": "TeacherScene",
            "unity_version": "6000.3.11f1",
            "univrm_version": "0.131.5",
            "avatar_asset": "Assets/Character/character.vrm",
            "sample_rate_hz": 30,
            "human_scale": 0.861704588,
            "muscle_count": len(muscle_names),
            "muscle_names": muscle_names,
            "action_semantics": {
                "sit": "impulse",
                "stand": "impulse",
                "actions_recorded": "accepted",
                "move_forward_range": [0, 1],
                "turn_range": [-1, 1],
                "run": "binary",
            },
            "chair_enabled": bool(chair_enabled),
            "generator": {"type": "seeded", "seed": int(seed), "sequence": sequence},
            "motion_source": motion_source,
        },
        "environment": {
            "chair_prefab": "Assets/Tables and Chairs/Prefabs/Chair2.prefab" if chair_enabled else None,
            "sit_anchor_position": [float(chair_xy[0]), 0.4807, float(chair_xy[1])] if chair_enabled else [0.0, 0.0, 0.0],
            "sit_anchor_rotation": [0.0, 1.0, 0.0, 0.0] if chair_enabled else [0.0, 0.0, 0.0, 1.0],
        },
        "states": states,
        "actions": actions,
    }


def _sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _make_p2_trial(eid, seed, sequence, path, n_states, table_yaw_deg=90.0):
    yr = math.radians(table_yaw_deg)
    hx, hz = 0.807084, 0.376833
    ex = abs(math.cos(yr)) * hx + abs(math.sin(yr)) * hz
    ez = abs(math.sin(yr)) * hx + abs(math.cos(yr)) * hz
    decor = [
        {"m_Center": {"x": -2.0 + i * 0.6, "y": 1.0, "z": 5.4}, "m_Extent": {"x": 0.25, "y": 1.0, "z": 0.25}}
        for i in range(7)
    ]
    return {
        "episode_id": eid,
        "sequence": sequence,
        "reason": "accepted",
        "sha256": _sha_file(path),
        "seed": seed,
        "attempt": 1,
        "states": n_states,
        "start": {"x": 0.0, "y": 0.0, "z": 0.0},
        "chair": {"x": 1.5, "y": 0.0, "z": 1.5},
        "table": {"x": 1.5, "y": 0.0, "z": 3.2},
        "yaw": 0.0,
        "chairYaw": table_yaw_deg,
        "tableYaw": table_yaw_deg,
        "decor": decor,
        "chairBounds": {"m_Center": {"x": 1.5, "y": 0.0, "z": 1.5}, "m_Extent": {"x": 0.2, "y": 1.0, "z": 0.2}},
        "tableBounds": {"m_Center": {"x": 1.5, "y": 0.0, "z": 3.2}, "m_Extent": {"x": ex, "y": 1.0, "z": ez}},
    }


class SyntheticBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.muscle_names = _muscle_names()
        cls.motion_source = _cmu_motion_source()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lcwm_p5f_test_"))
        self.ex_dir = self.tmp / "raw_existing"
        self.fc_dir = self.tmp / "raw_focus"
        self.ex_dir.mkdir()
        self.fc_dir.mkdir()

        # Existing synthetic allowlist: train 8100..8103 (4 eps), val 8400..8401 (2 eps)
        # Also drop a rogue reserved-seed file 7200 inside raw_existing to prove no globbing!
        self.ex_manifest = {"revision": "test-p2", "trials": []}
        ex_specs = [
            (8100, "IdleWalkRunStop", 80, None, None, False),
            (8101, "WalkApproachSitStand", 130, 20, 85, False),
            (8102, "WalkLeftWalkStop", 80, None, None, False),
            (8103, "WalkApproachSitStand", 130, 18, 90, False),
            (8400, "IdleWalkRunStop", 80, None, None, False),
            (8401, "WalkApproachSitStand", 130, 20, 86, False),
        ]
        for sd, seq, na, st, std, io_flag in ex_specs:
            eid = f"p2_syn_{sd}"
            ep = make_synthetic_episode(eid, sd, seq, na, self.muscle_names, self.motion_source,
                                        sit_step=st, stand_step=std, idle_only=io_flag,
                                        chair_xy=(1.2 + 0.1 * (sd % 5), 1.4))
            p = self.ex_dir / f"{eid}.json"
            p.write_text(json.dumps(ep), encoding="utf-8")
            self.ex_manifest["trials"].append(_make_p2_trial(eid, sd, seq, p, len(ep["states"]), table_yaw_deg=90.0 + (sd % 5)))

        # Unreferenced reserved test file in existing dir (must NEVER be read!)
        rogue_test = make_synthetic_episode("p2_syn_7200", 7200, "IdleWalkRunStop", 40, self.muscle_names, self.motion_source)
        (self.ex_dir / "p2_syn_7200.json").write_text(json.dumps(rogue_test), encoding="utf-8")
        self.ex_manifest["trials"].append(_make_p2_trial("p2_syn_7200", 7200, "IdleWalkRunStop",
                                                         self.ex_dir / "p2_syn_7200.json", len(rogue_test["states"])))

        # Focus synthetic batch: train 91000..91005 (6 eps across 3 scenarios & 4 groups),
        # val 95000..95002 (3 eps covering all 3 scenarios, disjoint groups!)
        self.fc_layouts = {
            "lay_A": {
                "bounds": [-5.75, -5.78, 5.71, 5.78],
                "obstacles": [
                    [-2.0, 5.4, 0.68, 0.28, 0.0],
                    [2.5, -1.0, 0.807, 0.377, 1.5707963],
                ],
            },
            "lay_B": {
                "bounds": [-5.50, -5.50, 5.50, 5.50],
                "obstacles": [
                    [-3.0, -3.0, 0.90, 0.50, 0.35],
                ],
            },
        }
        self.fc_rows = []
        fc_specs = [
            # (seed, split, group_id, scenario, layout_id, n_act, sit, stand, idle_only)
            (91000, "train", "grp_idle_01", "idle_long", "lay_A", 200, None, None, True),
            (91001, "train", "grp_idle_01", "idle_long", "lay_A", 190, None, None, True),
            (91002, "train", "grp_sit_01", "sit_stand_53_60", "lay_A", 130, 20, 75, False),
            (91003, "train", "grp_sit_02", "sit_stand_53_60", "lay_B", 130, 20, 78, False),
            (91004, "train", "grp_move_01", "move_stop_repeat", "lay_B", 90, None, None, False),
            (91005, "train", "grp_move_02", "move_stop_repeat", "lay_A", 95, None, None, False),
            (95000, "val", "grp_idle_val", "idle_long", "lay_A", 195, None, None, True),
            (95001, "val", "grp_sit_val", "sit_stand_53_60", "lay_B", 130, 20, 76, False),
            (95002, "val", "grp_move_val", "move_stop_repeat", "lay_A", 90, None, None, False),
        ]
        for sd, sp, gid, sc, lid, na, st, std, io_flag in fc_specs:
            eid = f"p5_focus_v1_{sd}"
            ep = make_synthetic_episode(eid, sd, sc, na, self.muscle_names, self.motion_source,
                                        sit_step=st, stand_step=std, idle_only=io_flag,
                                        start_xy=(-0.5 + 0.1 * (sd % 7), -0.3),
                                        chair_xy=(1.5 + 0.05 * (sd % 4), 1.2))
            rel = f"{eid}.json"
            p = self.fc_dir / rel
            p.write_text(json.dumps(ep), encoding="utf-8")
            self.fc_rows.append({
                "seed": sd,
                "split": sp,
                "group_id": gid,
                "scenario": sc,
                "file": rel,
                "layout_id": lid,
                "episode_id": eid,
                "sha256": _sha_file(p),
                "states": len(ep["states"]),
            })

        # Unreferenced rogue file in focus dir (must NEVER be read!)
        (self.fc_dir / "unreferenced_junk.json").write_text("{not valid json", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_inputs(self):
        (self.tmp / "ex_manifest.json").write_text(json.dumps(self.ex_manifest), encoding="utf-8")
        (self.fc_dir / "layouts.json").write_text(json.dumps(self.fc_layouts), encoding="utf-8")
        lines = [json.dumps(r) for r in self.fc_rows]
        (self.fc_dir / "manifest.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def run_pf(self, out="out", existing_over=None, focus_over=None, cfg_over=None, extra_argv=None):
        self._write_inputs()
        o = self.tmp / out
        cfg = {
            "dataset": "syn_focus",
            "existing": {
                "batch_dir": str(self.ex_dir),
                "manifest": str(self.tmp / "ex_manifest.json"),
                "episode_prefix": "p2_syn_",
                "train_seeds": [8100, 8103],
                "val_seeds": [8400, 8401],
                "require_complete": True,
                "layout_mode": "none",
            },
            "focus": {
                "batch_dir": str(self.fc_dir),
                "manifest_jsonl": str(self.fc_dir / "manifest.jsonl"),
                "layouts_json": str(self.fc_dir / "layouts.json"),
                "train_seeds": [91000, 94999],
                "val_seeds": [95000, 95999],
                "require_val_per_scenario": True,
            },
            "processed_dir": str(o / "processed"),
            "normalization_path": str(o / "norm.json"),
            "metadata_path": str(o / "meta.json"),
            "layouts_output_path": str(o / "layouts.json"),
            "heldout_plan": str(REPO / "data" / "metadata" / "heldout_plan.json"),
            "exclusions": str(REPO / "data" / "metadata" / "recording_exclusions.json"),
            "allowlist": str(ALLOWLIST_REF),
            "require_coverage": True,
            "emit_layout_subset_if_partial": True,
        }
        if existing_over is not None:
            if existing_over == "REMOVE":
                cfg["existing"] = None
            else:
                cfg["existing"].update(existing_over)
        if focus_over is not None:
            if focus_over == "REMOVE":
                cfg["focus"] = None
            else:
                cfg["focus"].update(focus_over)
        if cfg_over:
            cfg.update(cfg_over)
        cfg_path = self.tmp / f"cfg_{out}.json"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        err = io.StringIO()
        out_buf = io.StringIO()
        argv = ["--config", str(cfg_path)] + list(extra_argv or [])
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err):
            code = pf.main(argv, root=self.tmp)
        self.last_err = err.getvalue()
        self.last_out = out_buf.getvalue()
        return code, o


class HappyPathAndCompatibility(SyntheticBase):
    def test_end_to_end_combined_splits_subset_and_dataset_loader(self):
        # Record input file hashes to prove immutability
        raw_before = {p: _sha_file(p) for p in list(self.ex_dir.glob("*.json")) + list(self.fc_dir.glob("*.json"))}
        code, o = self.run_pf()
        self.assertEqual(code, 0, self.last_err)
        raw_after = {p: _sha_file(p) for p in raw_before}
        self.assertEqual(raw_before, raw_after)

        meta = json.loads((o / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["state_dim"], 113)
        self.assertEqual(meta["env_dim"], 5)
        self.assertEqual(meta["action_dim"], 5)
        self.assertTrue(all(v is True for k, v in meta["checks"].items() if k != "validator_exit_code"))
        self.assertEqual(meta["checks"]["validator_exit_code"], 0)
        self.assertEqual(meta["totals"]["episodes"], 15)  # 6 existing + 9 focus
        self.assertEqual(meta["totals"]["episodes_with_layout"], 9)

        # Verify train / val / val_existing / val_focus NPZs and WindowDataset compatibility
        for sname, exp_eps in (("train", 10), ("val", 5), ("val_existing", 2), ("val_focus", 3)):
            split = ds.load_split(o / "processed" / f"{sname}.npz", o / "norm.json")
            self.assertEqual(len(split["episode_ids"]), exp_eps)
            so, ao = split["ep_state_offsets"], split["ep_action_offsets"]
            self.assertTrue(np.array_equal(np.diff(so), np.diff(ao) + 1))
            self.assertTrue(np.array_equal(split["trans_next_state_idx"], split["trans_state_idx"] + 1))
            self.assertTrue(np.all(np.isfinite(split["states"])))
            w = ds.WindowDataset(split, context=8, horizon=8)
            self.assertGreater(len(w), 0)
            it = w[0]
            self.assertEqual(it["states"].shape, (17, 113))
            self.assertEqual(it["actions"].shape, (16, 5))
            self.assertEqual(it["env"].shape, (5,))

        # val == union of val_existing and val_focus
        zv = np.load(o / "processed" / "val.npz", allow_pickle=False)
        zve = np.load(o / "processed" / "val_existing.npz", allow_pickle=False)
        zvf = np.load(o / "processed" / "val_focus.npz", allow_pickle=False)
        self.assertEqual(len(zv["states"]), len(zve["states"]) + len(zvf["states"]))
        self.assertNotIn("p2_syn_7200", list(zv["episode_ids"]))
        self.assertNotIn("p2_syn_7200", list(np.load(o / "processed" / "train.npz")["episode_ids"]))

        # Layout-bearing subset automatically emitted because existing.layout_mode == "none"
        self.assertTrue(meta["layout_subset"]["emitted"])
        self.assertEqual(meta["layout_subset"]["train_episodes"], 6)
        self.assertEqual(meta["layout_subset"]["val_episodes"], 3)
        sub_tr = ds.load_split(o / "processed" / "train_with_layout.npz", o / "norm_with_layout.json")
        self.assertTrue(np.all(sub_tr["has_layout"]))

        # Focus diagnostics: idle streak >= 180 and sit->stand delays in [53, 60]
        fdiag = meta["splits"]["train"]["summary"]["focus_diagnostics"]
        self.assertGreaterEqual(fdiag["episodes_with_idle_streak_ge_180"], 2)
        self.assertGreaterEqual(fdiag["sit_to_stand_delays_steps"]["count_53_60"], 2)

        # Constant channels and binary channel in train-only norm
        n = json.loads((o / "norm.json").read_text(encoding="utf-8"))
        self.assertIn("root_position.y", n["state"]["constant_channels"])
        self.assertIn("root_velocity.y", n["state"]["constant_channels"])
        j = n["state"]["names"].index("chair_occupied.value")
        self.assertEqual((n["state"]["mean"][j], n["state"]["std"][j]), (0.0, 1.0))

        # Roundtrip precision
        rt = meta["roundtrip_max_error"]
        self.assertLess(rt["float32_body_rotation_deg"], 1e-3)
        self.assertLess(rt["float32_root_rotation_deg"], 1e-3)
        self.assertEqual(rt["other_max_abs"], 0.0)

    def test_dry_run_writes_nothing(self):
        code, o = self.run_pf(out="dry", extra_argv=["--dry-run"])
        self.assertEqual(code, 0, self.last_err)
        self.assertFalse(o.exists())

    def test_manifest_reconstruct_mode_for_existing_layouts(self):
        code, o = self.run_pf(
            out="recon",
            existing_over={
                "layout_mode": "manifest_reconstruct",
                "room_bounds": [-5.753, -5.782, 5.712, 5.782],
                "table_half_extents": [0.807084, 0.376833],
            },
        )
        self.assertEqual(code, 0, self.last_err)
        meta = json.loads((o / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["totals"]["episodes_with_layout"], 15)
        self.assertFalse(meta["layout_subset"]["emitted"])
        self.assertTrue(meta["layout_subset"]["all_episodes_have_layout"])
        lays = json.loads((o / "layouts.json").read_text(encoding="utf-8"))["layouts"]
        self.assertIn("p2_syn_8100", lays)
        self.assertEqual(len(lays["p2_syn_8100"]["obstacles"]), 8)  # 7 decor + 1 table (chair excluded)

    def test_layouts_json_wrapped_list_and_windows_relpath(self):
        # Test C# JsonUtility-style {"layouts": [{"layout_id":..., "bounds":..., "obstacles":[...]}]}
        self.fc_layouts = {
            "layouts": [
                {"layout_id": lid, "bounds": v["bounds"], "obstacles": v["obstacles"]}
                for lid, v in self.fc_layouts.items()
            ]
        }
        # Also test Windows backslash relative path in manifest.jsonl
        sub = self.fc_dir / "nested"
        sub.mkdir()
        first = self.fc_rows[0]
        shutil.move(str(self.fc_dir / first["file"]), str(sub / first["file"]))
        first["file"] = f"nested\\{first['file']}"
        code, o = self.run_pf(out="wrap")
        self.assertEqual(code, 0, self.last_err)
        self.assertTrue((o / "layouts.json").is_file())


class LeakageAndNoDebug(SyntheticBase):
    def test_val_perturbation_does_not_change_train_norm_or_train_npz(self):
        code, a = self.run_pf("a")
        self.assertEqual(code, 0, self.last_err)
        # Mutate a val episode heavily (both existing val and focus val)
        for p, is_fc in ((self.ex_dir / "p2_syn_8400.json", False), (self.fc_dir / "p5_focus_v1_95002.json", True)):
            d = json.loads(p.read_text(encoding="utf-8"))
            for s in d["states"]:
                s["muscles"][0] = 0.9
            d["environment"]["sit_anchor_position"][0] += 1.25
            p.write_text(json.dumps(d), encoding="utf-8")
            sha = _sha_file(p)
            if is_fc:
                for r in self.fc_rows:
                    if r["episode_id"] == d["meta"]["episode_id"]:
                        r["sha256"] = sha
            else:
                for t in self.ex_manifest["trials"]:
                    if t["episode_id"] == d["meta"]["episode_id"]:
                        t["sha256"] = sha
        code, b = self.run_pf("b")
        self.assertEqual(code, 0, self.last_err)
        na = json.loads((a / "norm.json").read_text(encoding="utf-8"))
        nb = json.loads((b / "norm.json").read_text(encoding="utf-8"))
        self.assertEqual(na["state"], nb["state"])
        self.assertEqual(na["env"], nb["env"])
        za, zb = np.load(a / "processed" / "train.npz"), np.load(b / "processed" / "train.npz")
        for k in za.files:
            self.assertTrue(np.array_equal(za[k], zb[k]), k)
        self.assertFalse(np.array_equal(np.load(a / "processed" / "val.npz")["states"],
                                        np.load(b / "processed" / "val.npz")["states"]))

    def test_debug_fields_never_affect_outputs(self):
        code, a = self.run_pf("a")
        self.assertEqual(code, 0, self.last_err)
        for r in self.fc_rows:
            p = self.fc_dir / r["file"]
            d = json.loads(p.read_text(encoding="utf-8"))
            for s in d["states"]:
                s["debug"]["hips_world_position"] = [99.0, 99.0, 99.0]
                s["debug"]["teacher_state"] = "StandingUp"
            for act in d["actions"]:
                act["debug"]["raw_action"] = {"moveForward": 1.0, "turn": -1.0, "run": 1, "sit": 1, "stand": 1}
            p.write_text(json.dumps(d), encoding="utf-8")
            r["sha256"] = _sha_file(p)
        code, b = self.run_pf("b")
        self.assertEqual(code, 0, self.last_err)
        for sname in ("train", "val", "val_focus"):
            za, zb = np.load(a / "processed" / f"{sname}.npz"), np.load(b / "processed" / f"{sname}.npz")
            for k in ("states", "actions", "env", "trans_state_idx", "trans_next_state_idx"):
                self.assertTrue(np.array_equal(za[k], zb[k]), (sname, k))


class RefusalGuards(SyntheticBase):
    def assertRefused(self, needle, **kwargs):
        code, o = self.run_pf(out="refused", **kwargs)
        self.assertEqual(code, 1, f"expected refusal containing {needle!r}, got exit 0")
        self.assertIn(needle, self.last_err)
        self.assertFalse((o / "processed").exists())
        self.assertFalse((o / "norm.json").exists())

    def test_group_id_leak_across_train_val_refused(self):
        self.fc_rows[-1]["group_id"] = "grp_idle_01"  # val episode shares train group_id
        self.assertRefused("spans both")

    def test_test_split_in_manifest_refused(self):
        self.fc_rows[-1]["split"] = "test"
        self.assertRefused("test forbidden")

    def test_reserved_seed_in_focus_refused(self):
        self.fc_rows[0]["seed"] = 7205
        self.assertRefused("reserved seed 7205")

    def test_reserved_seed_range_in_existing_refused(self):
        self.assertRefused("overlaps held-out reserved range", existing_over={"val_seeds": [7200, 7201]})

    def test_focus_seed_outside_split_range_refused(self):
        self.fc_rows[0]["seed"] = 95005  # val seed placed in train row
        self.assertRefused("outside focus.train_seeds")

    def test_duplicate_state_content_refused(self):
        # Copy episode 91000 states into 91001 (different seed, identical states)
        p0 = self.fc_dir / self.fc_rows[0]["file"]
        p1 = self.fc_dir / self.fc_rows[1]["file"]
        d0 = json.loads(p0.read_text(encoding="utf-8"))
        d1 = json.loads(p1.read_text(encoding="utf-8"))
        d1["states"] = d0["states"]
        d1["actions"] = d0["actions"]
        p1.write_text(json.dumps(d1), encoding="utf-8")
        self.fc_rows[1]["sha256"] = _sha_file(p1)
        self.fc_rows[1]["states"] = len(d1["states"])
        self.assertRefused("identical state content")

    def test_missing_layout_id_refused(self):
        self.fc_rows[0]["layout_id"] = "nonexistent_layout"
        self.assertRefused("not found in layouts.json")

    def test_malformed_layout_bounds_refused(self):
        self.fc_layouts["lay_A"]["bounds"] = [5.0, -5.0, -5.0, 5.0]  # xmin > xmax
        self.assertRefused("invalid bounds order")

    def test_malformed_obstacle_refused(self):
        self.fc_layouts["lay_A"]["obstacles"][0][2] = -0.1  # negative halfX
        self.assertRefused("half-extents must be > 0")

    def test_path_traversal_refused(self):
        self.fc_rows[0]["file"] = "../raw_existing/p2_syn_8100.json"
        self.assertRefused("safe relative path")

    def test_missing_val_scenario_refused(self):
        self.fc_rows[-1]["scenario"] = "idle_long"  # removes move_stop_repeat from val
        self.assertRefused("missing scenario(s) present in focus train")

    def test_ineligible_motion_source_refused(self):
        p = self.fc_dir / self.fc_rows[0]["file"]
        d = json.loads(p.read_text(encoding="utf-8"))
        d["meta"]["motion_source"]["dataset"] = "mixamo"
        p.write_text(json.dumps(d), encoding="utf-8")
        self.fc_rows[0]["sha256"] = _sha_file(p)
        self.assertRefused("not training-eligible")

    def test_non_finite_state_refused(self):
        p = self.fc_dir / self.fc_rows[0]["file"]
        d = json.loads(p.read_text(encoding="utf-8"))
        d["states"][5]["muscles"][0] = float("nan")
        p.write_text(json.dumps(d), encoding="utf-8")
        self.fc_rows[0]["sha256"] = _sha_file(p)
        self.assertRefused("validator FAIL")

    def test_protected_p2_output_path_refused(self):
        self.assertRefused("protected existing path", cfg_over={"processed_dir": str(self.tmp / "data/processed/p2_cmu_v1")})

    def test_manifest_reconstruct_detects_bad_table_half_extents(self):
        self.assertRefused(
            "reconstructed table AABB mismatch",
            existing_over={
                "layout_mode": "manifest_reconstruct",
                "room_bounds": [-5.753, -5.782, 5.712, 5.782],
                "table_half_extents": [0.50, 0.50],
            },
        )


class RealMetadataAndLayoutAudit(unittest.TestCase):
    """Read-only checks on config template and p2_cmu_v1 train/val manifest (NEVER reads test 7200..7299)."""

    def test_config_template_valid_and_no_heldout_overlap(self):
        cfg = pf.load_config(CONFIG_TEMPLATE)
        held = json.loads((REPO / cfg["heldout_plan"]).read_text(encoding="utf-8"))["reserved_seed_range"]
        hr = (int(held["first"]), int(held["last"]))
        for r in (cfg["existing"]["train_seeds"], cfg["existing"]["val_seeds"],
                  cfg["focus"]["train_seeds"], cfg["focus"]["val_seeds"]):
            self.assertFalse(pf._ranges_overlap(tuple(r), hr))

    @unittest.skipUnless(P2_MANIFEST_REF.is_file(), "p2_cmu_v1 manifest not present")
    def test_p2_train_val_manifest_layout_reconstructable(self):
        m = json.loads(P2_MANIFEST_REF.read_text(encoding="utf-8-sig"))
        allowed = set(range(8100, 8340)) | set(range(8400, 8430))
        acc = [t for t in m["trials"] if t.get("reason") == "accepted" and t.get("seed") in allowed]
        self.assertEqual(len(acc), 270)
        self.assertEqual(sum(t["states"] for t in acc), 43826)
        for t in acc:
            lay = pf.reconstruct_p2_layout(t, [-5.753, -5.782, 5.712, 5.782], [0.807084, 0.376833], aabb_tol_m=1e-3)
            self.assertEqual(len(lay["obstacles"]), 8)


if __name__ == "__main__":
    unittest.main()
