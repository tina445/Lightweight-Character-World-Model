import json, csv, hashlib, sys
from pathlib import Path
R = Path(sys.argv[1]); P = R / "results/p5focus"
E5, E21, CAP = "p5focus_C_H128h16e5_full_s0", "p5focus_C_H128h16e21_full_s0", "p5cap_C_H128h16_full_s0"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def strip(o, drop=("latency", "elapsed", "generated_at", "wall", "_ms", "time")):
    if isinstance(o, dict): return {k: strip(v) for k, v in o.items() if not any(d in k for d in drop)}
    if isinstance(o, list): return [strip(v) for v in o]
    return o
out = {}
# idle probe
fp = {}
for tag, rid in (("e5", E5), ("e21", E21)):
    j = json.loads((P / f"idle_probe/{tag}/{rid}.json").read_text(encoding="utf-8"))
    ja = json.loads((P / f"idle_probe_absout/{tag}/{rid}.json").read_text(encoding="utf-8"))
    onsets = [r["spontaneous_onset_count"] for r in j["idle_900"]]
    rel = {}
    for sc in j["sit_controls"]:
        key = sc.get("probe_id") or sc.get("seed")
        d = {}
        for k in ("early_stand_53", "normal_stand_62", f"recorded_stand_{sc['recorded_sit_to_stand']}"):
            c = sc["controls"].get(k)
            d[k] = "MISSING" if c is None else {"delay": c["release_delay_after_stand"], "stand_seq": c["stand_seq"], "first_release_seq": c["first_release_seq"], "occ_before_stand": c["occ_before_stand"], "runs": c["occupied_runs_seq"]}
        rel[str(key)] = d
    vals = [None if v == "MISSING" else v["delay"] for d in rel.values() for v in d.values()]; nostand = {str(sc["probe_id"]): {kk: sc["controls"]["no_stand"][kk] for kk in ("first_occ_seq","first_release_seq","hold_steps","occupied_runs_seq")} for sc in j["sit_controls"]}
    out[tag] = {"idle_n_probes": len(onsets), "idle_onsets_each": onsets, "idle_spont_onsets": sum(onsets),
                "n_sit_controls": len(j["sit_controls"]), "stand_release_delays": rel,
                "no_stand": nostand, "stand_released": sum(v is not None for v in vals), "n_stand": len(vals),
                "torch_threads": j["torch_threads"], "ckpt_sha": j["checkpoint"].get("sha256"),
                "absout_rerun_identical_excl_timing": strip(j) == strip(ja)}
    fp[tag] = json.loads((P / f"idle_probe/{tag}/fixed_probes.json").read_text(encoding="utf-8"))
out["fixed_probes_identical"] = fp["e5"] == fp["e21"]
out["fixed_probes_sha"] = {t: sha(P / f"idle_probe/{t}/fixed_probes.json") for t in ("e5", "e21")}
# long p2 val
for name, d in (("p2val", "long_analysis_p2val"), ("focusval", "long_analysis")):
    s = json.loads((P / d / "summary.json").read_text(encoding="utf-8"))
    out[name] = {rid: {"n": r["sit"]["n"], "mid_drop": r["sit"]["events_with_mid_drop"],
                       "drop_before_stand": r["sit"]["events_drop_before_stand"],
                       "iou": r["sit"].get("occupancy_iou_mean")} for rid, r in s["runs"].items()}
    out[name + "_keys"] = {rid: list(r.keys()) for rid, r in s["runs"].items()}
# val summary
rows = {r["run_id"]: r for r in csv.DictReader(open(P / "p5focus_val_summary.csv", encoding="utf-8"))}
for tag, rid in (("e5", E5), ("e21", E21)):
    r = rows[rid]
    out[tag].update({k: r[k] for k in ("h60_root_m", "walk_dir_agree_rel_1s", "walk_speed_order_1s", "params_total", "h120_root_m",
                                       "h60_muscle", "longterm_root_growth", "cpu_step_ms", "cpu_roll60_ms", "cuda_step_ms", "cuda_roll60_ms",
                                       "sit_success_rate", "state_dict_bytes")})
a, b = float(out["e5"]["h60_root_m"]), float(out["e21"]["h60_root_m"])
out["tie_ratio"] = abs(a - b) / min(a, b)
print(json.dumps(out, indent=1, ensure_ascii=False))
