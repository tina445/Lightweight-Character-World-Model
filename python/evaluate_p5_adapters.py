"""P5-E1 predictor adapters: one interface over the P3 B/C checkpoints, the P5 A/B/C models and the hold baseline.

All P5 evaluation (evaluate_p5.py) talks only to this interface. The P5 modules are imported lazily and only
through P5_API (API relayed by lcwm-lead 2026-12-17: msg_90d261065f50, msg_44e226b21c6f, msg_8fdaf011086a).

    pred = load_predictor(spec, device)       spec: "hold" | "legacy:<ckpt>" | "p5:<ckpt>"
    pred.predict(ctx, act, env, H)            evaluate.py predictor: ctx [B,C,113] normalized GT s_0..s_(C-1),
                                              act [B,C-1+H,5] = a_0..a_(C-2+H), env [B,5] normalized
                                              -> s_hat_C..s_hat_(C+H-1) [B,H,113] numpy, chair as probability
    pred.branch(ctx, prefix, env, branch_act) = predict(ctx, concat(prefix, branch_act), env, K)
    pred.warmup(ctx, ctx_act[B,C], env) -> carry holding s_hat_C;  pred.rollout_from(carry, act[B,K]) -> s_hat_(C+1)..
    pred.step_once(carry, a[B,5])             one decoded step (latency measurement)

Time convention (dataset.WindowDataset, rollout.py, rollout_p5): states[k+1] is the result of actions[k].
warmup reads C GT states and C actions a_0..a_(C-1) and yields s_hat_C; rollout_from continues with a_C...

Branch convention for P5 reactivity (one rule for every model, stated in eval_p5_val.json):
  branch point = the LAST CONTEXT STATE s_(C-1) (GT; the same pose for every model);
  every branch shares a_0..a_(C-2) and differs from a_(C-1) on, the input of the first prediction;
  branch step k = s_hat_(C-1+k), k = 1 is the first reaction.
A branch is therefore exactly the ordinary rollout with the branch actions spliced in after the context
prefix (no separate code path); each branch gets its own warm-up, so no hidden or accumulated state is shared.
"""
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluate as ev  # noqa: E402,F401  (PATH fix before numpy/torch)
import numpy as np  # noqa: E402
import torch  # noqa: E402

ROOT = HERE.parent

P5_API = {
    "model_module": "model_p5", "rollout_module": "rollout_p5",
    "build": "build_model",            # build_model(kind, norm, config=None)   (kind first)
    "load": "load_checkpoint",         # load_checkpoint(path, map_location='cpu', norm_path=None) -> (model, norm[CPU], ckpt)
    "save": "save_checkpoint",         # save_checkpoint(path, model, norm, kind=, loss_config=, train_config=, optimizer=, epoch=, metrics=, extra=)
    "norm_to": "norm_to",              # norm_to(norm, device)
    "loss_config": "default_loss_config", "loss": "compute_loss",   # compute_loss(model,batch,norm,cfg)->(total, logs floats)
    "warmup": "warmup",                # warmup(model, ctx_states[B,8], ctx_actions[B,8], env, return_pred=True) -> (carry, s_hat8, delta7)
    "rollout_from": "rollout_from",    # rollout_from(model, carry, actions, env, t0=0) -> {states, delta, carry}
    "rollout": "rollout",              # rollout(model, ctx_states, actions[B,7+H], env) -> {states, delta, carry}
    "step": "step",                    # step(model, carry, a, c) -> (state, delta, new_carry), decode + accumulation
    "clone": "clone_carry",            # clone_carry(carry, n=1) -> list
    "count": "count_parameters", "budget": "check_param_budget",
    "format": "lcwm-ckpt-p5-1",
    "loss_log_keys": ["single/delta_pos", "single/delta_yaw", "multi/delta_pos", "multi/delta_yaw"],
}


def p5_modules():
    return importlib.import_module(P5_API["model_module"]), importlib.import_module(P5_API["rollout_module"])


def rpath(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def _t(x, device):
    return x.to(device) if torch.is_tensor(x) else torch.from_numpy(np.ascontiguousarray(x, dtype=np.float32)).to(device)


class Predictor:
    """Subclasses implement _warmup(ctx, ctx_act[C], env) -> (carry, s_hat_C logits), _rollout_from, _step."""
    name = "predictor"
    kind = None
    model = None
    logits = True
    path_note = ""
    ckpt_path = None

    def __init__(self, device):
        self.device = torch.device(device)
        self.bin_idx = [112]

    def _prob(self, s):
        if not self.logits or not self.bin_idx:
            return s
        s = s.clone()
        s[..., self.bin_idx] = torch.sigmoid(s[..., self.bin_idx])
        return s

    @torch.inference_mode()
    def warmup(self, ctx, ctx_act, env):
        ctx, ctx_act = _t(ctx, self.device), _t(ctx_act, self.device)
        if ctx_act.shape[1] != ctx.shape[1]:
            raise ValueError(f"warmup takes C states and C actions, got {tuple(ctx.shape)} / {tuple(ctx_act.shape)}")
        carry, first = self._warmup(ctx, ctx_act, _t(env, self.device))
        return {"carry": carry, "first": self._prob(first), "env": _t(env, self.device), "t": ctx.shape[1]}

    @torch.inference_mode()
    def rollout_from(self, c, act):
        act = _t(act, self.device)
        if act.shape[1] == 0:
            return c["first"].new_zeros(c["first"].shape[0], 0, c["first"].shape[-1])
        c["carry"], out = self._rollout_from(c["carry"], act, c["env"], c["t"])
        c["t"] += act.shape[1]
        return self._prob(out)

    @torch.inference_mode()
    def step_once(self, c, a):
        return self._step(c["carry"], _t(a, self.device), c["env"])

    def predict(self, ctx, act, env, H):
        C = ctx.shape[1]
        if act.shape[1] < C - 1 + H:
            raise ValueError(f"need {C - 1 + H} actions for horizon {H}, got {act.shape[1]}")
        c = self.warmup(ctx, act[:, :C], env)
        rest = self.rollout_from(c, act[:, C:C - 1 + H])
        return torch.cat([c["first"][:, None], rest], 1).float().cpu().numpy()

    __call__ = predict

    def branch(self, ctx, prefix, env, branch_act):
        """ctx [B,C], prefix a_0..a_(C-2) [B,C-1], branch_act [B,K] -> s_hat_C..s_hat_(C+K-1) (branch step 1..K)."""
        if prefix.shape[1] != ctx.shape[1] - 1:
            raise ValueError("branch prefix must be the C-1 actions a_0..a_(C-2)")
        return self.predict(ctx, np.concatenate([prefix, branch_act], 1), env, branch_act.shape[1])

    def split_env(self, split, env):
        """Per-episode env the model reads, from dataset.load_split + its normalized anchors [n_ep, 5].
        Default: the anchors unchanged (5-channel path untouched). FocusC overrides (P5-M6)."""
        return env

    def bench_env(self, anchor):
        """Synthetic env for latency only ([1,5] anchor tensor in; same tensor for 5-channel models)."""
        return anchor

    def info(self):
        return {"name": self.name, "kind": self.kind, "class": type(self).__name__,
                "checkpoint": self.ckpt_path, "path_note": self.path_note}


class HoldPredictor(Predictor):
    """Stop / hold baseline: every future frame repeats the last context state (no reaction to actions by design)."""
    name = "baseline_hold"
    kind = "hold"
    logits = False
    path_note = "repeats GT s_(C-1)"

    def _warmup(self, ctx, ctx_act, env):
        return ctx[:, -1].clone(), ctx[:, -1].clone()

    def _rollout_from(self, carry, act, env, t0):
        return carry, carry[:, None].expand(-1, act.shape[1], -1).clone()

    def _step(self, carry, a, env):
        return carry.clone()


class LegacyPredictor(Predictor):
    """P3 B/C checkpoint (lcwm-ckpt-1) through the unchanged python/rollout.py (warmup + rollout_from)."""
    path_note = "rollout.warmup + rollout.rollout_from (= rollout.rollout); step = model.step + decode"

    def __init__(self, ckpt, device):
        super().__init__(device)
        import model as M
        import rollout as ro
        self.ro = ro
        self.model, self.norm, self.ckpt = M.load_checkpoint(rpath(ckpt), map_location=str(self.device))
        self.model.eval()
        self.bin_idx = list(self.norm["binary_idx"])
        self.kind = "P3-" + self.ckpt["kind"]
        self.name = Path(ckpt).parent.name
        self.ckpt_path = str(ckpt).replace("\\", "/")

    def _warmup(self, ctx, ctx_act, env):
        z, h = self.ro.warmup(self.model, ctx, ctx_act, env)
        return (z, h), self.model.decode(z)

    def _rollout_from(self, carry, act, env, t0):
        out = self.ro.rollout_from(self.model, carry[0], carry[1], act, env, t0=t0)
        return (out["z"][:, -1], out["h"]), out["states"]

    def _step(self, carry, a, env):
        z, h = self.model.step(carry[0], carry[1], a, env)
        return self.model.decode(z)


class P5Predictor(Predictor):
    """P5 A/B/C checkpoint through model-dev's rollout_p5 (names in P5_API).

    P5-M6: a model_p5_focus.FocusC checkpoint (21-channel env) is detected from the checkpoint and loaded through
    model_p5_focus.load_checkpoint; its env is the packed static layout (p5_focus_runtime.Layouts, the layouts file
    recorded in the checkpoint's train config). The 16 ranges are recomputed inside the model from the predicted
    pos/yaw at every step; rollout_p5 is unchanged. Other checkpoints keep the original load call and [B,5] env."""
    path_note = "rollout_p5.warmup(return_pred=True) + rollout_from; step = rollout_p5.step (decode + accumulation)"
    env_mode = "anchor5"
    layouts = None

    def __init__(self, ckpt, device):
        super().__init__(device)
        self.mm, self.rm = p5_modules()
        import p5_focus_runtime as FR
        if FR.is_focus(FR.peek(rpath(ckpt))):
            self.model, self.norm, self.ckpt = FR.load(rpath(ckpt), map_location=str(self.device))
            self.env_mode = FR.ENV_MODE_FOCUS
            self.layouts = FR.Layouts.for_checkpoint(self.ckpt)
            self.path_note += "; FocusC env = 5 anchor + packed static layout, 16 ranges from predicted pos/yaw each step"
        else:
            self.model, self.norm, self.ckpt = getattr(self.mm, P5_API["load"])(rpath(ckpt), map_location=str(self.device))
        self.model.to(self.device).eval()
        self.bin_idx = list(self.norm["binary_idx"])
        self.kind = "P5-" + self.ckpt["kind"]
        self.name = Path(ckpt).parent.name
        self.ckpt_path = str(ckpt).replace("\\", "/")

    def _warmup(self, ctx, ctx_act, env):
        carry, s_hat, _delta = getattr(self.rm, P5_API["warmup"])(self.model, ctx, ctx_act, env, return_pred=True)
        return carry, s_hat

    def _rollout_from(self, carry, act, env, t0):
        out = getattr(self.rm, P5_API["rollout_from"])(self.model, carry, act, env, t0=t0)
        return out["carry"], out["states"]

    def _step(self, carry, a, env):
        state, _delta, _new = getattr(self.rm, P5_API["step"])(self.model, carry, a, env)
        return state

    def split_env(self, split, env):
        if self.layouts is None:
            return env
        import p5_focus_runtime as FR
        if not FR.same_norm(split["norm"], self.norm):
            raise ValueError("evaluation split is normalized with different statistics than the FocusC checkpoint")
        packed = self.layouts.split_env(split)
        if not np.array_equal(packed[:, :5], np.asarray(env, np.float32)):
            raise ValueError("packed FocusC env anchors differ from the evaluation anchors")
        return packed

    def bench_env(self, anchor):
        if self.layouts is None:
            return anchor
        import model_p5_focus as MF
        first = sorted(self.layouts.doc["layouts"])[0]      # fixed layout: latency only, never a metric
        return MF.pack_env(anchor.detach().cpu(), [self.layouts.layout(first)]).to(anchor.device)

    def info(self):
        d = super().info()
        if self.layouts is not None:                        # 5-channel info stays exactly as before
            d["env_mode"] = self.env_mode
            d.update(self.layouts.info())
        return d


def load_predictor(spec, device="cpu"):
    if spec == "hold":
        return HoldPredictor(device)
    kind, _, path = spec.partition(":")
    if kind == "legacy":
        return LegacyPredictor(path, device)
    if kind == "p5":
        return P5Predictor(path, device)
    raise ValueError(f"unknown predictor spec {spec!r} (hold | legacy:<ckpt> | p5:<ckpt>)")
