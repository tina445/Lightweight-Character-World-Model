import json, csv, hashlib, sys, datetime
from pathlib import Path
R = Path(sys.argv[1]); P = R / "results/p5focus"
J = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
E5, E21, CAP = "p5focus_C_H128h16e5_full_s0", "p5focus_C_H128h16e21_full_s0", "p5cap_C_H128h16_full_s0"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
OUTS = ["results/eval_windows/p5_focus_v1_val.json", "results/eval_windows/p5focus_reactivity_val.json",
        "results/p5focus/runs/" + E5 + ".json", "results/p5focus/runs/" + E21 + ".json",
        "results/p5focus/eval/" + E5 + "_val.json", "results/p5focus/eval/" + E21 + "_val.json",
        "results/p5focus/metrics_p5focus.csv", "results/p5focus/p5focus_val_summary.csv", "results/p5focus/p5focus_val_table.md",
        "results/p5focus/long_analysis_p2val/summary.json", "results/p5focus/long_analysis/summary.json",
        f"results/p5focus/idle_probe/e5/{E5}.json", f"results/p5focus/idle_probe/e21/{E21}.json",
        "results/p5focus/idle_probe/e5/fixed_probes.json", "results/p5focus/idle_probe/e21/fixed_probes.json",
        f"results/p5focus/idle_probe_absout/e5/{E5}.json", f"results/p5focus/idle_probe_absout/e21/{E21}.json",
        "results/p5focus/sit_drift/sit_drift_report.json", "results/p5focus/eval_frozen.json",
        "results/p5focus/eval_logs/steps.tsv", "results/p5focus/eval_logs/run_t3_eval.ps1"]
frozen = json.loads((P / "eval_frozen.json").read_text(encoding="utf-8"))["files"]
cur_code = {f: sha(R / f) for f in frozen if not f.startswith("data/processed")}
code_unchanged = all(cur_code[f] == frozen[f]["sha256"] for f in cur_code)
cond = {}
for tag, rid in (("e5", E5), ("e21", E21)):
    x = J[tag]; p2 = J["p2val"][rid]
    c = {"1_idle_spont_onsets": {"value": x["idle_spont_onsets"], "per_probe": x["idle_onsets_each"], "rule": "== 0", "pass": x["idle_spont_onsets"] == 0,
                                 "source": f"results/p5focus/idle_probe/{tag}/{rid}.json idle_900[*].spontaneous_onset_count", "torch_threads": x["torch_threads"]},
         "2_stand_release": {"value": f"{x['stand_released']}/{x['n_stand']}", "rule": "== n_stand (9/9)", "pass": x["stand_released"] == x["n_stand"] == 9,
                             "delays": {p: {k: v["delay"] for k, v in d.items()} for p, d in x["stand_release_delays"].items()},
                             "source": f"results/p5focus/idle_probe/{tag}/{rid}.json sit_controls[*].controls.<early_stand_53|normal_stand_62|recorded_stand_<off>>.release_delay_after_stand"},
         "3_p2val_sit": {"drop_before_stand": p2["drop_before_stand"], "mid_drop": p2["mid_drop"], "n": p2["n"], "rule": "drop_before_stand == 0 and mid_drop <= 1",
                         "pass": p2["n"] == 10 and p2["drop_before_stand"] == 0 and p2["mid_drop"] <= 1,
                         "source": "results/p5focus/long_analysis_p2val/summary.json runs.<id>.sit.events_drop_before_stand / events_with_mid_drop"},
         "4_reactivity": {"walk_dir_agree_rel_1s": x["walk_dir_agree_rel_1s"], "walk_speed_order_1s": x["walk_speed_order_1s"], "rule": "both == 1",
                          "pass": float(x["walk_dir_agree_rel_1s"]) == 1 and float(x["walk_speed_order_1s"]) == 1,
                          "source": "results/p5focus/p5focus_val_summary.csv"}}
    c["all_pass"] = all(v["pass"] for v in c.values() if isinstance(v, dict))
    cond[tag] = c
a, b = float(J["e5"]["h60_root_m"]), float(J["e21"]["h60_root_m"])
tie = abs(a - b) / min(a, b)
if cond["e5"]["all_pass"] and cond["e21"]["all_pass"]:
    sel = "e5" if (tie < 0.05 or a < b) else "e21"; reason = ("tie -> fewer params (e5)" if tie < 0.05 else "both pass, smaller h60_root_m")
elif cond["e5"]["all_pass"] or cond["e21"]["all_pass"]:
    sel = "e5" if cond["e5"]["all_pass"] else "e21"; reason = "only one passes"
else:
    sel = None; reason = "both fail -> user decision"
doc = {"task": "P5-T3", "protocol": "docs/agents/briefs/P5/lead_P5-test-protocol.md section 2 (v2, fixed 2026-12-18 02:55)",
       "decided_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "split": "val (test not accessed)",
       "conditions": cond, "fixed_probes_identical_e5_e21": J["fixed_probes_identical"], "fixed_probes_sha256": J["fixed_probes_sha"]["e5"],
       "idle_probe_absout_rerun_identical_excl_timing": {t: J[t]["absout_rerun_identical_excl_timing"] for t in ("e5", "e21")},
       "selection": {"h60_root_m": {"e5": a, "e21": b}, "tie_ratio_abs_diff_over_min": tie, "tie_threshold": 0.05, "tie": tie < 0.05,
                     "params_total": {"e5": int(J["e5"]["params_total"]), "e21": int(J["e21"]["params_total"])},
                     "selected": {"e5": E5, "e21": E21}.get(sel), "reason": reason},
       "code_and_data_unchanged_since_freeze": code_unchanged,
       "outputs_sha256": {o: sha(R / o) for o in OUTS}}
out = P / "p5t3_selection.json"
if out.exists(): raise SystemExit("exists")
out.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps({k: doc[k] for k in ("selection", "code_and_data_unchanged_since_freeze")}, indent=1),
      {t: {k: v["pass"] for k, v in cond[t].items() if isinstance(v, dict)} for t in cond})
