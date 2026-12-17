#!/usr/bin/env python3
"""P1-P2 batch aggregation (standard library only, read-only on data/raw).

Aggregates exactly one batch folder (non-recursive, files named <prefix>_*.json) and
cross-checks it against the Unity batch manifest. Nothing outside the folder is read
as data, so earlier recordings and other batches cannot be mixed in.

    python aggregate_batch.py --batch-dir data/raw/p1t7_v3 --prefix p1t7_v3 \
        --manifest results/roundtrip/p1t7/manifest.json --out-dir data/metadata/p1p2_p1t7_v3

Writes into --out-dir:
  validation_report.json / .txt  validate_recording.py --require-eligible output (exit code kept)
  aggregate.json                 per-episode and batch figures (all measured, none enforced)
  inputs.json                    sha256 of every input file and of the tools used

Reported per episode and in total:
  - validator result, motion_source eligibility, exclusion-list status
  - T+1: len(states) == len(actions) + 1, actions[t].t == t, states[t].t == t
  - manifest match: file sha256, seed (meta.generator.seed and file name), sequence,
    state count, start root position
  - action distribution: active ratio per channel, value histograms, raw vs accepted
    sit/stand counts (raw from debug.raw_action)
  - horizontal root speed from root_position differences (m/s): quantiles, histogram
  - accepted sit/stand vs actual chair_occupied 0->1 / 1->0 transitions and delays
"""
import argparse
import hashlib
import io
import json
import math
import re
import sys
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_recording as vr  # noqa: E402

SPEED_BINS = [0.0, 0.05, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0]
MF_BINS = [0.0, 0.25, 0.5, 0.75, 1.0]
TURN_BINS = [-1.0, -0.5, 0.0, 0.5, 1.0]


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def quantiles(vals):
    if not vals:
        return None
    s = sorted(vals)
    def q(p):
        i = (len(s) - 1) * p
        lo, hi = math.floor(i), math.ceil(i)
        return s[lo] + (s[hi] - s[lo]) * (i - lo)
    return {"n": len(s), "min": s[0], "p05": q(0.05), "p25": q(0.25), "median": q(0.5),
            "p75": q(0.75), "p95": q(0.95), "max": s[-1], "mean": sum(s) / len(s)}


def histogram(vals, edges):
    """Bins [e0,e1), ..., last bin closed; values outside go to 'below'/'above'."""
    counts = [0] * (len(edges) - 1)
    below = above = 0
    for v in vals:
        if v < edges[0]:
            below += 1
        elif v > edges[-1]:
            above += 1
        else:
            for i in range(len(edges) - 1):
                if v < edges[i + 1] or i == len(edges) - 2:
                    counts[i] += 1
                    break
    return {"edges": edges, "counts": counts, "below": below, "above": above}


def transitions(occ):
    up = [t for t in range(1, len(occ)) if occ[t - 1] == 0 and occ[t] == 1]
    down = [t for t in range(1, len(occ)) if occ[t - 1] == 1 and occ[t] == 0]
    return up, down


def episode_figures(path, data, manifest_trial, fps):
    meta = data.get("meta", {})
    actions = data.get("actions", [])
    states = data.get("states", [])
    f = {"file": path.name}
    # T+1
    f["T_actions"] = len(actions)
    f["states"] = len(states)
    f["t_plus_1"] = len(states) == len(actions) + 1
    f["action_t_contiguous"] = all(isinstance(a, dict) and a.get("t") == i for i, a in enumerate(actions))
    f["state_t_contiguous"] = all(isinstance(s, dict) and s.get("t") == i for i, s in enumerate(states))
    # manifest
    gen = meta.get("generator") or {}
    m = re.search(r"_(\d+)$", path.stem)
    f["seed_meta"] = gen.get("seed")
    f["seed_filename"] = int(m.group(1)) if m else None
    f["sequence"] = gen.get("sequence")
    f["sha256"] = sha256_file(path)
    if manifest_trial is None:
        f["manifest"] = {"found": False}
    else:
        st = manifest_trial.get("start") or {}
        r0 = states[0].get("root_position") if states else None
        start_err = None
        if isinstance(r0, list) and len(r0) == 3 and all(k in st for k in "xyz"):
            start_err = max(abs(r0[0] - st["x"]), abs(r0[1] - st["y"]), abs(r0[2] - st["z"]))
        f["manifest"] = {
            "found": True,
            "attempt": manifest_trial.get("attempt"),
            "sha256_match": manifest_trial.get("sha256") == f["sha256"],
            "seed_match": manifest_trial.get("seed") == f["seed_meta"] == f["seed_filename"],
            "sequence_match": manifest_trial.get("sequence") == f["sequence"],
            "states_match": manifest_trial.get("states") == len(states),
            "start_max_abs_err_m": start_err,
        }
    # actions
    ch = ("moveForward", "turn", "run", "sit", "stand")
    vals = {k: [a.get(k, 0) for a in actions] for k in ch}
    f["active_steps"] = {k: sum(1 for v in vals[k] if v != 0) for k in ch}
    raw = [((a.get("debug") or {}).get("raw_action") or {}) for a in actions]
    f["raw_sit"] = sum(1 for r in raw if r.get("sit") == 1)
    f["raw_stand"] = sum(1 for r in raw if r.get("stand") == 1)
    f["accepted_sit"] = f["active_steps"]["sit"]
    f["accepted_stand"] = f["active_steps"]["stand"]
    # speed
    speeds = []
    for i in range(1, len(states)):
        p0, p1 = states[i - 1].get("root_position"), states[i].get("root_position")
        t0, t1 = states[i - 1].get("time"), states[i].get("time")
        if isinstance(p0, list) and isinstance(p1, list) and vr.is_number(t0) and vr.is_number(t1) and t1 > t0:
            speeds.append(math.hypot(p1[0] - p0[0], p1[2] - p0[2]) / (t1 - t0))
    f["speed"] = quantiles(speeds)
    # chair
    occ = [s.get("chair_occupied") for s in states]
    up, down = transitions(occ)
    delays = vr.measure_delays(actions, occ)
    f["occupied_0to1_at"] = up
    f["occupied_1to0_at"] = down
    f["delays"] = {k: [{"t": e["t"], "delay_steps": e["delay_steps"], "status": e["status"]} for e in delays[k]]
                   for k in ("sit", "stand")}
    f["declared_delays"] = (meta.get("action_semantics") or {}).get("observed_chair_delays_steps")
    f["sit_accept"] = (meta.get("action_semantics") or {}).get("sit_accept")
    return f, vals, speeds


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--batch-dir", required=True)
    ap.add_argument("--prefix", required=True, help="only <prefix>_*.json in --batch-dir are aggregated")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args(argv)

    bdir, out = Path(args.batch_dir), Path(args.out_dir)
    all_json = sorted(bdir.glob("*.json"))
    files = [p for p in all_json if re.fullmatch(re.escape(args.prefix) + r"_\d+", p.stem)]
    foreign = [p.name for p in all_json if p not in files]
    if not files:
        print(f"no {args.prefix}_*.json in {bdir}", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)

    # 1) validator, same options as the P1 checks
    vjson = out / "validation_report.json"
    buf = io.StringIO()
    with redirect_stdout(buf):
        vcode = vr.main([*map(str, files), "--require-eligible", "--json", str(vjson)])
    (out / "validation_report.txt").write_text(buf.getvalue(), encoding="utf-8")
    vrep = json.loads(vjson.read_text(encoding="utf-8"))
    by_file = {Path(r["file"]).name: r for r in vrep.get("files", [])}

    # 2) manifest
    man = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
    trials = man.get("trials", [])
    accepted = {t["episode_id"]: t for t in trials if t.get("reason") == "accepted"}
    rejected = [{"episode_id": t["episode_id"], "seed": t.get("seed"), "attempt": t.get("attempt"),
                 "reason": t.get("reason")} for t in trials if t.get("reason") != "accepted"]

    eps, all_vals, all_speeds = [], {k: [] for k in ("moveForward", "turn", "run", "sit", "stand")}, []
    for p in files:
        data = json.loads(p.read_text(encoding="utf-8"))
        eid = (data.get("meta") or {}).get("episode_id") or p.stem
        f, vals, speeds = episode_figures(p, data, accepted.get(eid), 30)
        f["episode_id"] = eid
        r = by_file.get(p.name, {})
        f["validator_result"] = r.get("result")
        f["failed_rules"] = r.get("failed_rules")
        f["warnings"] = len(r.get("warnings") or [])
        ms = (r.get("stats") or {}).get("motion_source") or {}
        f["training_eligible"] = ms.get("training_eligible")
        f["exclusion"] = r.get("exclusion")
        eps.append(f)
        for k in all_vals:
            all_vals[k] += vals[k]
        all_speeds += speeds

    n_steps = len(all_vals["moveForward"])
    ids = [e["episode_id"] for e in eps]
    tot = lambda k: sum(e[k] for e in eps)  # noqa: E731
    delay_vals = {k: Counter(d["delay_steps"] for e in eps for d in e["delays"][k] if d["status"] == "ok")
                  for k in ("sit", "stand")}
    delay_status = {k: Counter(d["status"] for e in eps for d in e["delays"][k]) for k in ("sit", "stand")}
    agg = {
        "batch_dir": str(bdir).replace("\\", "/"),
        "prefix": args.prefix,
        "manifest": str(Path(args.manifest)).replace("\\", "/"),
        "manifest_revision": man.get("revision"),
        "files_aggregated": [p.name for p in files],
        "foreign_files_in_dir_ignored": foreign,
        "manifest_check": {
            "accepted_in_manifest": sorted(accepted),
            "missing_files": sorted(set(accepted) - set(ids)),
            "files_not_in_manifest": sorted(set(ids) - set(accepted)),
            "rejected_attempts": rejected,
            "all_sha256_match": all(e["manifest"].get("sha256_match") for e in eps),
            "all_seed_match": all(e["manifest"].get("seed_match") for e in eps),
            "all_sequence_match": all(e["manifest"].get("sequence_match") for e in eps),
            "all_states_match": all(e["manifest"].get("states_match") for e in eps),
            "start_max_abs_err_m": max((e["manifest"].get("start_max_abs_err_m") or 0) for e in eps),
            "seeds": sorted(e["seed_meta"] for e in eps),
            "sequences": dict(Counter(e["sequence"] for e in eps)),
        },
        "validation": {
            "exit_code": vcode,
            "pass": sum(1 for e in eps if e["validator_result"] == "PASS"),
            "fail": sum(1 for e in eps if e["validator_result"] != "PASS"),
            "training_eligible": sum(1 for e in eps if e["training_eligible"] is True),
            "excluded_by_list": sum(1 for e in eps if (e["exclusion"] or {}).get("excluded") is True),
            "warnings": sum(e["warnings"] for e in eps),
            "pass_eligible_not_excluded": (vrep.get("summary") or {}).get("pass_eligible_not_excluded"),
        },
        "t_plus_1": {
            "all": all(e["t_plus_1"] and e["action_t_contiguous"] and e["state_t_contiguous"] for e in eps),
            "total_actions": n_steps,
            "total_states": tot("states"),
        },
        "actions": {
            "total_steps": n_steps,
            "duration_s": n_steps / 30.0,
            "active_ratio": {k: (sum(1 for v in all_vals[k] if v != 0) / n_steps if n_steps else None)
                             for k in all_vals},
            "moveForward_hist": histogram(all_vals["moveForward"], MF_BINS),
            "turn_hist": histogram(all_vals["turn"], TURN_BINS),
            "turn_sign": {"left(<0)": sum(1 for v in all_vals["turn"] if v < 0),
                          "zero": sum(1 for v in all_vals["turn"] if v == 0),
                          "right(>0)": sum(1 for v in all_vals["turn"] if v > 0)},
            "run_while_moving": sum(1 for m, r in zip(all_vals["moveForward"], all_vals["run"]) if m > 0 and r == 1),
            "moving_steps": sum(1 for m in all_vals["moveForward"] if m > 0),
        },
        "speed_m_s": {"from": "horizontal root_position difference / time difference",
                      "quantiles": quantiles(all_speeds), "hist": histogram(all_speeds, SPEED_BINS)},
        "chair": {
            "episodes_with_chair_enabled": None,
            "raw_sit": tot("raw_sit"), "accepted_sit": tot("accepted_sit"),
            "raw_stand": tot("raw_stand"), "accepted_stand": tot("accepted_stand"),
            "occupied_0to1": sum(len(e["occupied_0to1_at"]) for e in eps),
            "occupied_1to0": sum(len(e["occupied_1to0_at"]) for e in eps),
            "sit_delay_steps": {str(k): v for k, v in delay_vals["sit"].items()},
            "stand_delay_steps": {str(k): v for k, v in delay_vals["stand"].items()},
            "sit_status": dict(delay_status["sit"]), "stand_status": dict(delay_status["stand"]),
            "declared_delays": sorted({json.dumps(e["declared_delays"], sort_keys=True) for e in eps}),
            "sit_accept_meta": sorted({json.dumps(e["sit_accept"], sort_keys=True) for e in eps}),
            "note": "delays are observed values, reported only (contract 0.1), never enforced",
        },
        "episodes": eps,
    }
    agg["chair"]["episodes_with_chair_enabled"] = sum(
        1 for p in files if (json.loads(p.read_text(encoding="utf-8")).get("meta") or {}).get("chair_enabled") is True)
    (out / "aggregate.json").write_text(json.dumps(agg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    inputs = {"batch_files": {p.name: sha256_file(p) for p in files},
              "manifest": {str(Path(args.manifest)).replace("\\", "/"): sha256_file(args.manifest)},
              "tools": {n: sha256_file(HERE / n) for n in
                        ("aggregate_batch.py", "validate_recording.py", "motion_source.py")},
              "metadata": {n: sha256_file(HERE.parent.parent / "data" / "metadata" / n) for n in
                           ("motion_source_allowlist.json", "recording_exclusions.json")},
              "command": " ".join(["aggregate_batch.py", *(argv if argv is not None else sys.argv[1:])])}
    (out / "inputs.json").write_text(json.dumps(inputs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: agg[k] for k in ("manifest_check", "validation", "t_plus_1")}, indent=1)[:4000])
    print(json.dumps({k: agg[k] for k in ("actions", "speed_m_s", "chair")}, indent=1)[:6000])
    return 0 if vcode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
