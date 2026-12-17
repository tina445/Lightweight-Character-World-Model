"""P5-T2 explicit expansion experiments for model C (separate entry point; python/train_p5.py defaults untouched).

    python python/train_p5_capacity.py --list
    python python/train_p5_capacity.py --variant H384 --probe        # 1-epoch pre-check, run id p5cap_C_H384_probe1_s0
    python python/train_p5_capacity.py --variant H384                # full run, run id p5cap_C_H384_full_s0
    python python/train_p5_capacity.py --merge-history               # single-process merge of results/p5cap/history/*
    python python/train_p5_capacity.py --config python/configs/train_p5focus.json --variant <V>   # P5-T3 (run ids p5focus_*)

A variant = python/configs/train_p5_base.json + exactly the overrides listed in python/configs/train_p5cap.json.
The resolved config is written to results/p5cap/configs/<run_id>.json and passed to train_p5.main, so training,
logging, checkpoint format and refusal of duplicate runs are the same code as P5-T1. param_limit (max 1,100,000)
is set only here; runs above 500,000 parameters are flagged (exceeds_default_500k) in config.json.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import train_p5  # noqa: E402

ROOT = HERE.parent
CAP_CONFIG = "python/configs/train_p5cap.json"
ALLOWED_OVERRIDES = {"model_overrides", "horizon", "loss_override", "env_mode"}  # env_mode: P5-T3 (train_p5focus.json)


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def resolve(cap, variant, stage):
    if variant not in cap["variants"]:
        raise SystemExit(f"unknown variant {variant}; known: {sorted(cap['variants'])}")
    v = {k: x for k, x in cap["variants"][variant].items() if not k.startswith("_")}
    bad = set(v) - ALLOWED_OVERRIDES
    if bad:
        raise SystemExit(f"variant {variant} changes {bad}: only {sorted(ALLOWED_OVERRIDES)} may differ from the base")
    if "loss_override" in v and not v["loss_override"]:
        raise SystemExit(f"variant {variant}: loss_override not fixed yet (pending model-dev P5-M3)")
    cfg = copy.deepcopy(load(cap["base_config"]))
    base_note = cfg.pop("_note", "")
    cfg.update(copy.deepcopy(v))
    cfg["param_limit"] = cap["param_limit"]
    cfg["run_prefix"] = cap["run_prefix"]
    cfg["outputs"] = {k: cap["outputs"][k] for k in ("checkpoints_dir", "history_csv", "merged_history_csv", "runs_dir")}
    cfg["_note"] = (f"{cap.get('task', 'P5-T2')} variant {variant}: {cap['variants'][variant].get('_change', '')}. Base: {cap['base_config']} "
                    f"({base_note[:80]}...). Resolved by python/train_p5_capacity.py from {CAP_CONFIG}.")
    cfg[cap.get("record_key", "p5cap")] = {"variant": variant, "overrides": v, "stage": stage}
    tag = "probe1" if stage == "probe" else stage
    run_id = f"{cap['run_prefix']}_{cap['kind']}_{variant}_{tag}_s{cfg['seed']}"
    return cfg, run_id


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--variant")
    ap.add_argument("--probe", action="store_true", help="1-epoch pre-check on the full data (stage full, max 1 epoch)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--merge-history", action="store_true")
    ap.add_argument("--device", default=None)
    ap.add_argument("--config", default=CAP_CONFIG)
    a = ap.parse_args(argv)
    cap = load(a.config)
    if a.list:
        for k, v in cap["variants"].items():
            print(k, v.get("_change", ""))
        return None
    if a.merge_history:
        cfg, _ = resolve(cap, next(iter(cap["variants"])), "full")
        return train_p5.merge_history(cfg, [])
    if not a.variant:
        ap.error("--variant required")
    stage = "probe" if a.probe else "full"
    cfg, run_id = resolve(cap, a.variant, stage)
    out = ROOT / cap["outputs"]["resolved_configs_dir"] / f"{run_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    args = ["--config", str(out), "--kind", cap["kind"], "--stage", "full", "--run-id", run_id]
    if a.probe:
        args += ["--max-epochs", "1"]
    if a.device:
        args += ["--device", a.device]
    print(f"[{cap['run_prefix']}] variant={a.variant} stage={stage} run_id={run_id} config={out.relative_to(ROOT)}", flush=True)
    return train_p5.main(args)


if __name__ == "__main__":
    main()
