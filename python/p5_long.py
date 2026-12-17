"""P5-M3 long-horizon loss variants for the Phase 5 models (model_p5.py). Separate module; model_p5 is unchanged.

Two variants, each selectable on its own (train_p5.py "loss_override"):

  horizon 16   {"module": "p5_long", "loss_config": "loss_config_h16",  "loss": "compute_loss"}
               default_loss_config(kind) with horizon 16. The training config must also say "horizon": 16
               (train_p5.py copies cfg["horizon"] into the loss config and builds windows of context + horizon).
               With sit_weight absent the loss is exactly model_p5.compute_loss.

  sit weight   {"module": "p5_long", "loss_config": "loss_config_sitw", "loss": "compute_loss"}
               default_loss_config(kind) + cfg["sit_weight"]. Per-step weights on the single- and multi-step
               state and motion terms: a target state s_(t+1) gets weight W when an accepted sit action lies
               in the window at step k <= t with t - k < SIT_STEPS, or an accepted stand action with
               t - k < STAND_STEPS; every other step gets 1. Each term is the weighted mean
               sum(w * e) / sum(w), so a batch without transitions gives exactly the unweighted value.
               Recon is unweighted. Weights come from the window's recorded actions only; they are used
               in the loss only and never enter the model.

Fixed values (no tuning; provenance):
  SIT_STEPS   52  SittingDown clip 113_15 f42-94 (state_contract 0.1, 4) = 52 steps after the accepted sit
  STAND_STEPS 36  StandingUp clip 113_15 f136-172 = 36 steps after the accepted stand
  W           4.49  balance rule W = (1 - p) / p with p = 0.1821, the fraction of train steps inside those
                    spans (7,040 of 38,658 actions; 80 sit and 80 stand in p2_cmu_v1 train), so the flagged
                    and unflagged steps carry equal total weight over the train split.
Limitation: a window that starts after the sit/stand action is not flagged (the action is outside the
window); with stride-1 windows every transition step is still flagged in the windows that contain its action.

Signatures are those of model_p5: loss_config(kind) -> dict, compute_loss(model, batch, norm, cfg) ->
(total tensor, logs of floats with "total"); log keys are the same as model_p5.compute_loss plus
"sitw/frac_single" and "sitw/frac_multi" (flagged fraction) when sit_weight is on.
"""
import torch
import torch.nn.functional as F

import model as M
import model_p5 as M5

SIT_STEPS = 52
STAND_STEPS = 36
SIT_W = 4.49
SIT_W_PROVENANCE = {"rule": "W = (1 - p) / p", "p": 0.1821, "flagged_steps": 7040, "train_actions": 38658,
                    "train_sit": 80, "train_stand": 80, "dataset": "p2_cmu_v1"}


def loss_config_h16(kind):
    cfg = M5.default_loss_config(kind)
    cfg["horizon"] = 16
    return cfg


def loss_config_sitw(kind):
    cfg = M5.default_loss_config(kind)
    cfg["sit_weight"] = {"w": SIT_W, "sit_steps": SIT_STEPS, "stand_steps": STAND_STEPS}
    return cfg


def transition_mask(actions, sit_steps=SIT_STEPS, stand_steps=STAND_STEPS):
    """actions [B,T,5] -> bool [B,T]: step t lies within sit_steps after an accepted sit (k <= t, t-k < sit_steps)
    or stand_steps after an accepted stand, both inside the window."""
    T = actions.shape[1]
    t = torch.arange(T, device=actions.device)
    d = t[:, None] - t[None, :]                      # [t, k] = t - k
    near_sit = ((d >= 0) & (d < sit_steps)).to(actions.dtype)
    near_stand = ((d >= 0) & (d < stand_steps)).to(actions.dtype)
    sit = (actions[..., 3] > 0.5).to(actions.dtype)  # [B,T] over k
    stand = (actions[..., 4] > 0.5).to(actions.dtype)
    return (sit @ near_sit.T > 0) | (stand @ near_stand.T > 0)


def step_weights(actions, sw):
    m = transition_mask(actions, sw["sit_steps"], sw["stand_steps"])
    return torch.where(m, torch.full_like(actions[..., 0], float(sw["w"])), torch.ones_like(actions[..., 0])), m


def _wmean(e, w):
    return (e * w).sum() / w.sum()


def weighted_state_loss(pred, target, norm, cfg, w):
    """model.state_loss with per-step weights w [B,T] (pred/target [B,T,113]). w == 1 gives state_loss exactly
    up to float rounding."""
    cmask = norm["constant_mask"].to(pred.device)
    parts, total, wsum = {}, pred.new_zeros(()), 0.0
    for g, gw in cfg["group_weights"].items():
        lo, hi = M.STATE_GROUPS[g]
        if g == "body_rotation_6d" and cfg.get("rot_loss", "mse") == "chordal":
            mean, std = norm["state_mean"][lo:hi].to(pred.device), norm["state_std"][lo:hi].to(pred.device)
            rp, rt = M.rot6d_to_matrix(pred[..., lo:hi] * std + mean), M.rot6d_to_matrix(target[..., lo:hi] * std + mean)
            e = ((rp - rt) ** 2).sum((-1, -2))
        else:
            keep = ~cmask[lo:hi]
            if not bool(keep.any()):
                continue
            e = ((pred[..., lo:hi][..., keep] - target[..., lo:hi][..., keep]) ** 2).mean(-1)
        v = _wmean(e, w)
        parts[g] = v
        total = total + gw * v
        wsum += gw
    b = norm["binary_idx"]
    if b and cfg.get("w_binary", 0) > 0:
        e = F.binary_cross_entropy_with_logits(pred[..., b], target[..., b], reduction="none").mean(-1)
        v = _wmean(e, w)
        parts["chair_occupied"] = v
        total = total + cfg["w_binary"] * v
        wsum += cfg["w_binary"]
    return total / max(wsum, 1e-12), parts


def weighted_delta_loss(pred, target, model, w):
    sc = model.motion.scale
    pos = _wmean((((pred[..., :2] - target[..., :2]) / sc[:2]) ** 2).mean(-1), w)
    yaw = _wmean((M5.wrap_angle(pred[..., 2] - target[..., 2]) / sc[2]) ** 2, w)
    return pos + yaw, {"pos": pos, "yaw": yaw}


def compute_loss(model, batch, norm, cfg):
    """model_p5.compute_loss, or its per-step weighted form when cfg has "sit_weight"."""
    sw = cfg.get("sit_weight")
    if not sw:
        return M5.compute_loss(model, batch, norm, cfg)
    import rollout_p5 as R5
    s, a, c = batch["states"], batch["actions"], batch["env"]
    logs, total = {}, s.new_zeros(())
    gtd = M5.gt_deltas(s, model)
    w_all, m_all = step_weights(a, sw)
    w_recon = 0.0 if model.kind == "A" else cfg["w_recon"]
    if w_recon > 0:
        l, parts = M.state_loss(model.decode(model.encode(s)), s, norm, cfg)
        total = total + w_recon * l
        logs["recon"] = l.item()
        logs.update({f"recon/{k}": v.item() for k, v in parts.items()})
    if cfg["w_single"] > 0:
        pred, dl = R5.teacher_forced(model, s[:, :-1], a, c)
        l, parts = weighted_state_loss(pred, s[:, 1:], norm, cfg, w_all)
        ld, dparts = weighted_delta_loss(dl, gtd, model, w_all)
        total = total + cfg["w_single"] * (l + cfg["w_delta"] * ld)
        logs["single"] = l.item()
        logs.update({f"single/{k}": v.item() for k, v in parts.items()})
        logs.update({"single/delta_pos": dparts["pos"].item(), "single/delta_yaw": dparts["yaw"].item()})
        logs["sitw/frac_single"] = m_all.float().mean().item()
    if cfg["w_multi"] > 0:
        C, H = cfg["context"], cfg["horizon"]
        ctx, act, tgt = R5.split_window(s, a, C, H)
        out = R5.rollout(model, ctx, act, c)
        sl = slice(C - 1, C - 1 + H)   # action step of each multi-step target (s_C .. s_(C+H-1))
        w = w_all[:, sl]
        l, parts = weighted_state_loss(out["states"], tgt, norm, cfg, w)
        ld, dparts = weighted_delta_loss(out["delta"], gtd[:, sl], model, w)
        total = total + cfg["w_multi"] * (l + cfg["w_delta"] * ld)
        logs["multi"] = l.item()
        logs.update({f"multi/{k}": v.item() for k, v in parts.items()})
        logs.update({"multi/delta_pos": dparts["pos"].item(), "multi/delta_yaw": dparts["yaw"].item()})
        logs["sitw/frac_multi"] = m_all[:, sl].float().mean().item()
    logs["total"] = total.item()
    return total, logs
