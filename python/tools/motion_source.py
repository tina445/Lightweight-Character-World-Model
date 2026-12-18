"""motion_source checks for LCWM recordings (standard library only).

PROVISIONAL: the motion_source field is agreed in principle at P1-C1 but the
contract (docs/state_contract.md) has not fixed it yet. This module is only
used when validate_recording.py is run with --allowlist, so the default
validator behaviour does not depend on it.

Expected record shape (as proposed to lead / unity-teacher, P1-C1):

    "meta": {
      "motion_source": {
        "dataset": "cmu",                       # token: cmu | synthetic | mixamo | mixed | unknown
        "dataset_name": "...",                  # optional, free text
        "provider": "huggingface:gbionics/cmu-fbx",
        "revision": "<40-hex commit>",
        "clips": [                              # clips actually blended in this episode
          {"clip": "Walk", "source_clip_id": "16_15",
           "source_sha256": "<64 hex>", "source_frames": [16, 50]}
        ]
      }
    }

Policy (lead, msg_688bb3b8a73b / msg_491154b6e58a):
  - missing or malformed required values  -> FAIL (structure)
  - synthetic / mixamo / mixed / unknown dataset, or any mismatch against the
    allowlist (provider, revision, clip name, source id, sha256, frame range)
    -> training_eligible = False (excluded from training and evaluation)
  - --require-eligible turns "not eligible" into FAIL as well.
"""

import json
import re

ELIGIBLE_DATASET = "cmu"
KNOWN_DATASET_TOKENS = ("cmu", "synthetic", "mixamo", "mixed", "unknown")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def load_allowlist(path):
    with open(path, "r", encoding="utf-8") as f:
        al = json.load(f)
    for k in ("dataset", "provider", "revision", "sources", "clips"):
        if k not in al:
            raise ValueError(f"allowlist {path}: missing key {k!r}")
    return al


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def check_motion_source(ms, allowlist):
    """Return (structure_errors, eligible, reasons, used_clips).

    structure_errors: list of str -> these are FAILs.
    eligible: bool, reasons: list of str explaining ineligibility.
    used_clips: {clip_name: [first, last]} for per-frame debug checks.
    """
    errors, reasons, used = [], [], {}
    if ms is None:
        return ["meta.motion_source missing"], False, ["motion_source missing"], used
    if not isinstance(ms, dict):
        return ["meta.motion_source is not an object"], False, ["motion_source malformed"], used

    dataset = ms.get("dataset")
    if not isinstance(dataset, str) or not dataset:
        errors.append("motion_source.dataset missing or not a string")
    elif dataset not in KNOWN_DATASET_TOKENS:
        reasons.append(f"dataset {dataset!r} is not a known token {list(KNOWN_DATASET_TOKENS)}")

    clips = ms.get("clips")
    if dataset == ELIGIBLE_DATASET:
        # For a CMU claim every identifying value is required.
        for k in ("provider", "revision"):
            if not isinstance(ms.get(k), str) or not ms.get(k):
                errors.append(f"motion_source.{k} missing or not a string")
        if not isinstance(clips, list) or not clips:
            errors.append("motion_source.clips missing, not a list, or empty")
            clips = []
    elif clips is not None and not isinstance(clips, list):
        errors.append("motion_source.clips is not a list")
        clips = []
    else:
        clips = clips or []

    if dataset != ELIGIBLE_DATASET and isinstance(dataset, str) and dataset:
        reasons.append(f"dataset={dataset!r} (only {ELIGIBLE_DATASET!r} can be eligible)")

    if ms.get("provider") not in (None, allowlist["provider"]):
        reasons.append(f"provider {ms.get('provider')!r} != allowlist {allowlist['provider']!r}")
    if ms.get("revision") not in (None, allowlist["revision"]):
        reasons.append(f"revision {ms.get('revision')!r} != allowlist {allowlist['revision']!r}")

    for i, c in enumerate(clips):
        w = f"motion_source.clips[{i}]"
        if not isinstance(c, dict):
            errors.append(f"{w} is not an object")
            continue
        name = c.get("clip")
        sid = c.get("source_clip_id")
        sha = c.get("source_sha256")
        fr = c.get("source_frames")
        bad = False
        if not isinstance(name, str) or not name:
            errors.append(f"{w}.clip missing"); bad = True
        if not isinstance(sid, str) or not sid:
            errors.append(f"{w}.source_clip_id missing"); bad = True
        if not isinstance(sha, str) or not SHA256_RE.match(sha):
            errors.append(f"{w}.source_sha256 missing or not 64 lowercase hex"); bad = True
        if not (isinstance(fr, list) and len(fr) == 2 and all(_is_int(x) for x in fr) and fr[0] <= fr[1]):
            errors.append(f"{w}.source_frames must be [first, last] ints, first <= last"); bad = True
        if bad:
            continue
        used[name] = list(fr)

        ac = allowlist["clips"].get(name)
        if ac is None:
            reasons.append(f"clip {name!r} not in allowlist")
            continue
        if sid != ac["source_clip_id"]:
            reasons.append(f"clip {name!r}: source_clip_id {sid!r} != allowlist {ac['source_clip_id']!r}")
        src = allowlist["sources"].get(sid)
        if src is None:
            reasons.append(f"clip {name!r}: source {sid!r} not in allowlist sources")
        elif sha != src["sha256"]:
            reasons.append(f"clip {name!r}: source_sha256 does not match allowlist for {sid}")
        if list(fr) != list(ac["source_frames"]):
            reasons.append(f"clip {name!r}: source_frames {fr} != allowlist {ac['source_frames']}")
        if "source_file" in c and src is not None and c["source_file"] != src["source_file"]:
            reasons.append(f"clip {name!r}: source_file {c['source_file']!r} != allowlist {src['source_file']!r}")

    unlisted = ms.get("unlisted_clips")
    if unlisted is not None and not isinstance(unlisted, list):
        errors.append("motion_source.unlisted_clips is not a list")
    elif unlisted:
        reasons.append(f"unlisted_clips not empty: {unlisted}")

    eligible = not errors and not reasons
    return errors, eligible, reasons, used


def check_debug_clip_frames(states, used_clips):
    """Optional per-frame provenance (contract 05:30): states[].debug.clip,
    clip_frame (30 Hz frame inside the clip, from 0) and source_frame
    (= source_frames[0] + clip_frame, original CMU frame).

    Only checked when present. Returns list of (t, msg) problems that make the
    episode ineligible (frame claims a clip or frame not covered by motion_source).
    """
    problems = []
    for t, s in enumerate(states):
        dbg = s.get("debug") if isinstance(s, dict) else None
        if not isinstance(dbg, dict) or "clip" not in dbg:
            continue
        clip = dbg.get("clip")
        if clip not in used_clips:
            problems.append((t, f"debug.clip {clip!r} not listed in motion_source.clips"))
            continue
        lo, hi = used_clips[clip]
        cf, sf = dbg.get("clip_frame"), dbg.get("source_frame")
        if cf is not None and (not _is_int(cf) or not (0 <= cf <= hi - lo)):
            problems.append((t, f"debug.clip_frame {cf!r} outside {clip} [0, {hi - lo}]"))
        if sf is not None and (not _is_int(sf) or not (lo <= sf <= hi)):
            problems.append((t, f"debug.source_frame {sf!r} outside {clip} source_frames [{lo}, {hi}]"))
        elif _is_int(cf) and _is_int(sf) and sf != lo + cf:
            problems.append((t, f"debug.source_frame {sf} != {lo} + clip_frame {cf}"))
    return problems
