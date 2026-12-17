"""P5-M2 real-time CPU inference server for Unity (protocol p5-live-1).

Run (lcwm env, from the repo root):
    C:/Users/user/miniforge3/envs/lcwm/python.exe python/realtime_p5.py
    C:/Users/user/miniforge3/envs/lcwm/python.exe python/realtime_p5.py --checkpoint p5t2_C_h256_s0   # other C run
    C:/Users/user/miniforge3/envs/lcwm/python.exe python/realtime_p5.py --list-seeds                  # candidates

Protocol p5-live-1 (shared with unity-teacher P5-U2)
  TCP 127.0.0.1:18765 only. UTF-8 JSON, one object per line, terminated by LF. One request at a time per
  connection; every connection has its own state. Lines over MAX_LINE bytes, non-finite numbers, wrong
  types, wrong seq or out-of-contract actions get an error.
  -> {"op":"reset","seq":0}
  <- {"ok":true,"seq":0,"state":{s7},"environment":{...},"info":{...},"inference_ms":x}
     s7 is the recorded state 7 of the fixed train episode (contract 0.1 fields, debug removed).
  -> {"op":"step","seq":1,"action":[moveForward,turn,run,sit,stand]}     30 Hz, seq = previous + 1
  <- {"ok":true,"seq":1,"state":{s8},"inference_ms":x}
     The first step's action is a7. The recorded context s0..s7 and a0..a6 are the only shared past;
     every later state is the model's own prediction fed back (no recorded state after s7 is read).
  error <- {"ok":false,"seq":<seq or null>,"error":"..."}; the session then accepts only reset.
  Optional: {"op":"ping","seq":n} -> {"ok":true,"seq":n,"protocol":"p5-live-1"} (does not change the state).

Equivalence: the server's states equal rollout_p5.rollout(model, s0..s7, [a0..a6, a7, a8, ...], env)
for the same actions (python/tools/test_realtime_p5.py checks this over a real socket).

State output (contract 0.1, section 2): t, time, root_position, root_rotation [x,y,z,w] (yaw only),
root_velocity (world, m/s; = (p_t - p_(t-1)) * 30 of the accumulated root), body_position, body_rotation
[x,y,z,w], muscles (95, muscle_names order), chair_occupied (0/1 from sigmoid >= 0.5). No debug.
Checkpoint and episode are fixed on the server; the protocol carries no paths.

P5-M6 (FocusC, 21-channel env): the checkpoint kind is detected automatically. A model_p5_focus.FocusC checkpoint
reads the packed static layout of the fixed episode (walls + obstacles from the layouts file recorded in its train
config, target chair excluded) and recomputes its 16 ranges from its own predicted pos/yaw at every step. The room
is fixed on the server like the episode: the request/response shapes do not change. For FocusC only, reset adds
two fields that clients may ignore: environment.layout (layout_id, bounds [xmin,zmin,xmax,zmax], obstacles
[[x, z, half_x, half_z, yaw_rad], ...]) and info.env_mode / info.layouts_sha256. 5-channel checkpoints answer
byte-for-byte as before. Data normalization follows the checkpoint (p2_cmu_v1 or p5_focus_v1 statistics); the fixed
context stays the p2_cmu_v1 train recording (identical states in p5_focus_v1).
"""
import argparse
import hashlib
import json
import math
import socket
import socketserver
import sys
import threading
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import dataset as ds  # noqa: E402
import model_p5 as M5  # noqa: E402
import p5_focus_runtime as FR  # noqa: E402
import preprocess as pp  # noqa: E402

PROTOCOL = "p5-live-1"
HOST = "127.0.0.1"
PORT = 18765
CONTEXT = 8
FPS = 30
MAX_LINE = 4096
IDLE_TIMEOUT_S = 60.0
MAX_CLIENTS = 4
DEFAULT_CHECKPOINT = "p5t1_C_full_s0"   # run id under checkpoints/; best.pt is loaded
DEFAULT_SEED = 8288      # candidate_seeds() with the smallest |anchor bearing| (-4.2 deg, 1.354 m); recorded sit at a54
TRAIN_NPZ = ROOT / "data/processed/p2_cmu_v1/train.npz"
NORM = ROOT / "data/normalization/p2_cmu_v1.json"
PREPROCESS_META = ROOT / "data/metadata/p2_cmu_v1_preprocess.json"
RAW_DIR = ROOT / "data/raw/p2_cmu_v1"
CKPT_DIR = ROOT / "checkpoints"
STATE_KEYS = ("t", "time", "root_position", "root_rotation", "root_velocity", "body_position", "body_rotation",
              "muscles", "chair_occupied")


class ProtocolError(Exception):
    pass


def f32(x):
    return [float(str(v)) for v in np.asarray(x, np.float32).ravel()]


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------------------------------------------------------- fixed context
def candidate_seeds(split, meta):
    """Train episodes that start idle and unoccupied (s0..s7 at rest, a0..a6 all zero), have the chair on and
    contain an accepted sit later (the chair is reachable by walking from the start in the recording)."""
    seqs = meta["manifest_layout_per_episode"]["episodes"]
    s, a, so, ao = split["states"], split["actions"], split["ep_state_offsets"], split["ep_action_offsets"]
    out = []
    for e, eid in enumerate(split["episode_ids"]):
        S, A = s[so[e]:so[e + 1]], a[ao[e]:ao[e + 1]]
        sit = np.nonzero(A[:, 3] > 0.5)[0]
        if not (split["chair_enabled"][e] and len(sit) and np.abs(A[:CONTEXT - 1]).sum() == 0
                and S[:CONTEXT, -1].max() == 0 and np.abs(S[:CONTEXT, 3:6]).max() < 1e-3):
            continue
        c = split["env"][e]
        p, yaw = S[CONTEXT - 1, :3], math.atan2(S[CONTEXT - 1, 6], S[CONTEXT - 1, 7])
        dx, dz = c[0] - p[0], c[2] - p[2]
        bearing = (math.degrees(math.atan2(dx, dz) - yaw) + 180) % 360 - 180
        out.append({"seed": int(split["seeds"][e]), "episode_id": str(eid), "index": e,
                    "sequence": seqs[str(eid)]["sequence"], "actions": int(len(A)), "first_sit_action": int(sit[0]),
                    "anchor_distance_m": round(math.hypot(dx, dz), 3), "anchor_bearing_deg": round(bearing, 1)})
    return out


class FixedContext:
    """Recorded s0..s7, a0..a6 and environment of one train episode, checked against the NPZ."""

    def __init__(self, seed, split, meta, norm):
        cands = {c["seed"]: c for c in candidate_seeds(split, meta)}
        if seed not in cands:
            raise SystemExit(f"seed {seed} is not an idle-start train episode with a reachable chair (see --list-seeds)")
        self.cand = cands[seed]
        e = self.cand["index"]
        so, ao = split["ep_state_offsets"], split["ep_action_offsets"]
        states = split["states"][so[e]:so[e] + CONTEXT]
        self.actions = split["actions"][ao[e]:ao[e] + CONTEXT - 1].astype(np.float32)       # a0..a6
        self.episode_id = self.cand["episode_id"]
        p = RAW_DIR / f"{self.episode_id}.json"
        b = p.read_bytes()
        self.raw_sha256 = hashlib.sha256(b).hexdigest()
        if self.raw_sha256 != str(split["source_sha256"][e]):
            raise SystemExit(f"{p}: sha256 differs from the NPZ source_sha256")
        doc = json.loads(b.decode("utf-8"))
        if not np.array_equal(pp.encode_states(doc["states"][:CONTEXT]).astype(np.float32), states):
            raise SystemExit(f"{p}: encoded context states differ from the NPZ")
        if not np.array_equal(pp.encode_actions(doc["actions"][:CONTEXT - 1]).astype(np.float32), self.actions):
            raise SystemExit(f"{p}: context actions differ from the NPZ")
        self.s7 = {k: doc["states"][CONTEXT - 1][k] for k in STATE_KEYS}
        self.environment = {k: doc["environment"][k] for k in ("chair_prefab", "sit_anchor_position", "sit_anchor_rotation")}
        self.meta = doc["meta"]
        self.states_norm = ds.normalize_states(states, split["norm"]).astype(np.float32)
        self.env_norm = ds.normalize_env(split["env"][e][None], split["norm"])[0].astype(np.float32)


# ---------------------------------------------------------------- engine
class Engine:
    """Model + fixed context. Thread-safe: model calls are serialized by a lock."""

    def __init__(self, checkpoint=DEFAULT_CHECKPOINT, seed=DEFAULT_SEED, threads=1, ckpt_path=None, layouts_path=None):
        if not isinstance(checkpoint, str) or not checkpoint or any(ch in checkpoint for ch in "/\\:.") :
            raise SystemExit("--checkpoint is a run id under checkpoints/ (no path)")
        torch.set_num_threads(threads)
        self.ckpt_path = Path(ckpt_path) if ckpt_path else CKPT_DIR / checkpoint / "best.pt"
        if not self.ckpt_path.is_file():
            raise SystemExit(f"{self.ckpt_path} not found")
        ck0 = FR.peek(self.ckpt_path)
        self.focus = FR.is_focus(ck0)
        # p2_cmu_v1 checkpoints: exactly the previous call (norm_path=NORM). Others: the checkpoint's own statistics.
        self.norm_path = NORM if ck0["norm_sha256"] == sha256_file(NORM) else FR.rpath(ck0["norm_path"])
        if self.focus:
            self.model, self.norm, ck = FR.load(self.ckpt_path, map_location="cpu", norm_path=self.norm_path)
        else:
            self.model, self.norm, ck = M5.load_checkpoint(self.ckpt_path, map_location="cpu", norm_path=self.norm_path)
        if ck["kind"] != "C":
            raise SystemExit(f"{checkpoint}: kind {ck['kind']}; the live server serves C checkpoints only")
        self.model.eval()
        self.ck_info = {"run_id": checkpoint, "kind": ck["kind"], "epoch": ck.get("epoch"),
                        "param_count": ck["param_count"], "sha256": sha256_file(self.ckpt_path),
                        "hidden_dim": ck["model_config"].get("hidden_dim")}
        meta = json.loads(PREPROCESS_META.read_text(encoding="utf-8"))
        self.groups = meta["state_groups"]
        split = ds.load_split(TRAIN_NPZ, self.norm_path)
        self.ctx = FixedContext(seed, split, meta, self.norm)
        self.lock = threading.Lock()
        self.layouts, self.layout_ids = None, None
        if self.focus:
            self.layouts = FR.Layouts.for_checkpoint(ck, layouts_path)
            cfg = ck["train_config"]["config"]
            if self.layouts.dataset != cfg["dataset"]:
                raise SystemExit("layouts file dataset differs from the checkpoint's training dataset")
            self.layout_ids = FR.layout_id_map(FR.rpath(cfg["splits"]["train"]))
        with torch.inference_mode():
            s = torch.from_numpy(self.ctx.states_norm)[None]
            self.c = self.env_tensor(split, self.ctx.cand["index"])
            x_in = self.model.input_from_gt(s)
            pos, yaw = self.model.pose_of(s)
            h = M5.init_hidden(self.model, 1, "cpu")
            for t in range(CONTEXT - 1):          # a0..a6 on GT s0..s6 -> hidden after a6
                _, _, _, h, _, _ = self.model.step(x_in[:, t], h, torch.from_numpy(self.ctx.actions[t])[None],
                                                   self.c, pos[:, t], yaw[:, t])
            # carry for the first live step: GT s7 as input and pose (identical to rollout_p5.warmup at t = 7)
            self.start_carry = {"x": x_in[:, CONTEXT - 1].clone(), "h": h.clone(),
                                "pos": pos[:, CONTEXT - 1].clone(), "yaw": yaw[:, CONTEXT - 1].clone()}
        self.info = {"protocol": PROTOCOL, "episode_id": self.ctx.episode_id, "seed": self.ctx.cand["seed"],
                     "context_t": CONTEXT - 1, "checkpoint": self.ck_info, "sample_rate_hz": FPS,
                     "human_scale": self.ctx.meta.get("human_scale"), "muscle_count": self.ctx.meta.get("muscle_count"),
                     "action_order": list(pp.ACTION_KEYS)}
        if self.focus:
            lid = self.layout_ids[self.ctx.episode_id]
            lay = self.layouts.layout(lid)
            self.ctx.environment["layout"] = {"layout_id": lid, "bounds": lay["bounds"], "obstacles": lay["obstacles"],
                                              "obstacle_fields": ["x", "z", "half_x", "half_z", "yaw_rad"]}
            self.info.update({"env_mode": FR.ENV_MODE_FOCUS, "layouts_sha256": self.layouts.sha256})

    def env_tensor(self, split, e):
        """Env [1, D] the model reads for train-split episode e (split normalized with self.norm_path).
        5-channel: the normalized anchor (as before). FocusC: anchor + that episode's packed static layout."""
        anchor = ds.normalize_env(split["env"][e][None], split["norm"])[0].astype(np.float32)
        if not self.focus:
            return torch.from_numpy(anchor)[None]
        eid = str(split["episode_ids"][e])
        if eid not in self.layout_ids:
            raise SystemExit(f"{eid} has no layout in the checkpoint's training split")
        return self.layouts.episode_env(anchor, eid, self.layout_ids[eid])

    def new_carry(self):
        return {k: v.clone() for k, v in self.start_carry.items()}

    def step(self, carry, action):
        """One live step: (carry, action [5]) -> (raw float64 [113], chair probability, new carry)."""
        with self.lock, torch.inference_mode():
            a = torch.tensor([action], dtype=torch.float32)
            s1, _, x1, h1, p1, y1 = self.model.step(carry["x"], carry["h"], a, self.c, carry["pos"], carry["yaw"])
            raw = M5.denormalize(s1, self.norm, binary="prob")[0].double().numpy()
        return raw, {"x": x1, "h": h1, "pos": p1, "yaw": y1}

    def state_dict_from(self, raw, t):
        d = pp.decode_states(raw[None], self.groups)
        return {"t": t, "time": t / FPS,
                "root_position": f32(d["root_position"][0]), "root_rotation": f32(d["root_rotation"][0]),
                "root_velocity": f32(d["root_velocity"][0]), "body_position": f32(d["body_position"][0]),
                "body_rotation": f32(d["body_rotation"][0]), "muscles": f32(d["muscles"][0]),
                "chair_occupied": int(d["chair_occupied"][0])}


# ---------------------------------------------------------------- session (protocol)
def _finite_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_action(v):
    if not isinstance(v, list) or len(v) != 5:
        raise ProtocolError("action must be a list of 5 numbers [moveForward, turn, run, sit, stand]")
    if not all(_finite_number(x) for x in v):
        raise ProtocolError("action values must be finite numbers")
    mf, tu, ru, si, stn = (float(x) for x in v)
    if not 0.0 <= mf <= 1.0:
        raise ProtocolError("moveForward must be in [0, 1]")
    if not -1.0 <= tu <= 1.0:
        raise ProtocolError("turn must be in [-1, 1]")
    for name, x in (("run", ru), ("sit", si), ("stand", stn)):
        if x not in (0.0, 1.0):
            raise ProtocolError(f"{name} must be 0 or 1")
    if mf == 0.0 and (ru != 0.0 or tu != 0.0):
        raise ProtocolError("gate: moveForward = 0 requires run = 0 and turn = 0 (contract 0.1, 4)")
    if si == 1.0 and stn == 1.0:
        raise ProtocolError("gate: sit and stand cannot both be 1 (contract 0.1, 4)")
    if (si == 1.0 or stn == 1.0) and (mf != 0.0 or tu != 0.0 or ru != 0.0):
        raise ProtocolError("gate: an accepted sit/stand step has no movement input (contract 0.1, 4)")
    return [mf, tu, ru, si, stn]


class Session:
    """State of one connection. handle(line bytes) -> response dict."""

    def __init__(self, engine):
        self.engine = engine
        self.carry = None
        self.seq = None
        self.t = None

    def handle(self, line):
        seq = None
        try:
            try:
                req = json.loads(line.decode("utf-8"), parse_constant=lambda c: (_ for _ in ()).throw(ProtocolError(f"non-finite number {c}")))
            except UnicodeDecodeError:
                raise ProtocolError("request is not UTF-8")
            except json.JSONDecodeError as ex:
                raise ProtocolError(f"invalid JSON: {ex.msg}")
            if not isinstance(req, dict):
                raise ProtocolError("request must be a JSON object")
            seq = req.get("seq") if _finite_number(req.get("seq")) and float(req.get("seq")).is_integer() else None
            if seq is None:
                raise ProtocolError("seq must be an integer")
            seq = int(seq)
            op = req.get("op")
            allowed = {"reset": {"op", "seq"}, "step": {"op", "seq", "action"}, "ping": {"op", "seq"}}
            if op not in allowed:
                raise ProtocolError("op must be reset, step or ping")
            extra = set(req) - allowed[op]
            if extra:
                raise ProtocolError(f"unknown fields: {sorted(extra)}")
            if op == "ping":
                return {"ok": True, "seq": seq, "protocol": PROTOCOL}
            if op == "reset":
                if seq != 0:
                    raise ProtocolError("reset must have seq 0")
                t0 = time.perf_counter()
                self.carry, self.seq, self.t = self.engine.new_carry(), 0, CONTEXT - 1
                return {"ok": True, "seq": 0, "state": dict(self.engine.ctx.s7), "environment": dict(self.engine.ctx.environment),
                        "info": self.engine.info, "inference_ms": (time.perf_counter() - t0) * 1000.0}
            if self.carry is None:
                raise ProtocolError("no active session: send reset first")
            if seq != self.seq + 1:
                raise ProtocolError(f"seq must be {self.seq + 1}")
            action = check_action(req.get("action"))
            t0 = time.perf_counter()
            raw, carry = self.engine.step(self.carry, action)
            if not np.isfinite(raw).all():
                raise ProtocolError("model produced a non-finite state")
            state = self.engine.state_dict_from(raw, self.t + 1)
            ms = (time.perf_counter() - t0) * 1000.0
            self.carry, self.seq, self.t = carry, seq, self.t + 1
            return {"ok": True, "seq": seq, "state": state, "inference_ms": ms}
        except ProtocolError as ex:
            self.carry, self.seq, self.t = None, None, None
            return {"ok": False, "seq": seq, "error": str(ex)}


# ---------------------------------------------------------------- TCP
def encode(resp):
    return (json.dumps(resp, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        srv = self.server
        with srv.count_lock:
            if srv.active >= srv.max_clients:
                self.wfile.write(encode({"ok": False, "seq": None, "error": "too many clients"}))
                return
            srv.active += 1
        peer = "%s:%s" % self.client_address[:2]
        srv.log(f"connect {peer}")
        self.connection.settimeout(srv.idle_timeout)
        sess = Session(srv.engine)
        try:
            while True:
                try:
                    line = self.rfile.readline(MAX_LINE + 1)
                except (socket.timeout, TimeoutError):
                    srv.log(f"timeout {peer}")
                    break
                except OSError:
                    break
                if not line:
                    break
                if len(line) > MAX_LINE or not line.endswith(b"\n"):
                    resp = {"ok": False, "seq": None, "error": f"line longer than {MAX_LINE} bytes or not LF-terminated"}
                    sess.carry = None
                    self.wfile.write(encode(resp))
                    if len(line) > MAX_LINE:
                        break      # the rest of the oversized line cannot be resynchronized
                    continue
                resp = sess.handle(line.rstrip(b"\r\n"))
                self.wfile.write(encode(resp))
                if not resp["ok"]:
                    srv.log(f"error {peer} seq={resp['seq']}: {resp['error']}")
        finally:
            with srv.count_lock:
                srv.active -= 1
            srv.log(f"disconnect {peer} last_seq={sess.seq}")


class LiveServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, engine, port=PORT, idle_timeout=IDLE_TIMEOUT_S, max_clients=MAX_CLIENTS, quiet=False):
        self.engine, self.idle_timeout, self.max_clients, self.quiet = engine, idle_timeout, max_clients, quiet
        self.active, self.count_lock = 0, threading.Lock()
        super().__init__((HOST, port), Handler)

    def log(self, msg):
        if not self.quiet:
            print(time.strftime("%H:%M:%S"), msg, flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--checkpoint", default=DEFAULT_CHECKPOINT, help="C run id under checkpoints/ (best.pt)")
    ap.add_argument("--checkpoint-path", help="explicit .pt file instead of checkpoints/<run id>/best.pt (e.g. a copy); "
                                              "--checkpoint is then only the label")
    ap.add_argument("--layouts", help="FocusC only: layouts JSON (default: the one in the checkpoint's train config)")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED, help="fixed train episode seed (see --list-seeds)")
    ap.add_argument("--port", type=int, default=PORT, help="127.0.0.1 port (protocol default 18765)")
    ap.add_argument("--idle-timeout", type=float, default=IDLE_TIMEOUT_S)
    ap.add_argument("--threads", type=int, default=1, help="torch CPU threads")
    ap.add_argument("--list-seeds", action="store_true")
    a = ap.parse_args(argv)
    if a.list_seeds:
        split = ds.load_split(TRAIN_NPZ, NORM)
        meta = json.loads(PREPROCESS_META.read_text(encoding="utf-8"))
        for c in candidate_seeds(split, meta):
            print(json.dumps({k: v for k, v in c.items() if k != "index"}))
        return 0
    eng = Engine(a.checkpoint, a.seed, a.threads, ckpt_path=a.checkpoint_path, layouts_path=a.layouts)
    srv = LiveServer(eng, a.port, a.idle_timeout)
    print(json.dumps({"listening": f"{HOST}:{srv.server_address[1]}", **eng.info}), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
