"""P5-M3 analysis: val sit events (occupancy onset / release / mid-sitting drop) and the 91-120 step pose degradation.

    C:/Users/user/miniforge3/envs/lcwm/python.exe python/p5_long_analysis.py [--runs p5t1_C_full_s0 ...] [--out DIR]

Val split only (data/processed/p2_cmu_v1/val.npz); test is never read. GT-free rollouts exactly as
evaluate_p5 (longterm: from s0..s7 to the episode end; sit: from t0 = sit_action - 7). GT and the raw
debug labels (teacher_state, clip, clip_frame) are read here for evaluation labels only; nothing goes back
into a model. Output: one JSON per run plus a summary in --out (default results/p5/long_analysis).

P5-M6: --dataset p5_focus_v1 analyses the p5_focus_v1 val split (52 ep; raw labels from data/raw/<source>,
sequence = the NPZ scenario) and --ckpt-root reads run ids from another folder (e.g. copies). Each run normalizes
the data with its own checkpoint statistics (identical to before for p2_cmu_v1 checkpoints). FocusC runs get the
packed static layout of every episode (layouts file of the checkpoint); their 16 ranges are recomputed from the
predicted pos/yaw each step. Default (p2_cmu_v1, checkpoints/) is unchanged.

P5-M8: --split test (p2_cmu_v1 only, needs --allow-test; for the approved single test run) analyses
data/processed/p2_cmu_v1/test.npz with its p3e1-v1 test window manifest; --layouts gives FocusC runs the test layouts
file (layout_id = episode_id). Default --split val reads exactly the paths above.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import dataset as ds  # noqa: E402
import model_p5 as M5  # noqa: E402
import model_p5_focus as MF  # noqa: E402
import p5_focus_runtime as FR  # noqa: E402
import preprocess as pp  # noqa: E402
import rollout_p5 as R5  # noqa: E402

C = 8
VAL = ROOT / "data/processed/p2_cmu_v1/val.npz"
TRAIN = ROOT / "data/processed/p2_cmu_v1/train.npz"
NORM = ROOT / "data/normalization/p2_cmu_v1.json"
META = ROOT / "data/metadata/p2_cmu_v1_preprocess.json"
WINDOWS_VAL = ROOT / "results/eval_windows/p2_cmu_v1_val.json"
RAW = ROOT / "data/raw/p2_cmu_v1"
PHASES = ("Locomotion", "SittingDown", "SittingIdle", "StandingUp")
CKPT_ROOT = ROOT / "checkpoints"
DATASETS = {
    "p2_cmu_v1": dict(VAL=VAL, TRAIN=TRAIN, NORM=NORM, META=META, WINDOWS_VAL=WINDOWS_VAL, RAW=RAW),
    "p5_focus_v1": dict(VAL=ROOT / "data/processed/p5_focus_v1/val.npz", TRAIN=ROOT / "data/processed/p5_focus_v1/train.npz",
                        NORM=ROOT / "data/normalization/p5_focus_v1.json",
                        META=ROOT / "data/metadata/p5_focus_v1_preprocess.json",
                        WINDOWS_VAL=ROOT / "results/eval_windows/p5_focus_v1_val.json", RAW=None),
}


# P5-M8: evaluated split other than val -> VAL / WINDOWS_VAL point at that split (names kept for the analysis code)
SPLITS = {("p2_cmu_v1", "test"): dict(VAL=ROOT / "data/processed/p2_cmu_v1/test.npz",
                                      WINDOWS_VAL=ROOT / "results/eval_windows/p2_cmu_v1_test.json")}


def set_dataset(name, split="val"):
    """Rebind the module paths (default p2_cmu_v1 val = the original constants)."""
    globals().update(DATASETS[name])
    if split != "val":
        if (name, split) not in SPLITS:
            raise ValueError(f"no {split} split for dataset {name}")
        globals().update(SPLITS[(name, split)])


def raw_path(eid, split, e):
    return (RAW if "sources" not in split else ROOT / "data/raw" / str(split["sources"][e])) / f"{eid}.json"


def sequence_of(split, e, seqs):
    return str(split["scenarios"][e]) if "scenarios" in split else seqs[str(split["episode_ids"][e])]["sequence"]


def fnum(x):
    return None if x is None or not np.isfinite(x) else float(x)


def labels(eid, split, e):
    doc = json.loads(raw_path(eid, split, e).read_text(encoding="utf-8"))
    return [s.get("debug", {}).get("teacher_state") for s in doc["states"]], \
        [s.get("debug", {}).get("clip") for s in doc["states"]], [s.get("debug", {}).get("clip_frame") for s in doc["states"]]


def yaw_matrix(yaw):
    c, s = np.cos(yaw), np.sin(yaw)
    m = np.zeros(yaw.shape + (3, 3))
    m[..., 0, 0], m[..., 0, 2], m[..., 1, 1], m[..., 2, 0], m[..., 2, 2] = c, s, 1.0, -s, c
    return m


def geodesic_deg(r1, r2):
    tr = np.einsum("...ij,...ij->...", r1, r2)
    return np.degrees(np.arccos(np.clip((tr - 1.0) / 2.0, -1.0, 1.0)))


def frame_err(pd, gd, groups, human_scale=1.0):
    g = lambda x, k: x[:, groups[k][0]:groups[k][1]]  # noqa: E731
    yaw_p = np.arctan2(g(pd, "root_yaw")[:, 0], g(pd, "root_yaw")[:, 1])
    yaw_g = np.arctan2(g(gd, "root_yaw")[:, 0], g(gd, "root_yaw")[:, 1])
    rp_local = pp.quat_to_matrix(pp.sixd_to_quat(g(pd, "body_rotation_6d")))
    rg_local = pp.quat_to_matrix(pp.sixd_to_quat(g(gd, "body_rotation_6d")))
    rp_world = np.einsum("...ij,...jk->...ik", yaw_matrix(yaw_p), rp_local)
    rg_world = np.einsum("...ij,...jk->...ik", yaw_matrix(yaw_g), rg_local)
    return {"root_m": np.linalg.norm(g(pd, "root_position")[:, [0, 2]] - g(gd, "root_position")[:, [0, 2]], axis=1),
            "yaw_deg": np.degrees(np.abs((yaw_p - yaw_g + np.pi) % (2 * np.pi) - np.pi)),
            "muscle_mae": np.abs(g(pd, "muscles") - g(gd, "muscles")).mean(1),
            "body_pos_m": np.linalg.norm(g(pd, "body_position") - g(gd, "body_position"), axis=1) * human_scale,
            "pelvis_deg": pp.quat_angle_deg(pp.sixd_to_quat(g(pd, "body_rotation_6d")), pp.sixd_to_quat(g(gd, "body_rotation_6d"))),
            "pelvis_world_deg": geodesic_deg(rp_world, rg_world)}


class Run:
    def __init__(self, run_id, ckpt_root=None, layouts=None):
        self.run_id = run_id
        self.link_episode_id = False
        path = Path(ckpt_root or CKPT_ROOT) / run_id / "best.pt"
        ck0 = FR.peek(path)
        self.focus = FR.is_focus(ck0)
        # data statistics == checkpoint statistics: NORM for checkpoints trained on it (the previous call), else its own
        self.norm_path = NORM if ck0["norm_sha256"] == FR.sha256_file(NORM) else FR.rpath(ck0["norm_path"])
        if self.focus:
            self.model, self.norm, self.ck = FR.load(path, norm_path=self.norm_path)
            self.layouts = FR.Layouts.for_checkpoint(self.ck, layouts)
            self.link_episode_id = layouts is not None   # P5-M8 test layouts: layout_id = episode_id
        else:
            self.model, self.norm, self.ck = M5.load_checkpoint(path, norm_path=self.norm_path)
        self.np_norm = ds.load_norm(self.norm_path)
        self.model.eval()

    def env_all(self, val):
        """Per-episode env for this model: normalized anchors, FocusC + packed static layout."""
        anchor = ds.normalize_env(val["env"], self.np_norm)
        if not self.focus:
            return anchor
        if "layout_ids" in val:
            lids = [str(x) for x in val["layout_ids"]]
        elif self.link_episode_id:
            lids = [str(x) for x in val["episode_ids"]]
        else:   # p2_cmu_v1 val: same episodes are in the checkpoint's p5_focus_v1 val split
            m = FR.layout_id_map(FR.rpath(self.ck["train_config"]["config"]["splits"]["val"]))
            lids = [m[str(x)] for x in val["episode_ids"]]
        return MF.pack_env(anchor, [self.layouts.layout(l) for l in lids]).numpy()

    @torch.inference_mode()
    def rollout(self, ctx_n, actions, env_n):
        out = R5.rollout(self.model, torch.from_numpy(ctx_n)[None], torch.from_numpy(actions)[None],
                         torch.from_numpy(env_n)[None])["states"]
        x = M5.denormalize(out, self.norm, binary="prob")[0].double().numpy()
        return x


def runs_of(x):
    """Bool array -> list of (start, end_exclusive) runs of True."""
    out, i = [], 0
    while i < len(x):
        if x[i]:
            j = i
            while j < len(x) and x[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def post_onset_drops(p, g, pred_runs):
    """Runs where p < 0.5 while GT is occupied, strictly at or after pred_onset (excluding late-onset frames)."""
    pon = pred_runs[0][0] if pred_runs else None
    return [(a, b) for a, b in runs_of((p < 0.5) & g) if (pon is None or a >= pon)]


def analyse(run, val, groups, lab, human_scale):
    so, ao = val["ep_state_offsets"], val["ep_action_offsets"]
    sn_all = ds.normalize_states(val["states"], run.np_norm)
    env_all = run.env_all(val)
    chair = groups["chair_occupied"][0]
    seqs = json.loads(META.read_text(encoding="utf-8")).get("manifest_layout_per_episode", {}).get("episodes")
    # ---- long-term: s0..s7 context, roll to the end (evaluate_p5.longterm)
    rows = []
    for e in range(len(so) - 1):
        S, A = val["states"][so[e]:so[e + 1]], val["actions"][ao[e]:ao[e + 1]]
        H = len(S) - C
        x = run.rollout(sn_all[so[e]:so[e] + C].astype(np.float32), A[:C - 1 + H].astype(np.float32), env_all[e].astype(np.float32))
        fe = frame_err(x, S[C:C + H].astype(np.float64), groups, human_scale)
        ts, clip, cf = lab[e]
        for h in range(H):
            rows.append({"episode": e, "seq": sequence_of(val, e, seqs), "h": h + 1,
                         "phase": ts[C + h], "clip": clip[C + h], "phase_clip": f"{ts[C + h]}:{clip[C + h]}",
                         "chair_gt": float(S[C + h, chair]), "chair_p": float(x[h, chair]),
                         **{k: float(v[h]) for k, v in fe.items()}})
    lt = {}
    metrics = ("root_m", "yaw_deg", "muscle_mae", "body_pos_m", "pelvis_deg", "pelvis_world_deg")
    for win, (lo, hi) in {"h1_30": (1, 30), "h91_120": (91, 120), "h121_180": (121, 180)}.items():
        sel = [r for r in rows if lo <= r["h"] <= hi]
        by_h = {}
        for r in sel:
            by_h.setdefault(r["h"], []).append(r)
        d = {"n": len(sel),
             "all": {m: fnum(np.mean([r[m] for r in sel])) for m in metrics},
             "horizon_mean": {m: fnum(np.mean([np.mean([r[m] for r in rs]) for rs in by_h.values()])) for m in metrics},
             "by_phase": {}, "by_sequence": {}, "by_phase_clip": {}}
        for key, field in (("by_phase", "phase"), ("by_sequence", "seq"), ("by_phase_clip", "phase_clip")):
            for v in sorted({r[field] for r in sel}):
                ss = [r for r in sel if r[field] == v]
                d[key][v] = {"n": len(ss), **{m: fnum(np.mean([r[m] for r in ss])) for m in metrics},
                             "chair_wrong": fnum(np.mean([(r["chair_p"] >= 0.5) != (r["chair_gt"] >= 0.5) for r in ss]))}
        # share of the window's total error sum contributed by each phase
        d["share_of_error"] = {m: {v: fnum(sum(r[m] for r in sel if r["phase"] == v) / max(1e-12, sum(r[m] for r in sel)))
                                   for v in sorted({r["phase"] for r in sel})} for m in ("muscle_mae", "pelvis_deg", "pelvis_world_deg", "root_m")}
        lt[win] = d
    # ---- p3e1-v1 accuracy h=120 window breakdown by phase (val manifest only)
    acc120 = None
    if WINDOWS_VAL.is_file():
        w120 = [w for w in json.loads(WINDOWS_VAL.read_text(encoding="utf-8"))["windows"] if w["max_h"] >= 120]
        wrows = []
        for w in w120:
            e, t0 = w["episode"], w["t0"]
            S, A = val["states"][so[e]:so[e + 1]], val["actions"][ao[e]:ao[e + 1]]
            x = run.rollout(sn_all[so[e] + t0:so[e] + t0 + C].astype(np.float32),
                            A[t0:t0 + C - 1 + 120].astype(np.float32), env_all[e].astype(np.float32))
            fe = frame_err(x[119:120], S[t0 + C + 119:t0 + C + 120].astype(np.float64), groups, human_scale)
            ts, clip, _ = lab[e]
            wrows.append({"phase": ts[t0 + C + 119], "clip": clip[t0 + C + 119],
                          "chair_ok": float((x[119, chair] >= 0.5) == (S[t0 + C + 119, chair] >= 0.5)),
                          **{k: float(v[0]) for k, v in fe.items()}})
        acc120 = {"n": len(wrows),
                  "all": {**{m: fnum(np.mean([r[m] for r in wrows])) for m in metrics},
                          "chair_acc": fnum(np.mean([r["chair_ok"] for r in wrows]))},
                  "by_phase": {},
                  "share_of_error": {m: {v: fnum(sum(r[m] for r in wrows if r["phase"] == v) / max(1e-12, sum(r[m] for r in wrows)))
                                         for v in sorted({r["phase"] for r in wrows})} for m in ("muscle_mae", "pelvis_deg", "pelvis_world_deg", "root_m")}}
        for v in sorted({r["phase"] for r in wrows}):
            ss = [r for r in wrows if r["phase"] == v]
            acc120["by_phase"][v] = {"n": len(ss), **{m: fnum(np.mean([r[m] for r in ss])) for m in metrics},
                                     "chair_acc": fnum(np.mean([r["chair_ok"] for r in ss]))}
    # ---- sit events (evaluate_p5.sit_events / sit_eval alignment)
    events = []
    for e in range(len(so) - 1):
        A = val["actions"][ao[e]:ao[e + 1]]
        idx = np.nonzero(A[:, 3] == 1)[0]
        if not bool(val["chair_enabled"][e]) or not len(idx) or idx[0] - (C - 1) < 0:
            continue
        sa = int(idx[0])
        t0 = sa - (C - 1)
        S = val["states"][so[e]:so[e + 1]]
        H = len(S) - t0 - C
        x = run.rollout(sn_all[so[e] + t0:so[e] + t0 + C].astype(np.float32), A[t0:t0 + C - 1 + H].astype(np.float32),
                        env_all[e].astype(np.float32))
        G = S[t0 + C:t0 + C + H].astype(np.float64)
        p = x[:, chair]
        g = G[:, chair] >= 0.5
        ts, clip, cf = lab[e]
        ph = ts[t0 + C:t0 + C + H]
        stand = np.nonzero(A[t0 + C - 1:, 4] == 1)[0]
        st = int(stand[0]) if len(stand) else None     # relative index k: action a_(sa+k) -> state x[k] = S[sa+1+k]
        pr = runs_of(p >= 0.5)
        gr = runs_of(g)
        fe = frame_err(x, G, groups, human_scale)
        gon, goff = (gr[0] if gr else (None, None))
        pon = pr[0][0] if pr else None
        drops = post_onset_drops(p, g, pr)
        first_drop = drops[0][0] if drops else None
        pred_drift_52 = float(np.linalg.norm(x[first_drop, [0, 2]] - x[52, [0, 2]])) if first_drop is not None and first_drop > 52 else None
        gt_drift_52 = float(np.linalg.norm(G[first_drop, [0, 2]] - G[52, [0, 2]])) if first_drop is not None and first_drop > 52 else None
        ev = {"episode_id": str(val["episode_ids"][e]), "sit_action": sa, "t0": t0, "frames": int(H),
              "stand_rel": st, "gt_occupied": [gon, goff], "pred_occupied_runs": pr,
              "pred_onset": pon, "onset_err": (pon - gon) if pon is not None and gon is not None else None,
              "pred_release": pr[-1][1] if pr else None, "release_err": (pr[-1][1] - goff) if pr and goff is not None else None,
              "pred_occupied_len": (pr[-1][1] - pon) if pr else 0,
              "occupancy_iou": fnum(((p >= 0.5) & g).sum() / max(1, ((p >= 0.5) | g).sum())),
              "occupancy_acc": fnum(((p >= 0.5) == g).mean()),
              "mid_drop_runs": drops, "first_drop": first_drop,
              "first_drop_after_onset": (first_drop - gon) if first_drop is not None and gon is not None else None,
              "first_drop_phase": ph[first_drop] if first_drop is not None else None,
              "first_drop_clip_frame": cf[t0 + C + first_drop] if first_drop is not None else None,
              "first_drop_before_stand_steps": (st - first_drop) if first_drop is not None and st is not None else None,
              "pred_root_drift_52_to_drop_m": fnum(pred_drift_52),
              "gt_root_drift_52_to_drop_m": fnum(gt_drift_52),
              "pelvis_deg_at": {
                  "onset": fnum(fe["pelvis_deg"][gon]) if gon is not None else None,
                  "k52": fnum(fe["pelvis_deg"][52]) if H > 52 else None,
                  "pre_drop": fnum(fe["pelvis_deg"][first_drop - 1]) if first_drop is not None and first_drop > 0 else None,
                  "post_drop_5": fnum(fe["pelvis_deg"][min(H - 1, first_drop + 5)]) if first_drop is not None else None,
              },
              "prob_min_in_gt_occupied": fnum(p[g].min()) if g.any() else None,
              "idle_steps_gt": int(sum(1 for v in ph if v == "SittingIdle")),
              "muscle_mae_by_phase": {v: fnum(np.mean(fe["muscle_mae"][np.array(ph) == v])) for v in PHASES if v in ph},
              "pelvis_deg_by_phase": {v: fnum(np.mean(fe["pelvis_deg"][np.array(ph) == v])) for v in PHASES if v in ph},
              "chair_p": [round(float(v), 4) for v in p], "phase": ph}
        # evaluate_p5.sit_eval artifact: when pred_onset > gt_onset, first_true(~p[go:]) returns go
        ev["late_onset_release_artifact"] = bool(pon is not None and gon is not None and pon > gon)
        events.append(ev)
    return {"run_id": run.run_id, "longterm": lt, "accuracy_h120": acc120, "sit_events": events}


def train_idle_durations(split):
    """Recorded steps between an accepted sit and the next stand in train (SittingIdle length driver)."""
    a, ao = split["actions"], split["ep_action_offsets"]
    out = []
    for e in range(len(ao) - 1):
        A = a[ao[e]:ao[e + 1]]
        si, stn = np.nonzero(A[:, 3] == 1)[0], np.nonzero(A[:, 4] == 1)[0]
        if len(si) and len(stn):
            out.append(int(stn[0] - si[0]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", default=["p5t1_C_full_s0"])
    ap.add_argument("--out", default=str(ROOT / "results/p5/long_analysis"))
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--dataset", default="p2_cmu_v1", choices=sorted(DATASETS), help="val split to analyse (P5-M6)")
    ap.add_argument("--ckpt-root", default=str(CKPT_ROOT), help="folder holding <run id>/best.pt (P5-M6)")
    ap.add_argument("--split", default="val", choices=["val", "test"], help="evaluated split (P5-M8)")
    ap.add_argument("--allow-test", action="store_true", help="required for --split test (approved single run only)")
    ap.add_argument("--layouts", help="FocusC layouts file for the evaluated split (test: layout_id = episode_id)")
    a = ap.parse_args(argv)
    if a.split == "test" and not a.allow_test:
        ap.error("--split test needs --allow-test (only for the approved single test run)")
    set_dataset(a.dataset, a.split)
    torch.set_num_threads(a.threads)
    val = ds.load_split(VAL, NORM)
    meta_doc = json.loads(META.read_text(encoding="utf-8"))
    groups = meta_doc["state_groups"]
    human_scale = float(meta_doc["human_scale"])
    lab = [labels(str(val["episode_ids"][e]), val, e) for e in range(len(val["episode_ids"]))]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tr = ds.load_split(TRAIN, NORM)
    vd = train_idle_durations(val)
    td = train_idle_durations(tr)
    summary = {"split": a.split, "test_used": a.split == "test", "sit_to_stand_steps": {
        "train": {"n": len(td), "min": min(td), "median": float(np.median(td)), "max": max(td)},
        a.split: {"n": len(vd), "min": min(vd), "median": float(np.median(vd)), "max": max(vd)}}, "runs": {}}
    if a.dataset != "p2_cmu_v1":
        summary["dataset"] = a.dataset
    if a.layouts:
        summary["layouts"] = FR.Layouts(a.layouts).info()
    for rid in a.runs:
        res = analyse(Run(rid, a.ckpt_root, a.layouts), val, groups, lab, human_scale)
        (out / f"{rid}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        ev = res["sit_events"]
        summary["runs"][rid] = {
            "longterm": {w: {"n": d["n"], "all": d["all"], "horizon_mean": d["horizon_mean"],
                             "by_phase": d["by_phase"], "by_phase_clip": d["by_phase_clip"],
                             "by_sequence": d["by_sequence"], "share_of_error": d["share_of_error"]}
                         for w, d in res["longterm"].items()},
            "accuracy_h120": res["accuracy_h120"],
            "sit": {"n": len(ev),
                    "occupancy_iou_mean": fnum(np.mean([x["occupancy_iou"] for x in ev])),
                    "occupancy_acc_mean": fnum(np.mean([x["occupancy_acc"] for x in ev])),
                    "onset_err": [x["onset_err"] for x in ev], "release_err": [x["release_err"] for x in ev],
                    "pred_occupied_len": [x["pred_occupied_len"] for x in ev],
                    "events_with_mid_drop": sum(1 for x in ev if x["mid_drop_runs"]),
                    "events_drop_before_stand": sum(1 for x in ev if x["first_drop_before_stand_steps"] is not None and x["first_drop_before_stand_steps"] > 0),
                    "late_onset_release_artifact_count": sum(1 for x in ev if x["late_onset_release_artifact"]),
                    "first_drop_after_onset": [x["first_drop_after_onset"] for x in ev],
                    "first_drop_before_stand": [x["first_drop_before_stand_steps"] for x in ev],
                    "first_drop_phase": [x["first_drop_phase"] for x in ev],
                    "pred_root_drift_52_to_drop_m": [x["pred_root_drift_52_to_drop_m"] for x in ev],
                    "prob_min_in_gt_occupied": [x["prob_min_in_gt_occupied"] for x in ev]}}
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
