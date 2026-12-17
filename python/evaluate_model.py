"""P3-T1: evaluate a trained B/C checkpoint with the fixed P3-E1 protocol, and measure its efficiency.

    python python/evaluate_model.py rollout    --ckpt checkpoints/<run>/best.pt --split val [--run-id ID]
    python python/evaluate_model.py rollout    --ckpt ... --split test --final-test   (once per run; refuses to overwrite)
    python python/evaluate_model.py efficiency --ckpt checkpoints/<run>/best.pt [--train-summary checkpoints/<run>/summary.json]

rollout: wraps rollout.rollout (python/rollout.py, unchanged) as the evaluate.py predictor. The predictor gets
only the context GT states, the actions and env (evaluate.evaluate_predictor never hands it future states);
chair_occupied logit -> sigmoid probability. Metrics -> results/metrics.csv and results/eval/<run_id>_<split>.json.
efficiency: parameter count (all modules), weight bytes, training time / peak VRAM from the train summary, and
latency (batch 1, FP32) of one dynamics step (GRU step + decode) and of a 60-frame rollout (8-frame context warm-up
+ 60 predicted frames) on CUDA and CPU -> results/efficiency/<run_id>.json and results/efficiency.csv.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluate as ev  # noqa: E402  (PATH fix before numpy)
import numpy as np  # noqa: E402
import torch  # noqa: E402

import model as M  # noqa: E402
import rollout as ro  # noqa: E402
from evaluate_efficiency import benchmark_inference, count_parameters, weight_bytes  # noqa: E402

ROOT = HERE.parent


def make_predictor(model, device):
    model = model.to(device).eval()
    bin_idx = model.bin_idx

    @torch.inference_mode()
    def predict(ctx, act, env, H):
        c = torch.from_numpy(np.ascontiguousarray(ctx)).to(device)
        a = torch.from_numpy(np.ascontiguousarray(act)).to(device)
        e = torch.from_numpy(np.ascontiguousarray(env)).to(device)
        out = ro.rollout(model, c, a, e)["states"]          # [B, H, 113] normalized, chair as logit
        assert out.shape[1] == H
        out = out.clone()
        out[..., bin_idx] = torch.sigmoid(out[..., bin_idx])  # binary channel mean 0 / std 1 -> prob == denorm prob
        return out.float().cpu().numpy()

    return predict


def make_recon_oracle(model, device):
    """DIAGNOSTIC ONLY (oracle): Decoder(Encoder(GT s)) for every target frame. Reads the future GT on purpose,
    to measure the error the latent bottleneck alone causes (representation floor), separately from rollout error.
    Never a predictor result."""
    model = model.to(device).eval()
    bin_idx = model.bin_idx

    @torch.inference_mode()
    def predict(ctx, act, env, H, future_states):
        f = torch.from_numpy(np.ascontiguousarray(future_states)).to(device)
        out = model.decode(model.encode(f)).clone()
        out[..., bin_idx] = torch.sigmoid(out[..., bin_idx])
        return out.float().cpu().numpy()

    predict.oracle = True
    return predict


def cmd_rollout(a):
    cfg = ev.load_config(a.config)
    dev = torch.device(a.device)
    model, norm, ck = M.load_checkpoint(rpath(a.ckpt), map_location=str(dev))
    run_id = a.run_id or Path(a.ckpt).parent.name
    if a.recon_oracle:
        run_id = run_id + "_recon_oracle"
    if a.split == "test":
        if not a.final_test:
            raise SystemExit("test split is the final one-time evaluation: pass --final-test explicitly")
        out = ROOT / cfg["outputs"]["details_dir"] / f"{run_id}_test.json"
        if out.exists():
            raise SystemExit(f"{out} exists: test is evaluated once per run; refusing to re-run")
    if norm["sha256"] != ev.sha256_file(ev.rpath(cfg["normalization"])):
        raise SystemExit("checkpoint normalization differs from the evaluation config")
    pred = make_recon_oracle(model, dev) if a.recon_oracle else make_predictor(model, dev)
    d = ev.evaluate_predictor(pred, cfg, a.split, batch_size=a.batch)
    d["diagnostic"] = "recon_oracle: Decoder(Encoder(GT future)), reads future GT, not a prediction" if a.recon_oracle else None
    d["checkpoint"] = str(Path(a.ckpt)).replace("\\", "/")
    d["checkpoint_sha256"] = ev.sha256_file(rpath(a.ckpt))
    d["checkpoint_epoch"] = ck.get("epoch")
    d["device"] = str(dev)
    p = ev.write_results(d, run_id, f"{ck['kind']}_recon_oracle" if a.recon_oracle else ck["kind"], cfg)
    print(run_id, a.split, "->", p.relative_to(ROOT))
    for r in d["per_horizon"]:
        print("  h={horizon_frames:>3} n={n_windows:>3} root={root_pos_err_m_mean:.4f}m yaw={yaw_err_deg_mean:.3f}deg "
              "mus={muscle_mae_mean:.4f} musA={muscle_mae_active_mean:.4f} pelvR={pelvis_rot_err_deg_mean:.3f}deg "
              "pelvP={pelvis_pos_err_m_mean:.4f}m chair={chair_acc:.4f} bal={chair_bal_acc}".format(**r))


def rpath(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


EFF_FIELDS = ["run_id", "kind", "checkpoint", "params_total", "params_encoder", "params_gru", "params_proj",
              "params_decoder", "state_dict_bytes", "param_bytes", "ckpt_file_bytes", "train_time_s", "epochs_run",
              "peak_vram_allocated_mib", "peak_vram_reserved_mib", "gpu_free_mib_at_start",
              "cuda_step_ms_mean", "cuda_step_ms_std", "cuda_roll60_ms_mean", "cuda_roll60_ms_std",
              "cpu_step_ms_mean", "cpu_step_ms_std", "cpu_roll60_ms_mean", "cpu_roll60_ms_std", "cpu_threads",
              "warmup", "iters", "details"]


def cmd_efficiency(a):
    cfg = ev.load_config(a.config)
    eff = cfg["efficiency"]
    model, norm, ck = M.load_checkpoint(rpath(a.ckpt), map_location="cpu")
    run_id = a.run_id or Path(a.ckpt).parent.name
    C = cfg["context"]
    sd, ad, ed = model.state_dim, model.config["action_dim"], model.config["env_dim"]

    def make_inputs(device, batch):
        g = torch.Generator().manual_seed(0)
        return {"ctx": torch.randn(batch, C, sd, generator=g).to(device),
                "act": torch.rand(batch, C - 1 + eff["rollout_frames"], ad, generator=g).to(device),
                "env": torch.randn(batch, ed, generator=g).to(device),
                "z": torch.randn(batch, model.latent_dim, generator=g).to(device),
                "h": torch.randn(batch, model.hidden_dim, generator=g).to(device)}

    def step_fn(m, x):  # one dynamics step: GRU step + projection + decode (no encoder)
        z, h = m.step(x["z"], x["h"], x["act"][:, 0], x["env"])
        return m.decode(z)

    def rollout_fn(m, x, frames):  # 8-frame context warm-up + `frames` predicted frames
        return ro.rollout(m, x["ctx"], x["act"][:, :C - 1 + frames], x["env"])["states"]

    bench = benchmark_inference(model, step_fn, rollout_fn, make_inputs, devices=tuple(eff["devices"]),
                                rollout_frames=eff["rollout_frames"], batch=eff["batch"], warmup=eff["warmup"],
                                iters=eff["iters"])
    pc = count_parameters(model)
    wb = weight_bytes(model, rpath(a.ckpt))
    summ = json.loads(rpath(a.train_summary).read_text(encoding="utf-8")) if a.train_summary else {}
    meter = summ.get("meter", {})
    res = {"run_id": run_id, "kind": ck["kind"], "checkpoint": str(Path(a.ckpt)).replace("\\", "/"),
           "parameters": pc, "weights": wb, "train": {k: meter.get(k) for k in
                                                      ("train_time_s", "peak_vram_allocated_mib",
                                                       "peak_vram_reserved_mib", "gpu_free_mib", "gpu_total_mib",
                                                       "gpu")},
           "epochs_run": summ.get("epochs_run"), "latency": bench, "rules": eff,
           "note": "ckpt file includes optimizer state and metadata; state_dict_bytes is the model weights only."}
    od = ROOT / "results" / "efficiency"
    od.mkdir(parents=True, exist_ok=True)
    jp = od / f"{run_id}.json"
    jp.write_text(json.dumps(res, indent=1), encoding="utf-8")
    dv = bench["devices"]
    by = pc["by_module"]
    row = {"run_id": run_id, "kind": ck["kind"], "checkpoint": res["checkpoint"], "params_total": pc["total"],
           "params_encoder": by.get("encoder"), "params_gru": by.get("gru"), "params_proj": by.get("proj"),
           "params_decoder": by.get("decoder_trunk", 0) + by.get("head_cont", 0) + by.get("head_bin", 0),
           "state_dict_bytes": wb["state_dict_bytes"], "param_bytes": wb["param_bytes"],
           "ckpt_file_bytes": wb.get("file_bytes"), "train_time_s": meter.get("train_time_s"),
           "epochs_run": summ.get("epochs_run"), "peak_vram_allocated_mib": meter.get("peak_vram_allocated_mib"),
           "peak_vram_reserved_mib": meter.get("peak_vram_reserved_mib"), "gpu_free_mib_at_start": meter.get("gpu_free_mib"),
           "cpu_threads": dv.get("cpu", {}).get("cpu_threads"), "warmup": eff["warmup"], "iters": eff["iters"],
           "details": str(jp.relative_to(ROOT)).replace("\\", "/")}
    for d in ("cuda", "cpu"):
        if "single_step" in dv.get(d, {}):
            row[f"{d}_step_ms_mean"] = dv[d]["single_step"]["mean_ms"]
            row[f"{d}_step_ms_std"] = dv[d]["single_step"]["std_ms"]
            r = dv[d][f"rollout_{eff['rollout_frames']}"]
            row[f"{d}_roll60_ms_mean"], row[f"{d}_roll60_ms_std"] = r["mean_ms"], r["std_ms"]
    cp = ROOT / "results" / "efficiency.csv"
    old = []
    if cp.exists():
        with open(cp, newline="", encoding="utf-8") as f:
            old = [r for r in csv.DictReader(f) if r["run_id"] != run_id]
    with open(cp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=EFF_FIELDS)
        w.writeheader()
        for r in old + [row]:
            w.writerow({k: ("" if r.get(k) is None else (f"{r[k]:.6g}" if isinstance(r.get(k), float) else r[k]))
                        for k in EFF_FIELDS})
    print(json.dumps(row, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["rollout", "efficiency"])
    ap.add_argument("--config", default="python/configs/eval_p2_cmu_v1.json")
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--split", default="val", choices=["val", "test"])
    ap.add_argument("--final-test", action="store_true")
    ap.add_argument("--recon-oracle", action="store_true", help="diagnostic: Decoder(Encoder(GT)); on test also needs --final-test")
    ap.add_argument("--train-summary", default=None)
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--batch", type=int, default=256)
    a = ap.parse_args(argv)
    cmd_rollout(a) if a.cmd == "rollout" else cmd_efficiency(a)


if __name__ == "__main__":
    main()
