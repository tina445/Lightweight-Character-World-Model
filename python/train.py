"""P3-T1 training of latent world models B (single-step) and C (multi-step rollout loss).

    conda run -n lcwm python python/train.py --kind B --stage overfit
    conda run -n lcwm python python/train.py --kind C --stage small
    conda run -n lcwm python python/train.py --kind C --stage full

Uses python/model.py and python/rollout.py unchanged (P3-M1). Data: train/val NPZ only; test is never
opened here. Windows are exactly dataset.WindowDataset(context=8, horizon=8) windows (checked at start),
gathered on the device for speed. Early stopping and best checkpoint use the val loss of the model's own
objective (B: recon+single, C: recon+single+multi); all three val terms are logged for both kinds.

Outputs:
  checkpoints/<run_id>/config.json     full config, seed, git state, data/code SHA-256, device info
  checkpoints/<run_id>/best.pt|last.pt model.save_checkpoint format (lcwm-ckpt-1)
  checkpoints/<run_id>/summary.json    stage result, train time, peak VRAM
  results/training_history.csv         run_id, kind, stage, epoch/step, loss terms train/val (rows upserted per run_id)
  results/train_runs/<run_id>.json     copy of summary.json

numpy here does only elementwise work (no BLAS matmul): numpy MKL BLAS and torch OpenMP abort together
in the lcwm env (OMP Error #15, see DEVELOPMENT_LOG P3-E1).
"""
import argparse
import copy
import csv
import datetime as _dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

_libbin = Path(sys.prefix) / "Library" / "bin"  # MKL delay-load needs it on PATH without conda activate
if os.name == "nt" and _libbin.is_dir() and str(_libbin).lower() not in os.environ.get("PATH", "").lower():
    os.environ["PATH"] = str(_libbin) + os.pathsep + os.environ.get("PATH", "")

import numpy as np  # noqa: E402
import torch  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import dataset as ds  # noqa: E402
import model as M  # noqa: E402
from evaluate_efficiency import TrainingMeter, count_parameters, device_info  # noqa: E402

TERMS = ["total", "recon", "single", "multi"]
HIST_FIELDS = (["run_id", "kind", "stage", "unit", "epoch", "lr"]
               + [f"train_{t}" for t in TERMS] + [f"val_{t}" for t in TERMS] + ["val_own_total", "best",
                                                                                 "epoch_time_s", "logged_at"])
CODE_FILES = ["python/train.py", "python/model.py", "python/rollout.py", "python/dataset.py",
              "python/evaluate_efficiency.py"]


def rpath(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git_state():
    def run(*a):
        try:
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        except Exception:  # noqa: BLE001
            return None
    head = run("rev-parse", "HEAD")
    tracked = run("ls-files", "--", *CODE_FILES)
    tracked = tracked.splitlines() if tracked else []
    return {"head": head, "code_files_tracked": tracked,
            "code_committed": bool(tracked) and len(tracked) == len(CODE_FILES) and not run("status", "--porcelain", "--", *CODE_FILES),
            "note": "code is identified by code_sha256 (files are not committed in git at training time)"
            if len(tracked) < len(CODE_FILES) else ""}


def set_seed(seed):
    import random
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


class DeviceWindows:
    """All WindowDataset windows of a split, gathered on `device` from flat tensors."""

    def __init__(self, split, context, horizon, device, episodes=None):
        w = ds.WindowDataset(split, context=context, horizon=horizon)
        self.ref = w
        idx = [(k, e, i) for k, (e, i) in enumerate(w.index) if episodes is None or e in episodes]
        self.k = np.array([k for k, _, _ in idx], np.int64)
        e = np.array([e for _, e, _ in idx], np.int64)
        i = np.array([i for _, _, i in idx], np.int64)
        self.L = w.L
        self.s = torch.from_numpy(w.s).to(device)
        self.a = torch.from_numpy(w.a).to(device)
        self.c = torch.from_numpy(w.c).to(device)
        self.ep = torch.from_numpy(e).to(device)
        self.s0 = torch.from_numpy(w.so[e].astype(np.int64) + i).to(device)
        self.a0 = torch.from_numpy(w.ao[e].astype(np.int64) + i).to(device)
        self.ar_s = torch.arange(self.L + 1, device=device)
        self.ar_a = torch.arange(self.L, device=device)
        self.n_episodes = len(set(e.tolist()))

    def __len__(self):
        return len(self.k)

    def batch(self, rows):
        return {"states": self.s[self.s0[rows, None] + self.ar_s], "actions": self.a[self.a0[rows, None] + self.ar_a],
                "env": self.c[self.ep[rows]]}

    def check_against_dataset(self, n=32, seed=0):
        """Assert that gathered windows equal WindowDataset items (sampled)."""
        g = np.random.default_rng(seed)
        rows = g.choice(len(self), size=min(n, len(self)), replace=False)
        b = self.batch(torch.as_tensor(rows, device=self.s.device))
        for j, r in enumerate(rows):
            it = self.ref[int(self.k[r])]
            for key in ("states", "actions", "env"):
                if not np.array_equal(b[key][j].cpu().numpy(), it[key]):
                    raise AssertionError(f"window gather mismatch at row {r} key {key}")
        return len(rows)


def own_total(logs, cfg):
    return sum(cfg[f"w_{t}"] * logs[t] for t in ("recon", "single", "multi") if cfg[f"w_{t}"] > 0)


@torch.no_grad()
def evaluate_loss(model, windows, norm_dev, eval_cfg, own_cfg, batch=512):
    """Mean val loss terms (all of recon/single/multi via eval_cfg) and the model's own total."""
    model.eval()
    acc, n = {t: 0.0 for t in ("recon", "single", "multi")}, 0
    for b in range(0, len(windows), batch):
        rows = torch.arange(b, min(b + batch, len(windows)), device=windows.s.device)
        _, logs = M.compute_loss(model, windows.batch(rows), norm_dev, eval_cfg)
        for t in acc:
            acc[t] += logs[t] * len(rows)
        n += len(rows)
    model.train()
    out = {t: v / n for t, v in acc.items()}
    out["total"] = own_total(out, own_cfg)  # same as own; kept for the val_total column
    out["own_total"] = out["total"]
    return out


def write_history(path, run_id, rows):
    path = rpath(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    old = []
    if path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            old = [r for r in csv.DictReader(f) if r["run_id"] != run_id]
    with open(path, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=HIST_FIELDS)
        wr.writeheader()
        for r in old + rows:
            wr.writerow({k: r.get(k, "") for k in HIST_FIELDS})


def fmt(v):
    return "" if v is None else (f"{v:.6g}" if isinstance(v, float) else v)


def main(argv=None):
    ap = argparse.ArgumentParser(description="P3-T1 B/C training")
    ap.add_argument("--config", default="python/configs/train_p3_base.json")
    ap.add_argument("--kind", required=True, choices=["B", "C"])
    ap.add_argument("--stage", required=True, choices=["overfit", "small", "full"])
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    a = ap.parse_args(argv)

    cfg = json.loads(rpath(a.config).read_text(encoding="utf-8"))
    cfg["_config_path"] = a.config
    if a.seed is not None:
        cfg["seed"] = a.seed
    stage = cfg["stages"][a.stage]
    run_id = a.run_id or f"p3t1_{a.kind}_{a.stage}_s{cfg['seed']}"
    dev = torch.device(a.device)
    set_seed(cfg["seed"])

    loss_cfg = M.default_loss_config(a.kind)
    loss_cfg.update(cfg.get("loss_overrides", {}))
    loss_cfg["context"], loss_cfg["horizon"] = cfg["context"], cfg["horizon"]
    eval_cfg = dict(loss_cfg, w_recon=1.0, w_single=1.0, w_multi=1.0)  # log every term on val

    norm_path = rpath(cfg["normalization"])
    norm = M.load_norm_torch(norm_path)
    norm_dev = M.norm_to(norm, dev)
    train_split = ds.load_split(rpath(cfg["splits"]["train"]), norm_path)
    episodes = None
    if a.stage == "small":
        n_ep = len(train_split["episode_ids"])
        g = np.random.default_rng(stage["subset_seed"])
        episodes = set(sorted(g.choice(n_ep, size=max(1, int(round(stage["episode_fraction"] * n_ep))),
                                       replace=False).tolist()))
    tw = DeviceWindows(train_split, cfg["context"], cfg["horizon"], dev, episodes)
    n_checked = tw.check_against_dataset()
    vw = None
    if a.stage != "overfit":
        vw = DeviceWindows(ds.load_split(rpath(cfg["splits"]["val"]), norm_path), cfg["context"], cfg["horizon"], dev)
        vw.check_against_dataset()

    model = M.build_model(norm).to(dev)
    n_params = M.check_param_budget(model)
    opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"])

    ck_dir = rpath(cfg["outputs"]["checkpoints_dir"]) / run_id
    ck_dir.mkdir(parents=True, exist_ok=True)
    data_hashes = {k: sha256_file(rpath(v)) for k, v in cfg["splits"].items()}
    data_hashes["normalization"] = norm["sha256"]
    train_config = {
        "run_id": run_id, "kind": a.kind, "stage": a.stage, "stage_config": stage, "config": cfg,
        "seed": cfg["seed"], "device": device_info(dev), "precision": "fp32",
        "batch_size": cfg["batch_size"], "optimizer": cfg["optimizer"], "lr": cfg["lr"],
        "max_epochs": stage.get("max_epochs", cfg["max_epochs"]), "early_stopping": cfg["early_stopping"],
        "grad_clip_norm": cfg["grad_clip_norm"], "loss_config": loss_cfg,
        "data": {"dataset": cfg["dataset"], "splits": cfg["splits"], "normalization": cfg["normalization"],
                 "sha256": data_hashes, "n_train_windows": len(tw), "n_train_episodes": tw.n_episodes,
                 "train_episode_subset": sorted(episodes) if episodes is not None else None,
                 "n_val_windows": len(vw) if vw else None, "window_gather_checked": n_checked,
                 "test_used": False},
        "git": git_state(), "code_sha256": {f: sha256_file(rpath(f)) for f in CODE_FILES},
        "param_count": n_params, "param_breakdown": count_parameters(model),
        "started_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "command": " ".join([Path(sys.executable).name, *sys.argv]),
    }
    (ck_dir / "config.json").write_text(json.dumps(train_config, indent=1), encoding="utf-8")
    print(f"[{run_id}] params={n_params} train_windows={len(tw)} ({tw.n_episodes} ep) "
          f"val_windows={len(vw) if vw else 0} device={dev}", flush=True)

    hist, summary = [], {}
    gen = torch.Generator(device="cpu").manual_seed(cfg["seed"])
    now = lambda: _dt.datetime.now().astimezone().isoformat(timespec="seconds")  # noqa: E731

    def step(batch):
        loss, logs = M.compute_loss(model, batch, norm_dev, loss_cfg)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        if cfg["grad_clip_norm"]:
            torch.nn.utils.clip_grad_norm_(model.parameters(), cfg["grad_clip_norm"])
        opt.step()
        if not np.isfinite(logs["total"]):
            raise FloatingPointError(f"non-finite loss {logs}")
        return logs

    with TrainingMeter(dev) as meter:
        if a.stage == "overfit":
            g = np.random.default_rng(stage["batch_seed"])
            rows = torch.as_tensor(np.sort(g.choice(len(tw), size=cfg["batch_size"], replace=False)), device=dev)
            batch = tw.batch(rows)
            first = None
            for it in range(1, stage["steps"] + 1):
                logs = step(batch)
                first = first or logs
                if it == 1 or it % 25 == 0:
                    hist.append({"run_id": run_id, "kind": a.kind, "stage": a.stage, "unit": "step", "epoch": it,
                                 "lr": cfg["lr"], **{f"train_{t}": fmt(logs.get(t)) for t in TERMS},
                                 "logged_at": now()})
                    print(f"  step {it:4d} " + " ".join(f"{t}={logs[t]:.5f}" for t in TERMS if t in logs), flush=True)
            summary = {"first": first, "last": logs, "ratio_total": logs["total"] / first["total"]}
            M.save_checkpoint(ck_dir / "last.pt", model, norm, kind=a.kind, loss_config=loss_cfg,
                              train_config=train_config, optimizer=opt, epoch=stage["steps"], metrics=summary)
        else:
            max_ep = stage.get("max_epochs", cfg["max_epochs"])
            es = cfg["early_stopping"]
            best, best_ep, bad = float("inf"), None, 0
            v0 = evaluate_loss(model, vw, norm_dev, eval_cfg, loss_cfg)
            hist.append({"run_id": run_id, "kind": a.kind, "stage": a.stage, "unit": "epoch", "epoch": 0,
                         "lr": cfg["lr"], **{f"val_{t}": fmt(v0[t]) for t in TERMS},
                         "val_own_total": fmt(v0["own_total"]), "logged_at": now()})
            print(f"  ep 0 val own={v0['own_total']:.5f} recon={v0['recon']:.5f} single={v0['single']:.5f} "
                  f"multi={v0['multi']:.5f}", flush=True)
            stopped = "max_epochs"
            for ep in range(1, max_ep + 1):
                t0 = time.perf_counter()
                perm = torch.randperm(len(tw), generator=gen).to(dev)
                acc, n = {t: 0.0 for t in TERMS}, 0
                for b in range(0, len(tw), cfg["batch_size"]):
                    rows = perm[b:b + cfg["batch_size"]]
                    logs = step(tw.batch(rows))
                    for t in TERMS:
                        if t in logs:
                            acc[t] += logs[t] * len(rows)
                    n += len(rows)
                tr = {t: (acc[t] / n if t == "total" or loss_cfg[f"w_{t}"] > 0 else None) for t in TERMS}
                v = evaluate_loss(model, vw, norm_dev, eval_cfg, loss_cfg)
                dt = time.perf_counter() - t0
                improved = v["own_total"] < best - es["min_delta"]
                if improved:
                    best, best_ep, bad = v["own_total"], ep, 0
                    M.save_checkpoint(ck_dir / "best.pt", model, norm, kind=a.kind, loss_config=loss_cfg,
                                      train_config=train_config, optimizer=opt, epoch=ep,
                                      metrics={"val": v, "train": tr})
                else:
                    bad += 1
                hist.append({"run_id": run_id, "kind": a.kind, "stage": a.stage, "unit": "epoch", "epoch": ep,
                             "lr": cfg["lr"], **{f"train_{t}": fmt(tr[t]) for t in TERMS},
                             **{f"val_{t}": fmt(v[t]) for t in TERMS}, "val_own_total": fmt(v["own_total"]),
                             "best": int(improved), "epoch_time_s": f"{dt:.2f}", "logged_at": now()})
                print(f"  ep {ep:2d} {dt:5.1f}s train={tr['total']:.5f} val own={v['own_total']:.5f} "
                      f"recon={v['recon']:.5f} single={v['single']:.5f} multi={v['multi']:.5f}"
                      f"{' *' if improved else ''}", flush=True)
                write_history(cfg["outputs"]["history_csv"], run_id, hist)
                if bad >= es["patience"]:
                    stopped = f"early_stopping (patience {es['patience']})"
                    break
            M.save_checkpoint(ck_dir / "last.pt", model, norm, kind=a.kind, loss_config=loss_cfg,
                              train_config=train_config, optimizer=opt, epoch=ep, metrics={"val": v, "train": tr})
            summary = {"best_epoch": best_ep, "best_val_own_total": best, "epochs_run": ep, "stopped": stopped,
                       "val_epoch0": v0}
    write_history(cfg["outputs"]["history_csv"], run_id, hist)
    summary.update({"run_id": run_id, "kind": a.kind, "stage": a.stage, "param_count": n_params,
                    "meter": meter.result, "finished_at": now(),
                    "checkpoint_bytes": {p.name: p.stat().st_size for p in ck_dir.glob("*.pt")}})
    (ck_dir / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    rd = rpath(cfg["outputs"]["runs_dir"])
    rd.mkdir(parents=True, exist_ok=True)
    (rd / f"{run_id}.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"[{run_id}] done time={meter.result['train_time_s']:.1f}s "
          f"peak_vram={meter.result.get('peak_vram_allocated_mib', 0):.1f}MiB -> {ck_dir.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    main()
