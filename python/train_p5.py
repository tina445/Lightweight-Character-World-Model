"""P5-T1 training of models A / B / C (python/model_p5.py, python/rollout_p5.py) under identical conditions.

    conda run -n lcwm python python/train_p5.py --kind A --stage overfit
    conda run -n lcwm python python/train_p5.py --kind B --stage full

Same data, windows, seed, batch, optimizer and stopping rule as P3 (python/configs/train_p5_base.json): train/val
NPZ only (test is never opened), WindowDataset(context 8, horizon 8) windows gathered on the device (train.DeviceWindows,
checked against the dataset), Adam 1e-3, FP32, max 50 epochs, early stopping patience 8 on the model's OWN val
objective = sample-weighted mean over all val windows of the total that model_p5.compute_loss returns with the
model's own loss config (w_delta = 1 for every kind, no tuning). The best checkpoint is the minimum of that value.
Per-term val logs (recon/single/multi and the delta terms) come from a second, all-terms config and are for
inspection only: totals of different kinds have different objectives and are never used to rank models.

Outputs (P3 files are never touched; an existing run directory with a checkpoint is refused unless --overwrite):
  checkpoints/<run_id>/config.json|best.pt|last.pt|summary.json   (model_p5 format lcwm-ckpt-p5-1)
  results/p5/history/<run_id>.csv                                   per-run history (outputs.history_csv pattern):
                                                                    parallel runs never write a shared CSV
  results/p5/training_history_p5.csv                                written ONLY by `--merge-history` (single process,
                                                                    keeps existing rows, replaces rows per run_id)
  results/p5/train_runs/<run_id>.json
"""
import argparse
import importlib
import datetime as _dt
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import train as T  # noqa: E402  (PATH fix before numpy; DeviceWindows, git_state, set_seed, sha256_file)
import numpy as np  # noqa: E402
import torch  # noqa: E402

import dataset as ds  # noqa: E402
from evaluate_efficiency import TrainingMeter, count_parameters, device_info  # noqa: E402
from evaluate_p5_adapters import P5_API, p5_modules  # noqa: E402

ROOT = HERE.parent
TERMS = ["total", "recon", "single", "multi", "single/delta_pos", "single/delta_yaw", "multi/delta_pos",
         "multi/delta_yaw"]
COL = {t: t.replace("/", "_") for t in TERMS}
HIST_FIELDS = (["run_id", "kind", "stage", "unit", "epoch", "lr"] + [f"train_{COL[t]}" for t in TERMS]
               + [f"val_{COL[t]}" for t in TERMS] + ["val_own_total", "best", "epoch_time_s", "logged_at"])
CODE_FILES = ["python/train_p5.py", "python/train.py", "python/model_p5.py", "python/rollout_p5.py", "python/model.py",
              "python/dataset.py", "python/evaluate_efficiency.py", "python/evaluate_p5_adapters.py"]


def rpath(p):
    return T.rpath(p)


def now():
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def fmt(v):
    return "" if v is None else (f"{v:.6g}" if isinstance(v, float) else v)


def all_terms_cfg(own):
    """Config that computes every term (logging only). A has no autoencoder: model_p5 forces recon to 0 for A."""
    return dict(own, w_recon=1.0, w_single=1.0, w_multi=1.0)


def own_from_terms(logs, own):
    """Own objective rebuilt from the all-terms logs (model_p5.compute_loss formula)."""
    v = 0.0
    if own["kind"] != "A" and own["w_recon"] > 0:
        v += own["w_recon"] * logs["recon"]
    if own["w_single"] > 0:
        v += own["w_single"] * (logs["single"] + own["w_delta"] * (logs["single/delta_pos"] + logs["single/delta_yaw"]))
    if own["w_multi"] > 0:
        v += own["w_multi"] * (logs["multi"] + own["w_delta"] * (logs["multi/delta_pos"] + logs["multi/delta_yaw"]))
    return v


@torch.no_grad()
def evaluate_val(loss_fn, model, windows, norm_dev, own_cfg, batch=512, check_own=False):
    """Sample-weighted val means: own total (own config) and every term (all-terms config)."""
    model.eval()
    allc = all_terms_cfg(own_cfg)
    acc, own, n = {}, 0.0, 0
    for b in range(0, len(windows), batch):
        rows = torch.arange(b, min(b + batch, len(windows)), device=windows.s.device)
        bt = windows.batch(rows)
        _, logs = loss_fn(model, bt, norm_dev, allc)
        _, own_logs = loss_fn(model, bt, norm_dev, own_cfg)
        for k, v in logs.items():
            acc[k] = acc.get(k, 0.0) + v * len(rows)
        own += own_logs["total"] * len(rows)
        n += len(rows)
    model.train()
    out = {k: v / n for k, v in acc.items()}
    out["all_terms_total"] = out.pop("total")
    out["own_total"] = own / n
    if check_own:
        out["own_from_terms"] = own_from_terms(out, own_cfg)
    return out


def train_terms(logs):
    return {t: logs.get(t) for t in TERMS}


def main(argv=None):
    ap = argparse.ArgumentParser(description="P5-T1 A/B/C training")
    ap.add_argument("--config", default="python/configs/train_p5_base.json")
    ap.add_argument("--kind", choices=["A", "B", "C"])
    ap.add_argument("--stage", choices=["overfit", "small", "full"])
    ap.add_argument("--merge-history", nargs="*", metavar="RUN_ID",
                    help="merge per-run history CSVs (given run ids, or all) into outputs.merged_history_csv and exit")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--max-epochs", type=int, default=None, help="override (tests only; recorded in config.json)")
    ap.add_argument("--overwrite", action="store_true")
    a = ap.parse_args(argv)

    cfg = json.loads(rpath(a.config).read_text(encoding="utf-8"))
    if a.merge_history is not None:
        return merge_history(cfg, a.merge_history)
    if not a.kind or not a.stage:
        ap.error("--kind and --stage are required for training")
    M5, _R5 = p5_modules()
    cfg["_config_path"] = a.config
    if a.seed is not None:
        cfg["seed"] = a.seed
    stage = dict(cfg["stages"][a.stage])
    if a.max_epochs is not None:
        stage["max_epochs"] = a.max_epochs
        stage["_override"] = f"--max-epochs {a.max_epochs}"
    run_id = a.run_id or f"{cfg['run_prefix']}_{a.kind}_{a.stage}_s{cfg['seed']}"
    ck_dir = rpath(cfg["outputs"]["checkpoints_dir"]) / run_id
    if ck_dir.exists() and any(ck_dir.glob("*.pt")) and not a.overwrite:
        raise SystemExit(f"{ck_dir} already has checkpoints: refusing to re-run (pass --overwrite deliberately)")
    dev = torch.device(a.device)
    T.set_seed(cfg["seed"])

    # Optional explicit-experiment hooks (absent in train_p5_base.json -> default path unchanged):
    #   "loss_override": {"module", "loss_config", "loss"}  alternative loss (e.g. model-dev P5-M3)
    #   "param_limit": int                                   capacity experiments only (P5-T2, max 1,100,000)
    lspec = cfg.get("loss_override")
    lmod = importlib.import_module(lspec["module"]) if lspec else M5
    loss_fn = getattr(lmod, (lspec or {}).get("loss", P5_API["loss"]))
    loss_cfg = getattr(lmod, (lspec or {}).get("loss_config", P5_API["loss_config"]))(a.kind)
    loss_cfg.update(cfg.get("loss_overrides", {}))
    loss_cfg["context"], loss_cfg["horizon"] = cfg["context"], cfg["horizon"]

    norm_path = rpath(cfg["normalization"])
    norm = M5.load_norm_torch(norm_path)
    norm_dev = M5.norm_to(norm, dev)
    train_split = ds.load_split(rpath(cfg["splits"]["train"]), norm_path)
    episodes = None
    if a.stage == "small":
        n_ep = len(train_split["episode_ids"])
        g = np.random.default_rng(stage["subset_seed"])
        episodes = set(sorted(g.choice(n_ep, size=max(1, int(round(stage["episode_fraction"] * n_ep))),
                                       replace=False).tolist()))
    tw = T.DeviceWindows(train_split, cfg["context"], cfg["horizon"], dev, episodes)
    n_checked = tw.check_against_dataset()
    vw = None
    if a.stage != "overfit":
        val_split = ds.load_split(rpath(cfg["splits"]["val"]), norm_path)
        vw = T.DeviceWindows(val_split, cfg["context"], cfg["horizon"], dev)
        vw.check_against_dataset()

    #   "env_mode": "focus21" + "layouts": <json>   P5-T3 only: model_p5_focus.FocusC, packed static layout per episode
    #   (5 anchor + 16 ranges recomputed each step from predicted pos/yaw). Absent -> default 5-channel path.
    emode = cfg.get("env_mode")
    if emode not in (None, "focus21"):
        raise SystemExit(f"unknown env_mode {emode}")
    mconf = cfg.get("model_overrides", {}).get(a.kind)
    if emode == "focus21":
        import model_p5_focus as MF
        if a.kind != "C":
            raise SystemExit("env_mode focus21 is C only")
        layouts = json.loads(rpath(cfg["layouts"]).read_text(encoding="utf-8"))
        tw.c = MF.split_env(train_split, layouts).to(dev)
        if vw is not None:
            vw.c = MF.split_env(val_split, layouts).to(dev)
        model = MF.build_model(a.kind, norm, {**M5.default_config(a.kind), **(mconf or {})}).to(dev)
        CODE_FILES.append("python/model_p5_focus.py")
    else:
        model = getattr(M5, P5_API["build"])(a.kind, norm, mconf).to(dev)
    plimit = cfg.get("param_limit")
    if plimit is not None and plimit > 1_100_000:
        raise SystemExit("param_limit above 1,100,000 is not allowed (P5-T2)")
    n_params = getattr(M5, P5_API["budget"])(model, plimit) if plimit else getattr(M5, P5_API["budget"])(model)
    over_default = n_params > M5.PARAM_LIMIT
    opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"])
    save = getattr(M5, P5_API["save"])

    ck_dir.mkdir(parents=True, exist_ok=True)
    data_hashes = {k: T.sha256_file(rpath(v)) for k, v in cfg["splits"].items()}
    data_hashes["normalization"] = norm["sha256"]
    train_config = {
        "run_id": run_id, "kind": a.kind, "stage": a.stage, "stage_config": stage, "config": cfg,
        "seed": cfg["seed"], "device": device_info(dev), "precision": "fp32", "batch_size": cfg["batch_size"],
        "optimizer": cfg["optimizer"], "lr": cfg["lr"], "max_epochs": stage.get("max_epochs", cfg["max_epochs"]),
        "early_stopping": cfg["early_stopping"], "grad_clip_norm": cfg["grad_clip_norm"], "loss_config": loss_cfg,
        "model_config": model.config,
        "data": {"dataset": cfg["dataset"], "splits": cfg["splits"], "normalization": cfg["normalization"],
                 "sha256": data_hashes, "n_train_windows": len(tw), "n_train_episodes": tw.n_episodes,
                 "train_episode_subset": sorted(episodes) if episodes is not None else None,
                 "n_val_windows": len(vw) if vw else None, "window_gather_checked": n_checked, "test_used": False},
        "git": T.git_state(), "code_sha256": {f: T.sha256_file(rpath(f)) for f in CODE_FILES},
        "param_count": n_params, "param_breakdown": count_parameters(model), "started_at": now(),
        "param_limit": plimit or M5.PARAM_LIMIT, "exceeds_default_500k": over_default, "loss_override": lspec,
        "env_mode": emode or "anchor5", "env_dim": int(tw.c.shape[1]),
        "command": " ".join([Path(sys.executable).name, *sys.argv]),
    }
    (ck_dir / "config.json").write_text(json.dumps(train_config, indent=1), encoding="utf-8")
    print(f"[{run_id}] params={n_params} train_windows={len(tw)} ({tw.n_episodes} ep) "
          f"val_windows={len(vw) if vw else 0} device={dev}{' [>500k param_limit=' + str(plimit) + ']' if over_default else ''} loss={ {k: loss_cfg[k] for k in ('w_recon', 'w_single', 'w_multi', 'w_delta')} }",
          flush=True)

    hist, summary = [], {}
    gen = torch.Generator(device="cpu").manual_seed(cfg["seed"])
    hist_csv = cfg["outputs"]["history_csv"].format(run_id=run_id)
    train_config["history_csv"] = hist_csv
    (ck_dir / "config.json").write_text(json.dumps(train_config, indent=1), encoding="utf-8")

    def step(batch):
        loss, logs = loss_fn(model, batch, norm_dev, loss_cfg)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        if cfg["grad_clip_norm"]:
            torch.nn.utils.clip_grad_norm_(model.parameters(), cfg["grad_clip_norm"])
        opt.step()
        if not np.isfinite(logs["total"]):
            raise FloatingPointError(f"non-finite loss {logs}")
        return logs

    def hrow(unit, ep, tr=None, v=None, **kw):
        r = {"run_id": run_id, "kind": a.kind, "stage": a.stage, "unit": unit, "epoch": ep, "lr": cfg["lr"],
             "logged_at": now(), **kw}
        r.update({f"train_{COL[t]}": fmt((tr or {}).get(t)) for t in TERMS})
        if v is not None:
            r.update({f"val_{COL[t]}": fmt(v.get("all_terms_total" if t == "total" else t)) for t in TERMS})
            r["val_own_total"] = fmt(v["own_total"])
        return r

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
                    hist.append(hrow("step", it, train_terms(logs)))
                    print(f"  step {it:4d} " + " ".join(f"{t}={logs[t]:.5f}" for t in TERMS if t in logs), flush=True)
            summary = {"first": first, "last": logs, "ratio_total": logs["total"] / first["total"]}
            save(ck_dir / "last.pt", model, norm, kind=a.kind, loss_config=loss_cfg, train_config=train_config,
                 optimizer=opt, epoch=stage["steps"], metrics=summary)
        else:
            max_ep = stage.get("max_epochs", cfg["max_epochs"])
            es = cfg["early_stopping"]
            best, best_ep, bad = float("inf"), None, 0
            v0 = evaluate_val(loss_fn, model, vw, norm_dev, loss_cfg, check_own=not lspec)
            hist.append(hrow("epoch", 0, None, v0))
            print(f"  ep 0 val own={v0['own_total']:.5f}" + (f" (rebuilt from terms {v0['own_from_terms']:.5f})" if "own_from_terms" in v0 else ""), flush=True)
            stopped, ep, tr, v = "max_epochs", 0, None, v0
            for ep in range(1, max_ep + 1):
                t0 = time.perf_counter()
                perm = torch.randperm(len(tw), generator=gen).to(dev)
                acc, n = {}, 0
                for b in range(0, len(tw), cfg["batch_size"]):
                    rows = perm[b:b + cfg["batch_size"]]
                    logs = step(tw.batch(rows))
                    for k in TERMS:
                        if k in logs:
                            acc[k] = acc.get(k, 0.0) + logs[k] * len(rows)
                    n += len(rows)
                tr = {k: x / n for k, x in acc.items()}
                v = evaluate_val(loss_fn, model, vw, norm_dev, loss_cfg)
                dt = time.perf_counter() - t0
                improved = v["own_total"] < best - es["min_delta"]
                if improved:
                    best, best_ep, bad = v["own_total"], ep, 0
                    save(ck_dir / "best.pt", model, norm, kind=a.kind, loss_config=loss_cfg, train_config=train_config,
                         optimizer=opt, epoch=ep, metrics={"val": v, "train": tr})
                else:
                    bad += 1
                hist.append(hrow("epoch", ep, tr, v, best=int(improved), epoch_time_s=f"{dt:.2f}"))
                print(f"  ep {ep:2d} {dt:5.1f}s train={tr['total']:.5f} val own={v['own_total']:.5f} "
                      f"single={v.get('single', float('nan')):.5f} multi={v.get('multi', float('nan')):.5f} "
                      f"dpos={v.get('single/delta_pos', float('nan')):.4f} dyaw={v.get('single/delta_yaw', float('nan')):.4f}"
                      f"{' *' if improved else ''}", flush=True)
                write_history(hist_csv, run_id, hist)
                if bad >= es["patience"]:
                    stopped = f"early_stopping (patience {es['patience']})"
                    break
            save(ck_dir / "last.pt", model, norm, kind=a.kind, loss_config=loss_cfg, train_config=train_config,
                 optimizer=opt, epoch=ep, metrics={"val": v, "train": tr})
            summary = {"best_epoch": best_ep, "best_val_own_total": best, "epochs_run": ep, "stopped": stopped,
                       "val_epoch0": v0, "own_objective": "sample-weighted mean of model_p5.compute_loss total, own config"}
    write_history(hist_csv, run_id, hist)
    summary.update({"run_id": run_id, "kind": a.kind, "stage": a.stage, "param_count": n_params,
                    "meter": meter.result, "finished_at": now(),
                    "checkpoint_bytes": {p.name: p.stat().st_size for p in ck_dir.glob("*.pt")}})
    (ck_dir / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    rd = rpath(cfg["outputs"]["runs_dir"])
    rd.mkdir(parents=True, exist_ok=True)
    (rd / f"{run_id}.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"[{run_id}] done time={meter.result['train_time_s']:.1f}s "
          f"peak_vram={meter.result.get('peak_vram_allocated_mib', 0):.1f}MiB -> {ck_dir}", flush=True)
    return summary


def merge_history(cfg, run_ids):
    """Single-process merge of per-run histories into the shared CSV; rows of other run ids are kept."""
    import csv
    pattern = cfg["outputs"]["history_csv"]
    hdir = rpath(pattern.format(run_id="X")).parent
    files = sorted(hdir.glob("*.csv")) if not run_ids else [rpath(pattern.format(run_id=r)) for r in run_ids]
    new = {}
    for f in files:
        with open(f, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        ids = {r["run_id"] for r in rows}
        if len(ids) != 1 or Path(f).stem not in ids:
            raise SystemExit(f"{f}: expected rows of run_id {Path(f).stem} only, got {sorted(ids)}")
        new[Path(f).stem] = rows
    out = rpath(cfg["outputs"]["merged_history_csv"])
    old = []
    if out.exists():
        with open(out, newline="", encoding="utf-8") as fh:
            old = [r for r in csv.DictReader(fh) if r["run_id"] not in new]
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=HIST_FIELDS)
        wr.writeheader()
        for r in old + [r for k in new for r in new[k]]:
            wr.writerow({k: r.get(k, "") for k in HIST_FIELDS})
    with open(out, newline="", encoding="utf-8") as fh:
        back = list(csv.DictReader(fh))
    for k, rows in new.items():
        got = [r for r in back if r["run_id"] == k]
        if got != [{f: r.get(f, "") for f in HIST_FIELDS} for r in rows]:
            raise SystemExit(f"merge check failed for {k}")
    print(f"merged {len(new)} run(s) {sorted(new)} + kept {len(old)} row(s) -> {out} (verified)")
    return {"merged": sorted(new), "kept_rows": len(old), "path": str(out)}


def write_history(path, run_id, rows):
    import csv
    path = rpath(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    old = []
    if path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            old = [r for r in csv.DictReader(f) if r.get("run_id") != run_id]
    with open(path, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=HIST_FIELDS)
        wr.writeheader()
        for r in old + rows:
            wr.writerow({k: r.get(k, "") for k in HIST_FIELDS})


if __name__ == "__main__":
    main()
