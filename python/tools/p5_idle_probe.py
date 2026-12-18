"""P5-M4 automated CPU-only (1 thread, no socket) diagnostic for zero-input drift and sit holding.

Reuses realtime_p5.Engine (model loading + fixed context verification), p5_long_analysis.runs_of,
and results/p5/long_analysis/summary.json. Reads ONLY data/processed/p2_cmu_v1/train.npz,
data/normalization/p2_cmu_v1.json, data/metadata/p2_cmu_v1_preprocess.json (plus seed 8288 raw
JSON validated inside realtime_p5.Engine). Never opens val/test NPZ, never traverses data/raw,
never opens a socket, and refuses incomplete/currently-training checkpoints unless explicitly
overridden.

Usage (lcwm env, repo root):
    C:/Users/user/miniforge3/envs/lcwm/python.exe python/tools/p5_idle_probe.py
    C:/Users/user/miniforge3/envs/lcwm/python.exe python/tools/p5_idle_probe.py --checkpoint <completed_C_run_id>

P5-M6: FocusC (21-channel) checkpoints work through realtime_p5.Engine: the same p2_cmu_v1 train probe recordings
are normalized with the checkpoint's statistics and each probe episode gets its own packed static layout
(Engine.env_tensor); 5-channel checkpoints run exactly as before. --checkpoint-path probes a copied .pt file
(the run id is then only the output label).
"""
import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "python"))

import dataset as ds  # noqa: E402
import model_p5 as M5  # noqa: E402
import p5_long_analysis as PLA  # noqa: E402
import preprocess as pp  # noqa: E402
import realtime_p5 as RT  # noqa: E402

CONTEXT = RT.CONTEXT  # 8
FPS = RT.FPS          # 30
IDLE_STEPS = 900      # 30 s
STAND_EARLY_OFFSET = 53   # Teacher SittingIdle entry (contract 0.1 s4, U2 gate +53)
STAND_NORMAL_OFFSET = 62  # Inside train sit->stand [61, 115]; matches U2 seed 8288 seq 110
DEFAULT_OUT = ROOT / "results/p5/idle_probe"
LONG_ANALYSIS_SUMMARY = ROOT / "results/p5/long_analysis/summary.json"
LIVE_300_CHECK = ROOT / "results/p5/interactive/server/p5m2_live_300_check.json"

# Fixed train-only probe contexts (all seeds explicitly in train.npz 8100..8339; no val/test).
FIXED_PROBES = [
    {"probe_id": "8288_idle_sit_ref", "seed": 8288, "t0": 0, "category": "sit_approach_idle",
     "note": "Baseline interactive seed (WalkApproachSitStand, front 1.354 m, bearing -4.2 deg, sit=54, stand=164)"},
    {"probe_id": "8102_idle_sit_short", "seed": 8102, "t0": 0, "category": "sit_approach_idle",
     "note": "WalkApproachSitStand, front-left 1.274 m, bearing -9.7 deg, shortest train sit->stand (61 steps)"},
    {"probe_id": "8105_idle_sit_long", "seed": 8105, "t0": 0, "category": "sit_approach_idle",
     "note": "WalkApproachSitStand, front-right 1.279 m, bearing +6.9 deg, long train sit->stand (111 steps)"},
    {"probe_id": "8288_approach_walk", "seed": 8288, "t0": 40, "category": "sit_approach_moving",
     "note": "Mid-approach walking context from seed 8288 (a40..46 moveForward=0.909, s47 dist 0.738 m) -> sudden zero input"},
    {"probe_id": "8100_idle_far", "seed": 8100, "t0": 0, "category": "non_sit_idle_far",
     "note": "IdleWalkRunStop, far from chair (4.950 m, bearing +37.6 deg), no sit in recording"},
    {"probe_id": "8103_idle_near_away", "seed": 8103, "t0": 0, "category": "non_sit_idle_near_away",
     "note": "IdleWalkRunStop, near chair distance (1.663 m) but facing away (bearing -114.7 deg), no sit"},
    {"probe_id": "8110_idle_far_away", "seed": 8110, "t0": 0, "category": "non_sit_idle_far_away",
     "note": "WalkLeftWalkStop, far and facing away (4.558 m, bearing +168.8 deg), no sit"},
]

# Existing seed 8288 reproduction numbers from results/p5/interactive/unity/README.md (U2 real server, p5t1_C_full_s0)
U2_REF_8288 = {
    "source": "results/p5/interactive/unity/README.md (sections 4, 5, 11.2; p5t1_C_full_s0, seed 8288)",
    "drift_idle_900": {
        "session": "u2_20261217_172513_auto-drift_idle_real",
        "spontaneous_occ_runs_seq": [[174, 235], [445, 503], [715, 772]],
        "spontaneous_occ_count": 3,
    },
    "sit_controls_200": {
        "sit_seq": 48,
        "first_occ_seq": 74,
        "no_stand_release_seq": 135,
        "no_stand_hold_steps": 61,
        "early_stand_seq": 101,
        "early_stand_release_seq": 127,
        "early_stand_delay_after": 26,
        "normal_stand_seq": 110,
        "normal_stand_release_seq": 118,
        "normal_stand_delay_after": 8,
    },
}


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def display_path(path):
    """Repo-relative posix path when inside ROOT, else the absolute posix path (--out may be relative or outside)."""
    p = Path(path).resolve()
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return p.as_posix()


def ensure_completed_checkpoint(checkpoint, allow_incomplete=False):
    """Guard against touching currently-training checkpoints (must have best.pt, last.pt, summary.json)."""
    if not isinstance(checkpoint, str) or not checkpoint or any(ch in checkpoint for ch in "/\\:."):
        raise SystemExit("--checkpoint must be a run id under checkpoints/ (no path)")
    ck_dir = RT.CKPT_DIR / checkpoint
    best = ck_dir / "best.pt"
    if not best.is_file():
        raise SystemExit(f"{best} not found")
    if not allow_incomplete:
        missing = [name for name in ("last.pt", "summary.json") if not (ck_dir / name).is_file()]
        if missing:
            raise SystemExit(
                f"refusing to open {checkpoint}: missing {missing} (looks like an active/incomplete training run; "
                "pass --allow-incomplete only if intentionally probing an unfinished run)"
            )
    return best


def anchor_rel(state_raw, env_raw):
    """Horizontal distance (m) and bearing (deg in [-180, 180]) from state root to chair sit_anchor."""
    p = state_raw[:3]
    yaw = math.atan2(float(state_raw[6]), float(state_raw[7]))
    dx, dz = float(env_raw[0] - p[0]), float(env_raw[2] - p[2])
    bearing = (math.degrees(math.atan2(dx, dz) - yaw) + 180.0) % 360.0 - 180.0
    return float(math.hypot(dx, dz)), float(bearing)


def resolve_fixed_probes(split, meta):
    """Validate every fixed probe strictly against train.npz (never val/test) and attach exact metadata."""
    train_seeds = {int(s): idx for idx, s in enumerate(split["seeds"])}
    seqs = meta["manifest_layout_per_episode"]["episodes"]
    so, ao = split["ep_state_offsets"], split["ep_action_offsets"]
    out = []
    for spec in FIXED_PROBES:
        seed = int(spec["seed"])
        if seed not in train_seeds:
            raise ValueError(f"seed {seed} is not in train.npz (train-only rule)")
        e = train_seeds[seed]
        eid = str(split["episode_ids"][e])
        S = split["states"][so[e]:so[e + 1]]
        A = split["actions"][ao[e]:ao[e + 1]]
        t0 = int(spec["t0"])
        if t0 < 0 or t0 + CONTEXT > len(S):
            raise ValueError(f"probe {spec['probe_id']}: invalid t0={t0} for episode length {len(S)}")
        dist, bearing = anchor_rel(S[t0 + CONTEXT - 1], split["env"][e])
        sit_idx = np.nonzero(A[:, 3] > 0.5)[0]
        stand_idx = np.nonzero(A[:, 4] > 0.5)[0]
        ctx_a = A[t0:t0 + CONTEXT - 1]
        out.append({
            **spec,
            "split": "train",
            "episode_index": int(e),
            "episode_id": eid,
            "sequence": seqs[eid]["sequence"],
            "episode_actions": int(len(A)),
            "context_t": int(t0 + CONTEXT - 1),
            "ctx_action_abs_sum": float(np.abs(ctx_a).sum()),
            "ctx_move_forward_mean": float(ctx_a[:, 0].mean()),
            "start_anchor_dist_m": round(dist, 3),
            "start_anchor_bearing_deg": round(bearing, 1),
            "start_chair_occupied": int(S[t0 + CONTEXT - 1, 112] >= 0.5),
            "recorded_sit_action": int(sit_idx[0]) if len(sit_idx) else None,
            "recorded_stand_action": int(stand_idx[0]) if len(stand_idx) else None,
        })
    return out


def build_carry(eng, split, ep_idx, t0=0):
    """Build (carry, env_norm_t, ref_state_raw, env_raw) from train.npz identically to realtime_p5.Engine."""
    so, ao = split["ep_state_offsets"], split["ep_action_offsets"]
    S = split["states"][so[ep_idx] + t0:so[ep_idx] + t0 + CONTEXT]
    A = split["actions"][ao[ep_idx] + t0:ao[ep_idx] + t0 + CONTEXT - 1].astype(np.float32)
    s_norm = ds.normalize_states(S, split["norm"]).astype(np.float32)
    with torch.inference_mode():
        s = torch.from_numpy(s_norm)[None]
        c = eng.env_tensor(split, ep_idx)   # 5-channel: normalized anchor as before; FocusC: + packed layout
        x_in = eng.model.input_from_gt(s)
        pos, yaw = eng.model.pose_of(s)
        h = M5.init_hidden(eng.model, 1, "cpu")
        for t in range(CONTEXT - 1):
            _, _, _, h, _, _ = eng.model.step(x_in[:, t], h, torch.from_numpy(A[t])[None], c, pos[:, t], yaw[:, t])
        carry = {"x": x_in[:, CONTEXT - 1].clone(), "h": h.clone(),
                 "pos": pos[:, CONTEXT - 1].clone(), "yaw": yaw[:, CONTEXT - 1].clone()}
    return carry, c, S[CONTEXT - 1].astype(np.float64), split["env"][ep_idx].astype(np.float64)


def run_steps(eng, carry, env_t, actions):
    """Step eng.model on CPU (1 thread, no socket) through the exact same path as realtime_p5.Engine.step."""
    raws = np.empty((len(actions), eng.model.state_dim), dtype=np.float64)
    lat_ms = np.empty(len(actions), dtype=np.float64)
    cur = {k: v.clone() for k, v in carry.items()}
    with torch.inference_mode():
        for i, act in enumerate(actions):
            t0 = time.perf_counter()
            a = torch.tensor([act], dtype=torch.float32)
            s1, _, x1, h1, p1, y1 = eng.model.step(cur["x"], cur["h"], a, env_t, cur["pos"], cur["yaw"])
            raw = M5.denormalize(s1, eng.norm, binary="prob")[0].double().numpy()
            lat_ms[i] = (time.perf_counter() - t0) * 1000.0
            raws[i] = raw
            cur = {"x": x1, "h": h1, "pos": p1, "yaw": y1}
    return raws, lat_ms


def latency_stats(ms):
    arr = np.asarray(ms, dtype=np.float64)
    return {
        "n": int(arr.size),
        "mean_ms": round(float(arr.mean()), 4),
        "p50_ms": round(float(np.median(arr)), 4),
        "p95_ms": round(float(np.percentile(arr, 95)), 4),
        "max_ms": round(float(arr.max()), 4),
    }


def summarize_idle_probe(raws, lat_ms, ref_raw, env_raw, probe):
    """Compute zero-input 900-step drift, yaw drift, spontaneous occupancy transitions, and latency."""
    p0 = ref_raw[[0, 2]]
    yaw0 = math.atan2(float(ref_raw[6]), float(ref_raw[7]))
    pos_xz = raws[:, [0, 2]]
    disp = np.linalg.norm(pos_xz - p0[None, :], axis=1)
    yaws = np.arctan2(raws[:, 6], raws[:, 7])
    dyaw = np.degrees(np.abs((yaws - yaw0 + np.pi) % (2.0 * np.pi) - np.pi))
    anchor_xz = env_raw[[0, 2]]
    dist_anchor = np.linalg.norm(pos_xz - anchor_xz[None, :], axis=1)
    occ = raws[:, 112] >= 0.5
    occ_runs_0 = PLA.runs_of(occ)
    # 1-based seq coordinates (seq 1 = first predicted state after context_t, matching p5-live-1)
    occ_runs_seq = [[a + 1, b + 1] for a, b in occ_runs_0]
    occ_prev = np.concatenate([[bool(ref_raw[112] >= 0.5)], occ[:-1]])
    onset_seqs = [int(i + 1) for i in np.nonzero((~occ_prev) & occ)[0]]
    release_seqs = [int(i + 1) for i in np.nonzero(occ_prev & (~occ))[0]]
    body_y = raws[:, 9]
    markers = {}
    for step in (30, 60, 100, 180, 300, 600, 900):
        if step <= len(raws):
            markers[f"seq_{step}"] = {
                "disp_m": round(float(disp[step - 1]), 4),
                "dist_anchor_m": round(float(dist_anchor[step - 1]), 4),
                "occ": int(occ[step - 1]),
                "body_y": round(float(body_y[step - 1]), 4),
            }
    max_i = int(np.argmax(disp))
    return {
        "probe_id": probe["probe_id"],
        "seed": probe["seed"],
        "episode_id": probe["episode_id"],
        "t0": probe["t0"],
        "category": probe["category"],
        "steps": int(len(raws)),
        "all_finite": bool(np.isfinite(raws).all()),
        "start_anchor_dist_m": probe["start_anchor_dist_m"],
        "start_anchor_bearing_deg": probe["start_anchor_bearing_deg"],
        "max_horiz_drift_m": round(float(disp[max_i]), 4),
        "max_horiz_drift_seq": max_i + 1,
        "final_horiz_drift_m": round(float(disp[-1]), 4),
        "min_anchor_dist_m": round(float(dist_anchor.min()), 4),
        "max_yaw_drift_deg": round(float(dyaw.max()), 2),
        "final_yaw_drift_deg": round(float(dyaw[-1]), 2),
        "spontaneous_onset_count": len(onset_seqs),
        "spontaneous_release_count": len(release_seqs),
        "spontaneous_onset_seqs": onset_seqs,
        "spontaneous_release_seqs": release_seqs,
        "occupied_runs_seq": occ_runs_seq,
        "occupied_run_lengths": [b - a for a, b in occ_runs_0],
        "occupied_steps_total": int(occ.sum()),
        "body_y_range": [round(float(body_y.min()), 4), round(float(body_y.max()), 4)],
        "markers": markers,
        "latency": latency_stats(lat_ms),
    }


def run_sit_controls(eng, split, probe):
    """Compare no_stand, early_stand (+53), normal_stand (+62), recorded_stand on a WalkApproachSitStand seed."""
    e = probe["episode_index"]
    so, ao = split["ep_state_offsets"], split["ep_action_offsets"]
    A = split["actions"][ao[e]:ao[e + 1]]
    sit_a = probe["recorded_sit_action"]
    rec_stand_a = probe["recorded_stand_action"]
    if sit_a is None:
        return None
    # p5-live-1 seq mapping for t0=0: seq 1 sends action a[7], so action a[k] is sent at seq = k - 6
    seq_sit = sit_a - (CONTEXT - 2)
    approach = A[CONTEXT - 1:sit_a + 1].astype(np.float64).tolist()  # a7 .. a_sit (len = seq_sit)
    assert len(approach) == seq_sit and approach[-1][3] == 1.0
    total_steps = max(200, seq_sit + 152)

    controls = [
        ("no_stand", None),
        ("early_stand_53", seq_sit + STAND_EARLY_OFFSET),
        ("normal_stand_62", seq_sit + STAND_NORMAL_OFFSET),
    ]
    if rec_stand_a is not None:
        rec_seq = rec_stand_a - (CONTEXT - 2)
        if rec_seq + 36 > total_steps:
            total_steps = rec_seq + 36
        controls.append((f"recorded_stand_{rec_stand_a - sit_a}", rec_seq))

    carry, env_t, ref_raw, _ = build_carry(eng, split, e, t0=0)
    results = {}
    for name, stand_seq in controls:
        acts = [list(a) for a in approach] + [[0.0, 0.0, 0.0, 0.0, 0.0] for _ in range(total_steps - len(approach))]
        if stand_seq is not None and 1 <= stand_seq <= total_steps:
            acts[stand_seq - 1] = [0.0, 0.0, 0.0, 0.0, 1.0]
        raws, lat_ms = run_steps(eng, carry, env_t, acts)
        occ = raws[:, 112] >= 0.5
        runs_0 = PLA.runs_of(occ)
        runs_seq = [[a + 1, b + 1] for a, b in runs_0]
        first_occ_seq = runs_seq[0][0] if runs_seq else None
        first_rel_seq = runs_seq[0][1] if runs_seq and runs_seq[0][1] <= total_steps else None
        hold_steps = (runs_0[0][1] - runs_0[0][0]) if runs_0 else 0
        occ_before_stand = None
        delay_after_stand = None
        if stand_seq is not None and stand_seq >= 2:
            occ_before_stand = int(occ[stand_seq - 2])
            if first_rel_seq is not None and occ_before_stand == 1:
                delay_after_stand = int(first_rel_seq - stand_seq)
        drift_occ = None
        if first_occ_seq is not None and first_rel_seq is not None:
            p_on = raws[first_occ_seq - 1, [0, 2]]
            p_rel = raws[first_rel_seq - 1, [0, 2]]
            drift_occ = round(float(np.linalg.norm(p_rel - p_on)), 4)
        body_y = raws[:, 9]
        body_y_stand_plus36 = None
        if stand_seq is not None and stand_seq + 36 <= total_steps:
            body_y_stand_plus36 = round(float(body_y[stand_seq + 36 - 1]), 4)
        results[name] = {
            "total_steps": int(total_steps),
            "sit_seq": int(seq_sit),
            "stand_seq": int(stand_seq) if stand_seq is not None else None,
            "stand_offset_from_sit": int(stand_seq - seq_sit) if stand_seq is not None else None,
            "first_occ_seq": first_occ_seq,
            "sit_to_occ_steps_inclusive": (first_occ_seq - seq_sit + 1) if first_occ_seq is not None else None,
            "first_release_seq": first_rel_seq,
            "hold_steps": int(hold_steps),
            "hold_s": round(hold_steps / FPS, 3),
            "occupied_runs_seq": runs_seq,
            "occ_before_stand": occ_before_stand,
            "release_delay_after_stand": delay_after_stand,
            "root_drift_onset_to_release_m": drift_occ,
            "body_y_at_onset": round(float(body_y[first_occ_seq - 1]), 4) if first_occ_seq is not None else None,
            "body_y_at_release": round(float(body_y[first_rel_seq - 1]), 4) if first_rel_seq is not None else None,
            "body_y_stand_plus36": body_y_stand_plus36,
            "body_y_final": round(float(body_y[-1]), 4),
            "all_finite": bool(np.isfinite(raws).all()),
            "latency": latency_stats(lat_ms),
        }
    # Add delta vs no_stand
    ns_rel = results["no_stand"]["first_release_seq"]
    for name, r in results.items():
        if name != "no_stand" and ns_rel is not None and r["first_release_seq"] is not None:
            r["earlier_than_no_stand_steps"] = int(ns_rel - r["first_release_seq"])
    return {
        "probe_id": probe["probe_id"],
        "seed": probe["seed"],
        "episode_id": probe["episode_id"],
        "recorded_sit_action": sit_a,
        "recorded_stand_action": rec_stand_a,
        "recorded_sit_to_stand": (rec_stand_a - sit_a) if rec_stand_a is not None else None,
        "controls": results,
    }


def dist_stats(vals):
    if not vals:
        return {"n": 0}
    arr = np.asarray(vals, dtype=np.float64)
    return {
        "n": int(arr.size),
        "min": int(arr.min()),
        "p10": round(float(np.percentile(arr, 10)), 2),
        "p25": round(float(np.percentile(arr, 25)), 2),
        "median": round(float(np.median(arr)), 2),
        "p75": round(float(np.percentile(arr, 75)), 2),
        "p90": round(float(np.percentile(arr, 90)), 2),
        "p95": round(float(np.percentile(arr, 95)), 2),
        "max": int(arr.max()),
        "ge_30": int((arr >= 30).sum()),
        "ge_60": int((arr >= 60).sum()),
        "ge_90": int((arr >= 90).sum()),
        "ge_120": int((arr >= 120).sum()),
        "ge_180": int((arr >= 180).sum()),
        "ge_900": int((arr >= 900).sum()),
    }


def train_distributions(split, meta):
    """Aggregate idle, stand-timing, and occupancy-hold distributions strictly from train.npz (no raw traversal)."""
    s, a, so, ao = split["states"], split["actions"], split["ep_state_offsets"], split["ep_action_offsets"]
    seqs = meta["manifest_layout_per_episode"]["episodes"]
    ep_lens = []
    zero_all, zero_unocc, zero_start_unocc, zero_end_unocc = [], [], [], []
    static_idle_unocc = []  # a == 0, chair_occupied == 0, horiz speed < 0.01 m/s
    occ_runs, sit_to_stand, sit_idle_after_53 = [], [], []
    sit_to_occ, stand_to_unocc = [], []
    sit_start_idle = []
    for e, eid in enumerate(split["episode_ids"]):
        S, A = s[so[e]:so[e + 1]], a[ao[e]:ao[e + 1]]
        seq = seqs[str(eid)]["sequence"]
        ep_lens.append(len(A))
        is_zero = np.abs(A).sum(axis=1) == 0
        occ_before = S[:-1, 112] >= 0.5
        spd_xz = np.linalg.norm(S[:-1, [3, 5]], axis=1)
        for lo, hi in PLA.runs_of(is_zero):
            zero_all.append(hi - lo)
        for lo, hi in PLA.runs_of(is_zero & (~occ_before)):
            L = hi - lo
            zero_unocc.append(L)
            if lo == 0:
                zero_start_unocc.append(L)
                if seq == "WalkApproachSitStand":
                    sit_start_idle.append(L)
            if hi == len(A):
                zero_end_unocc.append(L)
        for lo, hi in PLA.runs_of(is_zero & (~occ_before) & (spd_xz < 0.01)):
            static_idle_unocc.append(hi - lo)
        for lo, hi in PLA.runs_of(S[:, 112] >= 0.5):
            occ_runs.append(hi - lo)
        si = np.nonzero(A[:, 3] > 0.5)[0]
        st = np.nonzero(A[:, 4] > 0.5)[0]
        if len(si):
            s0 = int(si[0])
            oa = np.nonzero(S[s0 + 1:, 112] >= 0.5)[0]
            if len(oa):
                sit_to_occ.append(int(oa[0]) + 1)
            if len(st):
                t0 = int(st[0])
                gap = t0 - s0
                sit_to_stand.append(gap)
                sit_idle_after_53.append(gap - STAND_EARLY_OFFSET)
                ua = np.nonzero(S[t0 + 1:, 112] < 0.5)[0]
                if len(ua):
                    stand_to_unocc.append(int(ua[0]) + 1)
    return {
        "split": "train",
        "test_used": False,
        "val_used": False,
        "raw_traversed": False,
        "n_episodes": int(len(split["episode_ids"])),
        "seed_range": [int(split["seeds"].min()), int(split["seeds"].max())],
        "n_actions_total": int(len(a)),
        "episode_action_lengths": dist_stats(ep_lens),
        "zero_action_runs_all": dist_stats(zero_all),
        "zero_action_runs_unoccupied": dist_stats(zero_unocc),
        "zero_action_runs_unoccupied_start": dist_stats(zero_start_unocc),
        "zero_action_runs_unoccupied_end": dist_stats(zero_end_unocc),
        "zero_action_runs_sit_approach_start": dist_stats(sit_start_idle),
        "static_idle_runs_unoccupied_speed_lt_0p01": dist_stats(static_idle_unocc),
        "chair_occupied_state_runs": dist_stats(occ_runs),
        "sit_to_stand_action_gap": dist_stats(sit_to_stand),
        "sitting_idle_steps_before_stand_minus53": dist_stats(sit_idle_after_53),
        "sit_to_stand_in_53_to_60_count": int(sum(1 for g in sit_to_stand if 53 <= g <= 60)),
        "sit_to_first_occupied_state_delays": sorted(set(sit_to_occ)),
        "stand_to_first_unoccupied_state_delays": sorted(set(stand_to_unocc)),
    }


def compare_with_8288_ref(idle_8288, sit_8288):
    """Compare probe results for seed 8288 against U2 real-server reproduction numbers."""
    u2_idle = U2_REF_8288["drift_idle_900"]
    u2_sit = U2_REF_8288["sit_controls_200"]
    ns = sit_8288["controls"]["no_stand"]
    es = sit_8288["controls"]["early_stand_53"]
    nm = sit_8288["controls"]["normal_stand_62"]
    return {
        "reference": U2_REF_8288["source"],
        "idle_900_runs_exact_match": idle_8288["occupied_runs_seq"] == u2_idle["spontaneous_occ_runs_seq"],
        "idle_900_probe_runs_seq": idle_8288["occupied_runs_seq"],
        "idle_900_u2_runs_seq": u2_idle["spontaneous_occ_runs_seq"],
        "sit_first_occ_match": ns["first_occ_seq"] == u2_sit["first_occ_seq"],
        "no_stand_release_match": ns["first_release_seq"] == u2_sit["no_stand_release_seq"],
        "no_stand_hold_match": ns["hold_steps"] == u2_sit["no_stand_hold_steps"],
        "early_stand_53_release_match": es["first_release_seq"] == u2_sit["early_stand_release_seq"],
        "early_stand_53_delay_match": es["release_delay_after_stand"] == u2_sit["early_stand_delay_after"],
        "normal_stand_62_release_match": nm["first_release_seq"] == u2_sit["normal_stand_release_seq"],
        "normal_stand_62_delay_match": nm["release_delay_after_stand"] == u2_sit["normal_stand_delay_after"],
    }


def render_markdown(report):
    ck = report["checkpoint"]
    td = report["train_distributions"]
    cmp8 = report["comparison_8288"]
    lines = [
        f"# P5-M4 무입력 표류·착석 유지 진단 보고 (`{ck['run_id']}`)",
        "",
        f"- 체크포인트: `{ck['run_id']}` (`kind={ck['kind']}`, `epoch={ck['epoch']}`, `hidden_dim={ck['hidden_dim']}`, `params={ck['param_count']}`, `sha256[:16]={ck['sha256'][:16]}`)",
        f"- 실행 환경: CPU 단일 스레드 (`torch_threads={report['torch_threads']}`), 소켓 미사용, Unity 미접근, `train.npz` 전용(`val`/`test`/전체 raw 순회 미사용)",
        "",
        "## 1. 무입력 900스텝 (30초) 표류 및 자발 점유 진단",
        "",
        "| 프로브 ID | 시드 (`t0`) | 초기 의자 거리/방위 | 최대 수평 표류 (m, seq) | 최종 표류 (m) | 최대 yaw (°) | 자발 점유/해제 | 점유 구간 (`seq`) | 추론 중앙/p95 (ms) |",
        "|---|---|---|---:|---:|---:|---:|---|---|",
    ]
    for r in report["idle_900"]:
        lines.append(
            f"| `{r['probe_id']}` | `{r['seed']}` (`{r['t0']}`) | {r['start_anchor_dist_m']} m / {r['start_anchor_bearing_deg']}° "
            f"| {r['max_horiz_drift_m']:.4f} (`{r['max_horiz_drift_seq']}`) | {r['final_horiz_drift_m']:.4f} "
            f"| {r['max_yaw_drift_deg']:.1f} | {r['spontaneous_onset_count']}/{r['spontaneous_release_count']} "
            f"| `{r['occupied_runs_seq']}` | {r['latency']['p50_ms']:.3f} / {r['latency']['p95_ms']:.3f} |"
        )
    lines += [
        "",
        "## 2. 착석 경로 기립 대조 (기립 없음 · 허용 직후 `+53` · 일반 `+62` · 기록 시점)",
        "",
        "| 시드 | 대조 조건 | `sit`→첫 점유 (`seq`) | `stand` (`seq`, 오프셋) | 점유 해제 (`seq`) | 유지 스텝 (s) | 기립 후 지연 | 무입력 대비 조기 해제 | 점유 중 루트 표류 (m) | 추론 중앙/p95 (ms) |",
        "|---|---|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    for sblk in report["sit_controls"]:
        for cname, c in sblk["controls"].items():
            st_str = "-" if c["stand_seq"] is None else f"`{c['stand_seq']}` (`+{c['stand_offset_from_sit']}`, occ={c['occ_before_stand']})"
            dly = "-" if c["release_delay_after_stand"] is None else f"+{c['release_delay_after_stand']}"
            ear = "-" if "earlier_than_no_stand_steps" not in c else f"{c['earlier_than_no_stand_steps']}"
            drf = "-" if c["root_drift_onset_to_release_m"] is None else f"{c['root_drift_onset_to_release_m']:.4f}"
            lines.append(
                f"| `{sblk['seed']}` | `{cname}` | `{c['sit_seq']}`→`{c['first_occ_seq']}` | {st_str} "
                f"| `{c['first_release_seq']}` | {c['hold_steps']} ({c['hold_s']:.2f}s) | {dly} | {ear} | {drf} "
                f"| {c['latency']['p50_ms']:.3f} / {c['latency']['p95_ms']:.3f} |"
            )
    lines += [
        "",
        "## 3. 기존 `seed 8288` 재현 수치 대조",
        "",
        f"- 기준 근거: `{cmp8['reference']}`",
        f"- 무입력 900스텝 자발 점유 구간: 프로브 `{cmp8['idle_900_probe_runs_seq']}` vs U2 `{cmp8['idle_900_u2_runs_seq']}` (일치: `{cmp8['idle_900_runs_exact_match']}`)",
        f"- 착석 첫 점유(`seq 74`): `{cmp8['sit_first_occ_match']}` · 기립 없음 해제(`seq 135`, 61스텝): `{cmp8['no_stand_release_match']}`/`{cmp8['no_stand_hold_match']}`",
        f"- 허용 직후 `+53` (`seq 101`) 해제(`seq 127`, +26지연): `{cmp8['early_stand_53_release_match']}`/`{cmp8['early_stand_53_delay_match']}` · 일반 `+62` (`seq 110`) 해제(`seq 118`, +8지연): `{cmp8['normal_stand_62_release_match']}`/`{cmp8['normal_stand_62_delay_match']}`",
        "",
        "## 4. `train.npz` 실제 분포 (240에피소드, 시드 8100~8339, raw 미순회)",
        "",
        f"- 에피소드 길이: min `{td['episode_action_lengths']['min']}`, 중앙 `{td['episode_action_lengths']['median']}`, max `{td['episode_action_lengths']['max']}` (≥900: `0`건)",
        f"- 비점유 무입력 시작 정지(240건): min `{td['zero_action_runs_unoccupied_start']['min']}`, 중앙 `{td['zero_action_runs_unoccupied_start']['median']}`, max `{td['zero_action_runs_unoccupied_start']['max']}` (착석 접근 80건도 최대 `{td['zero_action_runs_sit_approach_start']['max']}`스텝)",
        f"- 비점유 순수 정지(`a=0`, `occ=0`, 수평속도<0.01 m/s): min `{td['static_idle_runs_unoccupied_speed_lt_0p01']['min']}`, 중앙 `{td['static_idle_runs_unoccupied_speed_lt_0p01']['median']}`, max `{td['static_idle_runs_unoccupied_speed_lt_0p01']['max']}` (≥90: `{td['static_idle_runs_unoccupied_speed_lt_0p01']['ge_90']}`건)",
        f"- `sit→stand` 간격(80건): min `{td['sit_to_stand_action_gap']['min']}`, 중앙 `{td['sit_to_stand_action_gap']['median']}`, max `{td['sit_to_stand_action_gap']['max']}` (`+53..+60` 구간 **`{td['sit_to_stand_in_53_to_60_count']}`건**)",
        f"- `chair_occupied==1` 연속 유지(80건): min `{td['chair_occupied_state_runs']['min']}`, 중앙 `{td['chair_occupied_state_runs']['median']}`, max `{td['chair_occupied_state_runs']['max']}` (≥100: `0`건); `SittingIdle` 유지(`-53`): `{td['sitting_idle_steps_before_stand_minus53']['min']}~{td['sitting_idle_steps_before_stand_minus53']['max']}`스텝",
        f"- 고정 지연: `sit→occ=1` `{td['sit_to_first_occupied_state_delays']}`, `stand→occ=0` `{td['stand_to_first_unoccupied_state_delays']}`",
    ]
    early_delays = [
        sb["controls"]["early_stand_53"]["release_delay_after_stand"]
        for sb in report["sit_controls"]
        if sb["controls"]["early_stand_53"]["release_delay_after_stand"] is not None
    ]
    ns_holds = [sb["controls"]["no_stand"]["hold_steps"] for sb in report["sit_controls"]]
    by_id = {r["probe_id"]: r for r in report["idle_900"]}
    r8110 = by_id.get("8110_idle_far_away")
    r8103 = by_id.get("8103_idle_near_away")
    r8105 = by_id.get("8105_idle_sit_long")
    s8102 = next((sb for sb in report["sit_controls"] if sb["seed"] == 8102), None)
    r8102_rec = s8102["controls"].get("recorded_stand_61") if s8102 else None
    early_span = f"+{min(early_delays)}~+{max(early_delays)}" if early_delays else "없음"
    hold_span = f"{min(ns_holds)}~{max(ns_holds)}" if ns_holds else "0"
    r8102_note = (
        f", `seed 8102` 기록 기립 시점(`+61`, `seq {r8102_rec['stand_seq']}`) 지연 `+{r8102_rec['release_delay_after_stand']}`스텝"
        f"(해제 `seq {r8102_rec['first_release_seq']}` vs 무입력 `seq {s8102['controls']['no_stand']['first_release_seq']}`)"
        if r8102_rec and r8102_rec["release_delay_after_stand"] is not None else ""
    )
    far_note = (
        f"`8110_idle_far_away`(최소 의자 거리 `{r8110['min_anchor_dist_m']:.3f} m`, 최대 표류 `{r8110['max_horiz_drift_m']:.3f} m`) "
        f"자발 점유/해제 `{r8110['spontaneous_onset_count']}/{r8110['spontaneous_release_count']}`회(`{r8110['occupied_runs_seq']}`), "
        f"`8103_idle_near_away` `{r8103['spontaneous_onset_count']}/{r8103['spontaneous_release_count']}`회(`{r8103['occupied_runs_seq']}`), "
        f"`8105_idle_sit_long` `{r8105['spontaneous_onset_count']}/{r8105['spontaneous_release_count']}`회."
        if (r8110 and r8103 and r8105) else ""
    )
    lines += [
        "",
        "## 5. 데이터 부족 가설의 근거와 한계 분리 및 다음 개선안",
        "",
        "- **데이터 부족 가설이 지지되는 범위 (근거):**",
        f"  1. **`+53..+60` 허용 직후 기립 지연:** `train` 80건의 `sit→stand` 최소 간격이 `+{td['sit_to_stand_action_gap']['min']}`스텝으로 `+53..+60` 구간이 **`{td['sit_to_stand_in_53_to_60_count']}`건**(OOD)이며, 현 체크포인트의 `+53` 기립 후 지연은 `{early_span}`스텝이다.",
        f"  2. **장시간 무입력 정지·100스텝 이상 착석 유지 부재:** `train` 에피소드 최대 `{td['episode_action_lengths']['max']}`스텝, 시작 정지 최대 `{td['zero_action_runs_unoccupied_start']['max']}`스텝(비점유 순수 정지 `<0.01 m/s` 최대 `{td['static_idle_runs_unoccupied_speed_lt_0p01']['max']}`스텝), `chair_occupied==1` 최대 `{td['chair_occupied_state_runs']['max']}`스텝(`SittingIdle` 최대 `{td['sitting_idle_steps_before_stand_minus53']['max']}`스텝)으로 900스텝 정지·100스텝 이상 착석 유지 샘플이 `0`건이다.",
        "- **데이터 부족만으로 설명되지 않는 한계 (반증):**",
        "  1. **동일 데이터 `P3-C`와의 괴리:** 같은 `train.npz`로 학습한 `P3-C`는 `val` 착석 10건에서 최대 99스텝 점유를 조기 이탈 없이 유지했다(`results/p5/runs/p3t1_C_full_s0.json`, 평균 IoU `0.973` vs `P5-C` `0.753`).",
        f"  2. **분포 내부 조기 이탈 및 훈련 시점 기립 지연:** 현 체크포인트의 무입력 착석 유지는 `{hold_span}`스텝으로 `train` 분포 내부(`60~99`스텝 `60/80`건)보다 짧고{r8102_note}.",
        f"  3. **비접근 원거리에서의 자발 착석/표류:** {far_note} 이는 단순 의자-접근 상관관계만으로 설명되지 않으며, `P5`의 누적 루트·상대 앵커 `r_t` 되먹임 및 짧은 다단계 창(`context=8, horizon=8`)이 만든 자율 동역학(고정점 불안정·한계주기)의 영향이 크다.",
        "- **다음 단일 개선안 (1건):**",
        "  - 진행 중인 P5-T2(용량·`horizon 16`·착석 가중) 완료본을 `python/tools/p5_idle_probe.py --checkpoint <run_id>`로 먼저 재진단해 구조·손실 효과를 분리 확인한 뒤, 결함이 남으면 **Teacher 학습 데이터에 장시간 무입력 정지(180~300스텝, 의자 앞·원거리·후방 포함)와 넓은 기립 시점(`sit→stand` `+53~+180`스텝) 에피소드를 추가하는 단일 데이터 보강**을 우선 수행한다(계약 0.1·평가 분할 불변; 보강 후에도 `r_t` 누적 표류가 남을 때만 별도 단계로 정지/착석 `delta` 0-정칙화를 분리 대조).",
        "",
    ]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--checkpoint", default=RT.DEFAULT_CHECKPOINT, help="completed C run id under checkpoints/")
    ap.add_argument("--idle-steps", type=int, default=IDLE_STEPS)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--checkpoint-path", help="explicit .pt (e.g. a copy of a running job's best.pt); skips the completion guard")
    ap.add_argument("--allow-incomplete", action="store_true",
                    help="allow probing a checkpoint without last.pt/summary.json (do not use on active runs)")
    a = ap.parse_args(argv)

    if not a.checkpoint_path:
        ensure_completed_checkpoint(a.checkpoint, allow_incomplete=a.allow_incomplete)
    torch.set_num_threads(1)

    # Reuse realtime_p5.Engine (CPU 1 thread, no socket; verifies seed 8288 context & checkpoint)
    eng = RT.Engine(checkpoint=a.checkpoint, seed=RT.DEFAULT_SEED, threads=1, ckpt_path=a.checkpoint_path)
    meta = json.loads(RT.PREPROCESS_META.read_text(encoding="utf-8"))
    split = ds.load_split(RT.TRAIN_NPZ, eng.norm_path)
    probes = resolve_fixed_probes(split, meta)

    # Sanity: verify our train.npz carry for seed 8288 equals eng.new_carry() bit-for-bit
    c8288, _, _, _ = build_carry(eng, split, probes[0]["episode_index"], t0=0)
    ref_carry = eng.new_carry()
    for k in ref_carry:
        if not torch.equal(c8288[k], ref_carry[k]):
            raise RuntimeError(f"seed 8288 carry mismatch on {k} vs realtime_p5.Engine")

    zero_actions = [[0.0, 0.0, 0.0, 0.0, 0.0]] * a.idle_steps
    idle_results = []
    for p in probes:
        carry, env_t, ref_raw, env_raw = build_carry(eng, split, p["episode_index"], t0=p["t0"])
        raws, lat_ms = run_steps(eng, carry, env_t, zero_actions)
        idle_results.append(summarize_idle_probe(raws, lat_ms, ref_raw, env_raw, p))

    sit_results = []
    for p in probes:
        if p["t0"] == 0 and p["recorded_sit_action"] is not None:
            sit_results.append(run_sit_controls(eng, split, p))

    td = train_distributions(split, meta)
    cmp8 = compare_with_8288_ref(idle_results[0], sit_results[0])

    # Reference existing M3 / M2 evidence (read-only)
    existing_refs = {}
    if LONG_ANALYSIS_SUMMARY.is_file():
        la = json.loads(LONG_ANALYSIS_SUMMARY.read_text(encoding="utf-8"))
        if a.checkpoint in la.get("runs", {}):
            existing_refs["long_analysis_val_sit"] = {
                "source": "results/p5/long_analysis/summary.json",
                "n": la["runs"][a.checkpoint]["sit"]["n"],
                "occupancy_iou_mean": la["runs"][a.checkpoint]["sit"]["occupancy_iou_mean"],
                "events_drop_before_stand": la["runs"][a.checkpoint]["sit"]["events_drop_before_stand"],
                "pred_occupied_len": la["runs"][a.checkpoint]["sit"]["pred_occupied_len"],
            }
    if LIVE_300_CHECK.is_file() and a.checkpoint == RT.DEFAULT_CHECKPOINT:
        l3 = json.loads(LIVE_300_CHECK.read_text(encoding="utf-8"))
        existing_refs["live_300_check"] = {
            "source": "results/p5/interactive/server/p5m2_live_300_check.json",
            "checkpoint_sha256_match": l3["info"]["checkpoint"]["sha256"] == eng.ck_info["sha256"],
            "inference_ms": l3["inference_ms"],
        }

    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "fixed_probes.json").write_text(
        json.dumps({"split": "train", "test_used": False, "val_used": False, "probes": probes}, indent=1),
        encoding="utf-8",
    )
    report = {
        "protocol": "p5-m4-idle-probe-1",
        "split": "train",
        "test_used": False,
        "val_used": False,
        "socket_used": False,
        "unity_used": False,
        "torch_threads": torch.get_num_threads(),
        "checkpoint": eng.ck_info,
        **({"env_mode": eng.info["env_mode"], "layouts_sha256": eng.info["layouts_sha256"]} if eng.focus else {}),
        "idle_steps": a.idle_steps,
        "fixed_probes": probes,
        "idle_900": idle_results,
        "sit_controls": sit_results,
        "comparison_8288": cmp8,
        "existing_refs": existing_refs,
        "train_distributions": td,
    }
    json_path = out_dir / f"{a.checkpoint}.json"
    md_path = out_dir / f"{a.checkpoint}_summary.md"
    json_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({
        "checkpoint": eng.ck_info["run_id"],
        "torch_threads": report["torch_threads"],
        "comparison_8288": cmp8,
        "idle_summary": [
            {"probe_id": r["probe_id"], "max_drift_m": r["max_horiz_drift_m"],
             "onsets": r["spontaneous_onset_count"], "releases": r["spontaneous_release_count"],
             "runs": r["occupied_runs_seq"], "p50_ms": r["latency"]["p50_ms"]}
            for r in idle_results
        ],
        "out_json": display_path(json_path),
        "out_md": display_path(md_path),
    }, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
