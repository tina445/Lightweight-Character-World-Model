#!/usr/bin/env python3
"""P4-X1: export model predictions as contract-0.1 HumanPose episode JSON for Unity playback.

    C:/Users/user/miniforge3/envs/lcwm/python.exe python/export.py
    (defaults: --out results/prediction_sequences/p4 --models C,B --device cpu)

Predictions use python/rollout.py unchanged (rollout / warmup / branch_rollout). The model reads the
8 context GT states once (warm-up); after that only predicted z and h are fed back with actions and env.
No predicted frame ever reads a future GT state: the predictor functions below receive the context
states only (tools/test_export.py checks that replacing every future state leaves the output bit-identical).

Inputs (read-only): checkpoints/p3t1_{C,B}_full_s0/best.pt, data/processed/p2_cmu_v1/test.npz,
data/normalization/p2_cmu_v1.json, data/metadata/p2_cmu_v1_preprocess.json, data/raw/p2_cmu_v1/<episode>.json
(meta, environment and the context GT frames of the episode file).

Outputs under --out (see python/README.md "Phase 4 export"):
  manifest.json                                     every file, selection rules, hashes, command
  comparison/<category>__<episode>__s<start>/       gt.json, pred_C.json, pred_B.json  (8 GT + 120 states)
  imagination/<episode>__s<start>/<model>/<branch>.json   (8 GT + 1 shared + 60 branch states)
  playback/<episode>/                               gt.json, pred_C.json, pred_B.json  (8 GT + rest of the episode)

Every file is a contract-0.1 episode (states T+1, actions T). Exported changes against the contract
record, all stated in meta.export:
  * t and time are re-based to the window: t = 0.., time = t / 30 s.
  * states[0].root_velocity is 0 (contract: t=0 is 0); the recorded value is kept in debug.source_root_velocity.
  * predicted frames: root_velocity = finite difference of the predicted root_position (contract definition);
    the model's own velocity channel is in debug.model_root_velocity. chair_occupied = sigmoid(logit) >= 0.5,
    probability in debug.chair_occupied_prob. root_rotation = yaw quaternion from the predicted (sin, cos);
    body_rotation = Gram-Schmidt of the predicted 6D, both unit [x, y, z, w] with w >= 0.
  * meta.generator.type = "model", meta.generated_by_model = true and meta.prediction hold the model, checkpoint
    SHA-256, data/normalization hashes, episode, start frame, action sequence and the command. preprocess.py
    only accepts generator.type "seeded", so these files cannot enter a training set.
Output is deterministic: CPU, one thread, no randomness, float32 values written in shortest round-trip form,
no timestamps.
"""
import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402
import torch  # noqa: E402

import dataset as ds  # noqa: E402
import model as M  # noqa: E402
import preprocess as pp  # noqa: E402
import rollout as ro  # noqa: E402

EXPORT_VERSION = "p4-export-1"
CONTEXT = 8
FPS = 30
CMP_HORIZON = 120
BRANCH_STEPS = 60
MARKERS = (("0.5s", 15), ("1s", 30), ("2s", 60))
ACTION_KEYS = pp.ACTION_KEYS
DEFAULTS = {
    "ckpt": {"C": "checkpoints/p3t1_C_full_s0/best.pt", "B": "checkpoints/p3t1_B_full_s0/best.pt"},
    "npz": "data/processed/p2_cmu_v1/test.npz",
    "norm": "data/normalization/p2_cmu_v1.json",
    "preprocess_meta": "data/metadata/p2_cmu_v1_preprocess.json",
    "raw_dir": "data/raw/p2_cmu_v1",
    "out": "results/prediction_sequences/p4",
}

# ---------------------------------------------------------------- selection rules (no prediction error is read)
COMPARISON_RULES = [
    # category, source sequence, event = action index of the first ...
    ("straight", "IdleWalkRunStop", "first action with moveForward > 0 (walk start)"),
    ("run", "IdleWalkRunStop", "first action with run = 1"),
    ("stop", "IdleWalkRunStop", "first action after the last moveForward > 0"),
    ("turn_left", "WalkLeftWalkStop", "first action with turn < 0"),
    ("turn_right", "WalkRightWalkStop", "first action with turn > 0"),
    ("sit_stand", "WalkApproachSitStand", "first action with sit = 1 (stand follows in the window)"),
]
COMPARISON_RULE_TEXT = (
    "For each category in the order above: the test episodes of its sequence in ascending seed order, skipping an "
    "episode already used by an earlier category; take the first one whose window fits. Window start i = event - 8 "
    "(context = the 8 states before the event action), clamped to len(states) - 128 when the episode ends earlier. "
    "The window fits when the episode has >= 128 states, the event action is not in the context (event >= i + 8) and "
    "its result state is predicted (event + 1 <= i + 127). Prediction quality is never read.")
IMAGINATION_RULE_TEXT = (
    "The first 2 WalkApproachSitStand test episodes by seed. Start i = e - 8 with e the first sit action, so the 8 "
    "context states are the approach just before the recorded sit, and every branch starts at action index 8 of the "
    "file (= source action e). Branches share z_C, h_C from one warm-up and each rolls on its own clone (rollout.clone_latent).")
PLAYBACK_RULE_TEXT = "The first test episode by seed of each of the 4 sequences; context = states 0..7, predict to the end."
BRANCHES = {  # name -> (actions for 60 steps as function of k). Gates of contract 4 hold.
    "stop": lambda k: (0.0, 0.0, 0, 0, 0),
    "straight": lambda k: (1.0, 0.0, 0, 0, 0),
    "run": lambda k: (1.0, 0.0, 1, 0, 0),
    "turn_left": lambda k: (1.0, -1.0, 0, 0, 0),
    "turn_right": lambda k: (1.0, 1.0, 0, 0, 0),
    "sit": lambda k: (0.0, 0.0, 0, 1 if k == 0 else 0, 0),
}


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rel(p):
    p = Path(p).resolve()
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return p.as_posix()


def rpath(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def f32(x):
    """float32 value in shortest round-trip decimal (contract: float32 values, G9-equivalent precision)."""
    return [float(str(v)) for v in np.asarray(x, np.float32).ravel()]


# ---------------------------------------------------------------- data
class TestData:
    """The test split (NPZ, what the model was evaluated on) plus the raw episode files (meta, context frames)."""

    def __init__(self, npz, norm_path, preprocess_meta, raw_dir):
        self.split = ds.load_split(rpath(npz), rpath(norm_path))
        self.norm = self.split["norm"]
        self.meta = json.loads(rpath(preprocess_meta).read_text(encoding="utf-8"))
        self.groups = self.meta["state_groups"]
        self.raw_dir = rpath(raw_dir)
        self.ids = [str(x) for x in self.split["episode_ids"]]
        self.seeds = [int(x) for x in self.split["seeds"]]
        seqs = self.meta["manifest_layout_per_episode"]["episodes"]
        self.sequence = {e: seqs[e]["sequence"] for e in self.ids}
        self._raw = {}

    def episode(self, e):
        so, ao = self.split["ep_state_offsets"], self.split["ep_action_offsets"]
        return (self.split["states"][so[e]:so[e + 1]], self.split["actions"][ao[e]:ao[e + 1]], self.split["env"][e])

    def raw(self, e):
        if e not in self._raw:
            eid = self.ids[e]
            p = self.raw_dir / f"{eid}.json"
            b = p.read_bytes()
            sha = hashlib.sha256(b).hexdigest()
            if sha != str(self.split["source_sha256"][e]):
                raise SystemExit(f"{p}: sha256 differs from the NPZ source_sha256")
            doc = json.loads(b.decode("utf-8"))
            s, _, _ = self.episode(e)
            if not np.array_equal(pp.encode_states(doc["states"]).astype(np.float32), s):
                raise SystemExit(f"{p}: encoded states differ from the NPZ")
            self._raw[e] = (doc, rel(p), sha)
        return self._raw[e]

    def by_sequence(self, seq):
        return sorted([e for e in range(len(self.ids)) if self.sequence[self.ids[e]] == seq], key=lambda e: self.seeds[e])


# ---------------------------------------------------------------- prediction (context GT only)
class Predictor:
    def __init__(self, kind, ckpt, norm_path):
        self.kind = kind
        self.ckpt = rpath(ckpt)
        self.model, self.norm, self.ck = M.load_checkpoint(self.ckpt, map_location="cpu", norm_path=rpath(norm_path))
        if self.ck["kind"] != kind:
            raise SystemExit(f"{ckpt}: kind {self.ck['kind']} != {kind}")
        self.model.eval()
        self.sha = sha256_file(self.ckpt)

    def _t(self, x):
        return torch.from_numpy(np.ascontiguousarray(x, dtype=np.float32)).unsqueeze(0)

    @torch.inference_mode()
    def rollout(self, ctx_norm, actions, env_norm):
        """ctx_norm [8,113] normalized GT context; actions [8+H-1,5]; -> [H,113] normalized (chair logit)."""
        out = ro.rollout(self.model, self._t(ctx_norm), self._t(actions), self._t(env_norm))["states"]
        return out[0].numpy()

    @torch.inference_mode()
    def branches(self, ctx_norm, ctx_actions, branch_actions, env_norm):
        """Warm up once on the context, then roll every branch from its own clone of (z, h).

        Returns {name: [1+K,113]}: the shared first prediction s_hat_C (from the last context action)
        followed by the K branch predictions."""
        env = self._t(env_norm)
        z, h = ro.warmup(self.model, self._t(ctx_norm), self._t(ctx_actions), env)
        first = self.model.decode(z)[0]
        names = list(branch_actions)
        outs = ro.branch_rollout(self.model, z, h, [self._t(branch_actions[n]) for n in names], env, t0=CONTEXT)
        return {n: torch.cat([first.unsqueeze(0), o["states"][0]], 0).numpy() for n, o in zip(names, outs)}

    def denormalize(self, x_norm):
        """-> (raw float64 [N,113] with chair as probability, chair probability [N])."""
        x = M.denormalize(torch.from_numpy(np.asarray(x_norm, np.float32)), self.norm, binary="prob").numpy().astype(np.float64)
        b = self.norm["binary_idx"]
        return x, x[:, b[0]].copy()


# ---------------------------------------------------------------- episode JSON
def action_dicts(actions):
    out = []
    for t, a in enumerate(np.asarray(actions)):
        out.append({"t": t, "moveForward": f32([a[0]])[0], "turn": f32([a[1]])[0],
                    "run": int(round(a[2])), "sit": int(round(a[3])), "stand": int(round(a[4]))})
    return out


def action_runs(actions, offset=0):
    """Run-length description of an action sequence: [{from, to (inclusive), moveForward, turn, run, sit, stand}]."""
    runs = []
    for t, a in enumerate(np.asarray(actions, np.float64)):
        v = [float(np.float32(a[0])), float(np.float32(a[1])), int(round(a[2])), int(round(a[3])), int(round(a[4]))]
        if runs and runs[-1]["_v"] == v:
            runs[-1]["to"] = t + offset
        else:
            runs.append({"from": t + offset, "to": t + offset, "_v": v})
    return [{"from": r["from"], "to": r["to"], **dict(zip(ACTION_KEYS, r["_v"]))} for r in runs]


def gt_state(raw_state, t, src_t):
    s = copy.deepcopy(raw_state)
    dbg = dict(s.get("debug") or {})
    dbg["source"] = "gt"
    dbg["source_t"] = src_t
    if t == 0:
        dbg["source_root_velocity"] = s["root_velocity"]
        s["root_velocity"] = [0.0, 0.0, 0.0]
    s["t"], s["time"], s["debug"] = t, t / FPS, dbg
    return s


def predicted_states(x_raw, chair_prob, groups, t0, prev_pos):
    """Denormalized predictions -> contract state dicts starting at file index t0."""
    d = pp.decode_states(x_raw, groups)
    pos = np.asarray(d["root_position"], np.float32).astype(np.float64)
    prev = np.vstack([np.asarray(prev_pos, np.float32).astype(np.float64)[None], pos[:-1]])
    vel = (pos - prev) * FPS
    out = []
    for k in range(len(x_raw)):
        out.append({
            "t": t0 + k, "time": (t0 + k) / FPS,
            "root_position": f32(pos[k]), "root_rotation": f32(d["root_rotation"][k]), "root_velocity": f32(vel[k]),
            "body_position": f32(d["body_position"][k]), "body_rotation": f32(d["body_rotation"][k]),
            "muscles": f32(d["muscles"][k]), "chair_occupied": int(d["chair_occupied"][k]),
            "debug": {"source": "model", "model_root_velocity": f32(d["root_velocity"][k]),
                      "chair_occupied_prob": f32([chair_prob[k]])[0]},
        })
    return out


def episode_doc(src, episode_id, states, actions, generator, extra_meta):
    meta = copy.deepcopy(src["meta"])
    meta["episode_id"] = episode_id
    meta["generator"] = generator
    # Per-recording Teacher measurement of the whole source episode; it does not describe a window or a prediction.
    (meta.get("action_semantics") or {}).pop("observed_chair_delays_steps", None)
    meta.update(extra_meta)
    doc = {"schema_version": src["schema_version"], "representation": src["representation"], "meta": meta,
           "environment": copy.deepcopy(src["environment"]), "states": states, "actions": actions}
    if len(states) != len(actions) + 1:
        raise AssertionError("T+1 violated")
    return doc


EXPORT_NOTE = {
    "export_version": EXPORT_VERSION,
    "time": "t and time re-based to the window start: time = t / 30 s",
    "root_velocity_t0": "states[0].root_velocity set to 0 (contract t=0); recorded value in debug.source_root_velocity",
    "predicted_root_velocity": "finite difference of predicted root_position (contract definition); model channel in debug.model_root_velocity",
    "chair_occupied": "predicted: sigmoid(logit) >= 0.5; probability in debug.chair_occupied_prob",
    "rotations": "root_rotation = yaw quaternion of predicted (sin, cos); body_rotation = Gram-Schmidt of predicted 6D; unit [x,y,z,w], w >= 0",
    "observed_chair_delays_steps": "removed from meta.action_semantics (whole-episode Teacher measurement; optional in contract 0.1)",
    "debug_source": "every state has debug.source = 'gt' (context or ground-truth file) or 'model' (prediction)",
}


# ---------------------------------------------------------------- exporter
class Exporter:
    def __init__(self, data, predictors, out, command, inputs):
        self.data, self.preds, self.out, self.command, self.inputs = data, predictors, Path(out), command, inputs
        self.files = []

    def write(self, relpath, doc, info):
        p = self.out / relpath
        p.parent.mkdir(parents=True, exist_ok=True)
        b = (json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        p.write_bytes(b)
        self.files.append({"path": Path(relpath).as_posix(), "sha256": hashlib.sha256(b).hexdigest(),
                           "states": len(doc["states"]), "actions": len(doc["actions"]), **info})

    def prediction_meta(self, pr, e, start, mode, action_source, actions_used, n_pred, extra=None):
        src, src_rel, src_sha = self.data.raw(e)
        m = {"export_version": EXPORT_VERSION, "mode": mode, "model": pr.kind,
             "checkpoint": rel(pr.ckpt), "checkpoint_sha256": pr.sha, "checkpoint_epoch": pr.ck.get("epoch"),
             "run_id": pr.ckpt.parent.name, "future_gt_input": False,
             "predictor": "python/rollout.py rollout (comparison, playback) / warmup + branch_rollout (imagination)",
             "source_episode_id": self.data.ids[e], "source_seed": self.data.seeds[e], "source_file": src_rel,
             "source_sha256": src_sha, "source_sequence": self.data.sequence[self.data.ids[e]],
             "source_start_state": start, "context_frames": CONTEXT,
             "context_source_states": [start, start + CONTEXT - 1],
             "predicted_state_index_range": [CONTEXT, CONTEXT + n_pred - 1],
             "action_source": action_source, "action_sequence": action_runs(actions_used),
             **self.inputs, "command": self.command, "device": "cpu", "torch_version": torch.__version__}
        m.update(extra or {})
        return m

    def gt_doc(self, e, start, n_states, episode_id, extra):
        src, src_rel, src_sha = self.data.raw(e)
        st = [gt_state(src["states"][start + k], k, start + k) for k in range(n_states)]
        acts = []
        for k in range(n_states - 1):
            a = {kk: src["actions"][start + k][kk] for kk in ACTION_KEYS}
            acts.append({"t": k, **a})
        meta = {"generated_by_model": False, "export": EXPORT_NOTE,
                "ground_truth": {"source_episode_id": self.data.ids[e], "source_file": src_rel, "source_sha256": src_sha,
                                 "source_start_state": start, "source_state_range": [start, start + n_states - 1],
                                 **extra, "command": self.command}}
        return episode_doc(src, episode_id, st, acts, copy.deepcopy(src["meta"]["generator"]), meta)

    def pred_doc(self, pr, e, start, ctx_raw_states, actions, pred_norm, episode_id, pmeta):
        src = self.data.raw(e)[0]
        x, prob = pr.denormalize(pred_norm)
        st = [gt_state(s, k, start + k) for k, s in enumerate(ctx_raw_states)]
        st += predicted_states(x, prob, self.data.groups, CONTEXT, st[-1]["root_position"])
        gen = {"type": "model", "seed": None, "sequence": pmeta["mode"] + ":" + pmeta["action_source"]}
        meta = {"generated_by_model": True, "export": EXPORT_NOTE, "prediction": pmeta}
        return episode_doc(src, episode_id, st, action_dicts(actions), gen, meta)

    def _ctx(self, e, i):
        s, a, c = self.data.episode(e)
        norm = self.data.norm
        return (ds.normalize_states(s[i:i + CONTEXT], norm), ds.normalize_env(c, norm), a)

    # ---- comparison
    def select_comparison(self):
        used, sel = set(), []
        L = CONTEXT + CMP_HORIZON
        for cat, seq, rule in COMPARISON_RULES:
            chosen = None
            for e in self.data.by_sequence(seq):
                if e in used:
                    continue
                s, a, _ = self.data.episode(e)
                ev = event_index(cat, a)
                if ev is None or len(s) < L:
                    continue
                i = min(max(ev - CONTEXT, 0), len(s) - L)
                if ev >= i + CONTEXT and ev + 1 <= i + L - 1:
                    chosen = (e, i, ev)
                    break
            if chosen is None:
                raise SystemExit(f"comparison: no test episode fits category {cat}")
            used.add(chosen[0])
            sel.append({"category": cat, "rule": rule, "episode": chosen[0], "start": chosen[1], "event_action": chosen[2]})
        return sel

    def comparison(self):
        out = []
        for w in self.select_comparison():
            e, i, cat = w["episode"], w["start"], w["category"]
            eid = self.data.ids[e]
            folder = f"comparison/{cat}__{eid}__s{i:03d}"
            ctx, env, a = self._ctx(e, i)
            acts = a[i:i + CONTEXT + CMP_HORIZON - 1]
            markers = [{"label": lb, "horizon_frames": k, "state_index": CONTEXT - 1 + k} for lb, k in
                       (("0.5s", 15), ("1s", 30), ("2s", 60), ("4s", 120))]
            sel = {"category": cat, "selection_rule": w["rule"], "event_source_action": w["event_action"],
                   "event_file_action": w["event_action"] - i, "horizon_markers": markers,
                   "horizon_convention": "horizon k = state index 7 + k (k=1: first predicted state)"}
            self.write(f"{folder}/gt.json", self.gt_doc(e, i, CONTEXT + CMP_HORIZON, f"p4_cmp_{cat}_{eid}_s{i}_gt",
                                                         {"mode": "comparison", **sel}),
                       {"mode": "comparison", "role": "gt", "category": cat, "source_episode_id": eid, "source_start_state": i})
            src = self.data.raw(e)[0]
            for k, pr in self.preds.items():
                y = pr.rollout(ctx, acts, env)
                pm = self.prediction_meta(pr, e, i, "comparison", "gt_actions", acts, CMP_HORIZON,
                                          {**sel, "paired_gt": f"{folder}/gt.json"})
                doc = self.pred_doc(pr, e, i, src["states"][i:i + CONTEXT], acts, y, f"p4_cmp_{cat}_{eid}_s{i}_{k}", pm)
                self.write(f"{folder}/pred_{k}.json", doc, {"mode": "comparison", "role": "prediction", "model": k,
                                                            "category": cat, "source_episode_id": eid, "source_start_state": i})
            out.append({**w, "episode_id": eid, "folder": folder})
        return out

    # ---- imagination
    def imagination(self):
        starts = []
        for e in self.data.by_sequence("WalkApproachSitStand")[:2]:
            s, a, _ = self.data.episode(e)
            ev = event_index("sit_stand", a)
            i = ev - CONTEXT
            if i < 0 or ev + BRANCH_STEPS > len(a):
                raise SystemExit(f"imagination: episode {self.data.ids[e]} too short")
            starts.append((e, i, ev))
        out = []
        for e, i, ev in starts:
            eid = self.data.ids[e]
            folder = f"imagination/{eid}__s{i:03d}"
            ctx, env, a = self._ctx(e, i)
            ctx_act = a[i:i + CONTEXT]
            branch_acts = {n: np.array([f(k) for k in range(BRANCH_STEPS)], np.float32) for n, f in BRANCHES.items()}
            gt_future = a[ev:ev + BRANCH_STEPS]
            same_as_gt = {n: bool(np.array_equal(v, gt_future)) for n, v in branch_acts.items()}
            markers = [{"label": lb, "branch_steps": k, "state_index": CONTEXT + k, "time_s": (CONTEXT + k) / FPS}
                       for lb, k in MARKERS]
            common = {"branch_point_state_index": CONTEXT, "branch_first_action_index": CONTEXT,
                      "horizon_markers": markers,
                      "marker_convention": "k branch steps after the branch point = state index 8 + k (state 8 is s_hat_C, "
                                           "predicted from the context only and identical in every branch)",
                      "latent_cloning": "z_C and h_C from one warm-up; each branch rolls on its own clone (rollout.clone_latent)",
                      "branches": list(BRANCHES), "selection_rule": IMAGINATION_RULE_TEXT,
                      "source_sit_action": ev}
            if any(same_as_gt.values()):
                gtn = [n for n, v in same_as_gt.items() if v][0]
                self.write(f"{folder}/gt_{gtn}.json",
                           self.gt_doc(e, i, CONTEXT + BRANCH_STEPS + 1, f"p4_img_{eid}_s{i}_gt",
                                       {"mode": "imagination", "matches_branch": gtn, **common}),
                           {"mode": "imagination", "role": "gt", "branch": gtn, "source_episode_id": eid, "source_start_state": i})
            src = self.data.raw(e)[0]
            for k, pr in self.preds.items():
                ys = pr.branches(ctx, ctx_act, branch_acts, env)
                for n, y in ys.items():
                    acts = np.concatenate([ctx_act, branch_acts[n]], 0)
                    pm = self.prediction_meta(pr, e, i, "imagination", f"branch:{n}", acts, len(y),
                                              {**common, "branch": n, "branch_equals_recorded_actions": same_as_gt[n]})
                    doc = self.pred_doc(pr, e, i, src["states"][i:i + CONTEXT], acts, y, f"p4_img_{eid}_s{i}_{k}_{n}", pm)
                    self.write(f"{folder}/{k}/{n}.json", doc, {"mode": "imagination", "role": "prediction", "model": k,
                                                               "branch": n, "source_episode_id": eid, "source_start_state": i})
            out.append({"episode_id": eid, "start": i, "sit_action": ev, "folder": folder, "branch_equals_gt": same_as_gt})
        return out

    # ---- playback
    def playback(self):
        out = []
        for seq in ("IdleWalkRunStop", "WalkRightWalkStop", "WalkApproachSitStand", "WalkLeftWalkStop"):
            e = self.data.by_sequence(seq)[0]
            eid = self.data.ids[e]
            s, a, _ = self.data.episode(e)
            folder = f"playback/{eid}"
            H = len(s) - CONTEXT
            ctx, env, _ = self._ctx(e, 0)
            self.write(f"{folder}/gt.json", self.gt_doc(e, 0, len(s), f"p4_play_{eid}_gt",
                                                         {"mode": "playback", "selection_rule": PLAYBACK_RULE_TEXT}),
                       {"mode": "playback", "role": "gt", "source_episode_id": eid, "source_start_state": 0})
            src = self.data.raw(e)[0]
            for k, pr in self.preds.items():
                y = pr.rollout(ctx, a, env)
                pm = self.prediction_meta(pr, e, 0, "playback", "gt_actions", a, H,
                                          {"selection_rule": PLAYBACK_RULE_TEXT, "paired_gt": f"{folder}/gt.json"})
                doc = self.pred_doc(pr, e, 0, src["states"][:CONTEXT], a, y, f"p4_play_{eid}_{k}", pm)
                self.write(f"{folder}/pred_{k}.json", doc, {"mode": "playback", "role": "prediction", "model": k,
                                                            "source_episode_id": eid, "source_start_state": 0})
            out.append({"sequence": seq, "episode_id": eid, "folder": folder, "predicted_frames": H})
        return out


def event_index(cat, a):
    a = np.asarray(a)
    pick = {
        "straight": np.nonzero(a[:, 0] > 0)[0],
        "run": np.nonzero(a[:, 2] > 0)[0],
        "turn_left": np.nonzero(a[:, 1] < 0)[0],
        "turn_right": np.nonzero(a[:, 1] > 0)[0],
        "sit_stand": np.nonzero(a[:, 3] > 0)[0],
    }
    if cat == "stop":
        mv = np.nonzero(a[:, 0] > 0)[0]
        return int(mv[-1] + 1) if len(mv) and mv[-1] + 1 < len(a) else None
    idx = pick[cat]
    return int(idx[0]) if len(idx) else None


def run_export(out, models=("C", "B"), command=None, paths=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    P = dict(DEFAULTS)
    P.update(paths or {})
    data = TestData(P["npz"], P["norm"], P["preprocess_meta"], P["raw_dir"])
    preds = {k: Predictor(k, P["ckpt"][k], P["norm"]) for k in models}
    inputs = {"dataset": data.meta["dataset"], "test_npz": rel(rpath(P["npz"])), "test_npz_sha256": sha256_file(rpath(P["npz"])),
              "normalization": rel(rpath(P["norm"])), "normalization_sha256": sha256_file(rpath(P["norm"])),
              "preprocess_metadata": rel(rpath(P["preprocess_meta"])),
              "preprocess_metadata_sha256": sha256_file(rpath(P["preprocess_meta"])),
              "export_script_sha256": sha256_file(Path(__file__)), "rollout_script_sha256": sha256_file(HERE / "rollout.py"),
              "model_script_sha256": sha256_file(HERE / "model.py")}
    command = command or "python/export.py"
    ex = Exporter(data, preds, rpath(out), command, inputs)
    cmp_sel, img_sel, play_sel = ex.comparison(), ex.imagination(), ex.playback()
    manifest = {
        "export_version": EXPORT_VERSION, "command": command, "generated_by_model_note":
            "pred_* and imagination/<model>/* are model outputs (meta.generated_by_model = true); gt*.json are recorded Teacher frames",
        "models": {k: {"checkpoint": rel(p.ckpt), "checkpoint_sha256": p.sha, "epoch": p.ck.get("epoch"),
                       "run_id": p.ckpt.parent.name} for k, p in preds.items()},
        "inputs": inputs, "context_frames": CONTEXT, "fps": FPS,
        "comparison": {"horizon": CMP_HORIZON, "categories": [r[0] for r in COMPARISON_RULES],
                       "rules": [{"category": c, "sequence": s, "event": r} for c, s, r in COMPARISON_RULES],
                       "rule": COMPARISON_RULE_TEXT, "windows": cmp_sel},
        "imagination": {"branch_steps": BRANCH_STEPS,
                        "branches": {n: {"first_step": dict(zip(ACTION_KEYS, f(0))), "later_steps": dict(zip(ACTION_KEYS, f(1)))}
                                     for n, f in BRANCHES.items()},
                        "rule": IMAGINATION_RULE_TEXT, "starts": img_sel},
        "playback": {"rule": PLAYBACK_RULE_TEXT, "episodes": play_sel},
        "export": EXPORT_NOTE,
        "files": sorted(ex.files, key=lambda f: f["path"]),
    }
    mp = rpath(out) / "manifest.json"
    mp.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=DEFAULTS["out"])
    ap.add_argument("--models", default="C,B")
    a = ap.parse_args(argv)
    argv_s = " ".join(argv if argv is not None else sys.argv[1:])
    cmd = ("python/export.py " + argv_s).strip()
    m = run_export(a.out, tuple(a.models.split(",")), command=cmd)
    print(f"wrote {len(m['files'])} files + manifest.json to {a.out}")
    for w in m["comparison"]["windows"]:
        print(f"  comparison {w['category']:<10} {w['episode_id']} start {w['start']} event {w['event_action']}")
    for s in m["imagination"]["starts"]:
        print(f"  imagination {s['episode_id']} start {s['start']} sit {s['sit_action']}")
    for p in m["playback"]["episodes"]:
        print(f"  playback {p['episode_id']} predicted {p['predicted_frames']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
