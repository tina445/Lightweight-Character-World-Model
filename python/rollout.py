"""Ground-truth-free autoregressive rollout for the latent world model (PROJECT_SPEC 0.7).

Time convention (dataset.WindowDataset): states[k+1] is the result of actions[k].

    warmup(ctx_states s_0..s_(C-1), ctx_actions a_0..a_(C-1))
        h_0 = 0;  for t < C:  h_(t+1) = GRU(concat(Encoder(s_t), a_t, c), h_t)
        -> z_C = Projection(h_C), h_C            (the only place GT states are read)
    rollout_from(z, h, future_actions a_C..a_(C+K-1))
        z_(t+1), h_(t+1) = step(z_t, h_t, a_t, c)   predicted z and h only
    rollout(ctx_states, actions a_0..a_(C+H-2))
        -> predictions s_hat_C .. s_hat_(C+H-1)    (H states; horizon k = s_hat_(C+k-1))

`rollout` never receives future states: its signature has no argument for them. Actions and
env are the only per-step inputs after the context. Branches clone z and h independently
(`clone_latent`, `branch_rollout`). compute_loss (model.py) uses `rollout` for the
multi-step term, so training and evaluation share this path.
"""
import torch


def _env_at(c, t):
    """c is [B, env] (constant per episode) or [B, T, env] (per step)."""
    return c if c.dim() == 2 else c[:, t]


def split_window(states, actions, context=8, horizon=8):
    """Window batch -> (ctx_states [B,C,D], actions [B,C+H-1,5], targets [B,H,D]).

    states [B, T+1, D], actions [B, T, 5] as returned by WindowDataset (T = context + horizon).
    Targets are for the caller's loss/metrics only; never pass them to rollout.
    """
    C, H = context, horizon
    if actions.shape[1] < C + H - 1 or states.shape[1] < C + H:
        raise ValueError(f"window too short for context {C} + horizon {H}: states {tuple(states.shape)}, actions {tuple(actions.shape)}")
    return states[:, :C], actions[:, :C + H - 1], states[:, C:C + H]


def warmup(model, ctx_states, ctx_actions, env):
    """Read the C context GT states once. Returns (z_C, h_C) - predicted, not encoded from GT."""
    B, C, _ = ctx_states.shape
    if ctx_actions.shape[1] != C:
        raise ValueError("warmup needs one action per context state")
    h = model.init_hidden(B, ctx_states.device)
    z = None
    for t in range(C):
        z, h = model.step(model.encode(ctx_states[:, t]), h, ctx_actions[:, t], _env_at(env, t))
    return z, h


def rollout_from(model, z, h, actions, env, t0=0):
    """Continue from (z, h) with K actions; only predicted z and h are fed back.

    Returns dict states [B,K,D] (normalized, binary as logit), z [B,K,latent], h (final hidden).
    `t0` offsets the step index into a per-step env tensor.
    """
    states, zs = [], []
    for k in range(actions.shape[1]):
        z, h = model.step(z, h, actions[:, k], _env_at(env, t0 + k))
        zs.append(z)
        states.append(model.decode(z))
    D = model.state_dim
    if not states:
        return {"states": z.new_zeros(z.shape[0], 0, D), "z": z.new_zeros(z.shape[0], 0, z.shape[-1]), "h": h}
    return {"states": torch.stack(states, 1), "z": torch.stack(zs, 1), "h": h}


def rollout(model, ctx_states, actions, env):
    """Autoregressive rollout. ctx_states [B,C,D] GT (normalized); actions [B,C+H-1,5] = a_0..a_(C+H-2);
    env [B,5] (or [B,C+H-1,5]). Returns dict states [B,H,D] = s_hat_C..s_hat_(C+H-1), z [B,H,latent], h.
    """
    C = ctx_states.shape[1]
    if actions.shape[1] < C:
        raise ValueError("actions must cover the context")
    z, h = warmup(model, ctx_states, actions[:, :C], env)
    rest = rollout_from(model, z, h, actions[:, C:], env, t0=C)
    return {"states": torch.cat([model.decode(z).unsqueeze(1), rest["states"]], 1),
            "z": torch.cat([z.unsqueeze(1), rest["z"]], 1), "h": rest["h"]}


def teacher_forced(model, states, actions, env, z_in=None):
    """Single-step path (model B training): z_t = Encoder(GT s_t) at every step, h carried.

    states [B,T,D] = s_0..s_(T-1), actions [B,T,5]. Returns (pred [B,T,D] of s_1..s_T, z_pred [B,T,latent]).
    """
    B, T, _ = states.shape
    z_in = model.encode(states) if z_in is None else z_in
    h = model.init_hidden(B, states.device)
    zs = []
    for t in range(T):
        z, h = model.step(z_in[:, t], h, actions[:, t], _env_at(env, t))
        zs.append(z)
    zp = torch.stack(zs, 1)
    return model.decode(zp), zp


def clone_latent(z, h, n=1):
    """n independent copies of (z, h): separate storage, so a branch cannot alter another."""
    return [(z.clone(), h.clone()) for _ in range(n)]


def branch_rollout(model, z, h, action_branches, env, t0=0):
    """Roll several future action sequences from the same (z, h), each on its own clone.

    action_branches: list of [B,K_i,5]. Returns list of rollout_from outputs.
    """
    return [rollout_from(model, zc, hc, a, env, t0=t0) for (zc, hc), a in zip(clone_latent(z, h, len(action_branches)), action_branches)]
