#!/usr/bin/env python
"""Validate LCWM episode recordings against docs/state_contract.md (section 4).

Standard library only, so it runs with the Miniforge base interpreter:

    C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py <file|dir> [--json report.json]

Rules (R0-R7 as first written for 0.1-draft; the 0.1 profile below tightens them):
  R0 structure  required fields present, vector shapes (3 / 4), JSON parses
  R1            len(states) == len(actions) + 1, t is 0..N-1 consecutive
  R2            time strictly increasing, median dt within target +/- 10 %
  R3            quaternion norms 1 +/- 1e-3, no NaN / Inf anywhere
  R4            humanpose: len(muscles) == muscle_count == len(muscle_names)
                bone_local_rotation: len(bone_local_rotations) == len(meta.bones)
  R5            chair_occupied/run/sit/stand in {0,1}; chair_enabled=false ->
                chair_occupied/sit/stand all 0. Action ranges depend on the profile:
                0.1-draft: moveForward and turn in [--range-min, --range-max] (default [-1,1]);
                0.1: moveForward in [0,1] and turn in [-1,1], fixed (the --range options
                are ignored), plus the gates listed below.
  R6            root_velocity[t] ~= (p[t]-p[t-1]) / (time[t]-time[t-1]); t=0 is 0
  R7            schema_version and representation are supported (checked first;
                failure stops further checks for that file)
  R8            0.1-draft: only with --allowlist. 0.1: always.
                meta.motion_source present and well formed (FAIL), compared with the
                allowlist -> training_eligible. Not eligible is reported, and is a
                FAIL only with --require-eligible.

Schema profiles (contract 05:30 revision, "confirmation pending"):
  0.1-draft  behaviour of the first validator, unchanged (median dt +/- 10 %,
             moveForward/turn in [--range-min, --range-max], R8 opt-in).
  0.1        R7 representation must be humanpose; R2 every dt within 1/30 +/- 1e-4 s
             (--dt-abs-tol) and sample_rate_hz == 30; R4 muscle_count == 95;
             R5 moveForward in [0,1], turn in [-1,1], gates: moveForward=0 -> run=0
             and turn=0, sit and stand never both 1, sit=1 -> no movement input;
             R8 always on (default allowlist data/metadata/motion_source_allowlist.json),
             unlisted_clips non-empty -> not eligible.
             R9 warnings: |muscle| > 1.5 (Head Nod Down-Up / Head Tilt Left-Right > 2.5),
             horizontal root speed > 5 m/s, root yaw rate > 360 deg/s.
             debug.teacher_state gate checks are WARNINGS (state label semantics around
             cross-fades are not measured yet). Sit/stand -> chair_occupied delays are
             only measured and reported, never enforced (contract [unmeasured]).

Exclusion (not a rule, never a FAIL): every report shows, separately from
training_eligible, whether the episode is in data/metadata/recording_exclusions.json
(--exclusions), with its category and reason.

Exit code 1 if any file fails (or no file is found), else 0.
Tolerances that the contract leaves open are CLI options; see --help.
"""

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_source  # noqa: E402  (sibling module, standard library only)

SUPPORTED_SCHEMA_VERSIONS = ("0.1-draft", "0.1")
STRICT_SCHEMA_VERSIONS = ("0.1",)
SUPPORTED_REPRESENTATIONS = ("humanpose", "bone_local_rotation")
STRICT_REPRESENTATIONS = ("humanpose",)
STRICT_RATE_HZ = 30
STRICT_MUSCLE_COUNT = 95
HEAD_MUSCLES_WIDE = ("Head Nod Down-Up", "Head Tilt Left-Right")
SEATED_STATES = ("SittingDown", "SittingIdle", "StandingUp")
DEFAULT_ALLOWLIST = Path(__file__).resolve().parents[2] / "data" / "metadata" / "motion_source_allowlist.json"
DEFAULT_EXCLUSIONS = Path(__file__).resolve().parents[2] / "data" / "metadata" / "recording_exclusions.json"

BINARY_STATE_KEYS = ("chair_occupied",)
BINARY_ACTION_KEYS = ("run", "sit", "stand")
RANGE_ACTION_KEYS = ("moveForward", "turn")
ACTION_KEYS = RANGE_ACTION_KEYS + BINARY_ACTION_KEYS

RULE_TITLES = {
    "R0": "structure",
    "R1": "T actions / T+1 states, consecutive t",
    "R2": "time monotonic, dt",
    "R3": "quaternion norm, NaN/Inf",
    "R4": "channel counts",
    "R5": "binary values and ranges",
    "R6": "root_velocity consistency",
    "R7": "schema_version / representation",
    "R8": "motion_source",
}


class Report:
    def __init__(self, path):
        self.path = str(path)
        self.failures = []  # dicts: rule, t, where, msg
        self.warnings = []
        self.stats = {}
        self.exclusion = None

    def fail(self, rule, msg, t=None, where=None):
        self.failures.append({"rule": rule, "t": t, "where": where, "msg": msg})

    def warn(self, msg):
        self.warnings.append(msg)

    @property
    def passed(self):
        return not self.failures

    def to_dict(self):
        by_rule = {}
        for f in self.failures:
            by_rule[f["rule"]] = by_rule.get(f["rule"], 0) + 1
        return {
            "file": self.path,
            "result": "PASS" if self.passed else "FAIL",
            "failed_rules": sorted(by_rule),
            "failure_counts": by_rule,
            "failures": self.failures,
            "warnings": self.warnings,
            "stats": self.stats,
            "exclusion": self.exclusion,
        }


# ---------------------------------------------------------------- helpers

def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def find_non_finite(obj, path=""):
    """Yield JSON paths of NaN / Inf numbers anywhere in obj."""
    if isinstance(obj, float):
        if not math.isfinite(obj):
            yield path
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from find_non_finite(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from find_non_finite(v, f"{path}[{i}]")


def vec_ok(v, n):
    return isinstance(v, list) and len(v) == n and all(is_number(x) for x in v)


def t_of(path):
    """Extract the frame index from a path like 'states[12].muscles[3]'."""
    for prefix in ("states[", "actions["):
        if path.startswith(prefix):
            try:
                return int(path[len(prefix):path.index("]")])
            except ValueError:
                return None
    return None


def percentile_summary(values):
    if not values:
        return None
    return {
        "min": min(values),
        "median": statistics.median(values),
        "max": max(values),
    }


# ---------------------------------------------------------------- validation

def validate_episode(path, data, opts):
    rep = Report(path)

    if not isinstance(data, dict):
        rep.fail("R0", "top-level JSON is not an object")
        return rep

    # R7 first: unsupported versions stop everything else.
    sv = data.get("schema_version")
    rp = data.get("representation")
    if sv not in SUPPORTED_SCHEMA_VERSIONS:
        rep.fail("R7", f"schema_version {sv!r} not in {list(SUPPORTED_SCHEMA_VERSIONS)}")
    strict = sv in STRICT_SCHEMA_VERSIONS
    reps = STRICT_REPRESENTATIONS if strict else SUPPORTED_REPRESENTATIONS
    if rp not in reps:
        rep.fail("R7", f"representation {rp!r} not in {list(reps)} for schema {sv!r}")
    if rep.failures:
        return rep
    rep.stats["schema_profile"] = "0.1" if strict else "0.1-draft"

    meta = data.get("meta")
    states = data.get("states")
    actions = data.get("actions")
    env = data.get("environment")
    if not isinstance(meta, dict):
        rep.fail("R0", "meta missing or not an object")
        meta = {}
    if not isinstance(states, list) or not states:
        rep.fail("R0", "states missing, not a list, or empty")
        return rep
    if not isinstance(actions, list):
        rep.fail("R0", "actions missing or not a list")
        return rep

    rate = meta.get("sample_rate_hz")
    if not is_number(rate) or rate <= 0:
        rep.warn(f"meta.sample_rate_hz={rate!r}; using 30 Hz")
        rate = 30.0
    if strict and rate != STRICT_RATE_HZ:
        rep.fail("R2", f"meta.sample_rate_hz={rate!r} != {STRICT_RATE_HZ}")
        rate = float(STRICT_RATE_HZ)
    target_dt = 1.0 / rate

    # R3 (NaN / Inf) over the whole document.
    for p in find_non_finite(data):
        rep.fail("R3", "non-finite number", t=t_of(p), where=p)

    # R1 lengths and t continuity.
    if len(states) != len(actions) + 1:
        rep.fail("R1", f"len(states)={len(states)} != len(actions)+1={len(actions) + 1}")
    for name, seq in (("states", states), ("actions", actions)):
        for i, fr in enumerate(seq):
            if not isinstance(fr, dict):
                rep.fail("R0", "frame is not an object", t=i, where=f"{name}[{i}]")
                continue
            if fr.get("t") != i:
                rep.fail("R1", f"t={fr.get('t')!r}, expected {i}", t=i, where=f"{name}[{i}].t")

    # Representation-specific fields.
    humanpose = rp == "humanpose"
    if humanpose:
        mc = meta.get("muscle_count")
        names = meta.get("muscle_names")
        if not isinstance(mc, int) or isinstance(mc, bool) or mc <= 0:
            rep.fail("R4", f"meta.muscle_count={mc!r} is not a positive int")
            mc = None
        if not isinstance(names, list):
            rep.fail("R4", "meta.muscle_names missing or not a list")
        elif mc is not None and len(names) != mc:
            rep.fail("R4", f"len(meta.muscle_names)={len(names)} != muscle_count={mc}")
        if strict and mc is not None and mc != STRICT_MUSCLE_COUNT:
            rep.fail("R4", f"meta.muscle_count={mc} != {STRICT_MUSCLE_COUNT}")
        channel_key, quat_keys, channel_len = "muscles", ("root_rotation", "body_rotation"), mc
        vec3_keys = ("root_position", "root_velocity", "body_position")
    else:
        bones = meta.get("bones")
        if not isinstance(bones, list) or not bones:
            rep.fail("R4", "meta.bones missing or empty")
            bones = None
        channel_key, quat_keys = "bone_local_rotations", ("root_rotation",)
        channel_len = len(bones) if bones else None
        vec3_keys = ("root_position", "root_velocity", "hips_local_position")

    # Environment quaternion (R3) and shapes (R0).
    if isinstance(env, dict):
        if not vec_ok(env.get("sit_anchor_position"), 3):
            rep.fail("R0", "environment.sit_anchor_position is not a 3-vector")
        q = env.get("sit_anchor_rotation")
        if not vec_ok(q, 4):
            rep.fail("R0", "environment.sit_anchor_rotation is not a 4-vector")
        else:
            check_quat(rep, q, None, "environment.sit_anchor_rotation", opts)
    else:
        rep.fail("R0", "environment missing or not an object")

    chair_enabled = meta.get("chair_enabled")
    if not isinstance(chair_enabled, bool):
        rep.fail("R0", f"meta.chair_enabled={chair_enabled!r} is not a bool")
        chair_enabled = True

    # Per-state checks.
    times, positions, velocities, occupied = [], [], [], []
    for i, s in enumerate(states):
        if not isinstance(s, dict):
            times.append(None); positions.append(None); velocities.append(None); occupied.append(None)
            continue
        w = f"states[{i}]"
        tm = s.get("time")
        if not is_number(tm):
            rep.fail("R0", f"time={tm!r} is not a number", t=i, where=f"{w}.time")
            tm = None
        times.append(tm)
        for k in vec3_keys:
            if not vec_ok(s.get(k), 3):
                rep.fail("R0", f"{k} is not a 3-vector", t=i, where=f"{w}.{k}")
        positions.append(s["root_position"] if vec_ok(s.get("root_position"), 3) else None)
        velocities.append(s["root_velocity"] if vec_ok(s.get("root_velocity"), 3) else None)
        for k in quat_keys:
            q = s.get(k)
            if not vec_ok(q, 4):
                rep.fail("R0", f"{k} is not a 4-vector", t=i, where=f"{w}.{k}")
            else:
                check_quat(rep, q, i, f"{w}.{k}", opts)

        ch = s.get(channel_key)
        if not isinstance(ch, list):
            rep.fail("R4", f"{channel_key} missing or not a list", t=i, where=f"{w}.{channel_key}")
        else:
            if channel_len is not None and len(ch) != channel_len:
                rep.fail("R4", f"len({channel_key})={len(ch)} != {channel_len}", t=i, where=f"{w}.{channel_key}")
            if humanpose:
                if not all(is_number(x) for x in ch):
                    rep.fail("R0", "muscles contain non-numbers", t=i, where=f"{w}.muscles")
            else:
                for j, q in enumerate(ch):
                    if not vec_ok(q, 4):
                        rep.fail("R0", "bone rotation is not a 4-vector", t=i, where=f"{w}.{channel_key}[{j}]")
                    else:
                        check_quat(rep, q, i, f"{w}.{channel_key}[{j}]", opts)

        co = s.get("chair_occupied")
        if co not in (0, 1) or isinstance(co, bool):
            rep.fail("R5", f"chair_occupied={co!r} not in {{0,1}}", t=i, where=f"{w}.chair_occupied")
            occupied.append(None)
        else:
            occupied.append(co)
            if not chair_enabled and co != 0:
                rep.fail("R5", "chair_enabled=false but chair_occupied=1", t=i, where=f"{w}.chair_occupied")

    # Per-action checks.
    if strict:
        ranges = {"moveForward": (0.0, 1.0), "turn": (-1.0, 1.0)}
    else:
        ranges = {k: (opts.range_min, opts.range_max) for k in RANGE_ACTION_KEYS}
    active = {k: 0 for k in ACTION_KEYS}
    for i, a in enumerate(actions):
        if not isinstance(a, dict):
            continue
        w = f"actions[{i}]"
        for k in RANGE_ACTION_KEYS:
            v = a.get(k)
            lo, hi = ranges[k]
            if not is_number(v):
                rep.fail("R0", f"{k}={v!r} is not a number", t=i, where=f"{w}.{k}")
            elif not (lo <= v <= hi):
                rep.fail("R5", f"{k}={v} outside [{lo},{hi}]", t=i, where=f"{w}.{k}")
            elif abs(v) > opts.active_eps:
                active[k] += 1
        for k in BINARY_ACTION_KEYS:
            v = a.get(k)
            if v not in (0, 1) or isinstance(v, bool):
                rep.fail("R5", f"{k}={v!r} not in {{0,1}}", t=i, where=f"{w}.{k}")
            else:
                if v == 1:
                    active[k] += 1
                if not chair_enabled and k in ("sit", "stand") and v != 0:
                    rep.fail("R5", f"chair_enabled=false but {k}=1", t=i, where=f"{w}.{k}")

    if strict:
        check_gates(rep, states, actions)

    # R2 time.
    dts = []
    valid_times = all(tm is not None for tm in times)
    if valid_times:
        for i in range(1, len(times)):
            dt = times[i] - times[i - 1]
            dts.append(dt)
            if dt <= 0:
                rep.fail("R2", f"time not increasing (dt={dt:.6g})", t=i, where=f"states[{i}].time")
        if dts:
            med = statistics.median(dts)
            if abs(med - target_dt) > opts.dt_tol * target_dt:
                rep.fail("R2", f"median dt={med:.6g} outside {target_dt:.6g} +/- {opts.dt_tol:.0%}")
            if strict:
                for i, dt in enumerate(dts):
                    if dt > 0 and abs(dt - target_dt) > opts.dt_abs_tol:
                        rep.fail("R2", f"dt={dt:.9g} outside {target_dt:.9g} +/- {opts.dt_abs_tol:g} s",
                                 t=i + 1, where=f"states[{i + 1}].time")
                outliers = [i + 1 for i, dt in enumerate(dts) if abs(dt - target_dt) > opts.dt_abs_tol]
            else:
                outliers = [i + 1 for i, dt in enumerate(dts) if abs(dt - target_dt) > opts.dt_tol * target_dt]
            rep.stats["dt_outlier_frames"] = len(outliers)
            rep.stats["dt_outlier_first_t"] = outliers[:10]

    # R6 root velocity.
    if valid_times:
        v0 = velocities[0]
        if v0 is not None and any(abs(x) > opts.vel_abs_tol for x in v0):
            rep.fail("R6", f"root_velocity[0]={v0} should be 0", t=0, where="states[0].root_velocity")
        for i in range(1, len(states)):
            p0, p1, v = positions[i - 1], positions[i], velocities[i]
            dt = times[i] - times[i - 1]
            if p0 is None or p1 is None or v is None or dt <= 0:
                continue  # already reported under R0 / R2
            exp = [(b - a) / dt for a, b in zip(p0, p1)]
            err = max(abs(x - e) for x, e in zip(v, exp))
            tol = opts.vel_abs_tol + opts.vel_rel_tol * max(abs(e) for e in exp)
            if err > tol:
                rep.fail("R6", f"|root_velocity - dp/dt| = {err:.4g} > {tol:.4g}", t=i, where=f"states[{i}].root_velocity")

    # Stats.
    n_act = len(actions)
    rep.stats.update({
        "T": n_act,
        "num_states": len(states),
        "representation": rp,
        "sample_rate_hz": rate,
        "chair_enabled": chair_enabled,
    })
    if valid_times and dts:
        rep.stats["duration_s"] = times[-1] - times[0]
        rep.stats["dt_median"] = statistics.median(dts)
        rep.stats["dt_max_abs_dev"] = max(abs(dt - target_dt) for dt in dts)
    rep.stats["action_active_ratio"] = {k: (active[k] / n_act if n_act else None) for k in ACTION_KEYS}
    speeds = [math.sqrt(sum(x * x for x in v)) for v in velocities if v is not None]
    rep.stats["root_speed"] = percentile_summary(speeds)
    up = down = 0
    prev = None
    for co in occupied:
        if co is None:
            prev = None
            continue
        if prev is not None and co != prev:
            if co == 1:
                up += 1
            else:
                down += 1
        prev = co
    rep.stats["chair_occupied_transitions"] = {"0to1": up, "1to0": down}

    if strict:
        delays = measure_delays(actions, occupied)
        rep.stats["transition_delays"] = delays
        rep.stats["chair_delay_check"] = check_chair_transitions(rep, meta, actions, occupied, delays)
        check_warnings(rep, meta, states, times if valid_times else None, opts)
        allow = opts.allowlist_data
        if allow is None:
            allow = load_default_allowlist(rep)
        if allow is not None:
            check_source(rep, meta, states, opts, allow, strict=True)
        else:
            rep.fail("R8", f"no allowlist (--allowlist or {DEFAULT_ALLOWLIST})")
    elif opts.allowlist_data is not None:
        check_source(rep, meta, states, opts, opts.allowlist_data, strict=False)
    return rep


_DEFAULT_ALLOW_CACHE = {}


def load_default_allowlist(rep):
    if "a" not in _DEFAULT_ALLOW_CACHE:
        try:
            _DEFAULT_ALLOW_CACHE["a"] = motion_source.load_allowlist(DEFAULT_ALLOWLIST)
        except (OSError, ValueError, json.JSONDecodeError):
            _DEFAULT_ALLOW_CACHE["a"] = None
    return _DEFAULT_ALLOW_CACHE["a"]


def check_gates(rep, states, actions):
    """0.1 action gates (contract section 4). Debug-label checks are warnings."""
    for i, a in enumerate(actions):
        if not isinstance(a, dict):
            continue
        w = f"actions[{i}]"
        mf, tn, rn = a.get("moveForward"), a.get("turn"), a.get("run")
        st, sd = a.get("sit"), a.get("stand")
        if mf == 0 and (rn not in (0, None) or tn not in (0, None)):
            rep.fail("R5", f"gate: moveForward=0 but run={rn!r}, turn={tn!r}", t=i, where=w)
        if st == 1 and sd == 1:
            rep.fail("R5", "gate: sit and stand both 1", t=i, where=w)
        if st == 1 and any(is_number(x) and x != 0 for x in (mf, tn, rn)):
            rep.fail("R5", f"gate: sit=1 with movement input ({mf}, {tn}, {rn})", t=i, where=w)
        s = states[i] if i < len(states) and isinstance(states[i], dict) else {}
        ts = (s.get("debug") or {}).get("teacher_state") if isinstance(s.get("debug"), dict) else None
        if ts is None:
            continue
        if ts in SEATED_STATES and any(is_number(x) and x != 0 for x in (mf, tn, rn)):
            rep.warn(f"t={i}: movement input while debug.teacher_state={ts}")
        if sd == 1 and ts != "SittingIdle":
            rep.warn(f"t={i}: stand=1 while debug.teacher_state={ts} (expected SittingIdle)")
        if st == 1 and ts != "Locomotion":
            rep.warn(f"t={i}: sit=1 while debug.teacher_state={ts} (expected Locomotion)")


def measure_delays(actions, occupied):
    """Steps from an accepted sit/stand (actions[t]) to the chair_occupied change.

    delay d means states[t+d] is the first state with the new value (contract 0.1
    section 4: observed d=27 for sit and d=11 for stand in wave2_seat01..03; reported,
    never enforced as a constant). Each event also records the value one step before
    and after the change. status: ok | truncated (episode ends first) |
    already (value was already the target when accepted) | unknown (bad values).
    """
    out = {"sit": [], "stand": []}
    for t, a in enumerate(actions):
        if not isinstance(a, dict):
            continue
        for key, target in (("sit", 1), ("stand", 0)):
            if a.get(key) != 1:
                continue
            ev = {"t": t, "delay_steps": None, "status": "truncated", "before": None, "after": None}
            if t >= len(occupied) or occupied[t] is None:
                ev["status"] = "unknown"
            elif occupied[t] == target:
                ev["status"] = "already"
            else:
                for j in range(t + 1, len(occupied)):
                    if occupied[j] is None:
                        ev["status"] = "unknown"
                        break
                    if occupied[j] == target:
                        ev.update(delay_steps=j - t, status="ok", before=occupied[j - 1],
                                  after=occupied[j + 1] if j + 1 < len(occupied) else None)
                        break
            out[key].append(ev)
    return out


def check_chair_transitions(rep, meta, actions, occupied, delays):
    """0.1: every chair_occupied change must follow an accepted sit/stand, be clean for
    one step before/after, and agree with action_semantics.observed_chair_delays_steps
    when that optional field exists (older recordings do not have it)."""
    accepted = sorted([(e["t"], k) for k in ("sit", "stand") for e in delays[k]])
    for k in ("sit", "stand"):
        for e in delays[k]:
            if e["status"] == "already":
                rep.fail("R5", f"{k}=1 accepted while chair_occupied already {1 if k == 'sit' else 0}",
                         t=e["t"], where=f"actions[{e['t']}]")
            elif e["status"] == "ok" and e["after"] is not None and e["after"] != (1 if k == "sit" else 0):
                rep.fail("R5", f"chair_occupied flips back one step after the {k} transition",
                         t=e["t"] + e["delay_steps"] + 1, where=f"states[{e['t'] + e['delay_steps'] + 1}].chair_occupied")
    explained = {e["t"] + e["delay_steps"] for k in ("sit", "stand") for e in delays[k] if e["status"] == "ok"}
    for j in range(1, len(occupied)):
        if occupied[j] is None or occupied[j - 1] is None or occupied[j] == occupied[j - 1]:
            continue
        if j not in explained:
            prev = [x for x in accepted if x[0] < j]
            rep.fail("R5", f"chair_occupied {occupied[j - 1]}->{occupied[j]} not explained by an accepted sit/stand "
                           f"(last accepted before: {prev[-1] if prev else None})",
                     t=j, where=f"states[{j}].chair_occupied")

    sem = meta.get("action_semantics") if isinstance(meta.get("action_semantics"), dict) else {}
    obs = sem.get("observed_chair_delays_steps")
    info = {"field": "absent" if obs is None else "present"}
    for k in ("sit", "stand"):
        measured = [e["delay_steps"] for e in delays[k] if e["status"] == "ok"]
        info[k] = {"measured": measured, "truncated": sum(e["status"] == "truncated" for e in delays[k])}
        if obs is None:
            continue
        o = obs.get(k) if isinstance(obs, dict) else None
        if not (isinstance(o, list) and all(isinstance(x, int) and not isinstance(x, bool) for x in o)):
            rep.fail("R0", f"action_semantics.observed_chair_delays_steps.{k} is not a list of ints",
                     where="meta.action_semantics.observed_chair_delays_steps")
            continue
        info[k]["declared"] = o
        if o != measured:
            rep.fail("R5", f"observed_chair_delays_steps.{k}={o} != measured from chair_occupied {measured}",
                     where="meta.action_semantics.observed_chair_delays_steps")
    return info


def check_warnings(rep, meta, states, times, opts):
    names = meta.get("muscle_names") if isinstance(meta.get("muscle_names"), list) else []
    limits = [2.5 if n in HEAD_MUSCLES_WIDE else 1.5 for n in names]
    over, fast, spin = {}, [], []
    prev_yaw = None
    for i, s in enumerate(states):
        if not isinstance(s, dict):
            prev_yaw = None
            continue
        for j, m in enumerate(s.get("muscles") or []):
            if is_number(m) and j < len(limits) and abs(m) > limits[j]:
                over.setdefault(names[j], []).append(i)
        v = s.get("root_velocity")
        if vec_ok(v, 3) and math.hypot(v[0], v[2]) > opts.warn_speed:
            fast.append(i)
        q = s.get("root_rotation")
        yaw = None
        if vec_ok(q, 4):
            x, y, z, w = q
            yaw = math.atan2(2 * (w * y + x * z), 1 - 2 * (y * y + x * x))
        if yaw is not None and prev_yaw is not None and times is not None and i > 0:
            dt = times[i] - times[i - 1]
            if dt > 0:
                d = (yaw - prev_yaw + math.pi) % (2 * math.pi) - math.pi
                if abs(math.degrees(d)) / dt > opts.warn_yaw_rate:
                    spin.append(i)
        prev_yaw = yaw
    for n, ts in over.items():
        rep.warn(f"R9 |{n}| > {2.5 if n in HEAD_MUSCLES_WIDE else 1.5} at {len(ts)} state(s), first t={ts[:5]}")
    if fast:
        rep.warn(f"R9 horizontal root speed > {opts.warn_speed} m/s at {len(fast)} state(s), first t={fast[:5]}")
    if spin:
        rep.warn(f"R9 root yaw rate > {opts.warn_yaw_rate} deg/s at {len(spin)} state(s), first t={spin[:5]}")


def check_source(rep, meta, states, opts, allow, strict):
    errors, eligible, reasons, used = motion_source.check_motion_source(
        meta.get("motion_source"), allow)
    for e in errors:
        rep.fail("R8", e, where="meta.motion_source")
    if not errors:
        for t, msg in motion_source.check_debug_clip_frames(states, used):
            reasons.append(f"t={t}: {msg}")
            eligible = False
    rep.stats["motion_source"] = {
        "dataset": (meta.get("motion_source") or {}).get("dataset") if isinstance(meta.get("motion_source"), dict) else None,
        "training_eligible": eligible,
        "reasons": reasons,
    }
    if opts.require_eligible and not eligible and not errors:
        for r in reasons:
            rep.fail("R8", f"not eligible: {r}", where="meta.motion_source")


def check_quat(rep, q, t, where, opts):
    if not all(math.isfinite(x) for x in q):
        return  # reported by the NaN scan
    n = math.sqrt(sum(x * x for x in q))
    if abs(n - 1.0) > opts.quat_tol:
        rep.fail("R3", f"quaternion norm {n:.6g} not 1 +/- {opts.quat_tol:g}", t=t, where=where)


def load_exclusions(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    ex = data.get("excluded")
    if not isinstance(ex, dict):
        raise ValueError(f"{path}: 'excluded' must be an object")
    return ex


def lookup_exclusion(path, data, exclusions):
    meta = data.get("meta") if isinstance(data, dict) else None
    eid = meta.get("episode_id") if isinstance(meta, dict) and isinstance(meta.get("episode_id"), str) else None
    key = eid or Path(path).stem
    entry = exclusions.get(key) if exclusions is not None else None
    if exclusions is None:
        return {"episode_id": key, "excluded": None, "category": None, "reason": "no exclusion list loaded"}
    if entry is None:
        return {"episode_id": key, "excluded": False, "category": None, "reason": None}
    return {"episode_id": key, "excluded": True, "category": entry.get("category"), "reason": entry.get("reason"),
            "replaced_by": entry.get("replaced_by")}


def validate_file(path, opts):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        rep = Report(path)
        rep.fail("R0", f"cannot read / parse JSON: {e}")
        rep.exclusion = lookup_exclusion(path, None, opts.exclusions_data)
        return rep
    rep = validate_episode(path, data, opts)
    rep.exclusion = lookup_exclusion(path, data, opts.exclusions_data)
    return rep


# ---------------------------------------------------------------- output

def fmt_num(x, nd=4):
    return "-" if x is None else f"{x:.{nd}g}"


def print_report(rep, max_per_rule):
    d = rep.to_dict()
    print(f"[{d['result']}] {rep.path}")
    if rep.failures:
        by_rule = {}
        for f in rep.failures:
            by_rule.setdefault(f["rule"], []).append(f)
        for rule in sorted(by_rule):
            items = by_rule[rule]
            print(f"  {rule} ({RULE_TITLES[rule]}): {len(items)} failure(s)")
            for f in items[:max_per_rule]:
                loc = f"t={f['t']}" if f["t"] is not None else "file"
                where = f" @ {f['where']}" if f["where"] else ""
                print(f"    - {loc}{where}: {f['msg']}")
            if len(items) > max_per_rule:
                print(f"    ... {len(items) - max_per_rule} more")
    for w in rep.warnings:
        print(f"  warning: {w}")
    ex = rep.exclusion
    if ex is not None:
        if ex["excluded"] is None:
            print(f"  exclusion: unknown ({ex['reason']})")
        elif ex["excluded"]:
            print(f"  exclusion: EXCLUDED from training/evaluation [{ex['category']}] {ex['reason']}")
        else:
            print("  exclusion: not listed")
    s = rep.stats
    if "T" in s:
        print(f"  T={s['T']} actions, {s['num_states']} states, representation={s['representation']}, "
              f"chair_enabled={s['chair_enabled']}")
        if "duration_s" in s:
            print(f"  duration={s['duration_s']:.4f}s, dt median={s['dt_median']:.6g}, "
                  f"max |dt-target|={s['dt_max_abs_dev']:.4g}, dt outlier frames={s.get('dt_outlier_frames')}")
        ratios = ", ".join(f"{k}={fmt_num(v, 3)}" for k, v in s["action_active_ratio"].items())
        print(f"  action active ratio: {ratios}")
        rs = s["root_speed"]
        if rs:
            print(f"  root speed (m/s): min={fmt_num(rs['min'])}, median={fmt_num(rs['median'])}, max={fmt_num(rs['max'])}")
        tr = s["chair_occupied_transitions"]
        print(f"  chair_occupied transitions: 0->1={tr['0to1']}, 1->0={tr['1to0']}")
        td = s.get("transition_delays")
        if td is not None:
            fmt = lambda xs: ", ".join(f"t={x['t']}:+{x['delay_steps']}" + ("" if x["status"] == "ok" else f" ({x['status']})")
                                       for x in xs) or "none"
            decl = s.get("chair_delay_check", {}).get("field")
            print(f"  chair delays from accepted action t (reported, not enforced): sit->occupied [{fmt(td['sit'])}], "
                  f"stand->released [{fmt(td['stand'])}]; observed_chair_delays_steps {decl}")
        ms = s.get("motion_source")
        if ms is not None:
            print(f"  motion_source: dataset={ms['dataset']!r}, training_eligible={ms['training_eligible']}")
            for r in ms["reasons"][:max_per_rule]:
                print(f"    - {r}")
            if len(ms["reasons"]) > max_per_rule:
                print(f"    ... {len(ms['reasons']) - max_per_rule} more")


def collect_files(target):
    p = Path(target)
    if p.is_dir():
        return sorted(p.glob("*.json"))
    return [p]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+", help="episode JSON file(s) or folder(s) (non-recursive *.json)")
    ap.add_argument("--json", dest="json_out", help="write a machine-readable report here")
    ap.add_argument("--dt-tol", type=float, default=0.10, help="relative dt tolerance (default 0.10)")
    ap.add_argument("--quat-tol", type=float, default=1e-3, help="quaternion norm tolerance (default 1e-3)")
    ap.add_argument("--vel-abs-tol", type=float, default=1e-3, help="root_velocity abs tolerance m/s (default 1e-3)")
    ap.add_argument("--vel-rel-tol", type=float, default=1e-2, help="root_velocity rel tolerance (default 1e-2)")
    ap.add_argument("--range-min", type=float, default=-1.0, help="moveForward/turn min (default -1)")
    ap.add_argument("--range-max", type=float, default=1.0, help="moveForward/turn max (default 1)")
    ap.add_argument("--active-eps", type=float, default=1e-6, help="|moveForward|,|turn| above this counts as active")
    ap.add_argument("--max-per-rule", type=int, default=5, help="failures printed per rule (default 5)")
    ap.add_argument("--allowlist", help="motion_source allowlist JSON. 0.1-draft: enables R8. "
                                        "0.1: R8 always runs, default data/metadata/motion_source_allowlist.json")
    ap.add_argument("--dt-abs-tol", type=float, default=1e-4, help="0.1: per-frame |dt - 1/30| limit in s (default 1e-4)")
    ap.add_argument("--warn-speed", type=float, default=5.0, help="0.1: R9 horizontal root speed warning (m/s)")
    ap.add_argument("--warn-yaw-rate", type=float, default=360.0, help="0.1: R9 root yaw rate warning (deg/s)")
    ap.add_argument("--require-eligible", action="store_true",
                    help="a recording that is not training-eligible FAILs (R8); 0.1-draft needs --allowlist")
    ap.add_argument("--exclusions", default=str(DEFAULT_EXCLUSIONS),
                    help="recording exclusion list (reported separately from eligibility, never a FAIL); "
                         "'' to disable. Default data/metadata/recording_exclusions.json")
    opts = ap.parse_args(argv)
    opts.exclusions_data = None
    if opts.exclusions:
        try:
            opts.exclusions_data = load_exclusions(opts.exclusions)
        except FileNotFoundError:
            print(f"note: exclusion list {opts.exclusions} not found; exclusion shown as unknown", file=sys.stderr)
    opts.allowlist_data = motion_source.load_allowlist(opts.allowlist) if opts.allowlist else None

    files = []
    for t in opts.targets:
        files.extend(collect_files(t))
    if not files:
        print("no JSON files found", file=sys.stderr)
        return 1

    reports = [validate_file(f, opts) for f in files]
    for r in reports:
        print_report(r, opts.max_per_rule)
    n_fail = sum(not r.passed for r in reports)
    n_excl = sum(bool(r.exclusion and r.exclusion["excluded"]) for r in reports)
    usable = [r for r in reports if r.passed and not (r.exclusion and r.exclusion["excluded"])
              and (r.stats.get("motion_source") or {}).get("training_eligible") is True]
    print(f"\nSummary: {len(reports)} file(s), {len(reports) - n_fail} PASS, {n_fail} FAIL, "
          f"{n_excl} excluded by list, {len(usable)} PASS + source-eligible + not excluded")

    if opts.json_out:
        out = {
            "validator": "python/tools/validate_recording.py",
            "supported_schema_versions": list(SUPPORTED_SCHEMA_VERSIONS),
            "allowlist": opts.allowlist,
            "require_eligible": opts.require_eligible,
            "tolerances": {k: getattr(opts, k) for k in
                           ("dt_tol", "dt_abs_tol", "quat_tol", "vel_abs_tol", "vel_rel_tol", "range_min",
                            "range_max", "active_eps", "warn_speed", "warn_yaw_rate")},
            "files": [r.to_dict() for r in reports],
            "exclusions": opts.exclusions or None,
            "summary": {"files": len(reports), "pass": len(reports) - n_fail, "fail": n_fail,
                        "excluded": n_excl, "pass_eligible_not_excluded": [r.exclusion["episode_id"] for r in usable]},
        }
        with open(opts.json_out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
