"""P3-E1 efficiency measurement tools. The model is always an argument; nothing here depends on python/model.py.

    from evaluate_efficiency import count_parameters, weight_bytes, TrainingMeter, measure_latency, benchmark_inference

    count_parameters(model)                 -> {"total", "trainable", "by_module": {child: n}}
    weight_bytes(model, path=None)          -> {"state_dict_bytes", "file_bytes" (if path)}
    with TrainingMeter(device) as tm: train(...)
        tm.result                           -> wall time s, peak VRAM (max_memory_allocated / reserved), GPU free/total
    measure_latency(fn, device, warmup, iters) -> ms statistics of fn() (CUDA: synchronize around every call)
    benchmark_inference(model, step_fn, rollout_fn, make_inputs, devices=("cuda","cpu"), ...)
        step_fn(model, inputs)              one dynamics step (GRU step + decode), batch from make_inputs
        rollout_fn(model, inputs, frames)   context warm-up + `frames` autoregressive predicted frames
        make_inputs(device, batch)          dict of tensors on device

Rules (python/configs/eval_p2_cmu_v1.json "efficiency"): eval mode, torch.inference_mode, FP32, batch 1,
untimed warm-up, torch.cuda.synchronize() before and after each timed call on CUDA, CPU measured separately
with torch.get_num_threads() recorded. Unity rendering FPS is not part of these numbers.
"""
import copy
import io
import os
import platform
import statistics
import sys
import time
from pathlib import Path

_libbin = Path(sys.prefix) / "Library" / "bin"  # see evaluate.py: MKL needs it on PATH without conda activate
if os.name == "nt" and _libbin.is_dir() and str(_libbin).lower() not in os.environ.get("PATH", "").lower():
    os.environ["PATH"] = str(_libbin) + os.pathsep + os.environ.get("PATH", "")

import torch  # noqa: E402


def count_parameters(model):
    by = {name: sum(p.numel() for p in m.parameters()) for name, m in model.named_children()}
    direct = sum(p.numel() for n, p in model.named_parameters(recurse=False))
    if direct:
        by["<direct>"] = direct
    return {"total": sum(p.numel() for p in model.parameters()),
            "trainable": sum(p.numel() for p in model.parameters() if p.requires_grad),
            "by_module": by}


def weight_bytes(model, path=None):
    buf = io.BytesIO()
    torch.save(model.state_dict(), buf)
    r = {"state_dict_bytes": buf.getbuffer().nbytes,
         "param_bytes": sum(p.numel() * p.element_size() for p in model.parameters())}
    if path is not None:
        r["file"] = str(path)
        r["file_bytes"] = Path(path).stat().st_size
    return r


def _sync(device):
    if torch.device(device).type == "cuda":
        torch.cuda.synchronize(device)


def device_info(device):
    d = torch.device(device)
    info = {"device": str(d), "torch": torch.__version__, "cuda_runtime": torch.version.cuda,
            "cpu": platform.processor(), "cpu_threads": torch.get_num_threads()}
    if d.type == "cuda":
        free, total = torch.cuda.mem_get_info(d)
        info.update(gpu=torch.cuda.get_device_name(d), capability=list(torch.cuda.get_device_capability(d)),
                    gpu_free_mib=round(free / 2**20, 1), gpu_total_mib=round(total / 2**20, 1))
    return info


class TrainingMeter:
    """Wall-clock training time and peak VRAM of everything run inside the `with` block."""

    def __init__(self, device):
        self.device = torch.device(device)
        self.result = None

    def __enter__(self):
        self.info = device_info(self.device)
        if self.device.type == "cuda":
            _sync(self.device)
            torch.cuda.reset_peak_memory_stats(self.device)
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        _sync(self.device)
        r = {"train_time_s": time.perf_counter() - self.t0, **self.info}
        if self.device.type == "cuda":
            r["peak_vram_allocated_mib"] = torch.cuda.max_memory_allocated(self.device) / 2**20
            r["peak_vram_reserved_mib"] = torch.cuda.max_memory_reserved(self.device) / 2**20
        self.result = r
        return False


def measure_latency(fn, device, warmup=50, iters=200):
    """Time fn() `iters` times after `warmup` untimed calls. Returns ms statistics."""
    with torch.inference_mode():
        for _ in range(warmup):
            fn()
        _sync(device)
        ts = []
        for _ in range(iters):
            _sync(device)
            t = time.perf_counter()
            fn()
            _sync(device)
            ts.append((time.perf_counter() - t) * 1e3)
    ts_sorted = sorted(ts)
    return {"mean_ms": statistics.fmean(ts), "std_ms": statistics.stdev(ts) if len(ts) > 1 else 0.0,
            "median_ms": statistics.median(ts), "p95_ms": ts_sorted[min(len(ts) - 1, int(0.95 * len(ts)))],
            "min_ms": ts_sorted[0], "warmup": warmup, "iters": iters}


def benchmark_inference(model, step_fn, rollout_fn, make_inputs, devices=("cuda", "cpu"), rollout_frames=60,
                        batch=1, warmup=50, iters=200):
    """Single-step and `rollout_frames`-frame rollout latency on each available device (model copied per device)."""
    out = {"batch": batch, "rollout_frames": rollout_frames, "precision": "fp32", "devices": {}}
    for dev in devices:
        if dev.startswith("cuda") and not torch.cuda.is_available():
            out["devices"][dev] = {"skipped": "cuda not available"}
            continue
        m = copy.deepcopy(model).to(dev).float().eval()
        inputs = make_inputs(torch.device(dev), batch)
        out["devices"][dev] = {
            **device_info(dev),
            "single_step": measure_latency(lambda: step_fn(m, inputs), dev, warmup, iters),
            f"rollout_{rollout_frames}": measure_latency(lambda: rollout_fn(m, inputs, rollout_frames), dev,
                                                         warmup, iters),
        }
        del m
    return out
