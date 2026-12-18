#!/usr/bin/env python3
"""Phase 2 preprocessing: episode JSON (contract 0.1) -> NPZ + metadata + train-only normalization.

Run from the repository root with the lcwm env:

    C:/Users/user/miniforge3/envs/lcwm/python.exe python/preprocess.py --config data/metadata/p2_cmu_v1_split.json

The config names exactly one batch folder, its Unity manifest, and the seed range of each
split. Nothing else is read as data. The raw JSON files are only read.

Outputs (all paths from the config, relative to the repo root):
  data/processed/<dataset>/{train,val,test}.npz   raw (unnormalized) vectors per split
  data/normalization/<dataset>.json               mean/std from the train split only
  data/metadata/<dataset>_preprocess.json         channel layout, frames, units, versions,
                                                  hashes, split lists, checks, command

Vectors (contract 0.1 section 3, fixed order; names in the metadata):
  state s (113)  root_position 3 | root_velocity 3 (world frame, as recorded) |
                 root_yaw sin, cos 2 | body_position 3 (root-local / human_scale) |
                 body_rotation 6D 6 (first two columns of the rotation matrix) |
                 muscles 95 (meta.muscle_names order) | chair_occupied 1 (binary)
  env c (5)      sit_anchor_position 3 | anchor yaw sin, cos 2
  action a (5)   moveForward, turn, run, sit, stand  (accepted values only)

Only these fields are read: states[*].{t,time,root_position,root_velocity,root_rotation,
body_position,body_rotation,muscles,chair_occupied}, actions[*].{t,moveForward,turn,run,sit,
stand}, environment.sit_anchor_*, and meta. Every `debug` object is ignored, so teacher
labels and raw (unaccepted) inputs cannot leak into the vectors.

Transitions never cross an episode: transition k uses states[i], actions[i], states[i+1]
of one episode (the trans_* index arrays in each NPZ).

The run refuses (exit 1, nothing written) when any check fails: validator FAIL, source not
eligible, episode in recording_exclusions.json, non-finite value, duplicate episode_id /
seed / file hash / state content, file not in the manifest or manifest entry without a
file, sha256 / seed / sequence / state-count mismatch with the manifest, seed outside every
split, missing seed in a split range (when require_complete), a held-out reserved seed in
train or val, test seed outside the reserved range (when test_must_be_heldout), mixed
human_scale / muscle_names / representation / sample rate.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "python" / "tools"))
import validate_recording as vr  # noqa: E402

PREPROCESS_VERSION = "p2-preprocess-1"
SPLITS = ("train", "val", "test")
ACTION_KEYS = ("moveForward", "turn", "run", "sit", "stand")
ACTION_BINARY = (False, False, True, True, True)
STATE_FIELDS = ("t", "time", "root_position", "root_velocity", "root_rotation", "body_position",
                "body_rotation", "muscles", "chair_occupied")
STD_EPS = 1e-6


# ---------------------------------------------------------------- rotation helpers
def quat_to_matrix(q):
    """q [..., 4] as [x, y, z, w] (Unity order) -> rotation matrix [..., 3, 3]."""
    q = np.asarray(q, dtype=np.float64)
    q = q / np.linalg.norm(q, axis=-1, keepdims=True)
    x, y, z, w = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    m = np.empty(q.shape[:-1] + (3, 3))
    m[..., 0, 0] = 1 - 2 * (y * y + z * z)
    m[..., 0, 1] = 2 * (x * y - z * w)
    m[..., 0, 2] = 2 * (x * z + y * w)
    m[..., 1, 0] = 2 * (x * y + z * w)
    m[..., 1, 1] = 1 - 2 * (x * x + z * z)
    m[..., 1, 2] = 2 * (y * z - x * w)
    m[..., 2, 0] = 2 * (x * z - y * w)
    m[..., 2, 1] = 2 * (y * z + x * w)
    m[..., 2, 2] = 1 - 2 * (x * x + y * y)
    return m


def matrix_to_quat(m):
    """Rotation matrix [..., 3, 3] -> unit quaternion [x, y, z, w] with w >= 0."""
    m = np.asarray(m, dtype=np.float64)
    shp = m.shape[:-2]
    m = m.reshape(-1, 3, 3)
    q = np.empty((m.shape[0], 4))
    for i, r in enumerate(m):
        tr = r[0, 0] + r[1, 1] + r[2, 2]
        if tr > 0:
            s = math.sqrt(tr + 1.0) * 2
            q[i] = [(r[2, 1] - r[1, 2]) / s, (r[0, 2] - r[2, 0]) / s, (r[1, 0] - r[0, 1]) / s, 0.25 * s]
        elif r[0, 0] > r[1, 1] and r[0, 0] > r[2, 2]:
            s = math.sqrt(1.0 + r[0, 0] - r[1, 1] - r[2, 2]) * 2
            q[i] = [0.25 * s, (r[0, 1] + r[1, 0]) / s, (r[0, 2] + r[2, 0]) / s, (r[2, 1] - r[1, 2]) / s]
        elif r[1, 1] > r[2, 2]:
            s = math.sqrt(1.0 + r[1, 1] - r[0, 0] - r[2, 2]) * 2
            q[i] = [(r[0, 1] + r[1, 0]) / s, 0.25 * s, (r[1, 2] + r[2, 1]) / s, (r[0, 2] - r[2, 0]) / s]
        else:
            s = math.sqrt(1.0 + r[2, 2] - r[0, 0] - r[1, 1]) * 2
            q[i] = [(r[0, 2] + r[2, 0]) / s, (r[1, 2] + r[2, 1]) / s, 0.25 * s, (r[1, 0] - r[0, 1]) / s]
    q /= np.linalg.norm(q, axis=-1, keepdims=True)
    q[q[:, 3] < 0] *= -1
    return q.reshape(shp + (4,))


def quat_to_6d(q):
    """6D = first two columns of R, laid out [c0x, c0y, c0z, c1x, c1y, c1z]."""
    m = quat_to_matrix(q)
    return np.concatenate([m[..., :, 0], m[..., :, 1]], axis=-1)


def sixd_to_matrix(d6):
    """Gram-Schmidt: 6D [..., 6] -> rotation matrix [..., 3, 3] (columns b1, b2, b3)."""
    d6 = np.asarray(d6, dtype=np.float64)
    a1, a2 = d6[..., :3], d6[..., 3:]
    b1 = a1 / np.linalg.norm(a1, axis=-1, keepdims=True)
    b2 = a2 - np.sum(b1 * a2, axis=-1, keepdims=True) * b1
    b2 = b2 / np.linalg.norm(b2, axis=-1, keepdims=True)
    b3 = np.cross(b1, b2)
    return np.stack([b1, b2, b3], axis=-1)


def sixd_to_quat(d6):
    return matrix_to_quat(sixd_to_matrix(d6))


def quat_yaw(q):
    """Yaw (rad) about +Y of the rotated forward axis +Z: atan2(f.x, f.z) (Unity, left-handed)."""
    m = quat_to_matrix(q)
    return np.arctan2(m[..., 0, 2], m[..., 2, 2])


def yaw_to_quat(yaw):
    yaw = np.asarray(yaw, dtype=np.float64)
    z = np.zeros_like(yaw)
    return np.stack([z, np.sin(yaw / 2), z, np.cos(yaw / 2)], axis=-1)


def quat_angle_deg(q1, q2):
    """Angle between two rotations (deg), sign-invariant."""
    q1 = np.asarray(q1, np.float64)
    q2 = np.asarray(q2, np.float64)
    q1 = q1 / np.linalg.norm(q1, axis=-1, keepdims=True)
    q2 = q2 / np.linalg.norm(q2, axis=-1, keepdims=True)
    d = np.clip(np.abs(np.sum(q1 * q2, axis=-1)), 0.0, 1.0)
    return np.degrees(2 * np.arccos(d))


# ---------------------------------------------------------------- layout
def state_layout(muscle_names):
    names, groups, start = [], {}, 0

    def add(group, sub):
        nonlocal start
        groups[group] = [start, start + len(sub)]
        names.extend(f"{group}.{s}" for s in sub)
        start += len(sub)

    add("root_position", ["x", "y", "z"])
    add("root_velocity", ["x", "y", "z"])
    add("root_yaw", ["sin", "cos"])
    add("body_position", ["x", "y", "z"])
    add("body_rotation_6d", ["c0x", "c0y", "c0z", "c1x", "c1y", "c1z"])
    add("muscles", list(muscle_names))
    add("chair_occupied", ["value"])
    binary = [False] * len(names)
    binary[groups["chair_occupied"][0]] = True
    return names, groups, binary


ENV_NAMES = ["sit_anchor_position.x", "sit_anchor_position.y", "sit_anchor_position.z",
             "sit_anchor_yaw.sin", "sit_anchor_yaw.cos"]


def encode_states(states):
    """List of contract state dicts -> float64 [T+1, 113]. Reads no debug field."""
    rp = np.array([s["root_position"] for s in states], np.float64)
    rv = np.array([s["root_velocity"] for s in states], np.float64)
    rq = np.array([s["root_rotation"] for s in states], np.float64)
    bp = np.array([s["body_position"] for s in states], np.float64)
    bq = np.array([s["body_rotation"] for s in states], np.float64)
    mu = np.array([s["muscles"] for s in states], np.float64)
    co = np.array([[s["chair_occupied"]] for s in states], np.float64)
    yaw = quat_yaw(rq)
    return np.concatenate([rp, rv, np.stack([np.sin(yaw), np.cos(yaw)], -1), bp, quat_to_6d(bq), mu, co], axis=-1)


def decode_states(x, groups):
    """Inverse of encode_states: [N, 113] -> dict of contract fields (quaternions [x,y,z,w])."""
    x = np.asarray(x, np.float64)
    g = lambda k: x[..., groups[k][0]:groups[k][1]]  # noqa: E731
    ys = g("root_yaw")
    return {
        "root_position": g("root_position"),
        "root_velocity": g("root_velocity"),
        "root_rotation": yaw_to_quat(np.arctan2(ys[..., 0], ys[..., 1])),
        "body_position": g("body_position"),
        "body_rotation": sixd_to_quat(g("body_rotation_6d")),
        "muscles": g("muscles"),
        "chair_occupied": (g("chair_occupied")[..., 0] >= 0.5).astype(np.int64),
    }


def encode_env(environment):
    p = np.array(environment["sit_anchor_position"], np.float64)
    yaw = quat_yaw(np.array(environment["sit_anchor_rotation"], np.float64))
    return np.array([p[0], p[1], p[2], math.sin(yaw), math.cos(yaw)])


def encode_actions(actions):
    """Accepted inputs only (top-level keys). debug.raw_action is never read."""
    return np.array([[float(a[k]) for k in ACTION_KEYS] for a in actions], np.float64)


# ---------------------------------------------------------------- checks
class CheckError(Exception):
    pass


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    return sha256_bytes(Path(p).read_bytes())


def in_range(seed, r):
    return seed is not None and r[0] <= seed <= r[1]


def load_config(path):
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    for k in ("dataset", "batch_dir", "manifest", "splits"):
        if k not in cfg:
            raise CheckError(f"config missing '{k}'")
    for s in SPLITS:
        r = cfg["splits"].get(s)
        if not (isinstance(r, list) and len(r) == 2 and r[0] <= r[1]):
            raise CheckError(f"config splits.{s} must be [first, last] (inclusive)")
    rs = [cfg["splits"][s] for s in SPLITS]
    for i in range(3):
        for j in range(i + 1, 3):
            if rs[i][0] <= rs[j][1] and rs[j][0] <= rs[i][1]:
                raise CheckError(f"split ranges overlap: {SPLITS[i]} {rs[i]} and {SPLITS[j]} {rs[j]}")
    cfg.setdefault("require_complete", True)
    cfg.setdefault("test_must_be_heldout", True)
    cfg.setdefault("require_coverage", True)
    cfg.setdefault("processed_dir", f"data/processed/{cfg['dataset']}")
    cfg.setdefault("normalization_path", f"data/normalization/{cfg['dataset']}.json")
    cfg.setdefault("metadata_path", f"data/metadata/{cfg['dataset']}_preprocess.json")
    cfg.setdefault("heldout_plan", "data/metadata/heldout_plan.json")
    cfg.setdefault("exclusions", "data/metadata/recording_exclusions.json")
    cfg.setdefault("allowlist", "data/metadata/motion_source_allowlist.json")
    return cfg


def resolve(root, p):
    p = Path(p)
    return p if p.is_absolute() else root / p


def run_validator(files, root, cfg, tmp_json):
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = vr.main([*map(str, files), "--require-eligible", "--json", str(tmp_json),
                        "--allowlist", str(resolve(root, cfg["allowlist"])),
                        "--exclusions", str(resolve(root, cfg["exclusions"]))])
    rep = json.loads(Path(tmp_json).read_text(encoding="utf-8"))
    return code, rep, buf.getvalue()


def coverage(actions):
    a = actions
    return {"forward": bool(np.any(a[:, 0] > 0)), "run": bool(np.any(a[:, 2] > 0)),
            "turn_left": bool(np.any(a[:, 1] < 0)), "turn_right": bool(np.any(a[:, 1] > 0)),
            "sit": bool(np.any(a[:, 3] > 0))}


def collect(cfg, root):
    """Read, check and encode the batch. Raises CheckError listing every problem."""
    errors = []
    bdir = resolve(root, cfg["batch_dir"])
    files = sorted(bdir.glob("*.json"))
    if not files:
        raise CheckError(f"no *.json in {bdir}")
    man_path = resolve(root, cfg["manifest"])
    manifest = json.loads(man_path.read_text(encoding="utf-8-sig"))
    accepted = {}
    for t in manifest.get("trials", []):
        if t.get("reason") == "accepted":
            if t["episode_id"] in accepted:
                errors.append(f"manifest: episode_id {t['episode_id']} accepted twice")
            accepted[t["episode_id"]] = t

    # preliminary / superseded recordings named in the config are skipped (and reported),
    # never silently: any other file without a final-manifest acceptance is an error below.
    skip = cfg.get("skip_episode_ids") or {}
    skipped, kept = [], []
    for p in files:
        try:
            eid0 = (json.loads(p.read_text(encoding="utf-8")).get("meta") or {}).get("episode_id") or p.stem
        except Exception:  # noqa: BLE001
            eid0 = p.stem
        if eid0 in skip:
            if eid0 in accepted:
                errors.append(f"{p.name}: listed in skip_episode_ids but accepted in the final manifest")
            skipped.append({"file": p.name, "episode_id": eid0, "reason": skip[eid0]})
        else:
            kept.append(p)
    files = kept
    if not files:
        raise CheckError("no files left after skip_episode_ids")

    import tempfile
    with tempfile.TemporaryDirectory(prefix="lcwm_validate_") as td:
        vcode, vrep, vtext = run_validator(files, root, cfg, Path(td) / "report.json")
    vby = {Path(r["file"]).name: r for r in vrep.get("files", [])}

    heldout = json.loads(resolve(root, cfg["heldout_plan"]).read_text(encoding="utf-8"))
    hr = heldout["reserved_seed_range"]
    held = (hr["first"], hr["last"])

    eps, seen_id, seen_seed, seen_sha, seen_content = [], {}, {}, {}, {}
    ref_names = ref_scale = None
    for p in files:
        raw = p.read_bytes()
        fsha = sha256_bytes(raw)
        try:
            d = json.loads(raw.decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            errors.append(f"{p.name}: cannot parse ({e})")
            continue
        meta = d.get("meta") or {}
        eid = meta.get("episode_id")
        gen = meta.get("generator") or {}
        seed = gen.get("seed")
        r = vby.get(p.name) or {}
        if r.get("result") != "PASS":
            errors.append(f"{p.name}: validator {r.get('result')} {r.get('failed_rules')}")
        if ((r.get("stats") or {}).get("motion_source") or {}).get("training_eligible") is not True:
            errors.append(f"{p.name}: motion_source not training-eligible")
        if (r.get("exclusion") or {}).get("excluded") is not False:
            errors.append(f"{p.name}: exclusion list status {r.get('exclusion')}")
        if d.get("schema_version") != "0.1" or d.get("representation") != "humanpose":
            errors.append(f"{p.name}: schema {d.get('schema_version')} / {d.get('representation')}")
        if meta.get("sample_rate_hz") != 30:
            errors.append(f"{p.name}: sample_rate_hz {meta.get('sample_rate_hz')}")
        if gen.get("type") != "seeded" or not isinstance(seed, int):
            errors.append(f"{p.name}: generator must be seeded with an int seed, got {gen}")
        if ref_names is None:
            ref_names, ref_scale = meta.get("muscle_names"), meta.get("human_scale")
        else:
            if meta.get("muscle_names") != ref_names:
                errors.append(f"{p.name}: muscle_names differ from the first episode")
            if meta.get("human_scale") != ref_scale:
                errors.append(f"{p.name}: human_scale {meta.get('human_scale')} != {ref_scale}")
        # duplicates
        for key, table, label in ((eid, seen_id, "episode_id"), (seed, seen_seed, "seed"), (fsha, seen_sha, "file sha256")):
            if key in table:
                errors.append(f"{p.name}: duplicate {label} {key} (also {table[key]})")
            table[key] = p.name
        # manifest
        m = accepted.get(eid)
        if m is None:
            errors.append(f"{p.name}: episode_id {eid} not accepted in manifest")
        else:
            if m.get("sha256") != fsha:
                errors.append(f"{p.name}: sha256 differs from manifest")
            if m.get("seed") != seed:
                errors.append(f"{p.name}: seed {seed} != manifest {m.get('seed')}")
            if m.get("sequence") != gen.get("sequence"):
                errors.append(f"{p.name}: sequence {gen.get('sequence')} != manifest {m.get('sequence')}")
            if m.get("states") != len(d.get("states", [])):
                errors.append(f"{p.name}: {len(d.get('states', []))} states != manifest {m.get('states')}")
        # split
        split = [s for s in SPLITS if in_range(seed, cfg["splits"][s])]
        if len(split) != 1:
            errors.append(f"{p.name}: seed {seed} is in no split range")
            continue
        split = split[0]
        if split in ("train", "val") and in_range(seed, held):
            errors.append(f"{p.name}: held-out reserved seed {seed} in {split}")
        if split == "test" and cfg["test_must_be_heldout"] and not in_range(seed, held):
            errors.append(f"{p.name}: test seed {seed} outside held-out range {list(held)}")
        try:
            states, actions = d["states"], d["actions"]
            if len(states) != len(actions) + 1:
                raise ValueError("T+1 violated")
            for i, s in enumerate(states):
                if s.get("t") != i:
                    raise ValueError(f"states[{i}].t = {s.get('t')}")
            for i, a in enumerate(actions):
                if a.get("t") != i:
                    raise ValueError(f"actions[{i}].t = {a.get('t')}")
            sv = encode_states(states)
            av = encode_actions(actions)
            ev = encode_env(d["environment"])
            tm = np.array([s["time"] for s in states], np.float64)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{p.name}: cannot encode ({e})")
            continue
        for nm, arr in (("state", sv), ("action", av), ("env", ev), ("time", tm)):
            if not np.all(np.isfinite(arr)):
                errors.append(f"{p.name}: non-finite {nm} value")
        csha = sha256_bytes(np.ascontiguousarray(sv.astype(np.float32)).tobytes())
        if csha in seen_content:
            errors.append(f"{p.name}: identical state content to {seen_content[csha]}")
        seen_content[csha] = p.name
        rq = np.array([s["root_rotation"] for s in states], np.float64)
        eps.append({"file": p.name, "episode_id": eid, "seed": seed, "split": split, "sha256": fsha,
                    "sequence": gen.get("sequence"), "manifest_trial": m, "chair_enabled": bool(meta.get("chair_enabled")),
                    "states": sv, "actions": av, "env": ev, "time": tm,
                    "root_tilt_max": float(np.max(np.abs(rq[:, [0, 2]]))),
                    "raw_states": states, "raw_env": d["environment"]})

    for eid in sorted(set(accepted) - set(seen_id)):
        errors.append(f"manifest accepted {eid} has no file in {cfg['batch_dir']}")
    if cfg["require_complete"]:
        have = set(seen_seed)
        for s in SPLITS:
            lo, hi = cfg["splits"][s]
            miss = [k for k in range(lo, hi + 1) if k not in have]
            if miss:
                errors.append(f"split {s}: {len(miss)} seed(s) missing in [{lo}, {hi}], first {miss[:10]}")
    for s in SPLITS:
        sel = [e for e in eps if e["split"] == s]
        if not sel:
            errors.append(f"split {s}: empty")
            continue
        cov = coverage(np.concatenate([e["actions"] for e in sel]))
        if cfg["require_coverage"] and not all(cov.values()):
            errors.append(f"split {s}: missing behaviour {[k for k, v in cov.items() if not v]}")
    if errors:
        raise CheckError("\n".join(errors))
    return eps, {"skipped": skipped, "validator_exit_code": vcode, "validator_text": vtext, "manifest": manifest,
                 "manifest_sha256": sha256_file(man_path), "heldout": held, "muscle_names": ref_names,
                 "human_scale": ref_scale}


# ---------------------------------------------------------------- outputs
def pack_split(eps):
    s_off, a_off = [0], [0]
    for e in eps:
        s_off.append(s_off[-1] + len(e["states"]))
        a_off.append(a_off[-1] + len(e["actions"]))
    ts, ta, tn, te = [], [], [], []
    for k, e in enumerate(eps):
        n = len(e["actions"])
        ts.append(np.arange(n) + s_off[k])
        ta.append(np.arange(n) + a_off[k])
        tn.append(np.arange(n) + s_off[k] + 1)
        te.append(np.full(n, k))
    cat = lambda xs, dt: np.concatenate(xs).astype(dt) if xs else np.zeros(0, dt)  # noqa: E731
    return {
        "states": cat([e["states"] for e in eps], np.float32),
        "actions": cat([e["actions"] for e in eps], np.float32),
        "env": np.stack([e["env"] for e in eps]).astype(np.float32),
        "time": cat([e["time"] for e in eps], np.float64),
        "ep_state_offsets": np.array(s_off, np.int64),
        "ep_action_offsets": np.array(a_off, np.int64),
        "episode_ids": np.array([e["episode_id"] for e in eps]),
        "seeds": np.array([e["seed"] for e in eps], np.int64),
        "source_sha256": np.array([e["sha256"] for e in eps]),
        "chair_enabled": np.array([e["chair_enabled"] for e in eps], bool),
        "trans_state_idx": cat(ts, np.int64),
        "trans_action_idx": cat(ta, np.int64),
        "trans_next_state_idx": cat(tn, np.int64),
        "trans_episode": cat(te, np.int64),
    }


def norm_stats(x, binary):
    x = np.asarray(x, np.float64)
    mean, std = x.mean(0), x.std(0)
    const = [i for i in range(x.shape[1]) if not binary[i] and std[i] < STD_EPS]
    mean = np.where(binary, 0.0, mean)
    std = np.where(binary, 1.0, np.where(std < STD_EPS, 1.0, std))
    return mean, std, const


def roundtrip_errors(eps, groups):
    out = {"root_rotation_deg": 0.0, "body_rotation_deg": 0.0, "root_tilt_max_abs_xz": 0.0,
           "float32_body_rotation_deg": 0.0, "float32_root_rotation_deg": 0.0, "other_max_abs": 0.0}
    for e in eps:
        st = e["raw_states"]
        for xs, tag in ((e["states"], ""), (e["states"].astype(np.float32), "float32_")):
            dec = decode_states(xs, groups)
            rq = np.array([s["root_rotation"] for s in st])
            bq = np.array([s["body_rotation"] for s in st])
            out[f"{tag}root_rotation_deg"] = max(out[f"{tag}root_rotation_deg"], float(np.max(quat_angle_deg(dec["root_rotation"], rq))))
            out[f"{tag}body_rotation_deg"] = max(out[f"{tag}body_rotation_deg"], float(np.max(quat_angle_deg(dec["body_rotation"], bq))))
            if not tag:
                for k in ("root_position", "root_velocity", "body_position", "muscles"):
                    ref = np.array([s[k] for s in st], np.float64)
                    out["other_max_abs"] = max(out["other_max_abs"], float(np.max(np.abs(dec[k] - ref))))
                co = np.array([s["chair_occupied"] for s in st])
                if not np.array_equal(dec["chair_occupied"], co):
                    out["other_max_abs"] = max(out["other_max_abs"], 1.0)
        out["root_tilt_max_abs_xz"] = max(out["root_tilt_max_abs_xz"], e["root_tilt_max"])
    return out


def split_summary(eps):
    if not eps:
        return {}
    a = np.concatenate([e["actions"] for e in eps])
    s = np.concatenate([e["states"] for e in eps])
    t = np.concatenate([e["time"] for e in eps])
    sp = []
    for e in eps:
        p, tm = e["states"][:, 0:3], e["time"]
        sp.append(np.hypot(np.diff(p[:, 0]), np.diff(p[:, 2])) / np.diff(tm))
    sp = np.concatenate(sp)
    q = lambda v: {k: float(np.quantile(v, x)) for k, x in (("min", 0), ("p25", .25), ("median", .5), ("p75", .75), ("p95", .95), ("max", 1))}  # noqa: E731
    seq = {}
    for e in eps:
        seq[e["sequence"]] = seq.get(e["sequence"], 0) + 1
    return {"episodes": len(eps), "states": int(len(s)), "transitions": int(len(a)),
            "seconds": float(len(a) / 30.0), "seed_min": int(min(e["seed"] for e in eps)),
            "seed_max": int(max(e["seed"] for e in eps)), "sequences": seq,
            "chair_enabled_episodes": int(sum(e["chair_enabled"] for e in eps)),
            "action_active_ratio": {k: float(np.mean(a[:, i] != 0)) for i, k in enumerate(ACTION_KEYS)},
            "action_counts": {"sit": int(a[:, 3].sum()), "stand": int(a[:, 4].sum()),
                              "turn_left": int((a[:, 1] < 0).sum()), "turn_right": int((a[:, 1] > 0).sum()),
                              "run": int(a[:, 2].sum()), "forward": int((a[:, 0] > 0).sum())},
            "coverage": coverage(a),
            "chair_occupied_ratio": float(s[:, -1].mean()),
            "horizontal_speed_m_s": q(sp)}


def write_outputs(cfg, root, eps, info, command):
    names, groups, binary = state_layout(info["muscle_names"])
    by = {s: sorted([e for e in eps if e["split"] == s], key=lambda e: e["seed"]) for s in SPLITS}
    packs = {s: pack_split(by[s]) for s in SPLITS}

    tr = packs["train"]
    smean, sstd, sconst = norm_stats(tr["states"], binary)
    emean, estd, econst = norm_stats(tr["env"], [False] * 5)
    norm = {
        "dataset": cfg["dataset"], "preprocess_version": PREPROCESS_VERSION, "computed_on": "train",
        "train_episodes": [e["episode_id"] for e in by["train"]],
        "train_states": int(len(tr["states"])),
        "state": {"names": names, "mean": smean.tolist(), "std": sstd.tolist(), "binary": binary,
                  "constant_channels": [names[i] for i in sconst]},
        "env": {"names": ENV_NAMES, "mean": emean.tolist(), "std": estd.tolist(),
                "constant_channels": [ENV_NAMES[i] for i in econst]},
        "action": {"names": list(ACTION_KEYS), "normalized": False,
                   "note": "actions are bounded by the contract and kept as recorded"},
        "rule": "x_norm = (x - mean) / std. Binary channels: mean 0, std 1 (unchanged). "
                f"Continuous channels with train std < {STD_EPS}: std set to 1 and listed as constant.",
    }

    pdir = resolve(root, cfg["processed_dir"])
    pdir.mkdir(parents=True, exist_ok=True)
    npz_sha = {}
    for s in SPLITS:
        f = pdir / f"{s}.npz"
        np.savez(f, **packs[s])
        npz_sha[s] = sha256_file(f)
    npath = resolve(root, cfg["normalization_path"])
    npath.parent.mkdir(parents=True, exist_ok=True)
    npath.write_text(json.dumps(norm, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    rt = roundtrip_errors(eps, groups)
    tools = {n: sha256_file(REPO / "python" / n) for n in ("preprocess.py", "dataset.py")}
    tools.update({f"tools/{n}": sha256_file(REPO / "python" / "tools" / n) for n in ("validate_recording.py", "motion_source.py")})
    meta = {
        "dataset": cfg["dataset"], "preprocess_version": PREPROCESS_VERSION,
        "schema_version": "0.1", "representation": "humanpose",
        "command": command, "config": {k: v for k, v in cfg.items()},
        "frames": {
            "world": "Unity world, left-handed, Y-up, metres; no per-episode origin shift",
            "root_position": "world, m", "root_velocity": "world frame, m/s, as recorded (contract 3: frame left to Phase 2; kept world)",
            "root_yaw": "yaw = atan2(R[0,2], R[2,2]) of root_rotation (forward +Z about +Y); stored sin, cos",
            "body_position": "root-local / human_scale (contract 2.1)",
            "body_rotation_6d": "root-local; first two columns of the rotation matrix of body_rotation [x,y,z,w]; inverse by Gram-Schmidt",
            "muscles": "HumanPose muscle values, meta.muscle_names order",
            "chair_occupied": "binary 0/1",
            "env": "sit_anchor_position world m; anchor yaw sin, cos. chair_enabled=false gives [0,0,0, 0,1] (chair_enabled kept per episode in the NPZ)",
            "action": "accepted moveForward [0,1], turn [-1,1], run/sit/stand {0,1}",
        },
        "sample_rate_hz": 30, "human_scale": info["human_scale"],
        "state_dim": len(names), "env_dim": 5, "action_dim": 5,
        "state_channels": names, "state_groups": groups, "state_binary": binary,
        "env_channels": ENV_NAMES, "action_channels": list(ACTION_KEYS),
        "alignment": "transition k: states[trans_state_idx[k]] + actions[trans_action_idx[k]] -> states[trans_next_state_idx[k]], same episode trans_episode[k]",
        "excluded_fields": "every debug object (states[*].debug, actions[*].debug incl. raw_action) is never read",
        "splits": {s: {"seed_range": cfg["splits"][s], "episodes": [e["episode_id"] for e in by[s]],
                       "seeds": [e["seed"] for e in by[s]], "npz": f"{cfg['processed_dir']}/{s}.npz",
                       "npz_sha256": npz_sha[s], "summary": split_summary(by[s])} for s in SPLITS},
        "inputs": {"batch_dir": cfg["batch_dir"], "files": {e["file"]: e["sha256"] for e in sorted(eps, key=lambda e: e["file"])},
                   "manifest": cfg["manifest"], "manifest_sha256": info["manifest_sha256"],
                   "manifest_revision": info["manifest"].get("revision"),
                   "heldout_reserved_seed_range": list(info["heldout"]),
                   "metadata_sha256": {k: sha256_file(resolve(root, cfg[k])) for k in ("allowlist", "exclusions", "heldout_plan")}},
        "skipped_files": info["skipped"],
        "manifest_layout_per_episode": {
            "note": "copied from the manifest for traceability (furniture, chair, start). Not a model input; env c stays the 5 contract channels.",
            "episodes": {e["episode_id"]: e["manifest_trial"] for e in sorted(eps, key=lambda e: e["seed"])}},
        "normalization": {"path": cfg["normalization_path"], "sha256": sha256_file(npath)},
        "roundtrip_max_error": rt,
        "validator_exit_code": info["validator_exit_code"],
        "tool_sha256": tools,
    }
    mpath = resolve(root, cfg["metadata_path"])
    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return meta


def main(argv=None, root=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="split config JSON (see data/metadata/p2_cmu_v1_split.json)")
    args = ap.parse_args(argv)
    root = Path(root) if root else REPO
    command = "python/preprocess.py " + " ".join(argv if argv is not None else sys.argv[1:])
    try:
        cfg = load_config(resolve(root, args.config))
        eps, info = collect(cfg, root)
    except CheckError as e:
        print("PREPROCESS REFUSED (nothing written):\n" + str(e), file=sys.stderr)
        return 1
    meta = write_outputs(cfg, root, eps, info, command)
    print(json.dumps({s: {k: meta["splits"][s]["summary"].get(k) for k in ("episodes", "states", "transitions", "coverage")}
                      for s in SPLITS}, indent=1))
    print("roundtrip_max_error", json.dumps(meta["roundtrip_max_error"]))
    print("wrote", cfg["processed_dir"], cfg["normalization_path"], cfg["metadata_path"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
