import hashlib, json, sys, datetime, subprocess
from pathlib import Path
ROOT = Path(sys.argv[1]); OUT = ROOT / sys.argv[2]
FILES = [
 "python/evaluate.py", "python/evaluate_p5.py", "python/evaluate_p5_adapters.py", "python/p5_focus_runtime.py",
 "python/model_p5.py", "python/model_p5_focus.py", "python/rollout_p5.py", "python/p5_long_analysis.py", "python/p5_long.py",
 "python/tools/p5_idle_probe.py", "python/realtime_p5.py", "python/dataset.py", "python/evaluate_efficiency.py",
 "python/preprocess.py", "python/tools/p5_sit_drift_analysis.py", "python/model.py", "python/rollout.py",
 "python/configs/eval_p5focus_val.json", "python/configs/eval_p5_focus_v1.json",
 "data/metadata/p5_focus_v1_layouts.json", "data/metadata/p5_focus_v1_preprocess.json", "data/metadata/p2_cmu_v1_preprocess.json",
 "data/normalization/p5_focus_v1.json", "data/normalization/p2_cmu_v1.json",
 "data/processed/p5_focus_v1/train.npz", "data/processed/p5_focus_v1/val.npz",
 "data/processed/p2_cmu_v1/train.npz", "data/processed/p2_cmu_v1/val.npz",
 "docs/agents/briefs/P5/lead_P5-test-protocol.md", "docs/agents/briefs/P5/lead_P5-T3-eval.md",
]
for r in ("p5focus_C_H128h16e5_full_s0", "p5focus_C_H128h16e21_full_s0", "p5cap_C_H128h16_full_s0"):
    for f in ("best.pt", "last.pt", "summary.json", "config.json"):
        FILES.append(f"checkpoints/{r}/{f}")
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
res = {}
for f in FILES:
    p = ROOT / f
    res[f] = {"sha256": sha(p), "bytes": p.stat().st_size} if p.is_file() else {"missing": True}
doc = {"task": "P5-T3 eval (val only, test not accessed)", "recorded_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
       "git_head": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
       "note": "Hashes taken before any evaluation command of this task. data/processed/p2_cmu_v1/test.npz deliberately not hashed/opened.",
       "files": res}
if OUT.exists(): raise SystemExit(f"refuse to overwrite {OUT}")
OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps({k: (v.get("sha256", "MISSING")[:16]) for k, v in res.items()}, indent=0))
