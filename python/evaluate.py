"""P3-E1 horizon evaluation for state-prediction rollouts (numpy only; torch is not needed here).

Protocol (python/configs/eval_p2_cmu_v1.json, fixed for B, C and baselines):
  * windows are listed once per split in results/eval_windows/<dataset>_<split>.json
  * context = GT states[t0 .. t0+C-1] (normalized), C = 8
  * horizon h target = states[t0+C-1+h]; horizon 1 is the state produced by actions[t0+C-1]
  * the predictor receives ONLY: context states, actions[t0 .. t0+C-2+H], env c, H.
    It never receives a future state (GT baseline is the one explicit oracle, sanity check only).
  * metrics are computed on denormalized states (train-split statistics).

Predictor interface (wrap the model rollout of python/rollout.py in this):
    def predict(context_states, actions, env, horizon) -> pred
        context_states [B, C, 113] float32 normalized
        actions        [B, C-1+horizon, 5] float32 as recorded; actions[:, k] is applied to state k
                       (k relative to t0), so actions[:, C-1:] drive the future frames
        env            [B, 5] float32 normalized
        returns        [B, horizon, 113] float32 normalized; pred[:, h-1] is horizon h.
                       The chair_occupied channel must be a probability in [0, 1] (apply sigmoid to logits).

Metrics per horizon h (value at exactly frame h, averaged over windows):
  root_pos_err_m      |root_position_pred - gt| (3D, m; y is constant in the data)
  yaw_err_deg         wrapped |atan2(sin,cos)_pred - gt| (deg)
  muscle_mae          mean |muscle_pred - gt| over all 95 muscles (HumanPose muscle units)
  muscle_mae_active   same over the muscles that are not constant in train (normalization constant_channels)
  pelvis_rot_err_deg  geodesic angle of world pelvis rotation R_yaw(root) * R(body_6d) (deg).
                      This is the joint-rotation error available without Unity; per-joint rotations need
                      the avatar muscle limits (Unity) and are not computed here.
  pelvis_pos_err_m    world pelvis position root_position + R_yaw * body_position * human_scale (m)
  mpjpe_m             only if a forward-kinematics function is supplied (needs Unity avatar); else empty
  chair_acc           accuracy of (p >= threshold) vs GT chair_occupied; chair_bal_acc = mean class recall

CLI (repo root, lcwm env):
  python python/evaluate.py windows   --config python/configs/eval_p2_cmu_v1.json
  python python/evaluate.py baselines --config python/configs/eval_p2_cmu_v1.json --split val
"""
import argparse
import csv
import datetime as _dt
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

# Running envs/lcwm/python.exe without `conda activate` leaves <env>/Library/bin off PATH; numpy's MKL BLAS
# then crashes on its first matmul (exit 0xC06D007F, delay-load failure). Prepend it before importing numpy.
_libbin = Path(sys.prefix) / "Library" / "bin"
if os.name == "nt" and _libbin.is_dir() and str(_libbin).lower() not in os.environ.get("PATH", "").lower():
    os.environ["PATH"] = str(_libbin) + os.pathsep + os.environ.get("PATH", "")

import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import denormalize_states, load_split, normalize_env, normalize_states  # noqa: E402
from preprocess import sixd_to_matrix  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

METRICS = ["root_pos_err_m", "yaw_err_deg", "muscle_mae", "muscle_mae_active",
           "pelvis_rot_err_deg", "pelvis_pos_err_m", "mpjpe_m"]
CSV_FIELDS = (["run_id", "model", "split", "protocol_id", "horizon_frames", "horizon_s", "n_windows",
               "n_episodes", "n_episodes_excluded"]
              + [f"{m}_{s}" for m in METRICS for s in ("mean", "std")]
              + ["chair_acc", "chair_bal_acc", "chair_gt_occupied_frac", "evaluated_at", "details"])


# ---------------------------------------------------------------- small utils
def rpath(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git_head():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return None


def load_config(path):
    cfg = json.loads(rpath(path).read_text(encoding="utf-8"))
    cfg["_path"] = str(path)
    return cfg


class Layout:
    """Channel slices of the 113-D state, read from the normalization file names."""

    def __init__(self, norm_raw, human_scale):
        names = norm_raw["state"]["names"]
        self.names = names
        self.dim = len(names)

        def grp(prefix):
            idx = [i for i, n in enumerate(names) if n.startswith(prefix + ".")]
            assert idx and idx == list(range(idx[0], idx[-1] + 1)), prefix
            return slice(idx[0], idx[-1] + 1)

        self.root_pos = grp("root_position")
        self.root_yaw = grp("root_yaw")
        self.body_pos = grp("body_position")
        self.body_6d = grp("body_rotation_6d")
        self.muscles = grp("muscles")
        self.chair = grp("chair_occupied").start
        const = set(norm_raw["state"].get("constant_channels", []))
        mnames = names[self.muscles]
        self.muscle_active = np.array([n not in const for n in mnames])
        self.human_scale = float(human_scale)
        assert self.root_yaw.stop - self.root_yaw.start == 2 and self.body_6d.stop - self.body_6d.start == 6


# ---------------------------------------------------------------- geometry
def yaw_of(sincos):
    return np.arctan2(sincos[..., 0], sincos[..., 1])


def yaw_matrix(yaw):
    """Same convention as preprocess.yaw_to_quat -> quat_to_matrix: R = [[c,0,s],[0,1,0],[-s,0,c]]."""
    c, s = np.cos(yaw), np.sin(yaw)
    m = np.zeros(yaw.shape + (3, 3))
    m[..., 0, 0], m[..., 0, 2], m[..., 1, 1], m[..., 2, 0], m[..., 2, 2] = c, s, 1.0, -s, c
    return m


def wrap_deg(d):
    return np.abs((np.degrees(d) + 180.0) % 360.0 - 180.0)


def geodesic_deg(r1, r2):
    tr = np.einsum("...ij,...ij->...", r1, r2)  # trace(r1^T r2)
    return np.degrees(np.arccos(np.clip((tr - 1.0) / 2.0, -1.0, 1.0)))


def pelvis_world(x, L):
    """x denormalized [..., 113] -> (world pelvis position [...,3] m, world pelvis rotation [...,3,3])."""
    ry = yaw_matrix(yaw_of(x[..., L.root_yaw].astype(np.float64)))
    bp = x[..., L.body_pos].astype(np.float64) * L.human_scale
    pos = x[..., L.root_pos].astype(np.float64) + np.einsum("...ij,...j->...i", ry, bp)
    # einsum (no BLAS) on purpose: numpy's MKL BLAS loads libomp, which aborts the process when torch
    # (libiomp5md) is already loaded (OMP Error #15). Keep this module BLAS-free.
    rot = np.einsum("...ij,...jk->...ik", ry, sixd_to_matrix(x[..., L.body_6d]))
    return pos, rot


def frame_errors(pred, gt, L, fk_fn=None):
    """pred, gt denormalized [..., 113] -> dict of per-frame errors [...]."""
    pred = pred.astype(np.float64)
    gt = gt.astype(np.float64)
    e = {
        "root_pos_err_m": np.linalg.norm(pred[..., L.root_pos] - gt[..., L.root_pos], axis=-1),
        "yaw_err_deg": wrap_deg(yaw_of(pred[..., L.root_yaw]) - yaw_of(gt[..., L.root_yaw])),
    }
    mu = np.abs(pred[..., L.muscles] - gt[..., L.muscles])
    e["muscle_mae"] = mu.mean(-1)
    e["muscle_mae_active"] = mu[..., L.muscle_active].mean(-1)
    pp, pr = pelvis_world(pred, L)
    gp, gr = pelvis_world(gt, L)
    e["pelvis_pos_err_m"] = np.linalg.norm(pp - gp, axis=-1)
    e["pelvis_rot_err_deg"] = geodesic_deg(pr, gr)
    if fk_fn is not None:  # fk_fn(denorm states [...,113]) -> joint world positions [..., J, 3] m
        e["mpjpe_m"] = np.linalg.norm(fk_fn(pred) - fk_fn(gt), axis=-1).mean(-1)
    return e


# ---------------------------------------------------------------- windows
def episode_lengths(split):
    so = split["ep_state_offsets"]
    return np.diff(so).astype(int)


def make_windows(split, context, horizons, start, stride):
    hmax = max(horizons)
    wins = []
    for e, n_s in enumerate(episode_lengths(split)):
        t0 = start
        while t0 + context + 1 <= n_s:
            wins.append({"episode": e, "episode_id": str(split["episode_ids"][e]), "t0": t0,
                         "max_h": int(min(hmax, n_s - t0 - context))})
            t0 += stride
    return wins


def windows_path(cfg, split_name):
    return rpath(cfg["outputs"]["windows_dir"]) / f"{cfg['dataset']}_{split_name}.json"


def build_manifest(cfg, split_name):
    npz = rpath(cfg["splits"][split_name])
    split = load_split(npz, rpath(cfg["normalization"]))
    w = cfg["window"]
    wins = make_windows(split, cfg["context"], cfg["horizons"], w["start"], w["stride"])
    lens = episode_lengths(split)
    per_h = {}
    for h in cfg["horizons"]:
        ws = [x for x in wins if x["max_h"] >= h]
        per_h[str(h)] = {"n_windows": len(ws), "n_episodes": len({x["episode"] for x in ws}),
                         "n_episodes_excluded": int((lens < cfg["context"] + h).sum())}
    return {"protocol_id": cfg["protocol_id"], "dataset": cfg["dataset"], "split": split_name,
            "npz": cfg["splits"][split_name], "npz_sha256": sha256_file(npz),
            "normalization_sha256": sha256_file(rpath(cfg["normalization"])),
            "context": cfg["context"], "horizons": cfg["horizons"], "window": w,
            "n_episodes": int(len(lens)), "per_horizon": per_h, "windows": wins}


def load_manifest(cfg, split_name):
    """Load the fixed manifest and check it still matches the data and config (rebuild and compare)."""
    p = windows_path(cfg, split_name)
    m = json.loads(p.read_text(encoding="utf-8"))
    fresh = build_manifest(cfg, split_name)
    for k in ("protocol_id", "npz_sha256", "normalization_sha256", "context", "horizons", "windows"):
        if m[k] != fresh[k]:
            raise RuntimeError(f"window manifest {p} does not match current data/config on '{k}'")
    return m


# ---------------------------------------------------------------- evaluation
def evaluate_predictor(predict, cfg, split_name, fk_fn=None, batch_size=256):
    """Run `predict` on every manifest window of the split; return the details dict.

    If predict has attribute `oracle = True` it is additionally given `future_states` (normalized GT);
    this exists only for the GT sanity baseline.
    """
    manifest = load_manifest(cfg, split_name)
    split = load_split(rpath(cfg["splits"][split_name]), rpath(cfg["normalization"]))
    norm = split["norm"]
    meta = json.loads(rpath(cfg["preprocess_metadata"]).read_text(encoding="utf-8"))
    L = Layout(norm["raw"], meta["human_scale"])
    C, horizons = cfg["context"], cfg["horizons"]
    s_norm = normalize_states(split["states"], norm)
    acts = split["actions"].astype(np.float32)
    env = normalize_env(split["env"], norm)
    if hasattr(predict, "split_env"):   # P5-M6: FocusC packs its static layout here; other predictors return env
        env = predict.split_env(split, env)
    so, ao = split["ep_state_offsets"], split["ep_action_offsets"]
    oracle = bool(getattr(predict, "oracle", False))

    errs = {h: {m: [] for m in METRICS} for h in horizons}
    chair = {h: ([], []) for h in horizons}
    eps = {h: set() for h in horizons}
    wins = manifest["windows"]
    by_h = {}
    for w in wins:
        by_h.setdefault(w["max_h"], []).append(w)
    for H, group in sorted(by_h.items()):
        for b in range(0, len(group), batch_size):
            g = group[b:b + batch_size]
            sidx = np.array([int(so[w["episode"]]) + w["t0"] for w in g])
            aidx = np.array([int(ao[w["episode"]]) + w["t0"] for w in g])
            ctx = np.stack([s_norm[i:i + C] for i in sidx])
            act = np.stack([acts[i:i + C - 1 + H] for i in aidx])
            cvec = np.stack([env[w["episode"]] for w in g])
            fut = np.stack([s_norm[i + C:i + C + H] for i in sidx])  # [B, H, D] GT, for scoring only
            kw = {"future_states": fut.copy()} if oracle else {}
            pred = np.asarray(predict(ctx.copy(), act.copy(), cvec.copy(), H, **kw), dtype=np.float32)
            if pred.shape != fut.shape:
                raise ValueError(f"predict returned {pred.shape}, expected {fut.shape}")
            if not np.isfinite(pred).all():
                raise ValueError("predict returned non-finite values")
            pd, gd = denormalize_states(pred, norm), denormalize_states(fut, norm)
            for h in horizons:
                if h > H:
                    continue
                fe = frame_errors(pd[:, h - 1], gd[:, h - 1], L, fk_fn)
                for m in METRICS:
                    if m in fe:
                        errs[h][m].extend(fe[m].tolist())
                chair[h][0].extend((pd[:, h - 1, L.chair] >= cfg["chair_threshold"]).astype(int).tolist())
                chair[h][1].extend(np.round(gd[:, h - 1, L.chair]).astype(int).tolist())
                eps[h].update(w["episode"] for w in g)

    rows = {}
    for h in horizons:
        r = {"horizon_frames": h, "horizon_s": h / cfg["sample_rate_hz"], "n_windows": len(errs[h]["root_pos_err_m"]),
             "n_episodes": len(eps[h]), "n_episodes_excluded": manifest["per_horizon"][str(h)]["n_episodes_excluded"]}
        assert r["n_windows"] == manifest["per_horizon"][str(h)]["n_windows"]
        for m in METRICS:
            v = np.asarray(errs[h][m], np.float64)
            r[f"{m}_mean"] = float(v.mean()) if v.size else None
            r[f"{m}_std"] = float(v.std()) if v.size else None
        p, g = np.asarray(chair[h][0]), np.asarray(chair[h][1])
        r["chair_acc"] = float((p == g).mean()) if g.size else None
        rec = [float((p[g == c] == c).mean()) for c in (0, 1) if (g == c).any()]
        r["chair_bal_acc"] = float(np.mean(rec)) if len(rec) == 2 else None
        r["chair_gt_occupied_frac"] = float(g.mean()) if g.size else None
        rows[h] = r
    return {"protocol_id": cfg["protocol_id"], "config": cfg["_path"], "split": split_name,
            "npz_sha256": manifest["npz_sha256"], "normalization_sha256": manifest["normalization_sha256"],
            "windows_manifest": str(windows_path(cfg, split_name).relative_to(ROOT)).replace("\\", "/"),
            "n_windows_total": len(wins), "metric_space": cfg["metric_space"], "mpjpe": fk_fn is not None,
            "git_head": git_head(), "per_horizon": [rows[h] for h in horizons]}


def write_results(details, run_id, model, cfg):
    """Write results/eval/<run_id>_<split>.json and upsert rows (run_id, split) into results/metrics.csv."""
    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    details = dict(details, run_id=run_id, model=model, evaluated_at=now)
    ddir = rpath(cfg["outputs"]["details_dir"])
    ddir.mkdir(parents=True, exist_ok=True)
    dpath = ddir / f"{run_id}_{details['split']}.json"
    dpath.write_text(json.dumps(details, indent=1), encoding="utf-8")
    csv_path = rpath(cfg["outputs"]["metrics_csv"])
    old = []
    if csv_path.exists():
        with open(csv_path, newline="", encoding="utf-8") as f:
            old = [r for r in csv.DictReader(f) if not (r["run_id"] == run_id and r["split"] == details["split"])]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        wr.writeheader()
        for r in old:
            wr.writerow({k: r.get(k, "") for k in CSV_FIELDS})
        for r in details["per_horizon"]:
            row = {"run_id": run_id, "model": model, "split": details["split"], "protocol_id": details["protocol_id"],
                   "evaluated_at": now, "details": str(dpath.relative_to(ROOT)).replace("\\", "/")}
            row.update({k: ("" if v is None else (f"{v:.6g}" if isinstance(v, float) else v)) for k, v in r.items()})
            wr.writerow(row)
    return dpath


# ---------------------------------------------------------------- baselines
def hold_predictor(ctx, act, env, H):
    """Baseline (1): repeat the last context state for every future frame."""
    return np.repeat(ctx[:, -1:], H, axis=1)


def gt_predictor(ctx, act, env, H, future_states):
    """Baseline (2), oracle sanity check: return the GT future itself (all errors must be 0)."""
    return future_states


gt_predictor.oracle = True


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["windows", "baselines"])
    ap.add_argument("--config", default="python/configs/eval_p2_cmu_v1.json")
    ap.add_argument("--split", default="val", choices=["val", "test"])
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    if a.cmd == "windows":
        for s in cfg["splits"]:
            m = build_manifest(cfg, s)
            p = windows_path(cfg, s)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(m, indent=1), encoding="utf-8")
            print(s, len(m["windows"]), "windows ->", p.relative_to(ROOT), json.dumps(m["per_horizon"]))
    else:
        for run_id, model, fn in (("baseline_hold", "hold_last_context", hold_predictor),
                                  ("baseline_gt", "gt_oracle_sanity", gt_predictor)):
            d = evaluate_predictor(fn, cfg, a.split)
            p = write_results(d, run_id, model, cfg)
            print(run_id, "->", p.relative_to(ROOT))
            for r in d["per_horizon"]:
                print("  h={horizon_frames:>3} n={n_windows:>3} ep={n_episodes:>2} excl={n_episodes_excluded} "
                      "root={root_pos_err_m_mean:.4f}m yaw={yaw_err_deg_mean:.3f}deg mus={muscle_mae_mean:.4f} "
                      "pelvR={pelvis_rot_err_deg_mean:.3f}deg pelvP={pelvis_pos_err_m_mean:.4f}m "
                      "chair={chair_acc:.4f}".format(**r))


if __name__ == "__main__":
    main()
