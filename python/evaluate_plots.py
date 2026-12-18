"""P3-T1 figures (matplotlib only; no torch in this process).

    python python/evaluate_plots.py curves  --runs p3t1_B_full_s0 p3t1_C_full_s0 --out results/figures/p3t1_full_curves.png
    python python/evaluate_plots.py horizon --runs baseline_hold p3t1_B_full_s0 p3t1_C_full_s0 --split val \
        --out results/figures/p3t1_val_horizon.png
Inputs: results/training_history.csv (curves), results/metrics.csv (horizon). The figure's input files and
command are printed and written next to the PNG as <name>.json.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
COLORS = ["#4E79A7", "#E15759", "#59A14F", "#F28E2B", "#76B7B2", "#B07AA1"]


def read(p):
    with open(ROOT / p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fnum(v):
    return float(v) if v not in ("", None) else None


def curves(runs, out):
    rows = read("results/training_history.csv")
    terms = [("own_total", "own objective"), ("single", "single-step"), ("multi", "multi-step (h=8)")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
    for ci, run in enumerate(runs):
        rr = [r for r in rows if r["run_id"] == run and r["unit"] == "epoch"]
        ep = [int(r["epoch"]) for r in rr]
        col = COLORS[ci % len(COLORS)]
        for ax, (t, label) in zip(axes, terms):
            v = [fnum(r[f"val_{t}"]) for r in rr]
            ax.plot(ep, v, "-", color=col, label=f"{run} val")
            key = "train_total" if t == "own_total" else f"train_{t}"
            tv = [(e, fnum(r[key])) for e, r in zip(ep, rr) if fnum(r.get(key))]
            if tv:
                ax.plot([e for e, _ in tv], [x for _, x in tv], "--", color=col, alpha=0.7, label=f"{run} train")
            best = [int(r["epoch"]) for r in rr if r["best"] == "1"]
            if best and t == "own_total":
                ax.axvline(best[-1], color=col, lw=0.8, ls=":")
            ax.set_title(label)
            ax.set_xlabel("epoch")
            ax.set_yscale("log")
            ax.grid(alpha=0.3)
    axes[0].set_ylabel("loss (normalized space)")
    axes[0].legend(fontsize=7)
    fig.tight_layout()
    return fig, ["results/training_history.csv"]


def horizon(runs, split, out):
    rows = [r for r in read("results/metrics.csv") if r["split"] == split]
    mets = [("root_pos_err_m_mean", "root position error (m)"), ("yaw_err_deg_mean", "yaw error (deg)"),
            ("muscle_mae_active_mean", "muscle MAE (active)"), ("pelvis_rot_err_deg_mean", "pelvis rot error (deg)"),
            ("chair_bal_acc", "chair balanced acc")]
    fig, axes = plt.subplots(1, len(mets), figsize=(17, 3.6))
    for ci, run in enumerate(runs):
        rr = sorted([r for r in rows if r["run_id"] == run], key=lambda r: int(r["horizon_frames"]))
        if not rr:
            sys.exit(f"no {split} rows for {run}")
        h = [int(r["horizon_frames"]) for r in rr]
        for ax, (m, label) in zip(axes, mets):
            ax.plot(h, [fnum(r[m]) for r in rr], "o-", color=COLORS[ci % len(COLORS)], label=run)
            ax.set_xscale("log")
            ax.set_xticks(h, [str(x) for x in h])
            ax.set_title(label, fontsize=10)
            ax.set_xlabel("horizon (frames, 30 Hz)")
            ax.grid(alpha=0.3)
    axes[0].legend(fontsize=7)
    fig.suptitle(f"autoregressive rollout from 8 GT context frames, {split} split (protocol p3e1-v1)", fontsize=10)
    fig.tight_layout()
    return fig, ["results/metrics.csv"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["curves", "horizon"])
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--split", default="val")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    fig, inputs = curves(a.runs, a.out) if a.cmd == "curves" else horizon(a.runs, a.split, a.out)
    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=130)
    meta = {"figure": a.out, "script": "python/evaluate_plots.py", "argv": sys.argv[1:], "inputs": inputs}
    out.with_suffix(".json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print("->", a.out)


if __name__ == "__main__":
    main()
