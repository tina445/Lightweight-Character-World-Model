"""P5-E1 val evaluation: action reactivity (branches), real-action accuracy, long-term divergence, sitting, efficiency.

Protocol: python/configs/eval_p5_val.json (protocol_id p5e1-v1), fixed before P5 training. Every model goes through
evaluate_p5_adapters (GT-free warmup/rollout_from).

Split (P5-M8): the evaluated split is cfg "eval_split" or --split (default "val"; the probe/run code reads only that
split, plus the train split for the Teacher reference). "test" additionally needs --allow-test on the command line
(lead_P5-test-protocol: the single test run happens only after separate approval). Test configs may name their own
"layouts" file (FocusC static layouts) and "layout_link": "episode_id" when the split NPZ has no layout_ids.

    python python/evaluate_p5.py probes                       # build the fixed probe manifest + train reference
    python python/evaluate_p5.py run --model hold --run-id baseline_hold
    python python/evaluate_p5.py run --model legacy:checkpoints/p3t1_C_full_s0/best.pt
    python python/evaluate_p5.py run --model p5:checkpoints/p5_A_full_s0/best.pt [--parts reactivity,accuracy,...]
    python python/evaluate_p5.py table                        # results/p5/p5_val_table.md from the per-run JSON

Parts (all val):
  reactivity  branches stop/straight/run/turn_left/turn_right from the same carry (own clone each): forward and
              lateral displacement and signed yaw change vs the last GT context state at 0.5/1/2 s, direction
              agreement, speed ordering, reaction latency, GT-free plausibility, ratio to the train Teacher scale.
              No GT future is read: these are separated from accuracy on purpose.
  accuracy    p3e1-v1 val windows (evaluate.evaluate_predictor, same manifest as P3): h1/15/30/60/120 root, yaw,
              muscle, pelvis, chair. Written to results/p5/metrics_p5.csv (results/metrics.csv is not touched).
  longterm    whole-episode rollout from the first 8 states; per-horizon error curve, growth, plausibility.
  sit         sit events of val episodes: success, onset error, occupancy accuracy/IoU, stand release.
  efficiency  parameters, weight bytes, single-step and 60-frame rollout latency (CUDA and CPU).
"""
import argparse
import csv
import datetime as _dt
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluate as ev  # noqa: E402  (PATH fix before numpy)
import numpy as np  # noqa: E402
import torch  # noqa: E402

from dataset import denormalize_states, load_split, normalize_env, normalize_states  # noqa: E402
from evaluate_p5_adapters import load_predictor  # noqa: E402

ROOT = HERE.parent
PARTS = ["reactivity", "accuracy", "longterm", "sit", "efficiency"]
BRANCHES = ["stop", "straight", "run", "turn_left", "turn_right"]


def rpath(p):
    return ev.rpath(p)


def now():
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def load_cfg(path, split=None, allow_test=False):
    cfg = json.loads(rpath(path).read_text(encoding="utf-8"))
    cfg["_path"] = str(path).replace("\\", "/")
    if split is not None:
        cfg["_split"] = split
    cfg["_allow_test"] = bool(allow_test)
    return cfg


def split_name(cfg):
    """Evaluated split: --split, else cfg "eval_split", else "val". Test only with --allow-test (load_cfg)."""
    s = cfg.get("_split") or cfg.get("eval_split", "val")
    if s not in ("val", "test"):
        raise ValueError(f"evaluated split must be val or test, got {s!r}")
    if s == "test" and not cfg.get("_allow_test"):
        raise RuntimeError("test split refused: pass --allow-test (only for the approved single test run)")
    if s not in cfg["splits"]:
        raise KeyError(f"config {cfg.get('_path')} has no splits.{s}")
    return s


def apply_eval_layouts(pred, cfg):
    """Config "layouts" (test): FocusC predictors use that layouts file instead of the one in their train config.
    "layout_link": "episode_id" links layout_id = episode_id for split NPZs without layout_ids (p2_cmu_v1 test).
    Configs without "layouts" (all val configs) and non-FocusC predictors are returned unchanged."""
    if not cfg.get("layouts") or getattr(pred, "layouts", None) is None:
        return pred
    import p5_focus_runtime as FR
    lay = FR.Layouts(cfg["layouts"])
    if cfg.get("layouts_sha256") and lay.sha256 != cfg["layouts_sha256"]:
        raise RuntimeError(f"layouts {cfg['layouts']} sha256 {lay.sha256} != config layouts_sha256")
    pred.layouts = lay
    link = cfg.get("layout_link", "layout_ids")
    base_split_env = pred.split_env

    def split_env(split, env):
        if "layout_ids" not in split:
            if link != "episode_id":
                raise ValueError("split has no layout_ids and the config does not set layout_link = episode_id")
            split = dict(split, layout_ids=np.asarray(split["episode_ids"]).astype(str))
        return base_split_env(split, env)

    pred.split_env = split_env
    return pred


def rel(p):
    return str(Path(p).resolve().relative_to(ROOT)).replace("\\", "/")


def jdump(obj, path):
    path = rpath(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, default=_json_default), encoding="utf-8")
    return path


def _json_default(o):
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def fnum(v):
    v = float(v)
    return v if np.isfinite(v) else None


# ---------------------------------------------------------------- geometry (denormalized states)
def yaw_of(x):
    return np.arctan2(x[..., 6], x[..., 7])


def heading_frame(ref):
    """ref [N,113] -> forward [N,2], right [N,2] in (x, z); yaw 0 faces +z, turn>0 (yaw+) turns toward +x."""
    y = yaw_of(ref)
    return np.stack([np.sin(y), np.cos(y)], -1), np.stack([np.cos(y), -np.sin(y)], -1)


def relative_motion(traj, ref):
    """traj [N,K,113], ref [N,113] (denorm) -> dict fwd [N,K] m, lat [N,K] m (+ right), dyaw [N,K] deg (unwrapped)."""
    fwd, right = heading_frame(ref)
    d = traj[..., [0, 2]] - ref[:, None, [0, 2]]
    y = np.concatenate([yaw_of(ref)[:, None], yaw_of(traj)], 1)
    yu = np.unwrap(y, axis=1)
    return {"fwd": (d * fwd[:, None]).sum(-1), "lat": (d * right[:, None]).sum(-1),
            "dyaw": np.degrees(yu[:, 1:] - yu[:, :1])}


def first_cross(x, thr):
    """x [N,K]: 1-based index of the first k with x >= thr, NaN if never."""
    hit = x >= thr
    k = np.argmax(hit, 1).astype(float) + 1
    k[~hit.any(1)] = np.nan
    return k


def stats(v):
    v = np.asarray(v, np.float64)
    f = v[np.isfinite(v)]
    return {"n": int(v.size), "n_valid": int(f.size), "mean": fnum(f.mean()) if f.size else None,
            "std": fnum(f.std()) if f.size else None, "median": fnum(np.median(f)) if f.size else None}


class Ctx:
    """Data shared by all parts: splits, normalization, layout, train ranges."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.C = cfg["context"]
        self.fps = cfg["sample_rate_hz"]
        norm_path = rpath(cfg["normalization"])
        self.split_name = split_name(cfg)
        self.val = load_split(rpath(cfg["splits"][self.split_name]), norm_path)   # evaluated split (name kept)
        self.norm = self.val["norm"]
        meta = json.loads(rpath(cfg["preprocess_metadata"]).read_text(encoding="utf-8"))
        self.L = ev.Layout(self.norm["raw"], meta["human_scale"])
        self.s_norm = normalize_states(self.val["states"], self.norm)
        self.acts = self.val["actions"].astype(np.float32)
        self.env = normalize_env(self.val["env"], self.norm)
        self.so, self.ao = self.val["ep_state_offsets"], self.val["ep_action_offsets"]
        self._train = None

    def train(self):
        if self._train is None:
            self._train = load_split(rpath(self.cfg["splits"]["train"]), rpath(self.cfg["normalization"]))
        return self._train

    def ep_states(self, e):
        return self.val["states"][int(self.so[e]):int(self.so[e + 1])]

    def ep_actions(self, e):
        return self.acts[int(self.ao[e]):int(self.ao[e + 1])]

    def denorm(self, x):
        return denormalize_states(x, self.norm)


# ---------------------------------------------------------------- probes (selection reads actions + GT context only)
def _walk_ok(a):
    return (a[:, 0] >= 0.5).all() and (a[:, 2] == 0).all() and (np.abs(a[:, 1]) <= 0.05).all() \
        and (a[:, 3] == 0).all() and (a[:, 4] == 0).all()


def select_probes(cx):
    r = cx.cfg["reactivity"]
    C = cx.C
    idle_disp = r["context_types"]["idle"]["idle_max_disp_m"]
    probes = []
    for e in range(len(cx.so) - 1):
        s, a = cx.ep_states(e), cx.ep_actions(e)
        for ctype in r["context_types"]:
            taken = []
            for t0 in range(0, len(s) - C + 1):
                if len(taken) >= r["per_episode_max"]:
                    break
                if taken and t0 - taken[-1] < r["min_gap"]:
                    continue
                cs, ca = s[t0:t0 + C], a[t0:t0 + C - 1]
                if len(ca) < C - 1 or (cs[:, cx.L.chair] != 0).any() or (ca[:, 3:5] != 0).any():
                    continue
                if ctype == "idle":
                    ok = (ca == 0).all() and np.linalg.norm(cs[:, [0, 2]] - cs[0, [0, 2]], axis=1).max() < idle_disp
                else:
                    ok = _walk_ok(ca)
                if ok:
                    taken.append(t0)
                    probes.append({"episode": e, "episode_id": str(cx.val["episode_ids"][e]), "t0": t0,
                                   "context_type": ctype})
    return probes


def train_reference(cx):
    """Teacher response scale from train GT (see config train_reference)."""
    tr = cx.train()
    r = cx.cfg["reactivity"]["thresholds"]
    ref = cx.cfg["train_reference"]
    S, K = ref["steady_frames"], ref["response_frames"]
    mf_lo, mf_hi = ref["speed_move_forward_range"]
    so, ao = tr["ep_state_offsets"], tr["ep_action_offsets"]
    spd_walk, spd_run, yaw_rate = [], [], []
    lat = {"walk_start": [], "run_onset": [], "turn_onset": [], "stop": []}
    for e in range(len(so) - 1):
        s = tr["states"][int(so[e]):int(so[e + 1])].astype(np.float64)
        a = tr["actions"][int(ao[e]):int(ao[e + 1])]
        y = np.unwrap(yaw_of(s))
        fwd = np.stack([np.sin(y), np.cos(y)], -1)
        v = ((s[1:, [0, 2]] - s[:-1, [0, 2]]) * fwd[:-1]).sum(-1) * cx.fps       # forward speed of step t
        w = np.degrees(y[1:] - y[:-1]) * cx.fps                                 # yaw rate of step t
        for t in range(S, len(a)):
            prev = a[t - S:t]
            walk = (prev[:, 0] >= 0.5).all() and (prev[:, 3:5] == 0).all()
            straight = walk and (np.abs(prev[:, 1]) <= 0.05).all()
            mf_ok = mf_lo <= a[t, 0] <= mf_hi and (prev[:, 0] >= mf_lo).all() and (prev[:, 0] <= mf_hi).all()
            if straight and mf_ok and (prev[:, 2] == 0).all() and a[t, 2] == 0 and abs(a[t, 1]) <= 0.05:
                spd_walk.append(v[t])
            if straight and mf_ok and (prev[:, 2] == 1).all() and a[t, 2] == 1 and abs(a[t, 1]) <= 0.05:
                spd_run.append(v[t])
            if walk and (prev[:, 2] == 0).all() and (np.abs(prev[:, 1]) >= 0.99).all() and abs(a[t, 1]) >= 0.99:
                yaw_rate.append(w[t] / a[t, 1])
            Kt = min(K, len(s) - 1 - t)       # response window; shorter at the episode end (then possibly censored)
            if Kt < 1:
                continue
            d = ((s[t + 1:t + Kt + 1, [0, 2]] - s[t, [0, 2]]) * fwd[t]).sum(-1)          # k = 1..Kt
            dy = np.degrees(y[t + 1:t + Kt + 1] - y[t])
            kk = np.arange(1, Kt + 1) / cx.fps
            if (prev == 0).all() and a[t, 0] >= 0.5:
                lat["walk_start"].append(first_cross(d[None], r["latency_disp_m"])[0])
            if straight and (prev[:, 2] == 0).all():
                vloc = v[t - S:t].mean()
                if a[t, 2] == 1:
                    lat["run_onset"].append(first_cross((d - vloc * kk)[None], r["latency_disp_m"])[0])
                elif abs(a[t, 1]) >= 0.5:
                    lat["turn_onset"].append(first_cross((np.sign(a[t, 1]) * dy)[None], r["latency_yaw_deg"])[0])
                elif a[t, 0] == 0:
                    lat["stop"].append(first_cross((vloc * kk - d)[None], r["latency_disp_m"])[0])
    out = {"walk_speed_m_s": stats(spd_walk), "run_speed_m_s": stats(spd_run), "yaw_rate_deg_s_per_turn": stats(yaw_rate),
           "latency_frames": {k: dict(stats(v), censored=int(np.isnan(v).sum()) if len(v) else 0)
                              for k, v in lat.items()}}
    for k in out["latency_frames"]:
        out["latency_frames"][k]["n_events"] = len(lat[k])
    trs = tr["states"]
    out["train_ranges"] = {"muscle_min": trs[:, cx.L.muscles].min(0).tolist(), "muscle_max": trs[:, cx.L.muscles].max(0).tolist()}
    sp = []
    for e in range(len(so) - 1):
        s = trs[int(so[e]):int(so[e + 1])]
        sp.append(np.linalg.norm(np.diff(s[:, [0, 2]], axis=0), axis=1) * cx.fps)
    out["train_ranges"]["root_speed_max_m_s"] = float(np.concatenate(sp).max())
    return out


def cmd_probes(cfg):
    cx = Ctx(cfg)
    probes = select_probes(cx)
    ref = train_reference(cx)
    m = {"protocol_id": cfg["protocol_id"], "config": cfg["_path"], "dataset": cfg["dataset"], "split": cx.split_name,
         "npz_sha256": ev.sha256_file(rpath(cfg["splits"][cx.split_name])),
         "train_npz_sha256": ev.sha256_file(rpath(cfg["splits"]["train"])),
         "normalization_sha256": ev.sha256_file(rpath(cfg["normalization"])), "context": cx.C,
         "reactivity": cfg["reactivity"], "n_probes": len(probes),
         "n_by_type": {t: sum(p["context_type"] == t for p in probes) for t in cfg["reactivity"]["context_types"]},
         "n_episodes": len({p["episode"] for p in probes}), "probes": probes, "train_reference": ref,
         "created_at": now()}
    p = jdump(m, cfg["outputs"]["probes"])
    print("probes", m["n_by_type"], "episodes", m["n_episodes"], "->", rel(p))
    print("train reference: walk %.3f m/s, run %.3f m/s, yaw %.1f deg/s per turn" % (
        ref["walk_speed_m_s"]["median"], ref["run_speed_m_s"]["median"], ref["yaw_rate_deg_s_per_turn"]["median"]))
    for k, v in ref["latency_frames"].items():
        print(f"  latency {k}: median {v['median']} frames (n {v['n_events']}, censored {v['censored']})")
    return m


def load_probes(cfg):
    m = json.loads(rpath(cfg["outputs"]["probes"]).read_text(encoding="utf-8"))
    sp = split_name(cfg)
    if m.get("split") != sp:
        raise RuntimeError(f"probe manifest split {m.get('split')!r} != evaluated split {sp!r}")
    for k, f in (("npz_sha256", cfg["splits"][sp]), ("train_npz_sha256", cfg["splits"]["train"]),
                 ("normalization_sha256", cfg["normalization"])):
        if m[k] != ev.sha256_file(rpath(f)):
            raise RuntimeError(f"probe manifest {k} differs from current data: rebuild with `probes`")
    if m["protocol_id"] != cfg["protocol_id"] or m["reactivity"] != cfg["reactivity"]:
        raise RuntimeError("probe manifest was built with a different protocol/reactivity config")
    fresh = select_probes(Ctx(cfg))
    if fresh != m["probes"]:
        raise RuntimeError("probe selection no longer reproduces the manifest")
    return m


# ---------------------------------------------------------------- plausibility (GT-free)
def plausibility(traj, prev, cx, ref_train):
    """traj [N,K,113] denorm; prev [N,113] state before the first predicted frame. Per-trajectory flags."""
    p = cx.cfg["reactivity"]["plausibility"]
    full = np.concatenate([prev[:, None], traj], 1)
    speed = np.linalg.norm(np.diff(full[..., [0, 2]], axis=1), axis=-1) * cx.fps
    yr = np.abs(np.degrees(np.diff(np.unwrap(yaw_of(full), axis=1), axis=1))) * cx.fps
    lo = np.asarray(ref_train["train_ranges"]["muscle_min"])
    hi = np.asarray(ref_train["train_ranges"]["muscle_max"])
    act = cx.L.muscle_active
    margin = p["muscle_margin"] * (hi - lo)
    mus = traj[..., cx.L.muscles]
    oor = ((mus < lo - margin) | (mus > hi + margin))[..., act]
    smax = ref_train["train_ranges"]["root_speed_max_m_s"] * p["speed_factor_of_train_max"]
    return {"max_speed_m_s": speed.max(1), "max_yaw_rate_deg_s": yr.max(1),
            "speed_violation_frac": (speed > smax).mean(1), "yaw_rate_violation_frac": (yr > p["yaw_rate_limit_deg_s"]).mean(1),
            "muscle_oor_frac": oor.mean((1, 2)), "nonfinite": ~np.isfinite(traj).all((1, 2))}


def plaus_summary(pl):
    return {"max_speed_m_s": stats(pl["max_speed_m_s"]), "max_yaw_rate_deg_s": stats(pl["max_yaw_rate_deg_s"]),
            "speed_violation_frac_mean": fnum(pl["speed_violation_frac"].mean()),
            "yaw_rate_violation_frac_mean": fnum(pl["yaw_rate_violation_frac"].mean()),
            "muscle_oor_frac_mean": fnum(pl["muscle_oor_frac"].mean()), "n_nonfinite": int(pl["nonfinite"].sum())}


# ---------------------------------------------------------------- reactivity
def branch_trajectories(pred, cx, probes, batch=64):
    """-> {branch: traj [N,K,113] denorm, step k = s_hat_(C-1+k)}, ref [N,113] denorm GT s_(C-1).

    Branch convention (eval_p5_val.json): shared prefix a_0..a_(C-2), branch actions from a_(C-1) on; each branch is
    its own ordinary rollout (own warm-up), so no hidden or accumulated state is shared between branches."""
    r = cx.cfg["reactivity"]
    C, K = cx.C, r["branch_steps"]
    out = {b: [] for b in BRANCHES}
    refs = []
    for i in range(0, len(probes), batch):
        g = probes[i:i + batch]
        sidx = [int(cx.so[p["episode"]]) + p["t0"] for p in g]
        aidx = [int(cx.ao[p["episode"]]) + p["t0"] for p in g]
        ctx = np.stack([cx.s_norm[j:j + C] for j in sidx])
        prefix = np.stack([cx.acts[j:j + C - 1] for j in aidx])
        env = np.stack([cx.env[p["episode"]] for p in g])
        for b in BRANCHES:
            act = np.tile(np.asarray(r["branches"][b], np.float32), (len(g), K, 1))
            out[b].append(cx.denorm(pred.branch(ctx, prefix, env, act)))
        refs.append(cx.denorm(ctx[:, -1]))
    return {b: np.concatenate(v) for b, v in out.items()}, np.concatenate(refs)


def reactivity_metrics(traj, ref, probes, cx, ref_train):
    r = cx.cfg["reactivity"]
    th = r["thresholds"]
    mot = {b: relative_motion(traj[b], ref) for b in BRANCHES}
    types = np.array([p["context_type"] for p in probes])
    res = {"by_context": {}}
    ref_walk = ref_train["walk_speed_m_s"]["median"]
    ref_run = ref_train["run_speed_m_s"]["median"]
    ref_yaw = ref_train["yaw_rate_deg_s_per_turn"]["median"]
    per_probe = []
    lat_all = {
        "straight_vs_stop": first_cross(mot["straight"]["fwd"] - mot["stop"]["fwd"], th["latency_disp_m"]),
        "run_vs_straight": first_cross(mot["run"]["fwd"] - mot["straight"]["fwd"], th["latency_disp_m"]),
        "turn_left_vs_straight": first_cross(-(mot["turn_left"]["dyaw"] - mot["straight"]["dyaw"]), th["latency_yaw_deg"]),
        "turn_right_vs_straight": first_cross(mot["turn_right"]["dyaw"] - mot["straight"]["dyaw"], th["latency_yaw_deg"]),
    }
    for ctype in list(r["context_types"]) + ["all"]:
        sel = np.ones(len(probes), bool) if ctype == "all" else types == ctype
        if not sel.any():
            continue
        c = {"n_probes": int(sel.sum()), "markers": {}, "latency_frames": {}, "plausibility": {}}
        for mname, k in r["markers"].items():
            j = k - 1
            mk = {b: {q: stats(mot[b][q][sel, j]) for q in ("fwd", "lat", "dyaw")} for b in BRANCHES}
            rel_l = mot["turn_left"]["dyaw"][sel, j] - mot["straight"]["dyaw"][sel, j]
            rel_r = mot["turn_right"]["dyaw"][sel, j] - mot["straight"]["dyaw"][sel, j]
            t = th["direction_yaw_deg"]
            ds, dw, dr = (mot[b]["fwd"][sel, j] for b in ("stop", "straight", "run"))
            mk["direction_agreement"] = {
                "abs_both": fnum(((mot["turn_left"]["dyaw"][sel, j] < -t) & (mot["turn_right"]["dyaw"][sel, j] > t)).mean()),
                "rel_to_straight_both": fnum(((rel_l < -t) & (rel_r > t)).mean()),
                "left_minus_right_deg": stats(mot["turn_left"]["dyaw"][sel, j] - mot["turn_right"]["dyaw"][sel, j])}
            mk["speed_order"] = {"stop<straight<run": fnum(((ds < dw) & (dw < dr)).mean()),
                                 "stop<straight": fnum((ds < dw).mean()), "straight<run": fnum((dw < dr).mean())}
            mk["branch_spread_fwd_m"] = stats(dr - ds)
            mk["branch_spread_yaw_deg"] = stats(rel_r - rel_l)
            c["markers"][mname] = mk
        # steady-phase rates (1 s .. 2 s) relative to the train Teacher scale; >1 means faster than the Teacher
        k1, k2 = r["markers"]["1s"] - 1, r["markers"]["2s"] - 1
        dt = (k2 - k1) / cx.fps
        c["steady_rate_1to2s"] = {
            "straight_speed_m_s": stats((mot["straight"]["fwd"][sel, k2] - mot["straight"]["fwd"][sel, k1]) / dt),
            "run_speed_m_s": stats((mot["run"]["fwd"][sel, k2] - mot["run"]["fwd"][sel, k1]) / dt),
            "stop_speed_m_s": stats((mot["stop"]["fwd"][sel, k2] - mot["stop"]["fwd"][sel, k1]) / dt),
            "turn_left_yaw_deg_s": stats((mot["turn_left"]["dyaw"][sel, k2] - mot["turn_left"]["dyaw"][sel, k1]) / dt),
            "turn_right_yaw_deg_s": stats((mot["turn_right"]["dyaw"][sel, k2] - mot["turn_right"]["dyaw"][sel, k1]) / dt),
            "train_reference": {"walk_m_s": ref_walk, "run_m_s": ref_run, "yaw_deg_s": ref_yaw}}
        sr = c["steady_rate_1to2s"]
        c["ratio_to_train"] = {
            "straight_speed": fnum(sr["straight_speed_m_s"]["median"] / ref_walk) if sr["straight_speed_m_s"]["median"] is not None else None,
            "run_speed": fnum(sr["run_speed_m_s"]["median"] / ref_run) if sr["run_speed_m_s"]["median"] is not None else None,
            "turn_right_yaw": fnum(sr["turn_right_yaw_deg_s"]["median"] / ref_yaw) if sr["turn_right_yaw_deg_s"]["median"] is not None else None,
            "turn_left_yaw": fnum(-sr["turn_left_yaw_deg_s"]["median"] / ref_yaw) if sr["turn_left_yaw_deg_s"]["median"] is not None else None}
        for name, v in lat_all.items():
            c["latency_frames"][name] = dict(stats(v[sel]), censored=int(np.isnan(v[sel]).sum()))
        for b in BRANCHES:
            pl = plausibility(traj[b][sel], ref[sel], cx, ref_train)
            c["plausibility"][b] = plaus_summary(pl)
        res["by_context"][ctype] = c
    for i, p in enumerate(probes):
        row = {"episode_id": p["episode_id"], "t0": p["t0"], "context_type": p["context_type"]}
        for b in BRANCHES:
            for mname, k in r["markers"].items():
                row[f"{b}_{mname}"] = {q: fnum(mot[b][q][i, k - 1]) for q in ("fwd", "lat", "dyaw")}
        row["latency"] = {n: fnum(v[i]) for n, v in lat_all.items()}
        per_probe.append(row)
    res["per_probe"] = per_probe
    res["train_reference_latency_frames"] = ref_train["latency_frames"]
    res["note"] = ("Branch metrics never read GT after the context. A larger branch spread is not by itself an "
                   "improvement: compare the steady rates with the train Teacher scale (ratio_to_train ~ 1 is the "
                   "target) and check plausibility.")
    return res


# ---------------------------------------------------------------- accuracy (p3e1-v1 val windows)
def accuracy(pred, cfg, run_id, model_name):
    acfg = ev.load_config(cfg["accuracy_config"])
    acfg["outputs"] = dict(acfg["outputs"], metrics_csv=cfg["outputs"]["metrics_csv"],
                           details_dir=cfg["outputs"]["details_dir"])
    d = ev.evaluate_predictor(pred, acfg, split_name(cfg))
    d["predictor"] = pred.info()
    p = ev.write_results(d, run_id, model_name, acfg)
    return d, p


# ---------------------------------------------------------------- long-term divergence
def longterm(pred, cx, ref_train):
    C = cx.C
    curves, plaus = {}, []
    final = []
    for e in range(len(cx.so) - 1):
        s, a = cx.ep_states(e), cx.ep_actions(e)
        H = len(s) - C
        if H < 1:
            continue
        sn = cx.s_norm[int(cx.so[e]):int(cx.so[e + 1])]
        y = pred.predict(sn[None, :C], a[None, :C - 1 + H], cx.env[e][None], H)
        pd, gd = cx.denorm(y)[0], s[C:C + H]
        fe = ev.frame_errors(pd, gd, cx.L)
        for m in ("root_pos_err_m", "yaw_err_deg", "muscle_mae", "muscle_mae_active", "pelvis_rot_err_deg"):
            for h in range(H):
                curves.setdefault(m, {}).setdefault(h + 1, []).append(fe[m][h])
        pl = plausibility(pd[None], s[C - 1][None], cx, ref_train)
        plaus.append({k: v[0] for k, v in pl.items()})
        final.append({"episode_id": str(cx.val["episode_ids"][e]), "frames": H,
                      "root_err_final_m": fnum(fe["root_pos_err_m"][-1]), "yaw_err_final_deg": fnum(fe["yaw_err_deg"][-1]),
                      "muscle_mae_final": fnum(fe["muscle_mae"][-1])})
    out = {"curves": {}, "growth": {}, "episodes": final}
    for m, byh in curves.items():
        hs = sorted(byh)
        out["curves"][m] = {"horizon": hs, "mean": [fnum(np.mean(byh[h])) for h in hs], "n": [len(byh[h]) for h in hs]}
        early = [np.mean(byh[h]) for h in hs if 1 <= h <= 30]
        late = [np.mean(byh[h]) for h in hs if 91 <= h <= 120]
        out["growth"][m] = {"mean_1_30": fnum(np.mean(early)) if early else None,
                            "mean_91_120": fnum(np.mean(late)) if late else None,
                            "ratio": fnum(np.mean(late) / np.mean(early)) if early and late and np.mean(early) > 0 else None,
                            "max_horizon": hs[-1]}
    agg = {k: np.array([p[k] for p in plaus]) for k in plaus[0]} if plaus else {}
    out["plausibility"] = plaus_summary(agg) if plaus else None
    return out


# ---------------------------------------------------------------- sit
def sit_events(cx):
    C = cx.C
    ev_list = []
    for e in range(len(cx.so) - 1):
        a = cx.ep_actions(e)
        if not bool(cx.val["chair_enabled"][e]):
            continue
        idx = np.nonzero(a[:, 3] == 1)[0]
        if not len(idx) or idx[0] - (C - 1) < 0:
            continue
        ev_list.append({"episode": e, "episode_id": str(cx.val["episode_ids"][e]), "sit_action": int(idx[0]),
                        "t0": int(idx[0]) - (C - 1)})
    return ev_list


def first_true(x):
    i = np.nonzero(x)[0]
    return int(i[0]) if len(i) else None


def sit_eval(pred, cx):
    C, thr = cx.C, cx.cfg["sit"]["threshold"]
    rows = []
    for evt in sit_events(cx):
        e, t0 = evt["episode"], evt["t0"]
        s, a = cx.ep_states(e), cx.ep_actions(e)
        H = len(s) - t0 - C
        sn = cx.s_norm[int(cx.so[e]) + t0:int(cx.so[e]) + t0 + C]
        y = pred.predict(sn[None], a[None, t0:t0 + C - 1 + H], cx.env[e][None], H)
        p = cx.denorm(y)[0][:, cx.L.chair] >= thr
        g = s[t0 + C:t0 + C + H, cx.L.chair] >= 0.5
        go, po = first_true(g), first_true(p)
        st = np.nonzero(a[t0 + C - 1:, 4] == 1)[0]
        row = dict(evt, frames=int(H), gt_onset=go, pred_onset=po,
                   success=bool(go is not None and (p & g).any()),
                   onset_err_frames=(po - go) if (po is not None and go is not None) else None,
                   occupancy_acc=fnum((p == g).mean()),
                   occupancy_iou=fnum((p & g).sum() / max(1, (p | g).sum())),
                   stand_action_rel=int(st[0]) if len(st) else None)
        if go is not None:
            gr = first_true(~g[go:])
            pr = first_true(~p[go:]) if p[go:].any() else None
            row.update(gt_release=None if gr is None else go + gr, pred_release=None if pr is None else go + pr)
            pdn = cx.denorm(y)[0]
            row["root_err_at_gt_onset_m"] = fnum(np.linalg.norm(pdn[go, [0, 2]] - s[t0 + C + go, [0, 2]]))
        rows.append(row)
    n = len(rows)
    errs = [r["onset_err_frames"] for r in rows if r["onset_err_frames"] is not None]
    return {"n_events": n, "success_rate": fnum(np.mean([r["success"] for r in rows])) if n else None,
            "onset_err_frames": stats(errs), "onset_abs_err_frames": stats(np.abs(errs)) if errs else stats([]),
            "occupancy_acc_mean": fnum(np.mean([r["occupancy_acc"] for r in rows])) if n else None,
            "occupancy_iou_mean": fnum(np.mean([r["occupancy_iou"] for r in rows])) if n else None,
            "root_err_at_gt_onset_m": stats([r["root_err_at_gt_onset_m"] for r in rows if r.get("root_err_at_gt_onset_m") is not None]),
            "events": rows}


# ---------------------------------------------------------------- efficiency
def efficiency(spec, cfg):
    from evaluate_efficiency import count_parameters, measure_latency, weight_bytes
    eff = cfg["efficiency"]
    C = cfg["context"]
    res = {"rules": eff, "devices": {}}
    for dev in eff["devices"]:
        if dev == "cuda" and not torch.cuda.is_available():
            res["devices"][dev] = {"skipped": "cuda not available"}
            continue
        pred = load_predictor(spec, dev)
        if "parameters" not in res:
            if pred.model is not None:
                res["parameters"] = count_parameters(pred.model)
                res["weights"] = weight_bytes(pred.model, rpath(pred.ckpt_path))
            else:
                res["parameters"] = {"total": 0, "trainable": 0, "by_module": {}}
                res["weights"] = {"state_dict_bytes": 0, "param_bytes": 0}
            res["predictor"] = pred.info()
        g = torch.Generator().manual_seed(0)
        F = eff["rollout_frames"]
        ctx = torch.randn(1, C, 113, generator=g).to(dev)
        act = torch.rand(1, C - 1 + F, 5, generator=g).to(dev)
        env = pred.bench_env(torch.randn(1, 5, generator=g).to(dev))
        carry = pred.warmup(ctx, act[:, :C], env)
        a1 = act[:, C]

        def roll():  # warm-up on C context states + F predicted frames (s_hat_C .. s_hat_(C+F-1))
            c = pred.warmup(ctx, act[:, :C], env)
            return pred.rollout_from(c, act[:, C:C - 1 + F])

        res["devices"][dev] = {
            "single_step": measure_latency(lambda: pred.step_once(carry, a1), dev, eff["warmup"], eff["iters"]),
            f"rollout_{F}": measure_latency(roll, dev, eff["warmup"], eff["iters"]),
            "cpu_threads": torch.get_num_threads(), "path": pred.path_note}
    return res


# ---------------------------------------------------------------- run / table
SUMMARY_FIELDS = ["run_id", "model", "kind", "protocol_id", "evaluated_at", "params_total", "state_dict_bytes",
                  "cuda_step_ms", "cuda_roll60_ms", "cpu_step_ms", "cpu_roll60_ms"] + \
                 [f"h{h}_{m}" for h in (1, 15, 30, 60, 120) for m in ("root_m", "yaw_deg", "muscle", "chair_acc")] + \
                 [f"walk_{b}_{q}_{t}" for t in ("1s", "2s") for b, q in (("stop", "fwd"), ("straight", "fwd"),
                                                                         ("run", "fwd"), ("turn_left", "dyaw"),
                                                                         ("turn_right", "dyaw"))] + \
                 ["walk_dir_agree_rel_1s", "walk_speed_order_1s", "walk_ratio_straight", "walk_ratio_run",
                  "walk_ratio_yaw_right", "walk_lat_straight_vs_stop", "walk_lat_run_vs_straight",
                  "walk_lat_turn_right", "idle_lat_straight_vs_stop", "branch_muscle_oor_max",
                  "longterm_root_growth", "longterm_root_late_m", "sit_success_rate", "sit_onset_abs_err_frames",
                  "details"]


def _g(d, *keys):
    for k in keys:
        if d is None:
            return None
        d = d.get(k) if isinstance(d, dict) else None
    return d


def summarize(run_id, res):
    acc = {r["horizon_frames"]: r for r in (_g(res, "accuracy", "per_horizon") or [])}
    w = _g(res, "reactivity", "by_context", "walk") or {}
    idle = _g(res, "reactivity", "by_context", "idle") or {}
    row = {"run_id": run_id, "model": res.get("model"), "kind": _g(res, "predictor", "kind"),
           "protocol_id": res.get("protocol_id"), "evaluated_at": res.get("evaluated_at"),
           "params_total": _g(res, "efficiency", "parameters", "total"),
           "state_dict_bytes": _g(res, "efficiency", "weights", "state_dict_bytes")}
    for d in ("cuda", "cpu"):
        row[f"{d}_step_ms"] = _g(res, "efficiency", "devices", d, "single_step", "mean_ms")
        row[f"{d}_roll60_ms"] = _g(res, "efficiency", "devices", d, "rollout_60", "mean_ms")
    for h in (1, 15, 30, 60, 120):
        r = acc.get(h, {})
        row.update({f"h{h}_root_m": r.get("root_pos_err_m_mean"), f"h{h}_yaw_deg": r.get("yaw_err_deg_mean"),
                    f"h{h}_muscle": r.get("muscle_mae_mean"), f"h{h}_chair_acc": r.get("chair_acc")})
    for t in ("1s", "2s"):
        for b, q in (("stop", "fwd"), ("straight", "fwd"), ("run", "fwd"), ("turn_left", "dyaw"), ("turn_right", "dyaw")):
            row[f"walk_{b}_{q}_{t}"] = _g(w, "markers", t, b, q, "mean")
    row["walk_dir_agree_rel_1s"] = _g(w, "markers", "1s", "direction_agreement", "rel_to_straight_both")
    row["walk_speed_order_1s"] = _g(w, "markers", "1s", "speed_order", "stop<straight<run")
    row["walk_ratio_straight"] = _g(w, "ratio_to_train", "straight_speed")
    row["walk_ratio_run"] = _g(w, "ratio_to_train", "run_speed")
    row["walk_ratio_yaw_right"] = _g(w, "ratio_to_train", "turn_right_yaw")
    row["walk_lat_straight_vs_stop"] = _g(w, "latency_frames", "straight_vs_stop", "median")
    row["walk_lat_run_vs_straight"] = _g(w, "latency_frames", "run_vs_straight", "median")
    row["walk_lat_turn_right"] = _g(w, "latency_frames", "turn_right_vs_straight", "median")
    row["idle_lat_straight_vs_stop"] = _g(idle, "latency_frames", "straight_vs_stop", "median")
    pl = _g(res, "reactivity", "by_context", "all", "plausibility") or {}
    vals = [v.get("muscle_oor_frac_mean") for v in pl.values() if v.get("muscle_oor_frac_mean") is not None]
    row["branch_muscle_oor_max"] = max(vals) if vals else None
    row["longterm_root_growth"] = _g(res, "longterm", "growth", "root_pos_err_m", "ratio")
    row["longterm_root_late_m"] = _g(res, "longterm", "growth", "root_pos_err_m", "mean_91_120")
    row["sit_success_rate"] = _g(res, "sit", "success_rate")
    row["sit_onset_abs_err_frames"] = _g(res, "sit", "onset_abs_err_frames", "median")
    return row


def upsert_csv(path, row, fields, key="run_id"):
    path = rpath(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    old = []
    if path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            old = [r for r in csv.DictReader(f) if r[key] != row[key]]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in old + [row]:
            w.writerow({k: ("" if r.get(k) is None else (f"{r[k]:.6g}" if isinstance(r.get(k), float) else r[k]))
                        for k in fields})


def cmd_run(cfg, spec, run_id, parts, device, model_name=None):
    cx = Ctx(cfg)
    probes = load_probes(cfg)
    pred = apply_eval_layouts(load_predictor(spec, device), cfg)   # P5-M8: config layouts (test) for FocusC only
    cx.env = pred.split_env(cx.val, cx.env)   # P5-M6: FocusC -> packed layout rows; others unchanged
    run_id = run_id or pred.name
    model_name = model_name or (pred.kind or pred.name)
    out_path = rpath(cfg["outputs"]["dir"]) / "runs" / f"{run_id}.json"
    res = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}
    res.update({"run_id": run_id, "model": model_name, "spec": spec, "protocol_id": cfg["protocol_id"],
                "config": cfg["_path"], "predictor": pred.info(), "evaluated_at": now(), "split": cx.split_name,
                "test_used": cx.split_name == "test", "git_head": ev.git_head()})
    if getattr(pred, "ckpt_path", None):
        res["checkpoint_sha256"] = ev.sha256_file(rpath(pred.ckpt_path))
    ref_train = probes["train_reference"]
    if "reactivity" in parts:
        traj, ref = branch_trajectories(pred, cx, probes["probes"])
        res["reactivity"] = reactivity_metrics(traj, ref, probes["probes"], cx, ref_train)
        res["reactivity"]["probe_manifest"] = cfg["outputs"]["probes"]
        w = res["reactivity"]["by_context"].get("walk", {})
        print(f"[{run_id}] reactivity walk 1s: " + " ".join(
            f"{b}={_g(w, 'markers', '1s', b, 'fwd' if b in ('stop', 'straight', 'run') else 'dyaw', 'mean'):.3g}"
            for b in BRANCHES) + f"  dir_agree={_g(w, 'markers', '1s', 'direction_agreement', 'rel_to_straight_both')}")
    if "accuracy" in parts:
        d, p = accuracy(pred, cfg, run_id, model_name)
        res["accuracy"] = {"per_horizon": d["per_horizon"], "details": rel(p), "windows_manifest": d["windows_manifest"]}
        for r in d["per_horizon"]:
            print(f"[{run_id}] h={r['horizon_frames']:>3} root={r['root_pos_err_m_mean']:.4f} yaw={r['yaw_err_deg_mean']:.3f} "
                  f"mus={r['muscle_mae_mean']:.4f} chair={r['chair_acc']:.4f}")
    if "longterm" in parts:
        res["longterm"] = longterm(pred, cx, ref_train)
        print(f"[{run_id}] longterm root growth {res['longterm']['growth']['root_pos_err_m']}")
    if "sit" in parts:
        res["sit"] = sit_eval(pred, cx)
        print(f"[{run_id}] sit n={res['sit']['n_events']} success={res['sit']['success_rate']} "
              f"onset|err| median={res['sit']['onset_abs_err_frames']['median']}")
    if "efficiency" in parts:
        res["efficiency"] = efficiency(spec, cfg)
        print(f"[{run_id}] params={res['efficiency']['parameters']['total']} " + " ".join(
            f"{d}: step {v['single_step']['mean_ms']:.3f}ms roll60 {v['rollout_60']['mean_ms']:.2f}ms"
            for d, v in res["efficiency"]["devices"].items() if "single_step" in v))
    res["parts_done"] = sorted(set(res.get("parts_done", [])) | set(parts))
    jdump(res, out_path)
    row = summarize(run_id, res)
    row["details"] = rel(out_path)
    upsert_csv(cfg["outputs"]["summary_csv"], row, SUMMARY_FIELDS)
    print(f"[{run_id}] -> {rel(out_path)}")
    return res


def cmd_table(cfg):
    p = rpath(cfg["outputs"]["summary_csv"])
    rows = list(csv.DictReader(open(p, newline="", encoding="utf-8")))
    cols = [("run_id", "run"), ("kind", "kind"), ("params_total", "params"), ("cuda_roll60_ms", "CUDA roll60 ms"),
            ("h15_root_m", "h15 root m"), ("h60_root_m", "h60 root m"), ("h120_root_m", "h120 root m"),
            ("h60_yaw_deg", "h60 yaw"), ("h60_muscle", "h60 muscle"), ("h60_chair_acc", "h60 chair"),
            ("walk_straight_fwd_1s", "walk straight 1s m"), ("walk_run_fwd_1s", "walk run 1s m"),
            ("walk_turn_right_dyaw_1s", "right 1s deg"), ("walk_turn_left_dyaw_1s", "left 1s deg"),
            ("walk_dir_agree_rel_1s", "dir agree"), ("walk_speed_order_1s", "speed order"),
            ("walk_ratio_run", "run/Teacher"), ("walk_ratio_yaw_right", "yaw/Teacher"),
            ("walk_lat_turn_right", "turn lat f"), ("longterm_root_growth", "root growth"),
            ("sit_success_rate", "sit ok")]
    sp = cfg.get("_split") or cfg.get("eval_split", "val")
    lines = [f"# P5 {sp} comparison ({cfg['protocol_id']})", "",
             f"Source: `{rel(p)}` (generated by `python python/evaluate_p5.py table`). {sp.capitalize()} only. "
             "Reactivity columns are GT-free branch responses from the walk context; '/Teacher' is the ratio to the "
             "train-split Teacher scale (1 = same scale). A larger branch spread alone is not an improvement.", "",
             "| " + " | ".join(c[1] for c in cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        lines.append("| " + " | ".join(_fmt_cell(r.get(c[0], "")) for c in cols) + " |")
    out = rpath(cfg["outputs"]["table_md"])
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return out


def _fmt_cell(v):
    try:
        f = float(v)
        return f"{f:.4g}" if not f.is_integer() or abs(f) < 1e6 else f"{int(f)}"
    except (TypeError, ValueError):
        return v or "-"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["probes", "run", "table"])
    ap.add_argument("--config", default="python/configs/eval_p5_val.json")
    ap.add_argument("--model", help="hold | legacy:<ckpt> | p5:<ckpt>")
    ap.add_argument("--run-id")
    ap.add_argument("--name", help="model label in the CSVs")
    ap.add_argument("--parts", default=",".join(PARTS))
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--split", choices=["val", "test"], help="evaluated split (default: config eval_split, else val)")
    ap.add_argument("--allow-test", action="store_true", help="required for the test split (approved single run only)")
    a = ap.parse_args(argv)
    cfg = load_cfg(a.config, a.split, a.allow_test)
    if a.cmd == "probes":
        cmd_probes(cfg)
    elif a.cmd == "table":
        cmd_table(cfg)
    else:
        if not a.model:
            ap.error("run needs --model")
        parts = [p for p in a.parts.split(",") if p]
        bad = set(parts) - set(PARTS)
        if bad:
            ap.error(f"unknown parts {bad}")
        cmd_run(cfg, a.model, a.run_id, parts, a.device, a.name)


if __name__ == "__main__":
    main()
