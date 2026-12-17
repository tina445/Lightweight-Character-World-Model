"""Phase 5 world models A / B / C with learned root-relative motion accumulation (torch).

Same I/O as P3: states [.., 113] in the normalized space of data/normalization/<dataset>.json
(chair_occupied as a logit on output), actions [.., 5] as recorded, env [.., 5] normalized.
model.py / rollout.py (P3) are unchanged; this module reuses their normalization and state loss.

Models
  A  DirectStateModel   h_(t+1) = GRU([x_t, a_t, c, r_t], h_t);  s_hat_(t+1) = Head(h_(t+1))
                        x_t = GT s_t in the context, then its own previous prediction. No compression.
  B  LatentDeltaModel   z_t = Enc(s_t);  h_(t+1) = GRU([z_t, a_t, c, r_t], h_t);  z_(t+1) = Proj(h_(t+1));
                        s_hat_(t+1) = Dec(z_(t+1)). After the context only predicted z and h are fed back.
  C  same module as B, trained with the multi-step term.

Common to A/B/C: a learned motion head  m_t = MotionHead([h_(t+1), a_t, r_t]) = (dx, dz, dyaw)
predicts the planar root displacement in the CURRENT root frame (m per step) and the yaw change
(rad per step). The action enters this head directly (a trained path, not a rule). The root
channels of s_hat_(t+1) are not decoded but accumulated:
    yaw_(t+1) = yaw_t + dyaw
    p_(t+1)   = p_t + Rot(yaw_t) [dx, 0, dz]          (y kept from the last GT context state)
    v_(t+1)   = (p_(t+1) - p_t) * 30                  (world frame, contract 0.1 / P2 decision)
Rot(yaw): Unity left-handed, Y-up, forward +Z, yaw = atan2(fwd.x, fwd.z) as in preprocess.py:
    world_x =  cos(yaw) dx + sin(yaw) dz,   world_z = -sin(yaw) dx + cos(yaw) dz.
r_t (4) = anchor seen from the current accumulated root: local x/3, local z/3 (m), sin/cos of
(anchor yaw - root yaw). Computed from env c and the carried pose; it is an internal input only.

Constant channels (train std < 1e-6) are excluded from the loss and pinned to the train mean in
the output; root_position.y / root_velocity.y follow the accumulation (y held, vy = 0).
"""
import hashlib
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

import model as M  # P3: load_norm_torch, denormalize, state_loss, STATE_GROUPS

PARAM_LIMIT = M.PARAM_LIMIT
CKPT_FORMAT = "lcwm-ckpt-p5-1"
FPS = 30.0
REL_DIM = 4
REL_POS_SCALE = 3.0
KINDS = ("A", "B", "C")
I_POS, I_VEL, I_YAW = slice(0, 3), slice(3, 6), slice(6, 8)

load_norm_torch = M.load_norm_torch
denormalize = M.denormalize
normalize = M.normalize
norm_to = M.norm_to


# ---------------------------------------------------------------- geometry (recorded units)
def wrap_angle(a):
    return torch.atan2(torch.sin(a), torch.cos(a))


def local_to_world(dx, dz, yaw):
    c, s = torch.cos(yaw), torch.sin(yaw)
    return c * dx + s * dz, -s * dx + c * dz


def world_to_local(wx, wz, yaw):
    c, s = torch.cos(yaw), torch.sin(yaw)
    return c * wx - s * wz, s * wx + c * wz


def accumulate(pos, yaw, delta):
    """pos [..,3], yaw [..], delta [..,3]=(dx,dz,dyaw) -> (pos', yaw', world displacement [..,3])."""
    wx, wz = local_to_world(delta[..., 0], delta[..., 1], yaw)
    dw = torch.stack([wx, torch.zeros_like(wx), wz], -1)
    return pos + dw, yaw + delta[..., 2], dw


class _NormMixin:
    """Normalization buffers and pose read/write in the normalized 113 space."""

    def _init_norm(self, norm, state_dim, env_dim):
        self.register_buffer("state_mean", norm["state_mean"].clone().float())
        self.register_buffer("state_std", norm["state_std"].clone().float())
        self.register_buffer("env_mean", norm["env_mean"].clone().float())
        self.register_buffer("env_std", norm["env_std"].clone().float())
        bin_mask = torch.zeros(state_dim, dtype=torch.bool)
        bin_mask[list(norm["binary_idx"])] = True
        self.register_buffer("binary_mask", bin_mask)
        self.register_buffer("constant_mask", norm["constant_mask"].clone().bool())
        self.register_buffer("cont_idx", torch.nonzero(~bin_mask).flatten(), persistent=False)
        self.register_buffer("bin_idx", torch.nonzero(bin_mask).flatten(), persistent=False)

    def pose_of(self, s):
        """Normalized state [..,113] -> (pos [..,3] m, yaw [..] rad)."""
        pos = s[..., I_POS] * self.state_std[I_POS] + self.state_mean[I_POS]
        sc = s[..., I_YAW] * self.state_std[I_YAW] + self.state_mean[I_YAW]
        return pos, torch.atan2(sc[..., 0], sc[..., 1])

    def rel_env(self, c, pos, yaw):
        ce = c * self.env_std + self.env_mean
        lx, lz = world_to_local(ce[..., 0] - pos[..., 0], ce[..., 2] - pos[..., 2], yaw)
        ry = torch.atan2(ce[..., 3], ce[..., 4]) - yaw
        return torch.stack([lx / REL_POS_SCALE, lz / REL_POS_SCALE, torch.sin(ry), torch.cos(ry)], -1)

    def compose(self, dec, pos, yaw, delta):
        """Write accumulated root channels into a decoded normalized state.

        dec [B,113] (binary logit), pos [B,3], yaw [B], delta [B,3] -> (state [B,113], pos', yaw')."""
        pos1, yaw1, dw = accumulate(pos, yaw, delta)
        root = torch.cat([pos1, dw * FPS, torch.stack([torch.sin(yaw1), torch.cos(yaw1)], -1)], -1)
        root_n = (root - self.state_mean[:8]) / self.state_std[:8]
        return torch.cat([root_n, dec[..., 8:]], -1), pos1, yaw1

    def _assemble(self, cont, binl):
        out = torch.zeros(*cont.shape[:-1], self.state_dim, device=cont.device, dtype=cont.dtype)
        out[..., self.cont_idx] = cont
        out[..., self.bin_idx] = binl
        if self.config["fix_constant"]:
            out = out.masked_fill(self.constant_mask, 0.0)
        return out


def _mlp(sizes, last_act=False):
    layers = []
    for i in range(len(sizes) - 1):
        layers.append(nn.Linear(sizes[i], sizes[i + 1]))
        if i < len(sizes) - 2 or last_act:
            layers.append(nn.ReLU())
    return nn.Sequential(*layers)


class MotionHead(nn.Module):
    """[h, a, r] -> (dx, dz, dyaw) in recorded units via fixed scales (not data-derived)."""

    def __init__(self, hidden_dim, action_dim, hidden=64, pos_scale=0.1, yaw_scale=0.05):
        super().__init__()
        self.net = _mlp([hidden_dim + action_dim + REL_DIM, hidden, 3])
        self.register_buffer("scale", torch.tensor([pos_scale, pos_scale, yaw_scale]))

    def forward(self, h, a, r):
        return self.net(torch.cat([h, a, r], -1)) * self.scale


class LatentDeltaModel(_NormMixin, nn.Module):
    """Models B and C."""
    kind_family = "latent"

    def __init__(self, norm, kind="B", state_dim=113, action_dim=5, env_dim=5, latent_dim=32, hidden_dim=128,
                 enc_hidden=(128, 64), dec_hidden=(64, 128), motion_hidden=64, pos_scale=0.1, yaw_scale=0.05,
                 fix_constant=True):
        super().__init__()
        self.kind = kind
        self.config = {"kind": kind, "state_dim": state_dim, "action_dim": action_dim, "env_dim": env_dim,
                       "latent_dim": latent_dim, "hidden_dim": hidden_dim, "enc_hidden": list(enc_hidden),
                       "dec_hidden": list(dec_hidden), "motion_hidden": motion_hidden, "pos_scale": pos_scale,
                       "yaw_scale": yaw_scale, "fix_constant": bool(fix_constant)}
        self.state_dim, self.hidden_dim, self.latent_dim = state_dim, hidden_dim, latent_dim
        self._init_norm(norm, state_dim, env_dim)
        nb = int(self.binary_mask.sum())
        self.encoder = _mlp([state_dim, *enc_hidden, latent_dim])
        self.gru = nn.GRUCell(latent_dim + action_dim + env_dim + REL_DIM, hidden_dim)
        self.proj = nn.Linear(hidden_dim, latent_dim)
        self.decoder_trunk = _mlp([latent_dim, *dec_hidden], last_act=True)
        self.head_cont = nn.Linear(dec_hidden[-1], state_dim - nb)
        self.head_bin = nn.Linear(dec_hidden[-1], nb)
        self.motion = MotionHead(hidden_dim, action_dim, motion_hidden, pos_scale, yaw_scale)

    def encode(self, s):
        return self.encoder(s)

    def decode(self, z):
        f = self.decoder_trunk(z)
        return self._assemble(self.head_cont(f), self.head_bin(f))

    def input_from_gt(self, s):
        return self.encode(s)

    def step(self, x, h, a, c, pos, yaw):
        """(x=z_t, h_t, a_t, c, pose_t) -> (s_hat_(t+1) [B,113], delta [B,3], x', h', pos', yaw')."""
        r = self.rel_env(c, pos, yaw)
        h1 = self.gru(torch.cat([x, a, c, r], -1), h)
        z1 = self.proj(h1)
        delta = self.motion(h1, a, r)
        s1, pos1, yaw1 = self.compose(self.decode(z1), pos, yaw, delta)
        return s1, delta, z1, h1, pos1, yaw1


class DirectStateModel(_NormMixin, nn.Module):
    """Model A: no compression; the fed-back quantity is the predicted state itself."""
    kind_family = "direct"

    def __init__(self, norm, kind="A", state_dim=113, action_dim=5, env_dim=5, hidden_dim=128, head_hidden=128,
                 motion_hidden=64, pos_scale=0.1, yaw_scale=0.05, fix_constant=True):
        super().__init__()
        self.kind = kind
        self.config = {"kind": kind, "state_dim": state_dim, "action_dim": action_dim, "env_dim": env_dim,
                       "hidden_dim": hidden_dim, "head_hidden": head_hidden, "motion_hidden": motion_hidden,
                       "pos_scale": pos_scale, "yaw_scale": yaw_scale, "fix_constant": bool(fix_constant)}
        self.state_dim, self.hidden_dim = state_dim, hidden_dim
        self._init_norm(norm, state_dim, env_dim)
        nb = int(self.binary_mask.sum())
        self.gru = nn.GRUCell(state_dim + action_dim + env_dim + REL_DIM, hidden_dim)
        self.trunk = _mlp([hidden_dim, head_hidden], last_act=True)
        self.head_cont = nn.Linear(head_hidden, state_dim - nb)
        self.head_bin = nn.Linear(head_hidden, nb)
        self.motion = MotionHead(hidden_dim, action_dim, motion_hidden, pos_scale, yaw_scale)

    def input_from_gt(self, s):
        return s

    def feedback(self, s_pred):
        """Prediction -> next input: binary logit -> probability (GT inputs are 0/1)."""
        return torch.where(self.binary_mask, torch.sigmoid(s_pred), s_pred)

    def step(self, x, h, a, c, pos, yaw):
        r = self.rel_env(c, pos, yaw)
        h1 = self.gru(torch.cat([x, a, c, r], -1), h)
        f = self.trunk(h1)
        delta = self.motion(h1, a, r)
        s1, pos1, yaw1 = self.compose(self._assemble(self.head_cont(f), self.head_bin(f)), pos, yaw, delta)
        return s1, delta, self.feedback(s1), h1, pos1, yaw1


def init_hidden(model, batch, device):
    return torch.zeros(batch, model.hidden_dim, device=device)


# ---------------------------------------------------------------- build / budget
def default_config(kind):
    if kind == "A":
        return {"hidden_dim": 128, "head_hidden": 128, "motion_hidden": 64, "pos_scale": 0.1, "yaw_scale": 0.05,
                "fix_constant": True}
    return {"latent_dim": 32, "hidden_dim": 128, "enc_hidden": [128, 64], "dec_hidden": [64, 128],
            "motion_hidden": 64, "pos_scale": 0.1, "yaw_scale": 0.05, "fix_constant": True}


def build_model(kind, norm, config=None):
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    cfg = default_config(kind)
    cfg.update({k: v for k, v in (config or {}).items() if k != "kind"})
    cls = DirectStateModel if kind == "A" else LatentDeltaModel
    return cls(norm, kind=kind, **cfg)


def count_parameters(model):
    return sum(p.numel() for p in model.parameters())


def check_param_budget(model, limit=PARAM_LIMIT):
    n = count_parameters(model)
    if n > limit:
        raise ValueError(f"model has {n} parameters > limit {limit}")
    return n


# ---------------------------------------------------------------- losses
def default_loss_config(kind):
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    return {
        "kind": kind,
        "w_recon": 0.0 if kind == "A" else 1.0,
        "w_single": 1.0,
        "w_multi": 1.0 if kind == "C" else 0.0,
        "w_delta": 1.0,
        "context": 8, "horizon": 8,
        "group_weights": {"root_position": 1.0, "root_velocity": 1.0, "root_yaw": 1.0, "body_position": 1.0,
                          "body_rotation_6d": 1.0, "muscles": 1.0},
        "w_binary": 1.0,
        "rot_loss": "mse",
    }


def gt_deltas(states, model_or_norm):
    """GT (dx, dz, dyaw) per step from normalized states [B,T+1,113] -> [B,T,3] (recorded units)."""
    m = model_or_norm
    mean = m.state_mean if hasattr(m, "state_mean") and torch.is_tensor(m.state_mean) else m["state_mean"]
    std = m.state_std if hasattr(m, "state_std") and torch.is_tensor(m.state_std) else m["state_std"]
    mean, std = mean.to(states.device), std.to(states.device)
    pos = states[..., I_POS] * std[I_POS] + mean[I_POS]
    sc = states[..., I_YAW] * std[I_YAW] + mean[I_YAW]
    yaw = torch.atan2(sc[..., 0], sc[..., 1])
    dw = pos[:, 1:] - pos[:, :-1]
    dx, dz = world_to_local(dw[..., 0], dw[..., 2], yaw[:, :-1])
    return torch.stack([dx, dz, wrap_angle(yaw[:, 1:] - yaw[:, :-1])], -1)


def delta_loss(pred, target, model):
    """Relative displacement / angle loss, scaled by the model's fixed motion scales."""
    sc = model.motion.scale
    pos = (((pred[..., :2] - target[..., :2]) / sc[:2]) ** 2).mean()
    yaw = ((wrap_angle(pred[..., 2] - target[..., 2]) / sc[2]) ** 2).mean()
    return pos + yaw, {"pos": pos, "yaw": yaw}


def compute_loss(model, batch, norm, cfg):
    """Weighted Recon (B/C only) + Single-step + Multi-step (C) + relative motion loss.

    batch: states [B,T+1,113] normalized, actions [B,T,5], env [B,5] normalized (WindowDataset).
      single  teacher-forced over all T steps: state_loss(pred, s_1..s_T) + w_delta * delta_loss
      multi   rollout_p5.rollout from `context` GT states, `horizon` predictions, no future GT
      recon   Dec(Enc(s_t)) vs s_t; forced to 0 for A (no autoencoder).
    """
    import rollout_p5 as R5
    s, a, c = batch["states"], batch["actions"], batch["env"]
    logs, total = {}, s.new_zeros(())
    gtd = gt_deltas(s, model)
    w_recon = 0.0 if model.kind == "A" else cfg["w_recon"]
    if w_recon > 0:
        l, parts = M.state_loss(model.decode(model.encode(s)), s, norm, cfg)
        total = total + w_recon * l
        logs["recon"] = l.item()
        logs.update({f"recon/{k}": v.item() for k, v in parts.items()})
    if cfg["w_single"] > 0:
        pred, dl = R5.teacher_forced(model, s[:, :-1], a, c)
        l, parts = M.state_loss(pred, s[:, 1:], norm, cfg)
        ld, dparts = delta_loss(dl, gtd, model)
        total = total + cfg["w_single"] * (l + cfg["w_delta"] * ld)
        logs["single"] = l.item()
        logs.update({f"single/{k}": v.item() for k, v in parts.items()})
        logs.update({"single/delta_pos": dparts["pos"].item(), "single/delta_yaw": dparts["yaw"].item()})
    if cfg["w_multi"] > 0:
        C, H = cfg["context"], cfg["horizon"]
        ctx, act, tgt = R5.split_window(s, a, C, H)
        out = R5.rollout(model, ctx, act, c)
        l, parts = M.state_loss(out["states"], tgt, norm, cfg)
        ld, dparts = delta_loss(out["delta"], gtd[:, C - 1:C - 1 + H], model)
        total = total + cfg["w_multi"] * (l + cfg["w_delta"] * ld)
        logs["multi"] = l.item()
        logs.update({f"multi/{k}": v.item() for k, v in parts.items()})
        logs.update({"multi/delta_pos": dparts["pos"].item(), "multi/delta_yaw": dparts["yaw"].item()})
    logs["total"] = total.item()
    return total, logs


# ---------------------------------------------------------------- checkpoints
def save_checkpoint(path, model, norm, *, kind=None, loss_config=None, train_config=None, optimizer=None, epoch=None,
                    metrics=None, extra=None):
    kind = kind or model.kind
    if kind != model.kind:
        raise ValueError(f"kind {kind} != model.kind {model.kind}")
    ck = {"format": CKPT_FORMAT, "kind": kind, "model_class": type(model).__name__, "model_config": model.config,
          "state_dict": model.state_dict(), "param_count": count_parameters(model),
          "norm_path": norm["path"], "norm_sha256": norm["sha256"], "dataset": norm["dataset"],
          "representation": "humanpose", "state_names": norm["names"], "loss_config": loss_config,
          "train_config": train_config, "epoch": epoch, "metrics": metrics,
          "optimizer": optimizer.state_dict() if optimizer is not None else None, "extra": extra}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    torch.save(ck, path)
    return ck


def load_checkpoint(path, map_location="cpu", norm_path=None):
    ck = torch.load(path, map_location=map_location, weights_only=False)
    if ck.get("format") != CKPT_FORMAT:
        raise ValueError(f"unknown checkpoint format {ck.get('format')}")
    norm = load_norm_torch(norm_path or ck["norm_path"])
    if norm["sha256"] != ck["norm_sha256"]:
        raise ValueError("normalization file hash differs from the checkpoint's")
    model = build_model(ck["kind"], norm, ck["model_config"])
    model.load_state_dict(ck["state_dict"])
    return model.to(map_location), norm, ck


def file_sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
