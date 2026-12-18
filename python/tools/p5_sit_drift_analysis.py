"""P5-M7 analysis (CPU, read-only): why the root slides while the character stays seated.

    C:/Users/user/miniforge3/envs/lcwm/python.exe python/tools/p5_sit_drift_analysis.py
        [--focus-root <folder with p5focus_*/best.pt copies>] [--out results/p5m7_sit_drift] [--threads 1]

Parts (no model code is changed; interventions only override rel_env on an in-memory model instance):
  1 gt      Teacher GT: root displacement from occupancy onset to the stand action (seated hold), all train/val
            sit events of p2_cmu_v1 and p5_focus_v1 (test is never read).
  2 model   Val (and a train sample) sit events, GT context s_(sa-7..sa), recorded actions to the end: predicted vs GT
            root over the hold, motion-head (dx, dz, dyaw) during the hold, error growth, drift in the chair frame,
            r_t (anchor seen from the root) predicted vs GT. Plus a 150-step no-stand hold (zeros after the sit
            action, as in P5-U5) and the same with r_t frozen once the model predicts occupancy (causal check).
  3 replay  P5-U5 live sessions (results/realtime/p5u5_H128h16/sessions/*/steps.csv): the exact sent actions are
            replayed offline through realtime_p5.Engine; logged root vs offline root; frozen-r variant.
  5 focus   The same measurements for p5focus copies (mid-training snapshots, labelled as such).
Root displacement is horizontal (x, z) in metres; the hold window is [first GT-occupied state, state at the
stand action] for recorded actions, [predicted onset, onset + N] for the no-stand hold.
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))
import dataset as ds  # noqa: E402
import model_p5 as M5  # noqa: E402
import p5_focus_runtime as FR  # noqa: E402
import p5_long_analysis as PLA  # noqa: E402
import realtime_p5 as RT  # noqa: E402
import rollout_p5 as R5  # noqa: E402

C = 8
CHAIR = 112
SPLITS = {
    "p2_cmu_v1": {"norm": REPO / "data/normalization/p2_cmu_v1.json",
                  "train": REPO / "data/processed/p2_cmu_v1/train.npz", "val": REPO / "data/processed/p2_cmu_v1/val.npz"},
    "p5_focus_v1": {"norm": REPO / "data/normalization/p5_focus_v1.json",
                    "train": REPO / "data/processed/p5_focus_v1/train.npz", "val": REPO / "data/processed/p5_focus_v1/val.npz"},
}
SESSIONS = REPO / "results/realtime/p5u5_H128h16/sessions"
HOLD_STEPS = 150


def fnum(x, nd=4):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


def dist_stats(v):
    v = np.asarray([x for x in v if x is not None], np.float64)
    if not v.size:
        return {"n": 0}
    return {"n": int(v.size), "mean": fnum(v.mean()), "median": fnum(np.median(v)), "p90": fnum(np.percentile(v, 90)),
            "max": fnum(v.max()), "min": fnum(v.min())}


def wrap_deg(a):
    return (a + 180.0) % 360.0 - 180.0


def yaw_of(S):
    return np.arctan2(S[:, 6], S[:, 7])


def to_anchor_frame(dx, dz, env_raw):
    """World horizontal vector -> chair frame (along = anchor forward, side = anchor right). Anchor yaw from env sin/cos."""
    ay = math.atan2(float(env_raw[3]), float(env_raw[4]))
    fwd = (math.sin(ay), math.cos(ay))
    right = (math.cos(ay), -math.sin(ay))
    return dx * fwd[0] + dz * fwd[1], dx * right[0] + dz * right[1]


# ---------------------------------------------------------------- events
def sit_events(split):
    """Recorded sit events: sit action sa, GT onset (first occupied state after sa), stand action st, release."""
    so, ao = split["ep_state_offsets"], split["ep_action_offsets"]
    out = []
    for e in range(len(so) - 1):
        A = split["actions"][ao[e]:ao[e + 1]]
        S = split["states"][so[e]:so[e + 1]]
        sit = np.nonzero(A[:, 3] == 1)[0]
        if not bool(split["chair_enabled"][e]) or not len(sit):
            continue
        sa = int(sit[0])
        occ = S[:, CHAIR] >= 0.5
        on = np.nonzero(occ[sa + 1:])[0]
        if not len(on):
            continue
        onset = sa + 1 + int(on[0])
        stand = np.nonzero(A[sa:, 4] == 1)[0]
        st = sa + int(stand[0]) if len(stand) else None
        off = np.nonzero(~occ[onset:])[0]
        release = onset + int(off[0]) if len(off) else None
        out.append({"episode": e, "episode_id": str(split["episode_ids"][e]), "sa": sa, "onset": onset, "stand": st,
                    "release": release, "source": str(split["sources"][e]) if "sources" in split else "p2_cmu_v1",
                    "scenario": str(split["scenarios"][e]) if "scenarios" in split else None})
    return out


def gt_hold(split, ev):
    so = split["ep_state_offsets"]
    S = split["states"][so[ev["episode"]]:so[ev["episode"] + 1]].astype(np.float64)
    end = ev["stand"] if ev["stand"] is not None else (ev["release"] - 1 if ev["release"] else len(S) - 1)
    P = S[ev["onset"]:end + 1, [0, 2]]
    d = P - P[0]
    y = np.degrees(yaw_of(S[ev["onset"]:end + 1]))
    along, side = to_anchor_frame(d[-1, 0], d[-1, 1], split["env"][ev["episode"]])
    down = S[ev["onset"], [0, 2]] - S[ev["sa"], [0, 2]]
    return {"steps": int(end - ev["onset"]), "disp_m": float(np.linalg.norm(d[-1])),
            "max_disp_m": float(np.linalg.norm(d, axis=1).max()), "yaw_change_deg": float(wrap_deg(y[-1] - y[0])),
            "chair_along_m": along, "chair_side_m": side, "sitdown_disp_m": float(np.linalg.norm(down))}


def part_gt():
    res = {}
    for dsn, paths in SPLITS.items():
        for sp in ("train", "val"):
            split = ds.load_split(paths[sp], paths["norm"])
            rows = []
            for ev in sit_events(split):
                if dsn == "p5_focus_v1" and ev["source"] != "p5_focus_v1":
                    continue          # p2 episodes inside p5_focus_v1 are reported under p2_cmu_v1
                rows.append({**ev, **gt_hold(split, ev)})
            key = f"{dsn}/{sp}" + ("(focus-only)" if dsn == "p5_focus_v1" else "")
            res[key] = {"n_events": len(rows), **{k: dist_stats([r[k] for r in rows]) for k in
                        ("steps", "disp_m", "max_disp_m", "yaw_change_deg", "chair_along_m", "chair_side_m", "sitdown_disp_m")},
                        "abs_yaw_change_deg": dist_stats([abs(r["yaw_change_deg"]) for r in rows]),
                        "per_step_mm": dist_stats([1000 * r["disp_m"] / max(1, r["steps"]) for r in rows])}
    return res


# ---------------------------------------------------------------- model rollouts with recording / interventions
class Probe:
    """Wraps model.rel_env: records r_t per step; optionally freezes it after a trigger."""

    def __init__(self, model):
        self.model, self.orig = model, model.rel_env
        self.rs, self.frozen, self.freeze_when_occ = [], None, False
        model.rel_env = self

    def __call__(self, c, pos, yaw):
        r = self.orig(c, pos, yaw) if self.frozen is None else self.frozen
        self.rs.append(r.detach().clone())
        return r

    def close(self):
        del self.model.rel_env


@torch.inference_mode()
def roll(model, ctx, acts, env, freeze_r_on_occ=False):
    """ctx [1,C,113] normalized GT; acts [1,C+K-1,5]; env [1,D]. Returns per predicted step arrays:
    pos [K,3], yaw [K], delta [K,3], r [K,4] (r used to produce that step), occ prob [K]."""
    pr = Probe(model)
    try:
        carry, s, d = R5.warmup(model, ctx, acts[:, :C], env, return_pred=True)
        pos, yaw, dl, rr, oc = [carry["pos"][0]], [carry["yaw"][0]], [d[0]], [pr.rs[-1][0]], [torch.sigmoid(s[0, CHAIR])]
        for k in range(C, acts.shape[1]):
            if freeze_r_on_occ and pr.frozen is None and float(oc[-1]) >= 0.5:
                pr.frozen = pr.rs[-1].clone()
            s, d, carry = R5.step(model, carry, acts[:, k], env)
            pos.append(carry["pos"][0]); yaw.append(carry["yaw"][0]); dl.append(d[0]); rr.append(pr.rs[-1][0])
            oc.append(torch.sigmoid(s[0, CHAIR]))
    finally:
        pr.close()
    t = lambda xs: torch.stack(xs).double().numpy()  # noqa: E731
    return {"pos": t(pos), "yaw": t(yaw), "delta": t(dl), "r": t(rr), "occ": t(oc)}


def gt_r(S, env_raw):
    """GT r_t (anchor from GT root) in model units (local x/3, local z/3, sin, cos)."""
    yaw = yaw_of(S)
    dx, dz = env_raw[0] - S[:, 0], env_raw[2] - S[:, 2]
    c, s = np.cos(yaw), np.sin(yaw)
    lx, lz = c * dx - s * dz, s * dx + c * dz
    ry = math.atan2(env_raw[3], env_raw[4]) - yaw
    return np.stack([lx / 3, lz / 3, np.sin(ry), np.cos(ry)], -1)


def hold_drift(pos, yaw, a, b, env_raw):
    d = pos[a:b + 1, [0, 2]] - pos[a, [0, 2]]
    along, side = to_anchor_frame(d[-1, 0], d[-1, 1], env_raw)
    return {"disp_m": fnum(np.linalg.norm(d[-1])), "max_disp_m": fnum(np.linalg.norm(d, axis=1).max()),
            "yaw_change_deg": fnum(wrap_deg(math.degrees(yaw[b] - yaw[a]))), "chair_along_m": fnum(along),
            "chair_side_m": fnum(side)}


def env_rows(run, split):
    """Per-episode env for this model (PLA.Run.env_all, plus p2_cmu_v1 train episodes mapped to their focus layouts)."""
    if not run.focus or "layout_ids" in split:
        return run.env_all(split)
    m = {}
    for sp in ("train", "val"):
        m.update(FR.layout_id_map(SPLITS["p5_focus_v1"][sp]))
    import model_p5_focus as MF
    anchor = ds.normalize_env(split["env"], run.np_norm)
    return MF.pack_env(anchor, [run.layouts.layout(m[str(x)]) for x in split["episode_ids"]]).numpy()


def model_events(run, split, events, hold=HOLD_STEPS):
    so, ao = split["ep_state_offsets"], split["ep_action_offsets"]
    sn = ds.normalize_states(split["states"], run.np_norm).astype(np.float32)
    env_all = env_rows(run, split)
    rows = []
    for ev in events:
        e, sa = ev["episode"], ev["sa"]
        t0 = sa - (C - 1)
        if t0 < 0 or ev["stand"] is None:
            continue
        S = split["states"][so[e]:so[e + 1]].astype(np.float64)
        A = split["actions"][ao[e]:ao[e + 1]].astype(np.float32)
        env_raw = split["env"][e].astype(np.float64)
        ctx = torch.from_numpy(sn[so[e] + t0:so[e] + t0 + C])[None]
        env = torch.from_numpy(np.asarray(env_all[e], np.float32))[None]
        # (a) recorded actions to the end. predicted index k <-> state t0 + C + k... warmup gives s_(t0+C) at k=0
        acts = torch.from_numpy(A[t0:])[None]
        o = roll(run.model, ctx, acts, env)
        base = t0 + C - 1                     # o[...][0] is the carry after warmup = state index t0+C (pos of s_hat)
        on, st = ev["onset"] - base - 1, ev["stand"] - base - 1   # index into o arrays (o[i] = state t0+C+i)
        G = S[t0 + C:t0 + C + len(o["pos"])]
        err = np.linalg.norm(o["pos"][:, [0, 2]] - G[:, [0, 2]], axis=1)
        gtd = M5.gt_deltas(torch.from_numpy(ds.normalize_states(S, run.np_norm).astype(np.float32))[None], run.model)[0].double().numpy()
        gd = gtd[t0 + C - 1:t0 + C - 1 + len(o["pos"])]       # GT delta producing state t0+C+i
        hold_pred = o["delta"][on + 1:st + 1]
        hold_gt = gd[on + 1:st + 1]
        rg = gt_r(G, env_raw)
        row = {"episode_id": ev["episode_id"], "sa": sa, "gt_onset": ev["onset"], "stand": ev["stand"],
               "hold_steps": int(st - on),
               "pred_onset_rel": int(np.argmax(o["occ"] >= 0.5)) if (o["occ"] >= 0.5).any() else None,
               "gt_onset_rel": int(on),
               "pred_hold": hold_drift(o["pos"], o["yaw"], on, st, env_raw),
               "gt_hold": hold_drift(G, yaw_of(G), on, st, env_raw),
               "err_at_onset_m": fnum(err[on]), "err_at_stand_m": fnum(err[st]),
               "err_growth_hold_m": fnum(err[st] - err[on]),
               "head_hold_mm_per_step": {"pred_dx": fnum(1000 * np.abs(hold_pred[:, 0]).mean()),
                                         "pred_dz": fnum(1000 * np.abs(hold_pred[:, 1]).mean()),
                                         "pred_dz_signed": fnum(1000 * hold_pred[:, 1].mean()),
                                         "pred_dx_signed": fnum(1000 * hold_pred[:, 0].mean()),
                                         "gt_dx": fnum(1000 * np.abs(hold_gt[:, 0]).mean()),
                                         "gt_dz": fnum(1000 * np.abs(hold_gt[:, 1]).mean())},
               "head_hold_dyaw_deg_per_step": {"pred": fnum(np.degrees(np.abs(hold_pred[:, 2]).mean())),
                                               "pred_signed": fnum(np.degrees(hold_pred[:, 2].mean())),
                                               "gt": fnum(np.degrees(np.abs(hold_gt[:, 2]).mean()))},
               "r_hold": {"pred_dist_m_start": fnum(3 * np.hypot(*o["r"][on + 1, :2])),
                          "pred_dist_m_end": fnum(3 * np.hypot(*o["r"][st, :2])),
                          "gt_dist_m_start": fnum(3 * np.hypot(*rg[on, :2])), "gt_dist_m_end": fnum(3 * np.hypot(*rg[st, :2])),
                          "pred_lz_m_start": fnum(3 * o["r"][on + 1, 1]), "pred_lz_m_end": fnum(3 * o["r"][st, 1]),
                          "gt_lz_m_start": fnum(3 * rg[on, 1]), "gt_lz_m_end": fnum(3 * rg[st, 1])},
               "err_curve_m": [fnum(err[on + k]) if on + k < len(err) else None for k in (0, 15, 30, 45, 60, 90, 120)]}
        # (b) no-stand hold: recorded actions up to the sit action, then zeros
        Z = np.concatenate([A[t0:sa + 1], np.zeros((on + hold + 5, 5), np.float32)])
        for name, fr in (("nostand", False), ("nostand_freeze_r", True)):
            o2 = roll(run.model, ctx, torch.from_numpy(Z)[None], env, freeze_r_on_occ=fr)
            occ = o2["occ"] >= 0.5
            pon = int(np.argmax(occ)) if occ.any() else None
            if pon is None or pon + hold >= len(o2["pos"]):
                row[name] = {"pred_onset": pon}
                continue
            cur = {f"disp_{n}_m": fnum(np.linalg.norm(o2["pos"][pon + n, [0, 2]] - o2["pos"][pon, [0, 2]])) for n in (30, 60, 115, hold)}
            cur.update(hold_drift(o2["pos"], o2["yaw"], pon, pon + hold, env_raw))
            cur["occ_frac"] = fnum(occ[pon:pon + hold + 1].mean())
            cur["head_mm_per_step_0_60"] = fnum(1000 * np.linalg.norm(o2["delta"][pon + 1:pon + 61, :2], axis=1).mean())
            cur["head_mm_per_step_60_150"] = fnum(1000 * np.linalg.norm(o2["delta"][pon + 61:pon + hold + 1, :2], axis=1).mean())
            cur["r_dist_m_onset"] = fnum(3 * np.hypot(*o2["r"][pon + 1, :2]))
            cur["r_dist_m_end"] = fnum(3 * np.hypot(*o2["r"][pon + hold, :2]))
            row[name] = cur
        rows.append(row)
    return rows


def summarize_model(rows):
    g = lambda path: [eval("r" + path) for r in rows]  # noqa: E731,S307 (fixed internal paths)
    out = {"n": len(rows)}
    for k in ("disp_m", "max_disp_m", "yaw_change_deg", "chair_along_m", "chair_side_m"):
        out[f"pred_hold_{k}"] = dist_stats(g(f"['pred_hold']['{k}']"))
        out[f"gt_hold_{k}"] = dist_stats(g(f"['gt_hold']['{k}']"))
    for k in ("err_at_onset_m", "err_at_stand_m", "err_growth_hold_m", "hold_steps"):
        out[k] = dist_stats(g(f"['{k}']"))
    for k in ("pred_dx", "pred_dz", "pred_dx_signed", "pred_dz_signed", "gt_dx", "gt_dz"):
        out[f"head_{k}_mm"] = dist_stats(g(f"['head_hold_mm_per_step']['{k}']"))
    for k in ("pred", "pred_signed", "gt"):
        out[f"head_dyaw_{k}_deg"] = dist_stats(g(f"['head_hold_dyaw_deg_per_step']['{k}']"))
    for k in ("pred_lz_m_start", "pred_lz_m_end", "gt_lz_m_start", "gt_lz_m_end", "pred_dist_m_end", "gt_dist_m_end"):
        out[f"r_{k}"] = dist_stats(g(f"['r_hold']['{k}']"))
    for name in ("nostand", "nostand_freeze_r"):
        rr = [r[name] for r in rows if "disp_m" in r[name]]
        out[name] = {"n": len(rr), **{k: dist_stats([x[k] for x in rr]) for k in
                     ("disp_30_m", "disp_60_m", "disp_115_m", f"disp_{HOLD_STEPS}_m", "max_disp_m", "yaw_change_deg",
                      "chair_along_m", "chair_side_m", "occ_frac", "head_mm_per_step_0_60", "head_mm_per_step_60_150",
                      "r_dist_m_onset", "r_dist_m_end")}}
    out["err_curve_m_mean"] = [fnum(np.mean([r["err_curve_m"][i] for r in rows if r["err_curve_m"][i] is not None]))
                               if any(r["err_curve_m"][i] is not None for r in rows) else None for i in range(7)]
    return out


# ---------------------------------------------------------------- live replay
def read_session(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    return rows if len({r["connection"] for r in rows}) == 1 else None


def replay(eng, rows, freeze_r=False):
    pr = Probe(eng.model)
    try:
        sess = RT.Session(eng)
        sess.handle(b'{"op":"reset","seq":0}')
        out, occ_prev = [], False
        for r in rows:
            if freeze_r and pr.frozen is None and occ_prev:
                pr.frozen = pr.rs[-1].clone()
            a = [float(r[k]) for k in ("fwd", "turn", "run", "sit", "stand")]
            resp = sess.handle(json.dumps({"op": "step", "seq": int(r["seq"]), "action": a}).encode())
            if not resp["ok"]:
                raise RuntimeError(resp)
            st = resp["state"]
            occ_prev = st["chair_occupied"] == 1
            yaw = math.degrees(2 * math.atan2(st["root_rotation"][1], st["root_rotation"][3]))
            out.append((st["root_position"][0], st["root_position"][2], yaw, st["chair_occupied"]))
    finally:
        pr.close()
    return np.array(out, np.float64)


def session_metrics(arr, occ):
    """arr [N, (x, z, yaw_deg)], occ bool [N]: hold = first occupied .. last occupied before release."""
    m = {}
    if occ.any():
        a = int(np.argmax(occ))
        b = a + int(np.argmax(~occ[a:])) - 1 if (~occ[a:]).any() else len(occ) - 1
        d = arr[a:b + 1, :2] - arr[a, :2]
        m.update({"hold_first_seq": a + 1, "hold_last_seq": b + 1, "hold_disp_m": fnum(np.linalg.norm(d[-1])),
                  "hold_max_disp_m": fnum(np.linalg.norm(d, axis=1).max()),
                  "hold_yaw_change_deg": fnum(wrap_deg(arr[b, 2] - arr[a, 2]))})
    else:
        d = arr[:, :2] - arr[0, :2]
        m.update({"disp_m": fnum(np.linalg.norm(d[-1])), "max_disp_m": fnum(np.linalg.norm(d, axis=1).max()),
                  "yaw_change_deg": fnum(wrap_deg(arr[-1, 2] - arr[0, 2]))})
    return m


def part_replay(models):
    res = {}
    for sdir in sorted(SESSIONS.iterdir()):
        rows = read_session(sdir / "steps.csv")
        if rows is None:
            res[sdir.name] = {"skipped": "several connections/resets"}
            continue
        logged = np.array([[float(r["root_x"]), float(r["root_z"]), float(r["yaw_deg"])] for r in rows])
        occ_log = np.array([r["chair_occupied"] == "1" for r in rows])
        cur = {"steps": len(rows), "logged": session_metrics(logged, occ_log)}
        for label, eng in models.items():
            o = replay(eng, rows)
            occ = o[:, 3] == 1
            m = session_metrics(o[:, :3], occ)
            if label == "p5cap_C_H128h16_full_s0":
                m["max_abs_pos_diff_vs_log_m"] = fnum(np.abs(o[:, :2] - logged[:, :2]).max(), 6)
                m["max_abs_yaw_diff_vs_log_deg"] = fnum(np.abs(wrap_deg(o[:, 2] - logged[:, 2])).max(), 4)
                m["occ_equal_log"] = bool((occ == occ_log).all())
            of = replay(eng, rows, freeze_r=True)
            m["freeze_r"] = session_metrics(of[:, :3], of[:, 3] == 1)
            cur[label] = m
        res[sdir.name] = cur
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--focus-root", help="folder with p5focus_C_H128h16e5_full_s0/best.pt, ..e21.. copies")
    ap.add_argument("--out", default=str(REPO / "results/p5m7_sit_drift"))
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--train-sample", type=int, default=20, help="first N p2_cmu_v1 train sit events per model")
    a = ap.parse_args(argv)
    torch.set_num_threads(a.threads)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    report = {"analysis": "p5m7-sit-drift-1", "test_used": False, "threads": a.threads, "hold_steps": HOLD_STEPS}
    report["gt"] = part_gt()
    runs = {"p5cap_C_H128h16_full_s0": PLA.Run("p5cap_C_H128h16_full_s0")}
    if a.focus_root:
        for rid in ("p5focus_C_H128h16e5_full_s0", "p5focus_C_H128h16e21_full_s0"):
            runs[rid] = PLA.Run(rid, ckpt_root=a.focus_root)
    report["checkpoints"] = {k: {"epoch": r.ck.get("epoch"), "focus": r.focus, "norm": Path(r.norm_path).name,
                                 "sha256": FR.sha256_file(Path(a.focus_root if "p5focus" in k else REPO / "checkpoints") / k / "best.pt"),
                                 "snapshot_mid_training": "p5focus" in k} for k, r in runs.items()}
    data = {}
    for dsn in SPLITS:
        for sp in ("val", "train"):
            split = ds.load_split(SPLITS[dsn][sp], SPLITS[dsn]["norm"])
            evs = sit_events(split)
            if sp == "train":
                if dsn != "p2_cmu_v1":
                    continue
                evs = evs[:a.train_sample]
            data[f"{dsn}/{sp}"] = (split, evs)
    report["model"] = {}
    for rid, run in runs.items():
        for key, (split, evs) in data.items():
            rows = model_events(run, split, evs)
            report["model"][f"{rid}|{key}"] = {"summary": summarize_model(rows), "events": rows}
            print(rid, key, len(rows), flush=True)
    engines = {"p5cap_C_H128h16_full_s0": RT.Engine("p5cap_C_H128h16_full_s0", threads=a.threads)}
    if a.focus_root:
        for rid in ("p5focus_C_H128h16e5_full_s0", "p5focus_C_H128h16e21_full_s0"):
            engines[rid] = RT.Engine(rid, threads=a.threads, ckpt_path=Path(a.focus_root) / rid / "best.pt")
    report["replay"] = part_replay(engines)
    (out / "sit_drift_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"gt": report["gt"], "replay": report["replay"],
                      "model": {k: {kk: v["summary"][kk] for kk in ("n", "pred_hold_disp_m", "gt_hold_disp_m", "err_growth_hold_m",
                                                                     "head_pred_dz_mm", "head_gt_dz_mm", "nostand", "nostand_freeze_r")}
                                for k, v in report["model"].items()}}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
