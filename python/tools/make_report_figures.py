#!/usr/bin/env python3
"""Generate IEEE-formatted report figures (PNG 300 dpi + PDF) from confirmed result files.

Usage (from repository root, CPU only):
  C:/Users/user/miniforge3/envs/lcwm/python.exe python/tools/make_report_figures.py
  C:/Users/user/miniforge3/envs/lcwm/python.exe python/tools/make_report_figures.py --out results/figures/report --only fig01_learning_curves fig02_horizon_errors
  C:/Users/user/miniforge3/envs/lcwm/python.exe python/tools/make_report_figures.py --config path/to/custom_runs.json

Design constraints (P6-F1):
- Reads numeric values strictly from existing CSV/JSON files under results/; never computes model predictions, never uses GPU, never opens test split by default.
- Sized for IEEE single-column (3.5 in) and double-column (7.16 in) layouts, 8-9 pt fonts.
- Distinguishable in monochrome/grayscale print via distinct linestyles, markers, hatches, and luminance-varied colorblind-safe colors.
- Extensible: add new run_ids (e.g., P5-T3) in DEFAULT_SPEC or via --config JSON and re-run.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

# Force single-threaded CPU and headless Agg backend before importing matplotlib.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import matplotlib
matplotlib.use("Agg")
import matplotlib.image
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter, LogLocator, NullFormatter


IEEE_SINGLE_W = 3.50   # inches
IEEE_DOUBLE_W = 7.16   # inches
FS_ANNOT = 8.0         # minimum in-figure text size (pt); IEEE spec for this report is 8-9 pt
KST = timezone(timedelta(hours=9))

# Luminance-varied, colorblind-safe palette (Okabe-Ito / print-friendly) paired with
# distinct linestyles, markers, and hatches for grayscale readability.
PALETTE = {
    "black": "#111111",
    "blue": "#0072B2",
    "vermilion": "#D55E00",
    "green": "#009E73",
    "purple": "#7A378B",
    "amber": "#C98A00",
    "sky": "#3B9ED8",
    "gray": "#6E6E6E",
}

STYLE_CYCLE = [
    {"color": PALETTE["black"],     "ls": "-",              "marker": "o", "hatch": ""},
    {"color": PALETTE["blue"],      "ls": "--",             "marker": "s", "hatch": "//"},
    {"color": PALETTE["vermilion"], "ls": "-.",             "marker": "^", "hatch": "\\\\"},
    {"color": PALETTE["green"],     "ls": ":",              "marker": "D", "hatch": "xx"},
    {"color": PALETTE["purple"],    "ls": (0, (4, 1, 1, 1)),"marker": "v", "hatch": ".."},
    {"color": PALETTE["amber"],     "ls": (0, (2, 1)),      "marker": "P", "hatch": "--"},
    {"color": PALETTE["gray"],      "ls": (0, (5, 2)),      "marker": "X", "hatch": "++"},
    {"color": PALETTE["sky"],       "ls": (0, (1, 1)),      "marker": "*", "hatch": "oo"},
]

# Declarative specification of confirmed runs per figure.
# To include future runs (e.g., P5-T3 e5/e21), add entries to the relevant list or pass --config.
DEFAULT_SPEC: dict[str, Any] = {
    "fig01_learning_curves": {
        "width_in": IEEE_DOUBLE_W,
        "height_in": 2.45,
        "panels": [
            {
                "title": "(a) Phase 3 (B vs. C)",
                "ylabel": "Validation Loss (own)",
                "runs": [
                    {"run_id": "p3t1_B_full_s0", "label": "P3-B (Latent)", "csv": "results/training_history.csv",
                     "color": PALETTE["vermilion"], "ls": "--", "marker": "s"},
                    {"run_id": "p3t1_C_full_s0", "label": "P3-C (Multi h=8)", "csv": "results/training_history.csv",
                     "color": PALETTE["blue"], "ls": "-", "marker": "o"},
                ],
            },
            {
                "title": "(b) Phase 5-1 (A / B / C)",
                "ylabel": "",
                "runs": [
                    {"run_id": "p5t1_A_full_s0", "label": "P5-A (Direct)", "csv": "results/p5/training_history_p5.csv",
                     "color": PALETTE["purple"], "ls": "-.", "marker": "^"},
                    {"run_id": "p5t1_B_full_s0", "label": "P5-B (Latent)", "csv": "results/p5/training_history_p5.csv",
                     "color": PALETTE["vermilion"], "ls": "--", "marker": "s"},
                    {"run_id": "p5t1_C_full_s0", "label": "P5-C (Multi h=8)", "csv": "results/p5/training_history_p5.csv",
                     "color": PALETTE["blue"], "ls": "-", "marker": "o"},
                ],
            },
            {
                "title": "(c) Phase 5-2 (C Variants)",
                "ylabel": "",
                "runs": [
                    {"run_id": "p5t1_C_full_s0",          "label": "H128 h=8 (Base)", "csv": "results/p5/training_history_p5.csv",
                     "color": PALETTE["gray"],      "ls": ":",               "marker": "o"},
                    {"run_id": "p5cap_C_H256_full_s0",    "label": "H256",            "csv": "results/p5cap/training_history_p5cap.csv",
                     "color": PALETTE["sky"],       "ls": "--",              "marker": "s"},
                    {"run_id": "p5cap_C_H384_full_s0",    "label": "H384",            "csv": "results/p5cap/training_history_p5cap.csv",
                     "color": PALETTE["purple"],    "ls": "-.",              "marker": "^"},
                    {"run_id": "p5cap_C_H512_full_s0",    "label": "H512",            "csv": "results/p5cap/training_history_p5cap.csv",
                     "color": PALETTE["amber"],     "ls": (0, (3, 1, 1, 1)), "marker": "v"},
                    {"run_id": "p5cap_C_H128sitw_full_s0","label": "H128 sit-w",      "csv": "results/p5cap/training_history_p5cap.csv",
                     "color": PALETTE["vermilion"], "ls": (0, (2, 1)),       "marker": "P"},
                    {"run_id": "p5cap_C_H128h16_full_s0", "label": "H128 h=16 (Sel.)","csv": "results/p5cap/training_history_p5cap.csv",
                     "color": PALETTE["black"],     "ls": "-",               "marker": "D", "lw": 1.6},
                ],
            },
        ],
    },
    "fig02_horizon_errors": {
        "width_in": IEEE_DOUBLE_W,
        "height_in": 2.65,
        "split": "val",
        "horizons": [1, 15, 30, 60, 120],
        "runs": [
            {"run_id": "baseline_hold",           "label": "Hold Baseline",    "csv": "results/p5/metrics_p5.csv",
             "color": PALETTE["gray"],      "ls": ":",               "marker": "x"},
            {"run_id": "p3t1_B_full_s0",          "label": "P3-B (Latent)",    "csv": "results/p5/metrics_p5.csv",
             "color": PALETTE["vermilion"], "ls": "--",              "marker": "s"},
            {"run_id": "p3t1_C_full_s0",          "label": "P3-C (Multi h=8)", "csv": "results/p5/metrics_p5.csv",
             "color": PALETTE["amber"],     "ls": "-.",              "marker": "^"},
            {"run_id": "p5t1_A_full_s0",          "label": "P5-A (Direct)",    "csv": "results/p5/metrics_p5.csv",
             "color": PALETTE["purple"],    "ls": (0, (3, 1, 1, 1)), "marker": "v"},
            {"run_id": "p5t1_B_full_s0",          "label": "P5-B (Latent)",    "csv": "results/p5/metrics_p5.csv",
             "color": PALETTE["sky"],       "ls": (0, (2, 1)),       "marker": "P"},
            {"run_id": "p5t1_C_full_s0",          "label": "P5-C (H128 h=8)",  "csv": "results/p5/metrics_p5.csv",
             "color": PALETTE["blue"],      "ls": "--",              "marker": "o"},
            {"run_id": "p5cap_C_H128h16_full_s0", "label": "P5-C H128h16 (Sel.)", "csv": "results/p5cap/metrics_p5cap.csv",
             "color": PALETTE["black"],     "ls": "-",               "marker": "D", "lw": 1.7},
        ],
    },
    "fig03_branch_reactivity": {
        "width_in": IEEE_DOUBLE_W,
        "height_in": 2.65,
        "runs": [
            {"run_id": "p3t1_B_full_s0",          "label": "P3-B",        "csv": "results/p5/p5_val_summary.csv"},
            {"run_id": "p3t1_C_full_s0",          "label": "P3-C",        "csv": "results/p5/p5_val_summary.csv"},
            {"run_id": "p5t1_A_full_s0",          "label": "P5-A",        "csv": "results/p5/p5_val_summary.csv"},
            {"run_id": "p5t1_B_full_s0",          "label": "P5-B",        "csv": "results/p5/p5_val_summary.csv"},
            {"run_id": "p5t1_C_full_s0",          "label": "P5-C\n(h=8)", "csv": "results/p5/p5_val_summary.csv"},
            {"run_id": "p5cap_C_H128h16_full_s0", "label": "H128h16\n(Sel.)", "csv": "results/p5cap/p5cap_val_summary.csv", "highlight": True},
        ],
    },
    "fig04_capacity_scaling": {
        "width_in": IEEE_DOUBLE_W,
        "height_in": 2.65,
        "param_budget_k": 500.0,
        "runs": [
            {"run_id": "p5t1_A_full_s0",          "label": "P5-A",          "csv": "results/p5/p5_val_summary.csv",
             "group": "direct",  "color": PALETTE["purple"],    "marker": "^", "offset": (4, 5)},
            {"run_id": "p5t1_C_full_s0",          "label": "H128 (h=8)",    "csv": "results/p5cap/p5cap_val_summary.csv",
             "group": "width",   "color": PALETTE["blue"],      "marker": "o", "offset": (4, 4)},
            {"run_id": "p5cap_C_H256_full_s0",    "label": "H256",          "csv": "results/p5cap/p5cap_val_summary.csv",
             "group": "width",   "color": PALETTE["blue"],      "marker": "s", "offset": (4, -10)},
            {"run_id": "p5cap_C_H384_full_s0",    "label": "H384",          "csv": "results/p5cap/p5cap_val_summary.csv",
             "group": "width",   "color": PALETTE["blue"],      "marker": "s", "offset": (4, 4)},
            {"run_id": "p5cap_C_H512_full_s0",    "label": "H512",          "csv": "results/p5cap/p5cap_val_summary.csv",
             "group": "width",   "color": PALETTE["blue"],      "marker": "s", "offset": (-26, 5)},
            {"run_id": "p5cap_C_H128sitw_full_s0","label": "H128 sit-w",    "csv": "results/p5cap/p5cap_val_summary.csv",
             "group": "variant", "color": PALETTE["vermilion"], "marker": "P", "offset": (4, 4)},
            {"run_id": "p5cap_C_H128h16_full_s0", "label": "H128 h=16 (Sel.)", "csv": "results/p5cap/p5cap_val_summary.csv",
             "group": "selected","color": PALETTE["black"],     "marker": "D", "offset": (5, -10)},
        ],
    },
    "fig05_long_sit_stability": {
        "width_in": IEEE_DOUBLE_W,
        "height_in": 2.55,
        "long_csv": "results/p5cap/long_analysis/long_analysis_compare.csv",
        "idle_csv": "results/p5cap/idle_probe/idle_probe_summary.csv",
        "runs": [
            {"run_id": "p5t1_C_full_s0",          "label": "H128\n(h=8)"},
            {"run_id": "p5cap_C_H256_full_s0",    "label": "H256"},
            {"run_id": "p5cap_C_H384_full_s0",    "label": "H384"},
            {"run_id": "p5cap_C_H512_full_s0",    "label": "H512"},
            {"run_id": "p5cap_C_H128h16_full_s0", "label": "H128h16\n(Sel.)", "highlight": True},
            {"run_id": "p5cap_C_H128sitw_full_s0","label": "H128\nsit-w"},
        ],
    },
    "fig06_idle_drift": {
        "width_in": IEEE_SINGLE_W,
        "height_in": 2.65,
        "idle_csv": "results/p5cap/idle_probe/idle_probe_summary.csv",
        "runs": [
            {"run_id": "p5t1_C_full_s0",          "label": "H128\n(h=8)"},
            {"run_id": "p5cap_C_H256_full_s0",    "label": "H256"},
            {"run_id": "p5cap_C_H384_full_s0",    "label": "H384"},
            {"run_id": "p5cap_C_H512_full_s0",    "label": "H512"},
            {"run_id": "p5cap_C_H128h16_full_s0", "label": "H128h16\n(Sel.)", "highlight": True},
            {"run_id": "p5cap_C_H128sitw_full_s0","label": "H128\nsit-w"},
        ],
    },
    "fig07_efficiency_latency": {
        "width_in": IEEE_DOUBLE_W,
        "height_in": 2.75,
        "runs": [
            {"run_id": "p3t1_B_full_s0",          "label": "P3-B",        "json": "results/p5/runs/p3t1_B_full_s0.json"},
            {"run_id": "p3t1_C_full_s0",          "label": "P3-C",        "json": "results/p5/runs/p3t1_C_full_s0.json"},
            {"run_id": "p5t1_A_full_s0",          "label": "P5-A",        "json": "results/p5/runs/p5t1_A_full_s0.json"},
            {"run_id": "p5t1_B_full_s0",          "label": "P5-B",        "json": "results/p5/runs/p5t1_B_full_s0.json"},
            {"run_id": "p5t1_C_full_s0",          "label": "P5-C\n(h=8)", "json": "results/p5cap/runs/p5t1_C_full_s0.json"},
            {"run_id": "p5cap_C_H256_full_s0",    "label": "H256",        "json": "results/p5cap/runs/p5cap_C_H256_full_s0.json"},
            {"run_id": "p5cap_C_H384_full_s0",    "label": "H384",        "json": "results/p5cap/runs/p5cap_C_H384_full_s0.json"},
            {"run_id": "p5cap_C_H512_full_s0",    "label": "H512",        "json": "results/p5cap/runs/p5cap_C_H512_full_s0.json"},
            {"run_id": "p5cap_C_H128h16_full_s0", "label": "H128h16\n(Sel.)", "json": "results/p5cap/runs/p5cap_C_H128h16_full_s0.json", "highlight": True},
            {"run_id": "p5cap_C_H128sitw_full_s0","label": "H128\nsit-w", "json": "results/p5cap/runs/p5cap_C_H128sitw_full_s0.json"},
        ],
    },
}


def setup_ieee_rcparams() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 8.0,
        "axes.titlesize": 8.5,
        "axes.labelsize": 8.5,
        "xtick.labelsize": 8.0,
        "ytick.labelsize": 8.0,
        "legend.fontsize": 8.0,
        "axes.linewidth": 0.7,
        "grid.linewidth": 0.45,
        "grid.alpha": 0.45,
        "grid.linestyle": ":",
        "lines.linewidth": 1.2,
        "lines.markersize": 3.8,
        "patch.linewidth": 0.65,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.major.width": 0.65,
        "ytick.major.width": 0.65,
        "savefig.dpi": 300,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def normalize_ls(ls: Any) -> Any:
    if isinstance(ls, list) and len(ls) == 2 and isinstance(ls[1], list):
        return (ls[0], tuple(ls[1]))
    return ls


def get_style(entry: dict[str, Any], idx: int) -> dict[str, Any]:
    base = dict(STYLE_CYCLE[idx % len(STYLE_CYCLE)])
    for k in ("color", "ls", "marker", "hatch", "lw"):
        if k in entry:
            base[k] = entry[k]
    base["ls"] = normalize_ls(base["ls"])
    return base


def save_fig(fig: plt.Figure, out_dir: Path, stem: str) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    png_path = out_dir / f"{stem}.png"
    pdf_path = out_dir / f"{stem}.pdf"
    fig.savefig(png_path, dpi=300, bbox_inches="tight", pad_inches=0.04)
    fig.savefig(pdf_path, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    return [png_path.as_posix(), pdf_path.as_posix()]


def build_fig01_learning_curves(repo: Path, out_dir: Path, spec: dict[str, Any]) -> dict[str, Any]:
    panels = spec["panels"]
    fig, axes = plt.subplots(1, len(panels), figsize=(spec["width_in"], spec["height_in"]), sharex=True)
    if len(panels) == 1:
        axes = [axes]

    sources: set[str] = set()
    used_runs: list[str] = []

    for ax, panel in zip(axes, panels):
        for idx, entry in enumerate(panel["runs"]):
            rel = entry["csv"]
            sources.add(rel)
            rid = entry["run_id"]
            used_runs.append(rid)
            rows = [
                r for r in read_csv_rows(repo / rel)
                if r["run_id"] == rid and r.get("stage", "full") == "full" and int(r["epoch"]) >= 1
            ]
            rows.sort(key=lambda r: int(r["epoch"]))
            if not rows:
                raise ValueError(f"No epoch>=1 full rows for {rid} in {rel}")

            epochs = [int(r["epoch"]) for r in rows]
            vals = [float(r["val_own_total"]) for r in rows]
            best_rows = [r for r in rows if r.get("best") == "1"]
            st = get_style(entry, idx)
            lw = st.get("lw", 1.15)
            markevery = max(1, len(epochs) // 6)

            ax.plot(
                epochs, vals,
                label=entry["label"],
                color=st["color"],
                linestyle=st["ls"],
                marker=st["marker"],
                markevery=markevery,
                markersize=3.2,
                linewidth=lw,
            )
            if best_rows:
                b = best_rows[-1]
                ax.scatter(
                    [int(b["epoch"])], [float(b["val_own_total"])],
                    marker="*", s=34, color=st["color"], edgecolor="white", linewidth=0.35, zorder=5,
                )

        ax.set_yscale("log")
        ax.set_title(panel["title"], pad=4)
        ax.set_xlabel("Epoch")
        if panel["ylabel"]:
            ax.set_ylabel(panel["ylabel"])
        ax.set_xlim(1, 52)
        ax.grid(True, which="major")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.legend(frameon=True, facecolor="white", framealpha=0.88, edgecolor="#cccccc",
                  loc="upper right", handlelength=2.1, borderpad=0.3, labelspacing=0.25)

    fig.tight_layout(w_pad=0.9)
    outputs = save_fig(fig, out_dir, "fig01_learning_curves")
    return {
        "id": "fig01_learning_curves",
        "width_in": spec["width_in"],
        "height_in": spec["height_in"],
        "runs": used_runs,
        "sources": sorted(sources),
        "outputs": outputs,
        "caption_ko": (
            "확정 모델군의 50 epoch 검증 손실(`val_own_total`, 로그 축) 학습 곡선. "
            "(a) Phase 3 기본 모델(`P3-B` vs. `P3-C`), (b) Phase 5-1 상대 루트 변화량 모델(`P5-A/B/C`), "
            "(c) Phase 5-2 `C` 확장·변형 5종과 기준 `H128 h=8`. 별표(`*`)는 각 실행의 최저 검증 손실 epoch를 표시한다. "
            "모델 A/B/C와 착석 가중 변형(`H128 sit-w`)은 손실 항 구성이 다르므로 절대 손실값 비교가 아닌 수렴 추세 확인용이다(단일 시드 `seed=0`, `p2_cmu_v1` `val`)."
        ),
        "caption_en": (
            "Validation loss (`val_own_total`, log scale) over 50 training epochs across confirmed runs: "
            "(a) Phase 3 B vs. C, (b) Phase 5-1 A/B/C, and (c) Phase 5-2 C capacity/horizon variants. "
            "Stars mark each run's best validation checkpoint (`seed=0`, `p2_cmu_v1` val)."
        ),
    }


def build_fig02_horizon_errors(repo: Path, out_dir: Path, spec: dict[str, Any], allow_test: bool) -> dict[str, Any]:
    split = spec.get("split", "val")
    if split == "test" and not allow_test:
        raise ValueError("Refusing to plot test split without --allow-test")

    horizons = spec["horizons"]
    metrics = [
        ("root_pos_err_m_mean", "Root Position Error (m)", "(a) Root Position Error"),
        ("yaw_err_deg_mean", "Root Yaw Error (deg)", "(b) Root Yaw Error"),
        ("muscle_mae_active_mean", "Active Muscle MAE", "(c) Active Muscle MAE"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(spec["width_in"], spec["height_in"]), sharex=True)
    sources: set[str] = set()
    used_runs: list[str] = []

    for idx, entry in enumerate(spec["runs"]):
        rel = entry["csv"]
        sources.add(rel)
        rid = entry["run_id"]
        used_runs.append(rid)
        rows = [
            r for r in read_csv_rows(repo / rel)
            if r["run_id"] == rid and r["split"] == split
        ]
        by_h = {int(r["horizon_frames"]): r for r in rows}
        missing = [h for h in horizons if h not in by_h]
        if missing:
            raise ValueError(f"Missing horizons {missing} for {rid} ({split}) in {rel}")

        st = get_style(entry, idx)
        lw = st.get("lw", 1.15)
        for ax, (col, ylabel, title) in zip(axes, metrics):
            ys = [float(by_h[h][col]) for h in horizons]
            ax.plot(
                horizons, ys,
                label=entry["label"],
                color=st["color"],
                linestyle=st["ls"],
                marker=st["marker"],
                linewidth=lw,
                markersize=3.8,
            )

    for ax, (_, ylabel, title) in zip(axes, metrics):
        ax.set_yscale("log")
        ax.set_xticks(horizons)
        ax.set_xticklabels([str(h) for h in horizons])
        ax.set_xlabel("Rollout Horizon (frames @ 30 Hz)")
        ax.set_ylabel(ylabel)
        ax.set_title(title, pad=4)
        ax.grid(True, which="major")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.5, 1.03),
        ncol=4, frameon=True, facecolor="white", edgecolor="#cccccc",
        handlelength=2.2, columnspacing=1.0, borderpad=0.35,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.87), w_pad=0.9)
    outputs = save_fig(fig, out_dir, "fig02_horizon_errors")
    return {
        "id": "fig02_horizon_errors",
        "width_in": spec["width_in"],
        "height_in": spec["height_in"],
        "runs": used_runs,
        "sources": sorted(sources),
        "outputs": outputs,
        "caption_ko": (
            "`p2_cmu_v1` `val` 고정 평가 윈도우(`p3e1-v1`, `context=8`, 미래 GT 미입력; 윈도우 수는 `h=1` 324개에서 `h=120` 91개로 감소)에서 예측 길이 "
            "`h = 1, 15, 30, 60, 120`프레임(0.03~4.0 s)별 자기회귀 오차 비교(로그 축): "
            "(a) Root 위치 오차(m), (b) Root Yaw 오차(°), (c) 활성 근육 MAE. "
            "상대 루트 변화량 도입으로 `h=1` Root 위치 오차가 `P3-B/C` `0.057/0.082 m`에서 `P5-A/C` `0.00033/0.00051 m`로 줄었고, `horizon=16` 학습(`P5-C H128h16`)이 "
            "`h=30~120` 장기 오차를 전 지표에서 가장 낮게 유지한다(`test` 분할 미사용)."
        ),
        "caption_en": (
            "Autoregressive rollout errors across horizons h=1, 15, 30, 60, 120 frames (0.03-4.0 s) on "
            "p2_cmu_v1 val (p3e1-v1 fixed windows, 324 at h=1 down to 91 at h=120; log scale): (a) root position error, (b) root yaw error, and (c) active muscle MAE."
        ),
    }


def build_fig03_branch_reactivity(repo: Path, out_dir: Path, spec: dict[str, Any]) -> dict[str, Any]:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(spec["width_in"], spec["height_in"]))
    sources: set[str] = set()
    used_runs: list[str] = []
    rows_ordered: list[tuple[dict[str, Any], dict[str, str]]] = []

    for entry in spec["runs"]:
        rel = entry["csv"]
        sources.add(rel)
        rid = entry["run_id"]
        used_runs.append(rid)
        matches = [r for r in read_csv_rows(repo / rel) if r["run_id"] == rid]
        if not matches:
            raise ValueError(f"Run {rid} not found in {rel}")
        rows_ordered.append((entry, matches[-1]))

    n = len(rows_ordered)
    xs = list(range(n))
    labels = [e["label"] for e, _ in rows_ordered]

    # Panel (a): 1s walk-context branch forward displacement
    w = 0.25
    series_a = [
        ("walk_stop_fwd_1s",     "Stop",     PALETTE["gray"],      "//"),
        ("walk_straight_fwd_1s", "Straight", PALETTE["blue"],      ""),
        ("walk_run_fwd_1s",      "Run",      PALETTE["vermilion"], "\\\\"),
    ]
    for k, (col, lbl, color, hatch) in enumerate(series_a):
        vals = [float(r[col]) for _, r in rows_ordered]
        pos = [x + (k - 1) * w for x in xs]
        bars = ax1.bar(pos, vals, width=w, label=lbl, color=color, edgecolor="black", linewidth=0.55, hatch=hatch)
        for b, (e, _) in zip(bars, rows_ordered):
            if e.get("highlight"):
                b.set_linewidth(1.1)

    ax1.axhline(0.0, color="#333333", linewidth=0.6)
    ax1.set_xticks(xs)
    ax1.set_xticklabels(labels)
    ax1.set_ylabel("1 s Forward Displacement (m)")
    ax1.set_title("(a) Walk-Context 1 s Branch Displacement", pad=4)
    ax1.set_ylim(-0.45, 2.95)
    ax1.grid(True, axis="y")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(frameon=True, facecolor="white", edgecolor="#cccccc", loc="upper left", ncol=3, borderpad=0.3)

    # Panel (b): Ratio to Train Teacher Reference
    series_b = [
        ("walk_ratio_straight",  "Straight / Teacher", PALETTE["blue"],      ""),
        ("walk_ratio_run",       "Run / Teacher",      PALETTE["vermilion"], "//"),
        ("walk_ratio_yaw_right", "Yaw-R / Teacher",    PALETTE["green"],     ".."),
    ]
    for k, (col, lbl, color, hatch) in enumerate(series_b):
        vals = [float(r[col]) for _, r in rows_ordered]
        pos = [x + (k - 1) * w for x in xs]
        bars = ax2.bar(pos, vals, width=w, label=lbl, color=color, edgecolor="black", linewidth=0.55, hatch=hatch)
        for b, (e, _) in zip(bars, rows_ordered):
            if e.get("highlight"):
                b.set_linewidth(1.1)

    ax2.axhline(1.0, color=PALETTE["black"], linestyle="--", linewidth=0.9, label="Teacher Ref. (1.0)")
    ax2.axhline(0.0, color="#333333", linewidth=0.6)
    ax2.set_xticks(xs)
    ax2.set_xticklabels(labels)
    ax2.set_ylabel("Response Ratio (Model / Train Teacher)")
    ax2.set_title("(b) Branch Response Ratio vs. Teacher", pad=4)
    ax2.set_ylim(-0.25, 1.62)
    ax2.grid(True, axis="y")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(frameon=True, facecolor="white", edgecolor="#cccccc", loc="upper left", ncol=2, borderpad=0.3,
               columnspacing=0.9, handlelength=1.8)

    fig.tight_layout(w_pad=1.0)
    outputs = save_fig(fig, out_dir, "fig03_branch_reactivity")
    return {
        "id": "fig03_branch_reactivity",
        "width_in": spec["width_in"],
        "height_in": spec["height_in"],
        "runs": used_runs,
        "sources": sorted(sources),
        "outputs": outputs,
        "caption_ko": (
            "GT 미사용 행동 분기 반응성 비교(`p5e1-v1`, `p2_cmu_v1` `val` 걷기 문맥 48시작점). "
            "(a) `stop`/`straight`/`run` 1초(30스텝) 전진 변위(m), "
            "(b) `train` Teacher 정상 속도·각속도 기준 대비 모델 응답 비율(점선 1.0이 Teacher 기준). "
            "`P3-C`는 `0.24~0.40`배에 머물렀으나 상대 루트 변화량 모델(`P5-A`, `P5-C`, `H128h16`)은 `0.998~1.039`배로 반응성을 회복했다."
        ),
        "caption_en": (
            "GT-free branch reactivity on p2_cmu_v1 val walk-context probes (48 starts, p5e1-v1): "
            "(a) 1 s forward displacement under stop/straight/run actions and (b) speed/yaw-rate ratio relative to the train Teacher reference (1.0)."
        ),
    }


def build_fig04_capacity_scaling(repo: Path, out_dir: Path, spec: dict[str, Any]) -> dict[str, Any]:
    fig, axes = plt.subplots(1, 3, figsize=(spec["width_in"], spec["height_in"]))
    sources: set[str] = set()
    used_runs: list[str] = []
    pts: list[dict[str, Any]] = []

    for entry in spec["runs"]:
        rel = entry["csv"]
        sources.add(rel)
        rid = entry["run_id"]
        used_runs.append(rid)
        matches = [r for r in read_csv_rows(repo / rel) if r["run_id"] == rid]
        if not matches:
            raise ValueError(f"Run {rid} not found in {rel}")
        r = matches[-1]
        pts.append({
            **entry,
            "params_k": float(r["params_total"]) / 1000.0,
            "h60_root": float(r["h60_root_m"]),
            "h120_root": float(r["h120_root_m"]),
            "h60_muscle": float(r["h60_muscle"]),
            "h120_muscle": float(r["h120_muscle"]),
            "root_growth": float(r["longterm_root_growth"]),
        })

    width_pts = sorted([p for p in pts if p["group"] == "width"], key=lambda p: p["params_k"])
    budget_k = spec.get("param_budget_k", 500.0)

    panel_defs = [
        ("h60_root",   "h=60 Root Pos. Error (m)", "(a) 2 s Root Error vs. Params"),
        ("h60_muscle", "h=60 Muscle MAE (all 95)", "(b) 2 s Muscle MAE vs. Params"),
        ("root_growth","Long-Term Root Growth",    "(c) Root Error Growth (91-120 / 1-30)"),
    ]

    # Per-panel fine label offsets to prevent any text collision at ~130k params
    panel_offsets: dict[str, dict[str, tuple[float, float]]] = {
        "h60_root": {
            "p5t1_A_full_s0":          (5, 4),
            "p5t1_C_full_s0":          (6, -2),
            "p5cap_C_H128sitw_full_s0":(5, 4),
            "p5cap_C_H128h16_full_s0": (6, -3),
            "p5cap_C_H256_full_s0":    (4, -10),
            "p5cap_C_H384_full_s0":    (-12, 6),
            "p5cap_C_H512_full_s0":    (-24, 5),
        },
        "h60_muscle": {
            "p5t1_A_full_s0":          (6, -2),
            "p5t1_C_full_s0":          (6, 3),
            "p5cap_C_H128sitw_full_s0":(6, 2),
            "p5cap_C_H128h16_full_s0": (6, -2),
            "p5cap_C_H256_full_s0":    (4, -10),
            "p5cap_C_H384_full_s0":    (-30, 5),
            "p5cap_C_H512_full_s0":    (-10, 6),
        },
        "root_growth": {
            "p5t1_A_full_s0":          (6, 3),
            "p5t1_C_full_s0":          (6, -2),
            "p5cap_C_H128sitw_full_s0":(6, -9),
            "p5cap_C_H128h16_full_s0": (6, -2),
            "p5cap_C_H256_full_s0":    (4, -10),
            "p5cap_C_H384_full_s0":    (4, -12),
            "p5cap_C_H512_full_s0":    (-34, 2),
        },
    }

    for ax, (col, ylabel, title) in zip(axes, panel_defs):
        # Connect hidden-width sweep (H128 -> H256 -> H384 -> H512)
        ax.plot(
            [p["params_k"] for p in width_pts],
            [p[col] for p in width_pts],
            color=PALETTE["blue"], linestyle="--", linewidth=1.0, zorder=2, label="Width sweep (H128-512)"
        )
        # Budget line
        ax.axvline(budget_k, color=PALETTE["gray"], linestyle=":", linewidth=1.0, zorder=1)
        ymax_data = max(p[col] for p in pts)
        ax.text(budget_k + 12, ymax_data * 0.98, "500k\nbudget", fontsize=FS_ANNOT, color=PALETTE["gray"], va="top")

        for p in pts:
            sz = 46 if p["group"] == "selected" else 28
            ax.scatter(
                [p["params_k"]], [p[col]],
                color=p["color"], marker=p["marker"], s=sz,
                edgecolor="white" if p["group"] != "selected" else PALETTE["amber"],
                linewidth=0.9 if p["group"] == "selected" else 0.4,
                zorder=4 if p["group"] == "selected" else 3,
            )
            dx, dy = panel_offsets.get(col, {}).get(p["run_id"], p.get("offset", (4, 4)))
            fw = "bold" if p["group"] == "selected" else "normal"
            ax.annotate(
                p["label"],
                (p["params_k"], p[col]),
                xytext=(dx, dy), textcoords="offset points",
                fontsize=FS_ANNOT, fontweight=fw, color=p["color"],
            )

        ax.set_xlabel("Parameters (thousands)")
        ax.set_ylabel(ylabel)
        ax.set_title(title, pad=4)
        ax.set_xlim(60, 1080)
        ax.set_ylim(0, ymax_data * 1.18)
        ax.grid(True)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.tight_layout(w_pad=0.9)
    outputs = save_fig(fig, out_dir, "fig04_capacity_scaling")
    return {
        "id": "fig04_capacity_scaling",
        "width_in": spec["width_in"],
        "height_in": spec["height_in"],
        "runs": used_runs,
        "sources": sorted(sources),
        "outputs": outputs,
        "caption_ko": (
            "파라미터 수 대비 정확도 및 장기 오차 성장 비교(`p2_cmu_v1` `val`, 세로 점선 500k 명세 상한). "
            "(a) `h=60` Root 위치 오차(m), (b) `h=60` 전체 95근육 MAE, (c) 에피소드 장기 Root 오차 성장비(`h91-120 / h1-30`). "
            "은닉 폭 확장(`H128→H512`, 파란 점선)은 장기 오차 성장비를 `23.0`에서 `71.3`으로 키웠고 `H384`·`H512`는 500k 예산을 초과한 반면, "
            "파라미터를 `130.7k`로 유지하고 학습 horizon만 `16`으로 늘린 `H128 h=16`(검정 마름모)이 세 지표 모두 최선이다."
        ),
        "caption_en": (
            "Accuracy and long-term error growth versus parameter count on p2_cmu_v1 val (dotted line: 500k budget): "
            "(a) h=60 root position error, (b) h=60 muscle MAE, and (c) long-term root growth ratio. "
            "Extending training horizon (H128 h=16, 130.7k params) outperforms hidden-width scaling up to 960k params."
        ),
    }


def build_fig05_long_sit_stability(repo: Path, out_dir: Path, spec: dict[str, Any]) -> dict[str, Any]:
    long_rel = spec["long_csv"]
    idle_rel = spec["idle_csv"]
    long_by = {r["run"]: r for r in read_csv_rows(repo / long_rel)}
    idle_by = {r["run"]: r for r in read_csv_rows(repo / idle_rel)}

    runs = spec["runs"]
    used_runs = [e["run_id"] for e in runs]
    labels = [e["label"] for e in runs]
    xs = list(range(len(runs)))

    ious = []
    stand_rates = []
    stand_fracs = []
    drop_before = []
    mid_drop = []

    for e in runs:
        rid = e["run_id"]
        lr = long_by[rid]
        ir = idle_by[rid]
        ious.append(float(lr["iou"]))
        drop_before.append(int(lr["drop_before_stand"]))
        mid_drop.append(int(lr["mid_drop"]))
        tokens = ir["stand_release_delay"].split()
        n_ok = sum(1 for t in tokens if t != "None")
        n_tot = int(ir["n_stand"])
        stand_rates.append(n_ok / n_tot if n_tot > 0 else 0.0)
        stand_fracs.append(f"{n_ok}/{n_tot}")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(spec["width_in"], spec["height_in"]))

    # Panel (a): Seated IoU & Stand Release Success Rate
    w = 0.34
    b1 = ax1.bar([x - w / 2 for x in xs], ious, width=w, label="Seated IoU (val 10 ep)",
                 color=PALETTE["blue"], edgecolor="black", linewidth=0.55)
    b2 = ax1.bar([x + w / 2 for x in xs], stand_rates, width=w, label="Stand Release Rate (9 probes)",
                 color=PALETTE["green"], edgecolor="black", linewidth=0.55, hatch="//")
    for idx, e in enumerate(runs):
        if e.get("highlight"):
            b1[idx].set_linewidth(1.2)
            b2[idx].set_linewidth(1.2)
        ax1.text(xs[idx] - w / 2, ious[idx] - 0.03, f"{ious[idx]:.3f}", ha="center", va="top", fontsize=FS_ANNOT,
                 rotation=90, color="white")
        ax1.text(xs[idx] + w / 2, stand_rates[idx] + 0.015, stand_fracs[idx], ha="center", va="bottom", fontsize=FS_ANNOT)

    ax1.set_xticks(xs)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0.0, 1.42)
    ax1.set_ylabel("Ratio (Higher is Better)")
    ax1.set_title("(a) Seated Occupancy IoU & Stand Release", pad=4)
    ax1.grid(True, axis="y")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax1.legend(frameon=True, facecolor="white", edgecolor="#cccccc", loc="upper center", ncol=2, borderpad=0.3,
               columnspacing=0.9, handlelength=1.8)

    # Panel (b): Failure counts (Early Drop Before Stand & Mid-Sit Drop)
    b3 = ax2.bar([x - w / 2 for x in xs], drop_before, width=w, label="Early Drop Before Stand",
                 color=PALETTE["vermilion"], edgecolor="black", linewidth=0.55, hatch="\\\\")
    b4 = ax2.bar([x + w / 2 for x in xs], mid_drop, width=w, label="Episodes w/ Mid-Sit Drop",
                 color=PALETTE["amber"], edgecolor="black", linewidth=0.55, hatch="xx")
    for idx, e in enumerate(runs):
        if e.get("highlight"):
            b3[idx].set_linewidth(1.2)
            b4[idx].set_linewidth(1.2)
        ax2.text(xs[idx] - w / 2, drop_before[idx] + 0.18, str(drop_before[idx]), ha="center", va="bottom", fontsize=FS_ANNOT)
        ax2.text(xs[idx] + w / 2, mid_drop[idx] + 0.18, str(mid_drop[idx]), ha="center", va="bottom", fontsize=FS_ANNOT)

    ax2.set_xticks(xs)
    ax2.set_xticklabels(labels)
    ax2.set_ylim(0, 15.5)
    ax2.set_ylabel("Count out of 10 (Lower is Better)")
    ax2.set_title("(b) Seated Instability Failure Counts (val 10 ep)", pad=4)
    ax2.grid(True, axis="y")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.set_yticks([0, 2, 4, 6, 8, 10])
    ax2.legend(frameon=True, facecolor="white", edgecolor="#cccccc", loc="upper center", ncol=2, borderpad=0.3,
               columnspacing=0.9, handlelength=1.8)

    fig.tight_layout(w_pad=1.0)
    outputs = save_fig(fig, out_dir, "fig05_long_sit_stability")
    return {
        "id": "fig05_long_sit_stability",
        "width_in": spec["width_in"],
        "height_in": spec["height_in"],
        "runs": used_runs,
        "sources": sorted({long_rel, idle_rel}),
        "outputs": outputs,
        "caption_ko": (
            "Phase 5-2 모델군의 장기 착석 유지 안정성 비교(IoU·이탈 건수는 `p2_cmu_v1` `val` 착석 10건, 기립 해제는 `train` 고정 프로브 9건). "
            "(a) 착석 점유 IoU와 기립 해제 성공률(9건 중 성공 수 표기), "
            "(b) 기립 입력 전 조기 이탈 건수와 중간 끊김이 있는 에피소드 수. "
            "기존 `H128 h=8`은 10건 중 7건이 조기 이탈했으나, `H128h16`(선정)과 `H256`은 조기 이탈·중간 끊김 모두 `0/10` 및 기립 해제 `9/9`를 달성했다."
        ),
        "caption_en": (
            "Long-duration seated stability across Phase 5-2 models (IoU and drop counts: p2_cmu_v1 val, 10 sit episodes; stand release: 9 fixed train probes): "
            "(a) seated occupancy IoU and stand-release success rate, (b) early drops before stand and episodes with a mid-sit drop."
        ),
    }


def build_fig06_idle_drift(repo: Path, out_dir: Path, spec: dict[str, Any]) -> dict[str, Any]:
    idle_rel = spec["idle_csv"]
    idle_by = {r["run"]: r for r in read_csv_rows(repo / idle_rel)}

    runs = spec["runs"]
    used_runs = [e["run_id"] for e in runs]
    labels = [e["label"] for e in runs]
    xs = list(range(len(runs)))

    max_drifts = [float(idle_by[e["run_id"]]["idle_max_drift_m"]) for e in runs]
    mean_drifts = [float(idle_by[e["run_id"]]["idle_mean_maxdrift_m"]) for e in runs]
    spont = [int(idle_by[e["run_id"]]["idle_spont_onsets"]) for e in runs]

    fig, ax = plt.subplots(1, 1, figsize=(spec["width_in"], spec["height_in"]))
    w = 0.36
    b1 = ax.bar([x - w / 2 for x in xs], max_drifts, width=w, label="Max of Max Drift (m)",
                color=PALETTE["vermilion"], edgecolor="black", linewidth=0.55, hatch="//")
    b2 = ax.bar([x + w / 2 for x in xs], mean_drifts, width=w, label="Mean of Max Drift (m)",
                color=PALETTE["blue"], edgecolor="black", linewidth=0.55)

    for idx, e in enumerate(runs):
        if e.get("highlight"):
            b1[idx].set_linewidth(1.25)
            b2[idx].set_linewidth(1.25)
        ax.text(xs[idx] - w / 2, max_drifts[idx] + 0.04, f"{max_drifts[idx]:.2f}", ha="center", va="bottom", fontsize=FS_ANNOT)
        ax.text(xs[idx] + w / 2, mean_drifts[idx] + 0.04, f"{mean_drifts[idx]:.2f}", ha="center", va="bottom", fontsize=FS_ANNOT)

    # Annotate spontaneous occupancy onsets explicitly
    for idx, s in enumerate(spont):
        if s > 0:
            ax.annotate(
                f"Spont. occ:\n{s} onsets",
                xy=(xs[idx] - w / 2, max_drifts[idx]),
                xytext=(xs[idx] + 0.75, max_drifts[idx] * 0.78),
                fontsize=FS_ANNOT, fontweight="bold", color=PALETTE["vermilion"],
                arrowprops={"arrowstyle": "->", "color": PALETTE["vermilion"], "lw": 0.8},
                bbox={"boxstyle": "round,pad=0.2", "facecolor": "white", "edgecolor": PALETTE["vermilion"], "lw": 0.6},
            )
    if all(s == 0 for s in spont[1:]):
        ax.text(
            0.98, 0.72, "All P5-T2 variants:\n0 spontaneous\nchair onsets",
            transform=ax.transAxes, ha="right", va="top", fontsize=FS_ANNOT,
            bbox={"boxstyle": "round,pad=0.25", "facecolor": "#f7f7f7", "edgecolor": "#999999", "lw": 0.55},
        )

    ax.set_xticks(xs)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, max(max_drifts) * 1.18)
    ax.set_ylabel("30 s Zero-Action Drift (m)")
    ax.set_title("900-Step Idle Probe Drift & Spont. Occupancy", pad=4)
    ax.grid(True, axis="y")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor="white", edgecolor="#cccccc", loc="upper right", borderpad=0.3)

    fig.tight_layout()
    outputs = save_fig(fig, out_dir, "fig06_idle_drift")
    return {
        "id": "fig06_idle_drift",
        "width_in": spec["width_in"],
        "height_in": spec["height_in"],
        "runs": used_runs,
        "sources": [idle_rel],
        "outputs": outputs,
        "caption_ko": (
            "`train` 고정 문맥의 무입력 900스텝(30 s) 프로브(`p5_idle_probe.py`, CPU 1스레드)에서 프로브별 최대 루트 표류 거리의 최댓값·평균(m) 및 자발 착석 점유 발생 수. "
            "기존 `H128 h=8`은 최대 `2.654 m` 표류와 자발 점유 `13`회(1,172스텝)가 발생했으나, "
            "`P5-T2` 5종은 모두 자발 점유 `0`회를 기록했고 `H128h16`(선정)이 최소 표류(`max 0.770 m`, `mean 0.385 m`)를 보였다."
        ),
        "caption_en": (
            "30 s (900-step) zero-action idle probe on fixed train contexts (CPU 1 thread): maximum and mean of per-probe max root drift, and spontaneous occupancy onsets. "
            "All P5-T2 variants eliminate spontaneous chair onsets (0 vs. 13), and H128h16 achieves the lowest drift (0.770 m max / 0.385 m mean)."
        ),
    }


def build_fig07_efficiency_latency(repo: Path, out_dir: Path, spec: dict[str, Any], allow_test: bool) -> dict[str, Any]:
    runs = spec["runs"]
    sources: set[str] = set()
    used_runs: list[str] = []
    labels = [e["label"] for e in runs]
    xs = list(range(len(runs)))

    cuda_step_m, cuda_step_s = [], []
    cpu_step_m, cpu_step_s = [], []
    cuda_r60_m, cuda_r60_s = [], []
    cpu_r60_m, cpu_r60_s = [], []
    cpu_threads_set: set[int] = set()

    for e in runs:
        rel = e["json"]
        sources.add(rel)
        used_runs.append(e["run_id"])
        data = json.loads((repo / rel).read_text(encoding="utf-8"))
        if data.get("test_used") and not allow_test:
            raise ValueError(f"Refusing JSON with test_used=True: {rel}")
        devs = data["efficiency"]["devices"]
        cuda_step_m.append(float(devs["cuda"]["single_step"]["mean_ms"]))
        cuda_step_s.append(float(devs["cuda"]["single_step"]["std_ms"]))
        cpu_step_m.append(float(devs["cpu"]["single_step"]["mean_ms"]))
        cpu_step_s.append(float(devs["cpu"]["single_step"]["std_ms"]))
        cuda_r60_m.append(float(devs["cuda"]["rollout_60"]["mean_ms"]))
        cuda_r60_s.append(float(devs["cuda"]["rollout_60"]["std_ms"]))
        cpu_r60_m.append(float(devs["cpu"]["rollout_60"]["mean_ms"]))
        cpu_r60_s.append(float(devs["cpu"]["rollout_60"]["std_ms"]))
        cpu_threads_set.add(int(devs["cpu"]["cpu_threads"]))

    thr_str = "/".join(str(t) for t in sorted(cpu_threads_set))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(spec["width_in"], spec["height_in"]))
    w = 0.37

    # Panel (a): Single-step latency
    b1 = ax1.bar([x - w / 2 for x in xs], cuda_step_m, yerr=cuda_step_s, width=w,
                 label="CUDA (shared GPU)", color=PALETTE["vermilion"], edgecolor="black",
                 linewidth=0.55, hatch="//", capsize=2.0, error_kw={"lw": 0.7})
    b2 = ax1.bar([x + w / 2 for x in xs], cpu_step_m, yerr=cpu_step_s, width=w,
                 label=f"CPU ({thr_str} threads)", color=PALETTE["blue"], edgecolor="black",
                 linewidth=0.55, capsize=2.0, error_kw={"lw": 0.7})
    for idx, e in enumerate(runs):
        if e.get("highlight"):
            b1[idx].set_linewidth(1.2)
            b2[idx].set_linewidth(1.2)
    ax1.set_xticks(xs)
    ax1.set_xticklabels([l.replace("\n", " ") for l in labels], fontsize=FS_ANNOT, rotation=35, ha="right",
                        rotation_mode="anchor")
    ax1.set_ylim(0, max(m + s for m, s in zip(cuda_step_m, cuda_step_s)) * 1.42)
    ax1.set_ylabel("Single-Step Latency (ms)")
    ax1.set_title("(a) Single-Step Latency (30 Hz Budget = 33.3 ms)", pad=4)
    ax1.grid(True, axis="y")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(frameon=True, facecolor="white", edgecolor="#cccccc", loc="upper center", ncol=2, borderpad=0.3,
               columnspacing=0.9, handlelength=1.8)

    # Panel (b): 60-frame rollout latency
    b3 = ax2.bar([x - w / 2 for x in xs], cuda_r60_m, yerr=cuda_r60_s, width=w,
                 label="CUDA (shared GPU)", color=PALETTE["vermilion"], edgecolor="black",
                 linewidth=0.55, hatch="//", capsize=2.0, error_kw={"lw": 0.7})
    b4 = ax2.bar([x + w / 2 for x in xs], cpu_r60_m, yerr=cpu_r60_s, width=w,
                 label=f"CPU ({thr_str} threads)", color=PALETTE["blue"], edgecolor="black",
                 linewidth=0.55, capsize=2.0, error_kw={"lw": 0.7})
    for idx, e in enumerate(runs):
        if e.get("highlight"):
            b3[idx].set_linewidth(1.2)
            b4[idx].set_linewidth(1.2)
    ax2.set_xticks(xs)
    ax2.set_xticklabels([l.replace("\n", " ") for l in labels], fontsize=FS_ANNOT, rotation=35, ha="right",
                        rotation_mode="anchor")
    ax2.set_ylim(0, max(m + s for m, s in zip(cuda_r60_m, cuda_r60_s)) * 1.36)
    ax2.set_ylabel("60-Frame Rollout Latency (ms)")
    ax2.set_title("(b) 60-Frame (2 s) Autoregressive Rollout Latency", pad=4)
    ax2.grid(True, axis="y")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(frameon=True, facecolor="white", edgecolor="#cccccc", loc="upper center", ncol=2, borderpad=0.3,
               columnspacing=0.9, handlelength=1.8)

    fig.tight_layout(w_pad=0.9)
    outputs = save_fig(fig, out_dir, "fig07_efficiency_latency")
    return {
        "id": "fig07_efficiency_latency",
        "width_in": spec["width_in"],
        "height_in": spec["height_in"],
        "runs": used_runs,
        "sources": sorted(sources),
        "outputs": outputs,
        "caption_ko": (
            "확정 모델군의 배치 1 FP32 추론 지연 비교(50 warm-up 후 200회 평균±표준편차, CUDA 동기화 적용, CPU 6스레드). "
            "(a) 단일 스텝 지연(ms; 30 Hz 프레임 예산 33.3 ms 대비 평균 최대 `1.49 ms`), "
            "(b) 60프레임(2 s) 자기회귀 rollout 지연(ms). 소형 모델·배치 1에서 CPU(`10.6~29.1 ms`)가 공유 GPU CUDA(`34.8~94.3 ms`)보다 빨랐으며, "
            "`H128h16`(선정)은 `H128 h=8`과 같은 구조(`130,676` 파라미터)로 지연도 같은 수준이다(CPU rollout `25.7` vs. `26.3 ms`; Unity 렌더링 FPS 미포함, GPU 공유 상태 측정)."
        ),
        "caption_en": (
            "Batch-1 FP32 inference latency (mean +/- std over 200 timed iterations after 50 warm-up iterations, shared GPU CUDA vs. 6-thread CPU): "
            "(a) single-step latency and (b) 60-frame (2 s) autoregressive rollout latency. Unity rendering FPS is excluded."
        ),
    }


def write_captions_md(out_dir: Path, records: list[dict[str, Any]], repo: Path) -> Path:
    lines = [
        "# Report Figures — IEEE Captions & Provenance (P6-F1, Confirmed Results Only)",
        "",
        f"- Generated: `{datetime.now(KST).isoformat(timespec='seconds')}`",
        "- Script: `python/tools/make_report_figures.py`",
        f"- Matplotlib: `{matplotlib.__version__}` (CPU-only, `CUDA_VISIBLE_DEVICES=''`, `OMP_NUM_THREADS=1`)",
        "- Scope: Confirmed Phase 3 (`val`), Phase 5-1 (`P5-T1` `val`), and Phase 5-2 (`P5-T2` `val` / `long_analysis` / `idle_probe`) results only.",
        "- Excluded (pending): `P5-T3` (5ch vs. 21ch), final realtime re-verification, and `test` split figures.",
        "- IEEE sizing: Single-column `3.50 in`, double-column `7.16 in` (saved width is slightly smaller after tight bbox; place at column width), all text `8-9 pt`, PNG 300 dpi + vector PDF, grayscale-distinguishable styles (line style, marker, hatch).",
        "",
    ]
    for idx, rec in enumerate(records, start=1):
        stem = rec["id"]
        col_kind = "Single-column" if rec["width_in"] <= 4.0 else "Double-column"
        lines.extend([
            f"## Fig. {idx}. `{stem}` ({col_kind}, nominal {rec['width_in']:.2f} x {rec['height_in']:.2f} in; "
            f"saved {rec['saved_size_in'][0]:.2f} x {rec['saved_size_in'][1]:.2f} in after tight bbox)",
            "",
            f"- **Files:** `{rec['outputs'][0]}` (300 dpi), `{rec['outputs'][1]}`",
            f"- **IEEE Caption (KO):** *Fig. {idx}. {rec['caption_ko']}*",
            f"- **IEEE Caption (EN):** *Fig. {idx}. {rec['caption_en']}*",
            f"- **Run IDs:** `{', '.join(rec['runs'])}`",
            "- **Source Files:**",
        ])
        for s in rec["sources"]:
            sha = sha256_file(repo / s)[:12]
            lines.append(f"  - `{s}` (`sha256:{sha}`)")
        lines.append("")

    cap_path = out_dir / "captions.md"
    cap_path.write_text("\n".join(lines), encoding="utf-8")
    return cap_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate IEEE report figures from confirmed LCWM result files.")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2], help="Repository root path")
    parser.add_argument("--out", type=Path, default=Path("results/figures/report"), help="Output directory (relative to repo or absolute)")
    parser.add_argument("--config", type=Path, default=None, help="Optional JSON overriding/extending DEFAULT_SPEC")
    parser.add_argument("--only", nargs="*", default=None, help="Optional subset of figure IDs to generate")
    parser.add_argument("--allow-test", action="store_true", help="Explicitly allow test split (disabled by default)")
    args = parser.parse_args()

    repo = args.repo.resolve()
    out_dir = args.out if args.out.is_absolute() else (repo / args.out)
    spec = json.loads(json.dumps(DEFAULT_SPEC))
    if args.config is not None:
        override = json.loads(args.config.read_text(encoding="utf-8"))
        spec.update(override)

    setup_ieee_rcparams()

    builders = [
        ("fig01_learning_curves",    lambda s: build_fig01_learning_curves(repo, out_dir, s)),
        ("fig02_horizon_errors",     lambda s: build_fig02_horizon_errors(repo, out_dir, s, args.allow_test)),
        ("fig03_branch_reactivity",  lambda s: build_fig03_branch_reactivity(repo, out_dir, s)),
        ("fig04_capacity_scaling",   lambda s: build_fig04_capacity_scaling(repo, out_dir, s)),
        ("fig05_long_sit_stability", lambda s: build_fig05_long_sit_stability(repo, out_dir, s)),
        ("fig06_idle_drift",         lambda s: build_fig06_idle_drift(repo, out_dir, s)),
        ("fig07_efficiency_latency", lambda s: build_fig07_efficiency_latency(repo, out_dir, s, args.allow_test)),
    ]

    selected = set(args.only) if args.only else None
    records: list[dict[str, Any]] = []
    for fid, fn in builders:
        if selected is not None and fid not in selected:
            continue
        rec = fn(spec[fid])
        # bbox_inches="tight" trims whitespace, so record the saved PNG size next to the nominal size.
        png = Path(rec["outputs"][0])
        h_px, w_px = matplotlib.image.imread(str(png)).shape[:2]
        rec["saved_png_px"] = [int(w_px), int(h_px)]
        rec["saved_size_in"] = [round(w_px / 300.0, 3), round(h_px / 300.0, 3)]
        rec["outputs"] = [
            Path(o).resolve().relative_to(repo).as_posix() if Path(o).resolve().is_relative_to(repo) else Path(o).as_posix()
            for o in rec["outputs"]
        ]
        records.append(rec)
        print(f"[OK] {fid}: {', '.join(Path(p).name for p in rec['outputs'])}")

    cap_path = write_captions_md(out_dir, records, repo)
    manifest_path = out_dir / "figures_manifest.json"
    manifest = {
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "matplotlib_version": matplotlib.__version__,
        "script": "python/tools/make_report_figures.py",
        "allow_test": bool(args.allow_test),
        "figures": records,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] captions: {cap_path}")
    print(f"[OK] manifest: {manifest_path}")


if __name__ == "__main__":
    main()
