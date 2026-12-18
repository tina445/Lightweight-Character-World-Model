"""Latent world model B/C (PROJECT_SPEC 0.7) and its losses (torch).

    z_t         = Encoder(s_t)                      113 -> 128 -> 64 -> 32 (MLP/ReLU)
    h_(t+1)     = GRU(concat(z_t, a_t, c), h_t)     1 layer, hidden 128, input 32+5+5
    z_(t+1)     = Projection(h_(t+1))               Linear 128 -> 32
    s_hat_(t+1) = Decoder(z_(t+1))                  32 -> 64 -> 128 -> {continuous 112 | binary logit 1}

B and C are the same module (`LatentWorldModel`); they differ only in loss weights
(B: multi=0, C: multi>0). States are in the normalized space of
data/normalization/<dataset>.json; the decoder returns the same space, except that the binary
channel(s) (chair_occupied) hold a logit. `denormalize` maps back to recorded units.
Constant channels (train std < 1e-6) are excluded from the loss and, with fix_constant=True,
pinned to 0 (= train mean) in the decoded state.

Single-step and rollout paths live in rollout.py; `compute_loss` here calls rollout.rollout for
the multi-step term, so training and evaluation share one GT-free path.
"""
import hashlib
import json
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

STATE_GROUPS = {"root_position": [0, 3], "root_velocity": [3, 6], "root_yaw": [6, 8], "body_position": [8, 11],
                "body_rotation_6d": [11, 17], "muscles": [17, 112], "chair_occupied": [112, 113]}
PARAM_LIMIT = 500_000
CKPT_FORMAT = "lcwm-ckpt-1"


# ---------------------------------------------------------------- normalization
def load_norm_torch(path):
    """Normalization stats + channel layout as tensors (CPU). Move with `norm_to(norm, device)`."""
    p = Path(path)
    raw = json.loads(p.read_text(encoding="utf-8"))
    st = raw["state"]
    names = st["names"]
    const = set(st["constant_channels"])
    return {
        "state_mean": torch.tensor(st["mean"], dtype=torch.float32),
        "state_std": torch.tensor(st["std"], dtype=torch.float32),
        "env_mean": torch.tensor(raw["env"]["mean"], dtype=torch.float32),
        "env_std": torch.tensor(raw["env"]["std"], dtype=torch.float32),
        "binary_idx": [i for i, b in enumerate(st["binary"]) if b],
        "constant_mask": torch.tensor([n in const for n in names], dtype=torch.bool),
        "names": names,
        "path": str(p).replace("\\", "/"),
        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        "dataset": raw.get("dataset"),
    }


def norm_to(norm, device):
    return {k: (v.to(device) if torch.is_tensor(v) else v) for k, v in norm.items()}


def normalize(states, norm):
    """Recorded units -> normalized space. Binary channels are unchanged (mean 0, std 1)."""
    return (states - norm["state_mean"].to(states.device)) / norm["state_std"].to(states.device)


def denormalize(states_norm, norm, binary="prob"):
    """Normalized model output -> recorded units.

    binary: how to read the binary channel(s), which the decoder emits as logits:
      "prob"  sigmoid -> [0,1];  "hard"  sigmoid >= 0.5 -> {0,1};  "keep"  value as given
      (use "keep" for GT states that are already 0/1).
    """
    x = states_norm.clone()
    b = norm["binary_idx"]
    if b and binary != "keep":
        p = torch.sigmoid(x[..., b])
        x[..., b] = (p >= 0.5).to(x.dtype) if binary == "hard" else p
    return x * norm["state_std"].to(x.device) + norm["state_mean"].to(x.device)


# ---------------------------------------------------------------- model
def _mlp(sizes):
    layers = []
    for i in range(len(sizes) - 1):
        layers.append(nn.Linear(sizes[i], sizes[i + 1]))
        if i < len(sizes) - 2:
            layers.append(nn.ReLU())
    return nn.Sequential(*layers)


class LatentWorldModel(nn.Module):
    """Model B / C. Config keys are those of `default_config()`."""

    def __init__(self, state_dim=113, action_dim=5, env_dim=5, latent_dim=32, hidden_dim=128,
                 enc_hidden=(128, 64), dec_hidden=(64, 128), binary_idx=(112,), constant_mask=None,
                 fix_constant=True):
        super().__init__()
        self.config = {"state_dim": state_dim, "action_dim": action_dim, "env_dim": env_dim, "latent_dim": latent_dim,
                       "hidden_dim": hidden_dim, "enc_hidden": list(enc_hidden), "dec_hidden": list(dec_hidden),
                       "binary_idx": list(binary_idx), "fix_constant": bool(fix_constant)}
        bin_mask = torch.zeros(state_dim, dtype=torch.bool)
        bin_mask[list(binary_idx)] = True
        cmask = torch.zeros(state_dim, dtype=torch.bool) if constant_mask is None else torch.as_tensor(constant_mask, dtype=torch.bool)
        self.register_buffer("binary_mask", bin_mask, persistent=True)
        self.register_buffer("constant_mask", cmask, persistent=True)
        self.register_buffer("cont_idx", torch.nonzero(~bin_mask).flatten(), persistent=False)
        self.register_buffer("bin_idx", torch.nonzero(bin_mask).flatten(), persistent=False)
        self.encoder = _mlp([state_dim, *enc_hidden, latent_dim])
        self.gru = nn.GRUCell(latent_dim + action_dim + env_dim, hidden_dim)
        self.proj = nn.Linear(hidden_dim, latent_dim)
        self.decoder_trunk = nn.Sequential(_mlp([latent_dim, *dec_hidden]), nn.ReLU())
        self.head_cont = nn.Linear(dec_hidden[-1], int((~bin_mask).sum()))
        self.head_bin = nn.Linear(dec_hidden[-1], int(bin_mask.sum()))
        self.hidden_dim, self.latent_dim, self.state_dim = hidden_dim, latent_dim, state_dim

    # pieces ---------------------------------------------------------------
    def encode(self, s):
        """[..., state_dim] normalized state -> [..., latent_dim]."""
        return self.encoder(s)

    def decode(self, z):
        """[..., latent_dim] -> [..., state_dim] normalized; binary channel(s) are logits."""
        f = self.decoder_trunk(z)
        out = z.new_zeros(*z.shape[:-1], self.state_dim)
        out[..., self.cont_idx] = self.head_cont(f)
        out[..., self.bin_idx] = self.head_bin(f)
        if self.config["fix_constant"]:
            out = out.masked_fill(self.constant_mask, 0.0)
        return out

    def init_hidden(self, batch, device=None):
        return torch.zeros(batch, self.hidden_dim, device=device or self.proj.weight.device)

    def step(self, z, h, a, c):
        """One transition: (z_t, h_t, a_t, c) -> (z_(t+1), h_(t+1)). No state input."""
        h = self.gru(torch.cat([z, a, c], dim=-1), h)
        return self.proj(h), h

    def forward(self, z, h, a, c):
        z1, h1 = self.step(z, h, a, c)
        return self.decode(z1), z1, h1


def default_config():
    return {"state_dim": 113, "action_dim": 5, "env_dim": 5, "latent_dim": 32, "hidden_dim": 128,
            "enc_hidden": [128, 64], "dec_hidden": [64, 128], "fix_constant": True}


def build_model(norm, config=None):
    """Create B/C. `norm` from load_norm_torch supplies binary and constant channels."""
    cfg = default_config()
    cfg.update(config or {})
    cfg.pop("binary_idx", None)
    return LatentWorldModel(binary_idx=norm["binary_idx"], constant_mask=norm["constant_mask"], **cfg)


def count_parameters(model):
    return sum(p.numel() for p in model.parameters())


def check_param_budget(model, limit=PARAM_LIMIT):
    n = count_parameters(model)
    if n > limit:
        raise ValueError(f"model has {n} parameters > limit {limit}")
    return n


# ---------------------------------------------------------------- losses
def default_loss_config(kind="B"):
    """kind 'B': single-step only. 'C': + multi-step rollout (horizon 8). All keys overridable."""
    return {
        "w_recon": 1.0, "w_single": 1.0, "w_multi": 0.0 if kind == "B" else 1.0, "w_latent": 0.0,
        "context": 8, "horizon": 8,
        "group_weights": {"root_position": 1.0, "root_velocity": 1.0, "root_yaw": 1.0, "body_position": 1.0,
                          "body_rotation_6d": 1.0, "muscles": 1.0},
        "w_binary": 1.0,
        "rot_loss": "mse",   # "mse" (normalized 6D) or "chordal" (|R_pred - R_gt|_F^2 after denormalizing)
    }


def rot6d_to_matrix(x):
    """[..., 6] (first two columns c0, c1) -> [..., 3, 3] by Gram-Schmidt (columns b1, b2, b3)."""
    a1, a2 = x[..., 0:3], x[..., 3:6]
    b1 = F.normalize(a1, dim=-1, eps=1e-6)
    b2 = F.normalize(a2 - (b1 * a2).sum(-1, keepdim=True) * b1, dim=-1, eps=1e-6)
    b3 = torch.cross(b1, b2, dim=-1)
    return torch.stack([b1, b2, b3], dim=-1)


def state_loss(pred, target, norm, cfg):
    """Group-weighted loss between decoded states and GT, both [..., 113] normalized.

    Continuous groups: MSE over non-constant channels (constant channels get weight 0).
    body_rotation_6d: MSE, or chordal distance of the Gram-Schmidt rotation (rot_loss='chordal').
    Binary: BCEWithLogits on the decoder logit. Returns (total, {group: value}).
    """
    cmask = norm["constant_mask"].to(pred.device)
    parts, total, wsum = {}, pred.new_zeros(()), 0.0
    for g, w in cfg["group_weights"].items():
        lo, hi = STATE_GROUPS[g]
        if g == "body_rotation_6d" and cfg.get("rot_loss", "mse") == "chordal":
            mean, std = norm["state_mean"][lo:hi].to(pred.device), norm["state_std"][lo:hi].to(pred.device)
            rp, rt = rot6d_to_matrix(pred[..., lo:hi] * std + mean), rot6d_to_matrix(target[..., lo:hi] * std + mean)
            v = ((rp - rt) ** 2).sum((-1, -2)).mean()
        else:
            keep = ~cmask[lo:hi]
            if not bool(keep.any()):
                continue
            v = ((pred[..., lo:hi][..., keep] - target[..., lo:hi][..., keep]) ** 2).mean()
        parts[g] = v
        total = total + w * v
        wsum += w
    b = norm["binary_idx"]
    if b and cfg.get("w_binary", 0) > 0:
        v = F.binary_cross_entropy_with_logits(pred[..., b], target[..., b])
        parts["chair_occupied"] = v
        total = total + cfg["w_binary"] * v
        wsum += cfg["w_binary"]
    return total / max(wsum, 1e-12), parts


def compute_loss(model, batch, norm, cfg):
    """Weighted Recon + Single-step + Multi-step (+ optional latent) loss on a window batch.

    batch: dict from dataset.WindowDataset via DataLoader (tensors on the model's device):
      states [B, T+1, 113] normalized, actions [B, T, 5], env [B, 5] normalized,
      with T >= context + horizon - 1.
    Terms (each the group-weighted state_loss):
      recon   Decoder(Encoder(s_t)) vs s_t over all T+1 states.
      single  teacher-forced: z_t = Encoder(GT s_t), h carried, predict s_(t+1) for t = 0..T-1.
      multi   rollout.rollout from `context` GT states, `horizon` predictions, no future GT input.
      latent  |Projection(h_(t+1)) - Encoder(s_(t+1))|^2 on the teacher-forced path (default weight 0).
    Terms with weight 0 are not computed. Returns (total, logs) with logs[name] floats.
    """
    import rollout as ro  # local import: rollout imports model
    s, a, c = batch["states"], batch["actions"], batch["env"]
    logs, total = {}, s.new_zeros(())
    need_tf = cfg["w_single"] > 0 or cfg.get("w_latent", 0) > 0
    z_all = model.encode(s) if (cfg["w_recon"] > 0 or need_tf) else None
    if cfg["w_recon"] > 0:
        l, parts = state_loss(model.decode(z_all), s, norm, cfg)
        total = total + cfg["w_recon"] * l
        logs["recon"] = l.item()
        logs.update({f"recon/{k}": v.item() for k, v in parts.items()})
    if need_tf:
        pred, zp = ro.teacher_forced(model, s[:, :-1], a, c, z_in=z_all[:, :-1])
        if cfg["w_single"] > 0:
            l, parts = state_loss(pred, s[:, 1:], norm, cfg)
            total = total + cfg["w_single"] * l
            logs["single"] = l.item()
            logs.update({f"single/{k}": v.item() for k, v in parts.items()})
        if cfg.get("w_latent", 0) > 0:
            l = ((zp - z_all[:, 1:]) ** 2).mean()
            total = total + cfg["w_latent"] * l
            logs["latent"] = l.item()
    if cfg["w_multi"] > 0:
        C, H = cfg["context"], cfg["horizon"]
        ctx, act, tgt = ro.split_window(s, a, C, H)
        out = ro.rollout(model, ctx, act, c)
        l, parts = state_loss(out["states"], tgt, norm, cfg)
        total = total + cfg["w_multi"] * l
        logs["multi"] = l.item()
        logs.update({f"multi/{k}": v.item() for k, v in parts.items()})
    logs["total"] = total.item()
    return total, logs


# ---------------------------------------------------------------- checkpoints
def save_checkpoint(path, model, norm, *, kind, loss_config=None, train_config=None, optimizer=None, epoch=None,
                    metrics=None, extra=None):
    """Write a self-describing checkpoint (format CKPT_FORMAT). `kind` is 'B' or 'C'."""
    ck = {"format": CKPT_FORMAT, "kind": kind, "model_class": "LatentWorldModel", "model_config": model.config,
          "state_dict": model.state_dict(), "param_count": count_parameters(model),
          "norm_path": norm["path"], "norm_sha256": norm["sha256"], "dataset": norm["dataset"],
          "representation": "humanpose", "state_names": norm["names"],
          "loss_config": loss_config, "train_config": train_config, "epoch": epoch, "metrics": metrics,
          "optimizer": optimizer.state_dict() if optimizer is not None else None, "extra": extra}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    torch.save(ck, path)
    return ck


def load_checkpoint(path, map_location="cpu", norm_path=None):
    """-> (model, norm, ckpt). Verifies the normalization file hash if it is found."""
    ck = torch.load(path, map_location=map_location, weights_only=False)
    if ck.get("format") != CKPT_FORMAT:
        raise ValueError(f"unknown checkpoint format {ck.get('format')}")
    norm = load_norm_torch(norm_path or ck["norm_path"])
    if norm["sha256"] != ck["norm_sha256"]:
        raise ValueError("normalization file hash differs from the checkpoint's")
    cfg = {k: v for k, v in ck["model_config"].items() if k != "binary_idx"}
    model = LatentWorldModel(binary_idx=ck["model_config"]["binary_idx"], constant_mask=norm["constant_mask"], **cfg)
    model.load_state_dict(ck["state_dict"])
    return model.to(map_location), norm, ck
