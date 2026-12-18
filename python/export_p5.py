#!/usr/bin/env python3
"""P6-M2: export the selected P5 model e5 (p5focus_C_H128h16e5_full_s0) as contract-0.1 episode JSON for the
video cases 1-3 (docs/report/video_shotlist.md): Comparison (GT vs e5, 8 + 120 states) and Imagination
(6 branches, 8 + 1 + 60 states) from the SAME start frame and the same 8-frame context.

    C:/Users/user/miniforge3/envs/lcwm/python.exe python/export_p5.py
    (default --out results/prediction_sequences/p6_e5; the folder must not exist)

Data: p2_cmu_v1 VAL only (data/processed/p2_cmu_v1/val.npz + data/raw/p2_cmu_v1/p2_cmu_v1_84xx.json).
These 30 episodes are not in e5's training set (p5_focus_v1 train) but were used for e5 early stopping and
model selection; every file says so. Test paths / 72xx episodes are refused before anything is loaded.
e5 is normalized with p5_focus_v1 statistics (its own); state names and human_scale equal p2_cmu_v1.

Prediction uses python/rollout_p5.py unchanged: warmup(return_pred=True) reads the 8 GT context states and the
8 context actions a_0..a_7 once and gives s_hat_8 (state index 8, the same in the comparison and in every branch);
after that only predicted x, h, pos, yaw are fed back (rollout_from / branch_rollout on independent carry clones).
No future GT state is an input (tools/test_export_p5.py perturbs them and checks byte-identical predictions).

Cases are fixed (lcwm-lead P6-M2, user approval e616); they were chosen from data only (event timing, length,
empty chair in the context), never from prediction quality, and are not replaced by prediction quality.
JSON writing, contract conversion and raw/NPZ checks are reused from python/export.py (P4-X1, not modified).
Output is deterministic (CPU, one thread, no timestamps); --out is not written into any file, so a
regeneration in another folder is byte-identical.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402
import torch  # noqa: E402

import dataset as ds  # noqa: E402
import export as ex  # noqa: E402
import model as M  # noqa: E402
import model_p5_focus as MF  # noqa: E402
import rollout_p5 as R5  # noqa: E402

EXPORT_VERSION = "p6-e5-export-1"
CONTEXT, FPS, CMP_HORIZON, BRANCH_STEPS = ex.CONTEXT, ex.FPS, ex.CMP_HORIZON, ex.BRANCH_STEPS
RUN_ID = "p5focus_C_H128h16e5_full_s0"
MODEL_LABEL = "P5 e5 (p5focus_C_H128h16e5_full_s0)"   # Unity badge text; must not read as P3 "C"
MODEL_KEY = "e5"
CANON_COMMAND = "python/export_p5.py"                  # --out is deliberately not recorded
PATHS = {
    "ckpt": f"checkpoints/{RUN_ID}/best.pt",
    "norm": "data/normalization/p5_focus_v1.json",
    "npz": "data/processed/p2_cmu_v1/val.npz",
    "preprocess_meta": "data/metadata/p2_cmu_v1_preprocess.json",
    "raw_dir": "data/raw/p2_cmu_v1",
    "frozen": "results/test_final/frozen.json",
    "out": "results/prediction_sequences/p6_e5",
}
EXPECTED_SHA = {   # frozen values (results/test_final/frozen.json files_35); checked again against that file
    "ckpt": "051896d21dbdef831469e0a003d017115f1c7c5e7999383d89654c4861d390c3",
    "norm": "3d3c0a9dd8c4ecd3b2c71fefb8f81583429ef36ff1ffe60b389ad324494c7438",
}
FROZEN_CHECKED = ["checkpoints/p5focus_C_H128h16e5_full_s0/best.pt", "data/normalization/p5_focus_v1.json",
                  "data/metadata/p2_cmu_v1_preprocess.json", "python/model_p5.py", "python/model_p5_focus.py",
                  "python/rollout_p5.py", "python/dataset.py", "python/preprocess.py"]
SPLIT_NOTE = ("p2_cmu_v1 val (episodes 8400-8429): not in e5's training set; used for e5 early stopping and model "
              "selection (lead_P5-test-protocol section 2). Not a test result.")
# case, episode, start, source sequence, event description, event column test
CASES = [
    ("straight_run", "p2_cmu_v1_8400", 20, "IdleWalkRunStop",
     "context idle; walk start (first moveForward > 0) at file action 8, run onset later in the 120 frames"),
    ("turn_left", "p2_cmu_v1_8404", 26, "WalkLeftWalkStop",
     "context straight walk; first turn < 0 inside the 120 frames (start = min(event - 8, n_states - 128))"),
    ("sit_stand", "p2_cmu_v1_8402", 61, "WalkApproachSitStand",
     "context approach; first sit = 1 at file action 8, stand follows inside the 120 frames"),
]
CASE_RULE_TEXT = (
    "One start i per case, used for both Comparison and Imagination. Conditions: i >= 0, i + 128 <= n_states, "
    "chair_occupied = 0 in the 8 context states, the case event action lies after the context (file index >= 8) and "
    "inside the comparison window; the first episode by seed of the case's sequence that satisfies them "
    "(lcwm-model-dev P6-M1 msg_39f6b4e0cdb5, fixed by lcwm-lead P6-M2 / user e616). Prediction quality is never read.")
MOVE = 0.9   # P5 protocol p5e1-v1 branch moveForward (train range 0.56-0.95; 1.0 would be an extrapolation)
BRANCHES = {
    "stop": lambda k: (0.0, 0.0, 0, 0, 0),
    "straight": lambda k: (MOVE, 0.0, 0, 0, 0),
    "run": lambda k: (MOVE, 0.0, 1, 0, 0),
    "turn_left": lambda k: (MOVE, -1.0, 0, 0, 0),
    "turn_right": lambda k: (MOVE, 1.0, 0, 0, 0),
    "sit": lambda k: (0.0, 0.0, 0, 1 if k == 0 else 0, 0),
}
MARKERS = ex.MARKERS


def sha256_file(p):
    return hashlib.sha256(ex.rpath(p).read_bytes()).hexdigest()


def refuse_test(paths):
    """Refuse anything but the p2 val split before any data file is opened."""
    npz = ex.rpath(paths["npz"]).resolve()
    if npz != (ROOT / "data/processed/p2_cmu_v1/val.npz").resolve():
        raise SystemExit(f"export_p5: only data/processed/p2_cmu_v1/val.npz is allowed, got {paths['npz']}")
    if ex.rpath(paths["raw_dir"]).resolve() != (ROOT / "data/raw/p2_cmu_v1").resolve():
        raise SystemExit(f"export_p5: raw_dir must be data/raw/p2_cmu_v1, got {paths['raw_dir']}")
    for _, eid, _, _, _ in CASES:
        if not eid.startswith("p2_cmu_v1_84"):
            raise SystemExit(f"export_p5: case episode {eid} is not a p2 val episode")


def check_frozen(paths):
    fz = json.loads(ex.rpath(paths["frozen"]).read_text(encoding="utf-8"))["files_35"]["files"]
    out = {}
    for p in FROZEN_CHECKED:
        h = sha256_file(p)
        if h != fz[p]["sha256_frozen"]:
            raise SystemExit(f"export_p5: {p} sha256 {h} differs from frozen.json")
        out[p] = h
    for k, v in EXPECTED_SHA.items():
        if sha256_file(paths[k]) != v:
            raise SystemExit(f"export_p5: {paths[k]} sha256 differs from the approved value")
    return out


class E5Predictor:
    """e5 through rollout_p5 (base LatentDeltaModel, [B,5] env). Same interface as export.Predictor."""

    def __init__(self, ckpt, norm_path):
        self.ckpt = ex.rpath(ckpt)
        self.model, self.norm, self.ck = MF.load_any_checkpoint(self.ckpt, map_location="cpu", norm_path=ex.rpath(norm_path))
        if self.ck["model_class"] != "LatentDeltaModel" or self.ck["model_config"].get("env_dim") != 5:
            raise SystemExit("export_p5: expected the 5-channel LatentDeltaModel e5 checkpoint")
        self.model.eval()
        self.sha = sha256_file(self.ckpt)
        self.kind = MODEL_LABEL

    def _t(self, x):
        return torch.from_numpy(np.ascontiguousarray(x, dtype=np.float32)).unsqueeze(0)

    @torch.inference_mode()
    def rollout(self, ctx_norm, actions, env_norm):
        """ctx [8,113] normalized GT, actions a_0..a_(8+H-2) -> [H,113] = s_hat_8..s_hat_(8+H-1)."""
        return R5.rollout(self.model, self._t(ctx_norm), self._t(actions), self._t(env_norm))["states"][0].numpy()

    @torch.inference_mode()
    def branches(self, ctx_norm, ctx_actions, branch_actions, env_norm):
        """{name: [1+K,113]}: shared s_hat_8 (from a_7) + K branch predictions (from a_8 on, own carry clone)."""
        env = self._t(env_norm)
        carry, s_c, _ = R5.warmup(self.model, self._t(ctx_norm), self._t(ctx_actions), env, return_pred=True)
        names = list(branch_actions)
        outs = R5.branch_rollout(self.model, carry, [self._t(branch_actions[n]) for n in names], env, t0=CONTEXT)
        return {n: torch.cat([s_c, o["states"][0]], 0).numpy() for n, o in zip(names, outs)}

    def denormalize(self, x_norm):
        x = M.denormalize(torch.from_numpy(np.asarray(x_norm, np.float32)), self.norm, binary="prob").numpy().astype(np.float64)
        b = self.norm["binary_idx"]
        return x, x[:, b[0]].copy()


def case_windows(data):
    """Check every fixed case against the rule (never choose by prediction); -> list of dicts."""
    chair = data.groups["chair_occupied"][0]
    out = []
    for case, eid, i, seq, desc in CASES:
        e = data.ids.index(eid)
        if data.sequence[eid] != seq:
            raise SystemExit(f"{eid}: sequence {data.sequence[eid]} != {seq}")
        s, a, _ = data.episode(e)
        col = {"straight_run": (0, 1), "turn_left": (1, -1), "sit_stand": (3, 1)}[case]
        ev = int(np.nonzero(a[:, col[0]] * col[1] > 0)[0][0])
        ok = (i >= 0 and i + CONTEXT + CMP_HORIZON <= len(s) and (s[i:i + CONTEXT, chair] == 0).all()
              and i + CONTEXT <= ev <= i + CONTEXT + CMP_HORIZON - 2 and i + CONTEXT + BRANCH_STEPS <= len(a))
        if not ok:
            raise SystemExit(f"case {case}: {eid} s{i} does not satisfy the selection rule (not replaced)")
        extra = {}
        if case == "straight_run":
            r = np.nonzero(a[:, 2] > 0)[0]
            extra["run_onset_file_action"] = int(r[0]) - i if len(r) else None
        if case == "sit_stand":
            st = np.nonzero(a[:, 4] > 0)[0]
            extra["stand_file_action"] = int(st[0]) - i if len(st) else None
        out.append({"case": case, "episode": e, "episode_id": eid, "start": i, "sequence": seq,
                    "event_source_action": ev, "event_file_action": ev - i, "description": desc, **extra})
    return out


def branch_actions():
    return {n: np.array([f(k) for k in range(BRANCH_STEPS)], np.float32) for n, f in BRANCHES.items()}


def observe(x_raw, ctx_last_raw, groups):
    """GT-free description of one branch (from the GT branch point s_7): forward/lateral displacement and yaw change
    at +0.5/+1/+2 s, max chair probability. Uses predicted states and the last context state only."""
    def yaw(v):
        y = v[..., groups["root_yaw"][0]:groups["root_yaw"][1]]
        return np.arctan2(y[..., 0], y[..., 1])
    p0 = ctx_last_raw[groups["root_position"][0]:groups["root_position"][0] + 3]
    y0 = float(yaw(ctx_last_raw))
    fwd, right = np.array([np.sin(y0), np.cos(y0)]), np.array([np.cos(y0), -np.sin(y0)])
    pos = x_raw[:, groups["root_position"][0]:groups["root_position"][0] + 3]
    yu = np.unwrap(np.concatenate([[y0], yaw(x_raw)]))
    res = {}
    for lb, k in MARKERS:            # branch step k = row k of [s_hat_8, b_1..b_60]
        d = pos[k][[0, 2]] - p0[[0, 2]]
        res[lb] = {"forward_m": round(float(d @ fwd), 4), "lateral_m": round(float(d @ right), 4),
                   "yaw_deg": round(float(np.degrees(yu[k + 1] - yu[0])), 2)}
    ch = x_raw[:, groups["chair_occupied"][0]]
    res["chair_prob_max"] = round(float(ch.max()), 4)
    res["chair_occupied_frames"] = int((ch >= 0.5).sum())
    return res


class E5Exporter(ex.Exporter):
    def prediction_meta(self, pr, e, start, mode, action_source, actions_used, n_pred, extra=None):
        m = super().prediction_meta(pr, e, start, mode, action_source, actions_used, n_pred, extra)
        m.update({"export_version": EXPORT_VERSION, "model_key": MODEL_KEY,
                  "predictor": "python/rollout_p5.py rollout (comparison) / warmup(return_pred) + branch_rollout (imagination)",
                  "split": "val", "split_note": SPLIT_NOTE})
        return m

    def cases(self, windows):
        out = []
        bacts = branch_actions()
        pr = self.preds[MODEL_KEY]
        for w in windows:
            e, i, case, eid = w["episode"], w["start"], w["case"], w["episode_id"]
            ctx, env, a = self._ctx(e, i)
            src = self.data.raw(e)[0]
            ctx_raw = src["states"][i:i + CONTEXT]
            common = {"case": case, "case_rule": CASE_RULE_TEXT, "case_description": w["description"],
                      "event_source_action": w["event_source_action"], "event_file_action": w["event_file_action"],
                      "split": "val", "split_note": SPLIT_NOTE, "paired_start_state": i}
            # comparison: recorded actions, 8 + 120 states
            cf = f"comparison/{case}__{eid}__s{i:03d}"
            acts = a[i:i + CONTEXT + CMP_HORIZON - 1]
            markers = [{"label": lb, "horizon_frames": k, "state_index": CONTEXT - 1 + k}
                       for lb, k in (("0.5s", 15), ("1s", 30), ("2s", 60), ("4s", 120))]
            sel = {**common, "horizon_markers": markers,
                   "horizon_convention": "horizon k = state index 7 + k (k=1: first predicted state)",
                   "paired_imagination": f"imagination/{eid}__s{i:03d}/{MODEL_KEY}"}
            self.write(f"{cf}/gt.json", self.gt_doc(e, i, CONTEXT + CMP_HORIZON, f"p6_cmp_{case}_{eid}_s{i}_gt",
                                                     {"mode": "comparison", **sel}),
                       {"mode": "comparison", "role": "gt", "case": case, "source_episode_id": eid, "source_start_state": i})
            y = pr.rollout(ctx, acts, env)
            pm = self.prediction_meta(pr, e, i, "comparison", "gt_actions", acts, CMP_HORIZON,
                                      {**sel, "paired_gt": f"{cf}/gt.json"})
            self.write(f"{cf}/pred_{MODEL_KEY}.json",
                       self.pred_doc(pr, e, i, ctx_raw, acts, y, f"p6_cmp_{case}_{eid}_s{i}_{MODEL_KEY}", pm),
                       {"mode": "comparison", "role": "prediction", "model": MODEL_KEY, "case": case,
                        "source_episode_id": eid, "source_start_state": i})
            # imagination: same start and context, shared s_hat_8, 6 branches x 60
            imf = f"imagination/{eid}__s{i:03d}"
            ctx_act = a[i:i + CONTEXT]
            gt_future = a[i + CONTEXT:i + CONTEXT + BRANCH_STEPS]
            same = {n: bool(np.array_equal(v, gt_future)) for n, v in bacts.items()}
            bmark = [{"label": lb, "branch_steps": k, "state_index": CONTEXT + k, "time_s": (CONTEXT + k) / FPS}
                     for lb, k in MARKERS]
            icommon = {**common, "branch_point_state_index": CONTEXT, "branch_first_action_index": CONTEXT,
                       "horizon_markers": bmark, "branch_move_forward": MOVE,
                       "marker_convention": "k branch steps after the branch point = state index 8 + k (state 8 is "
                                            "s_hat_8, predicted from the context only and identical in every branch "
                                            "and in the comparison prediction)",
                       "latent_cloning": "one rollout_p5.warmup; each branch rolls on its own carry clone (clone_carry)",
                       "branches": list(BRANCHES), "paired_comparison": f"{cf}"}
            ys = pr.branches(ctx, ctx_act, bacts, env)
            obs = {}
            last_raw = np.asarray(self.data.episode(e)[0][i + CONTEXT - 1], np.float64)
            for n, yb in ys.items():
                acts_b = np.concatenate([ctx_act, bacts[n]], 0)
                pmb = self.prediction_meta(pr, e, i, "imagination", f"branch:{n}", acts_b, len(yb),
                                           {**icommon, "branch": n, "branch_equals_recorded_actions": same[n]})
                self.write(f"{imf}/{MODEL_KEY}/{n}.json",
                           self.pred_doc(pr, e, i, ctx_raw, acts_b, yb, f"p6_img_{case}_{eid}_s{i}_{MODEL_KEY}_{n}", pmb),
                           {"mode": "imagination", "role": "prediction", "model": MODEL_KEY, "branch": n, "case": case,
                            "source_episode_id": eid, "source_start_state": i})
                obs[n] = observe(pr.denormalize(yb)[0], last_raw, self.data.groups)
            out.append({**{k: v for k, v in w.items() if k != "episode"}, "comparison_folder": cf,
                        "imagination_folder": f"{imf}/{MODEL_KEY}", "branch_equals_recorded_actions": same,
                        "branch_observation_gt_free": obs})
        return out


def build(out_dir, paths=None, command=CANON_COMMAND, data=None):
    """Write all files into out_dir (must exist and be empty). Returns the manifest dict."""
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    P = dict(PATHS)
    P.update(paths or {})
    refuse_test(P)
    frozen = check_frozen(P)
    data = data or ex.TestData(P["npz"], P["norm"], P["preprocess_meta"], P["raw_dir"])
    pr = E5Predictor(P["ckpt"], P["norm"])
    if not np.array_equal(np.asarray(pr.norm["state_mean"]), data.norm["state_mean"]):
        raise SystemExit("export_p5: data normalization differs from the checkpoint's")
    inputs = {"dataset": "p2_cmu_v1", "split": "val", "split_npz": ex.rel(ex.rpath(P["npz"])),
              "split_npz_sha256": sha256_file(P["npz"]), "normalization": ex.rel(ex.rpath(P["norm"])),
              "normalization_sha256": sha256_file(P["norm"]), "preprocess_metadata": ex.rel(ex.rpath(P["preprocess_meta"])),
              "preprocess_metadata_sha256": sha256_file(P["preprocess_meta"]),
              "export_p5_script_sha256": sha256_file(Path(__file__)), "export_script_sha256": sha256_file(HERE / "export.py"),
              "rollout_p5_script_sha256": sha256_file(HERE / "rollout_p5.py"),
              "model_p5_script_sha256": sha256_file(HERE / "model_p5.py")}
    exp = E5Exporter(data, {MODEL_KEY: pr}, out_dir, command, inputs)
    cases = exp.cases(case_windows(data))
    manifest = {
        "export_version": EXPORT_VERSION, "command": command,
        "out_note": "--out only selects the folder and is not recorded, so a regeneration elsewhere is byte-identical",
        "generated_by_model_note": "pred_e5.json and imagination/<ep>/e5/* are model outputs (meta.generated_by_model = true); "
                                   "gt.json files are recorded Teacher frames",
        "model": {"key": MODEL_KEY, "label": MODEL_LABEL, "run_id": RUN_ID, "checkpoint": ex.rel(pr.ckpt),
                  "checkpoint_sha256": pr.sha, "epoch": pr.ck.get("epoch"), "model_class": pr.ck["model_class"],
                  "param_count": pr.ck.get("param_count"), "selection": "results/p5focus/p5t3_selection.json (val)"},
        "split": "val", "split_note": SPLIT_NOTE, "inputs": inputs, "frozen_sha256_checked": frozen,
        "context_frames": CONTEXT, "fps": FPS, "comparison_horizon": CMP_HORIZON, "branch_steps": BRANCH_STEPS,
        "case_rule": CASE_RULE_TEXT,
        "branches": {n: {"first_step": dict(zip(ex.ACTION_KEYS, f(0))), "later_steps": dict(zip(ex.ACTION_KEYS, f(1)))}
                     for n, f in BRANCHES.items()},
        "cases": cases,
        "unity": {"scene": "TrainWorld/Assets/LCWM/Scenes/SimulationScene.unity (SimulationDirector)",
                  "comparison": "comparisonGtPath = <comparison folder>/gt.json, comparisonPredPath = <comparison folder>/pred_e5.json",
                  "imagination": "imaginationBranchPaths = <imagination folder>/{stop,straight,run,turn_left,turn_right,sit}.json",
                  "badge": f"meta.prediction.model = '{MODEL_LABEL}' -> '모델 예측 ({MODEL_LABEL})'"},
        "export": ex.EXPORT_NOTE,
        "files": sorted(exp.files, key=lambda f: f["path"]),
    }
    mp = Path(out_dir) / "manifest.json"
    mp.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return manifest


def run(out, paths=None):
    """Exclusive creation: build into <out>.partial, then rename to <out>. Refuses an existing <out> or partial."""
    out = ex.rpath(out)
    part = out.with_name(out.name + ".partial")
    if out.exists() or part.exists():
        raise SystemExit(f"export_p5: {ex.rel(out)} (or .partial) already exists; not overwritten")
    refuse_test({**PATHS, **(paths or {})})
    part.mkdir(parents=True)
    try:
        m = build(part, paths)
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise
    os.rename(part, out)
    return m


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=PATHS["out"])
    a = ap.parse_args(argv)
    m = run(a.out)
    print(f"wrote {len(m['files'])} files + manifest.json to {ex.rel(ex.rpath(a.out))}")
    for c in m["cases"]:
        print(f"  {c['case']:<13} {c['episode_id']} start {c['start']} event file action {c['event_file_action']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
