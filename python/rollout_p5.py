"""Ground-truth-free rollout for the Phase 5 models A / B / C (model_p5.py).

Time convention (dataset.WindowDataset, as P3): states[k+1] is the result of actions[k].

    carry = {"x": fed-back input (A: predicted state, B/C: z), "h": GRU hidden,
             "pos": [B,3] accumulated root position (m), "yaw": [B] accumulated yaw (rad)}

    warmup(ctx_states s_0..s_(C-1), ctx_actions a_0..a_(C-1))     C states, C actions
        each context step reads GT s_t (x from GT, pose from GT) and predicts s_hat_(t+1);
        returns the carry after the last context step and its prediction s_hat_C.
        This is the only place GT states are read.
    rollout_from(carry, actions a_C..a_(C+K-1))  -> s_hat_(C+1) .. s_hat_(C+K)
        only predicted x, h, pos, yaw are fed back.
    rollout(ctx_states, actions a_0..a_(C+H-2)) -> s_hat_C .. s_hat_(C+H-1)   (H states)
    step(carry, a, c) -> (state, delta, carry')    one public step (latency measurement)

`rollout` and `rollout_from` have no argument for future states. Branches clone x, h, pos, yaw
independently (`clone_carry`, `branch_rollout`).
"""
import torch

import model_p5 as M5


def _env_at(c, t):
    return c if c.dim() == 2 else c[:, t]


def split_window(states, actions, context=8, horizon=8):
    """Window batch -> (ctx_states [B,C,D], actions [B,C+H-1,5], targets [B,H,D]); same as P3."""
    C, H = context, horizon
    if actions.shape[1] < C + H - 1 or states.shape[1] < C + H:
        raise ValueError(f"window too short for context {C} + horizon {H}: states {tuple(states.shape)}, actions {tuple(actions.shape)}")
    return states[:, :C], actions[:, :C + H - 1], states[:, C:C + H]


def step(model, carry, a, c):
    """One prediction step from a carry. Returns (state [B,113] normalized/logit, delta [B,3], new carry)."""
    s1, d, x1, h1, p1, y1 = model.step(carry["x"], carry["h"], a, c, carry["pos"], carry["yaw"])
    return s1, d, {"x": x1, "h": h1, "pos": p1, "yaw": y1}


def teacher_forced(model, states, actions, env):
    """Single-step path: every step reads GT s_t (input and pose), h carried.

    states [B,T,D] = s_0..s_(T-1), actions [B,T,5] -> (pred [B,T,D] of s_1..s_T, delta [B,T,3])."""
    B, T, _ = states.shape
    x_in = model.input_from_gt(states)
    pos, yaw = model.pose_of(states)
    h = M5.init_hidden(model, B, states.device)
    preds, deltas = [], []
    for t in range(T):
        s1, d, _, h, _, _ = model.step(x_in[:, t], h, actions[:, t], _env_at(env, t), pos[:, t], yaw[:, t])
        preds.append(s1)
        deltas.append(d)
    return torch.stack(preds, 1), torch.stack(deltas, 1)


def warmup(model, ctx_states, ctx_actions, env, return_pred=False):
    """C GT context states + C actions -> carry after a_(C-1) (and s_hat_C, delta if return_pred)."""
    B, C, _ = ctx_states.shape
    if ctx_actions.shape[1] != C:
        raise ValueError("warmup needs one action per context state (C states, C actions)")
    x_in = model.input_from_gt(ctx_states)
    pos, yaw = model.pose_of(ctx_states)
    h = M5.init_hidden(model, B, ctx_states.device)
    for t in range(C):
        s1, d, x1, h, p1, y1 = model.step(x_in[:, t], h, ctx_actions[:, t], _env_at(env, t), pos[:, t], yaw[:, t])
    carry = {"x": x1, "h": h, "pos": p1, "yaw": y1}
    return (carry, s1, d) if return_pred else carry


def rollout_from(model, carry, actions, env, t0=0):
    """Continue K steps from a carry with actions [B,K,5]; only predictions are fed back.

    Returns {"states" [B,K,D], "delta" [B,K,3], "carry"}. The input carry is not modified."""
    carry = dict(carry)
    states, deltas = [], []
    for k in range(actions.shape[1]):
        s1, d, carry = step(model, carry, actions[:, k], _env_at(env, t0 + k))
        states.append(s1)
        deltas.append(d)
    B = carry["h"].shape[0]
    if not states:
        z = carry["h"]
        return {"states": z.new_zeros(B, 0, model.state_dim), "delta": z.new_zeros(B, 0, 3), "carry": carry}
    return {"states": torch.stack(states, 1), "delta": torch.stack(deltas, 1), "carry": carry}


def rollout(model, ctx_states, actions, env):
    """ctx_states [B,C,D] GT; actions [B,C+H-1,5] = a_0..a_(C+H-2); env [B,5] or [B,C+H-1,5].

    Returns {"states" [B,H,D] = s_hat_C..s_hat_(C+H-1), "delta" [B,H,3], "carry"}."""
    C = ctx_states.shape[1]
    if actions.shape[1] < C:
        raise ValueError("actions must cover the context")
    carry, s_c, d_c = warmup(model, ctx_states, actions[:, :C], env, return_pred=True)
    rest = rollout_from(model, carry, actions[:, C:], env, t0=C)
    return {"states": torch.cat([s_c.unsqueeze(1), rest["states"]], 1),
            "delta": torch.cat([d_c.unsqueeze(1), rest["delta"]], 1), "carry": rest["carry"]}


def clone_carry(carry, n=1):
    """n independent copies (separate storage for x, h, pos, yaw). Returns a list of length n."""
    return [{k: v.clone() for k, v in carry.items()} for _ in range(n)]


def branch_rollout(model, carry, action_branches, env, t0=0):
    """Roll each action sequence [B,K_i,5] from its own clone of carry. Returns a list of rollout_from outputs."""
    return [rollout_from(model, cc, a, env, t0=t0)
            for cc, a in zip(clone_carry(carry, len(action_branches)), action_branches)]
