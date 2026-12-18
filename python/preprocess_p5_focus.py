#!/usr/bin/env python3
"""Phase 5 focus (#29) preprocessing: existing p2_cmu_v1 allowlist + new p5_focus_v1 -> NPZ + norm + metadata + layouts.

Separate from python/preprocess.py (P2 pipeline and outputs stay untouched).

Run from the repository root with the lcwm env (after U4 produces data/raw/p5_focus_v1):

    C:/Users/user/miniforge3/envs/lcwm/python.exe python/preprocess_p5_focus.py \
        --config data/metadata/p5_focus_v1_config.json

Key invariants:
  - Raw files are immutable and NEVER discovered by globbing data/raw.
  - Existing data uses ONLY explicit allowed seed ranges (train 8100..8339, val 8400..8429).
  - Test split and reserved held-out seeds (data/metadata/heldout_plan.json, 7200..7299) are
    hard-refused everywhere.
  - Focus data reads ONLY files named in manifest.jsonl (relative paths inside batch_dir),
    with seed ranges train 91000..94999 and val 95000..95999, group_id strictly disjoint
    between train and val, and layouts.json validated per layout_id.
  - No debug fields (states[*].debug, actions[*].debug) are ever read.
  - Normalization statistics are computed on the train split ONLY.
  - Existing layouts are NEVER fabricated: layout_mode="none" marks has_layout=False and emits
    a clean layout-bearing subset (train_with_layout.npz / val_with_layout.npz) for 5-ch vs
    21-ch comparison; layout_mode="manifest_reconstruct" requires explicit U4-confirmed room
    bounds + table half-extents and verifies reconstructed table AABBs against the manifest;
    layout_mode="layouts_json" reads a U4-exported existing layouts file.
  - Separate outputs:
      data/processed/p5_focus_v1/{train,val,val_existing,val_focus}.npz
      (and {train_with_layout,val_with_layout}.npz when only a subset has verified layouts)
      data/normalization/p5_focus_v1.json (and *_with_layout.json when subset emitted)
      data/metadata/p5_focus_v1_preprocess.json
      data/metadata/p5_focus_v1_layouts.json
"""
import argparse
import contextlib
import io
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "python"))
sys.path.insert(0, str(REPO / "python" / "tools"))
import preprocess as pp  # noqa: E402
import validate_recording as vr  # noqa: E402

PREPROCESS_VERSION = "p5-focus-preprocess-1"
LAYOUT_FORMAT = "p5-focus-layouts-1"
SPLITS = ("train", "val")
REQUIRED_MANIFEST_KEYS = ("seed", "split", "group_id", "scenario", "file", "layout_id")
PROTECTED_FRAGMENTS = ("p2_cmu_v1", "p1t7")


class CheckError(Exception):
    pass


def resolve(root, p):
    p = Path(p)
    return p if p.is_absolute() else root / p


def in_range(seed, r):
    return isinstance(seed, int) and not isinstance(seed, bool) and r[0] <= seed <= r[1]


def _is_finite_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _check_not_protected_output(root, rel_or_abs, label):
    p = resolve(root, rel_or_abs).resolve()
    raw_dir = (root / "data" / "raw").resolve()
    try:
        p.relative_to(raw_dir)
        raise CheckError(f"{label} ({rel_or_abs}) points inside data/raw (immutable)")
    except ValueError:
        pass
    low = str(p).replace("\\", "/").lower()
    for frag in PROTECTED_FRAGMENTS:
        if f"/{frag}" in low or low.endswith(f"/{frag}.json") or f"/{frag}_" in low:
            raise CheckError(f"{label} ({rel_or_abs}) targets protected existing path '{frag}'")


def _validate_range(r, label):
    if not (isinstance(r, list) and len(r) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in r) and r[0] <= r[1]):
        raise CheckError(f"{label} must be [first, last] inclusive ints, got {r!r}")
    return (r[0], r[1])


def _ranges_overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def load_config(path):
    cfg = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if "dataset" not in cfg or not isinstance(cfg["dataset"], str) or not cfg["dataset"].strip():
        raise CheckError("config missing non-empty 'dataset'")
    if "focus" not in cfg and "existing" not in cfg:
        raise CheckError("config must configure at least 'focus' or 'existing'")

    if cfg.get("existing") is not None:
        ex = cfg["existing"]
        for k in ("batch_dir", "manifest", "episode_prefix", "train_seeds", "val_seeds"):
            if k not in ex:
                raise CheckError(f"config.existing missing '{k}'")
        etr = _validate_range(ex["train_seeds"], "existing.train_seeds")
        eva = _validate_range(ex["val_seeds"], "existing.val_seeds")
        if _ranges_overlap(etr, eva):
            raise CheckError(f"existing train/val seed ranges overlap: {etr} vs {eva}")
        lm = ex.get("layout_mode", "none")
        if lm not in ("none", "layouts_json", "manifest_reconstruct"):
            raise CheckError(f"existing.layout_mode must be none|layouts_json|manifest_reconstruct, got {lm!r}")
        if lm == "layouts_json" and not ex.get("layouts_json"):
            raise CheckError("existing.layout_mode='layouts_json' requires existing.layouts_json")
        if lm == "manifest_reconstruct":
            rb = ex.get("room_bounds")
            th = ex.get("table_half_extents")
            if not (isinstance(rb, list) and len(rb) == 4 and all(_is_finite_num(v) for v in rb) and rb[0] < rb[2] and rb[1] < rb[3]):
                raise CheckError("existing.layout_mode='manifest_reconstruct' requires valid existing.room_bounds [xmin,zmin,xmax,zmax]")
            if not (isinstance(th, list) and len(th) == 2 and all(_is_finite_num(v) and float(v) > 0 for v in th)):
                raise CheckError("existing.layout_mode='manifest_reconstruct' requires positive existing.table_half_extents [halfX,halfZ]")
        ex.setdefault("require_complete", True)
        ex.setdefault("table_aabb_tol_m", 1e-3)

    if cfg.get("focus") is not None:
        fc = cfg["focus"]
        for k in ("batch_dir", "manifest_jsonl", "layouts_json", "train_seeds", "val_seeds"):
            if k not in fc:
                raise CheckError(f"config.focus missing '{k}'")
        ftr = _validate_range(fc["train_seeds"], "focus.train_seeds")
        fva = _validate_range(fc["val_seeds"], "focus.val_seeds")
        if _ranges_overlap(ftr, fva):
            raise CheckError(f"focus train/val seed ranges overlap: {ftr} vs {fva}")
        fc.setdefault("require_val_per_scenario", True)

    if cfg.get("existing") is not None and cfg.get("focus") is not None:
        ranges = [
            ("existing.train", tuple(cfg["existing"]["train_seeds"])),
            ("existing.val", tuple(cfg["existing"]["val_seeds"])),
            ("focus.train", tuple(cfg["focus"]["train_seeds"])),
            ("focus.val", tuple(cfg["focus"]["val_seeds"])),
        ]
        for i in range(len(ranges)):
            for j in range(i + 1, len(ranges)):
                if _ranges_overlap(ranges[i][1], ranges[j][1]):
                    raise CheckError(f"seed ranges collide: {ranges[i][0]} {list(ranges[i][1])} vs {ranges[j][0]} {list(ranges[j][1])}")

    ds = cfg["dataset"]
    cfg.setdefault("processed_dir", f"data/processed/{ds}")
    cfg.setdefault("normalization_path", f"data/normalization/{ds}.json")
    cfg.setdefault("metadata_path", f"data/metadata/{ds}_preprocess.json")
    cfg.setdefault("layouts_output_path", f"data/metadata/{ds}_layouts.json")
    cfg.setdefault("heldout_plan", "data/metadata/heldout_plan.json")
    cfg.setdefault("exclusions", "data/metadata/recording_exclusions.json")
    cfg.setdefault("allowlist", "data/metadata/motion_source_allowlist.json")
    cfg.setdefault("require_coverage", True)
    cfg.setdefault("emit_layout_subset_if_partial", True)
    cfg.setdefault("bounds_check_tol_m", 0.05)
    cfg.setdefault("fail_on_out_of_bounds", False)
    return cfg


def _parse_obstacle(ob, ctx):
    if isinstance(ob, dict):
        keys = ("cx", "cz", "halfX", "halfZ", "yawRad")
        if not all(k in ob for k in keys):
            raise CheckError(f"{ctx}: obstacle dict missing keys {keys}")
        vals = [ob[k] for k in keys]
    elif isinstance(ob, list) and len(ob) == 5:
        vals = ob
    else:
        raise CheckError(f"{ctx}: obstacle must be [cx,cz,halfX,halfZ,yawRad], got {ob!r}")
    if not all(_is_finite_num(v) for v in vals):
        raise CheckError(f"{ctx}: non-finite obstacle value {vals!r}")
    cx, cz, hx, hz, yaw = [float(v) for v in vals]
    if hx <= 0.0 or hz <= 0.0:
        raise CheckError(f"{ctx}: obstacle half-extents must be > 0, got ({hx}, {hz})")
    return [cx, cz, hx, hz, yaw]


def _parse_layout_entry(lid, entry, source_tag, ctx):
    if not isinstance(entry, dict):
        raise CheckError(f"{ctx}: layout '{lid}' must be an object")
    b = entry.get("bounds")
    if not (isinstance(b, list) and len(b) == 4 and all(_is_finite_num(v) for v in b)):
        raise CheckError(f"{ctx}: layout '{lid}' bounds must be 4 finite floats [xmin,zmin,xmax,zmax]")
    bounds = [float(v) for v in b]
    if not (bounds[0] < bounds[2] and bounds[1] < bounds[3]):
        raise CheckError(f"{ctx}: layout '{lid}' invalid bounds order {bounds}")
    obs_raw = entry.get("obstacles")
    if not isinstance(obs_raw, list):
        raise CheckError(f"{ctx}: layout '{lid}' obstacles must be a list")
    obstacles = [_parse_obstacle(ob, f"{ctx}:{lid}[{i}]") for i, ob in enumerate(obs_raw)]
    return {"bounds": bounds, "obstacles": obstacles, "source": source_tag}


def load_layouts_file(path, source_tag):
    raw_text = Path(path).read_text(encoding="utf-8-sig")
    data = json.loads(raw_text)
    out = {}
    if isinstance(data, dict) and "layouts" in data:
        inner = data["layouts"]
        if isinstance(inner, dict):
            for lid, entry in inner.items():
                out[str(lid)] = _parse_layout_entry(str(lid), entry, source_tag, str(path))
        elif isinstance(inner, list):
            for i, entry in enumerate(inner):
                if not isinstance(entry, dict) or not entry.get("layout_id"):
                    raise CheckError(f"{path}: layouts[{i}] missing 'layout_id'")
                lid = str(entry["layout_id"])
                if lid in out:
                    raise CheckError(f"{path}: duplicate layout_id '{lid}'")
                out[lid] = _parse_layout_entry(lid, entry, source_tag, str(path))
        else:
            raise CheckError(f"{path}: 'layouts' must be dict or list")
    elif isinstance(data, dict):
        for lid, entry in data.items():
            if str(lid).startswith("_"):
                continue
            out[str(lid)] = _parse_layout_entry(str(lid), entry, source_tag, str(path))
    else:
        raise CheckError(f"{path}: top-level JSON must be an object")
    if not out:
        raise CheckError(f"{path}: no layouts found")
    return out, pp.sha256_file(path)


def reconstruct_p2_layout(trial, room_bounds, table_half_extents, aabb_tol_m):
    """Deterministically reconstruct static obstacles for a p2_cmu_v1 episode from its manifest trial.

    Obstacles: 7 world-axis-aligned decor AABBs (sek1..4, bed1, bed2, tumba_fur; yawRad=0)
               + 1 rotated Table1 OBB (target chair excluded).
    Verifies reconstructed table OBB world AABB against manifest tableBounds within aabb_tol_m.
    """
    decor = trial.get("decor")
    if not isinstance(decor, list) or len(decor) != 7:
        raise CheckError(f"{trial.get('episode_id')}: expected 7 decor bounds in manifest, got {len(decor) if isinstance(decor, list) else decor!r}")
    obstacles = []
    for i, b in enumerate(decor):
        c = b.get("m_Center") or {}
        e = b.get("m_Extent") or {}
        vals = [c.get("x"), c.get("z"), e.get("x"), e.get("z"), 0.0]
        obstacles.append(_parse_obstacle(vals, f"{trial.get('episode_id')}:decor[{i}]"))

    tb = trial.get("tableBounds") or {}
    tc = tb.get("m_Center") or {}
    te = tb.get("m_Extent") or {}
    tyaw_deg = trial.get("tableYaw")
    if not (_is_finite_num(tyaw_deg) and all(_is_finite_num(v) for v in (tc.get("x"), tc.get("z"), te.get("x"), te.get("z")))):
        raise CheckError(f"{trial.get('episode_id')}: incomplete tableBounds/tableYaw in manifest")
    yaw_rad = math.radians(float(tyaw_deg))
    # Wrap to (-pi, pi]
    yaw_rad = math.atan2(math.sin(yaw_rad), math.cos(yaw_rad))
    hx, hz = float(table_half_extents[0]), float(table_half_extents[1])
    pred_ex = abs(math.cos(yaw_rad)) * hx + abs(math.sin(yaw_rad)) * hz
    pred_ez = abs(math.sin(yaw_rad)) * hx + abs(math.cos(yaw_rad)) * hz
    err_x = abs(pred_ex - float(te["x"]))
    err_z = abs(pred_ez - float(te["z"]))
    if max(err_x, err_z) > aabb_tol_m:
        raise CheckError(
            f"{trial.get('episode_id')}: reconstructed table AABB mismatch "
            f"(err_x={err_x:.6f}m, err_z={err_z:.6f}m > tol {aabb_tol_m}m)"
        )
    obstacles.append(_parse_obstacle([float(tc["x"]), float(tc["z"]), hx, hz, yaw_rad], f"{trial.get('episode_id')}:table"))
    return {
        "bounds": [float(v) for v in room_bounds],
        "obstacles": obstacles,
        "source": "p2_cmu_v1_manifest_reconstruct",
    }


def _safe_rel_path(batch_dir, root, rel_str, ctx):
    if not isinstance(rel_str, str) or not rel_str.strip():
        raise CheckError(f"{ctx}: 'file' must be a non-empty relative string")
    norm = rel_str.replace("\\", "/")
    p_rel = Path(norm)
    if p_rel.is_absolute() or (len(norm) >= 2 and norm[1] == ":") or ".." in p_rel.parts:
        raise CheckError(f"{ctx}: 'file' must be a safe relative path, got {rel_str!r}")
    bdir_res = batch_dir.resolve()
    cand = (batch_dir / p_rel).resolve()
    try:
        cand.relative_to(bdir_res)
        if cand.is_file():
            return cand
    except ValueError:
        pass
    # Fallback: allow repo-relative path if it still resolves inside batch_dir
    cand_root = (root / p_rel).resolve()
    try:
        cand_root.relative_to(bdir_res)
        if cand_root.is_file():
            return cand_root
    except ValueError:
        pass
    raise CheckError(f"{ctx}: file '{rel_str}' not found inside {batch_dir}")


def load_focus_manifest_jsonl(path, batch_dir, root, fc, held, layouts):
    rows = []
    errors = []
    raw_lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    for line_no, raw in enumerate(raw_lines, start=1):
        s = raw.strip()
        if not s:
            continue
        ctx = f"{Path(path).name}:{line_no}"
        try:
            obj = json.loads(s)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{ctx}: invalid JSON ({e})")
            continue
        if not isinstance(obj, dict):
            errors.append(f"{ctx}: row must be a JSON object")
            continue
        miss = [k for k in REQUIRED_MANIFEST_KEYS if k not in obj]
        if miss:
            errors.append(f"{ctx}: missing required key(s) {miss}")
            continue
        if "reason" in obj and obj["reason"] not in (None, "", "accepted"):
            errors.append(f"{ctx}: non-accepted trial reason={obj['reason']!r} must not be in manifest")
            continue
        if obj.get("accepted") is False:
            errors.append(f"{ctx}: accepted=false row must not be in manifest")
            continue
        seed = obj["seed"]
        split = obj["split"]
        group_id = obj["group_id"]
        scenario = obj["scenario"]
        layout_id = obj["layout_id"]
        if not (isinstance(seed, int) and not isinstance(seed, bool)):
            errors.append(f"{ctx}: seed must be int, got {seed!r}")
            continue
        if split not in SPLITS:
            errors.append(f"{ctx}: split must be 'train' or 'val' (test forbidden), got {split!r}")
            continue
        if in_range(seed, held):
            errors.append(f"{ctx}: held-out reserved seed {seed} forbidden")
            continue
        expected_range = fc["train_seeds"] if split == "train" else fc["val_seeds"]
        if not in_range(seed, expected_range):
            errors.append(f"{ctx}: seed {seed} outside focus.{split}_seeds {expected_range}")
            continue
        if not isinstance(group_id, str) or not group_id.strip():
            errors.append(f"{ctx}: group_id must be a non-empty string")
            continue
        if not isinstance(scenario, str) or not scenario.strip():
            errors.append(f"{ctx}: scenario must be a non-empty string")
            continue
        if not isinstance(layout_id, str) or not layout_id.strip():
            errors.append(f"{ctx}: layout_id must be a non-empty string")
            continue
        if layout_id not in layouts:
            errors.append(f"{ctx}: layout_id '{layout_id}' not found in layouts.json")
            continue
        try:
            fpath = _safe_rel_path(batch_dir, root, obj["file"], ctx)
        except CheckError as e:
            errors.append(str(e))
            continue
        rows.append({
            "source": "p5_focus_v1",
            "path": fpath,
            "seed": seed,
            "split": split,
            "group_id": group_id.strip(),
            "scenario": scenario.strip(),
            "layout_id": layout_id.strip(),
            "has_layout": True,
            "manifest_row": obj,
        })
    if not rows and not errors:
        errors.append(f"{path}: manifest.jsonl has no entries")
    return rows, errors


def load_existing_allowlist(ex, root, held):
    """Build explicit existing episode entries ONLY from allowed train/val seed ranges (never globs)."""
    errors = []
    bdir = resolve(root, ex["batch_dir"])
    man_path = resolve(root, ex["manifest"])
    manifest = json.loads(man_path.read_text(encoding="utf-8-sig"))
    etr = tuple(ex["train_seeds"])
    eva = tuple(ex["val_seeds"])
    if _ranges_overlap(etr, held) or _ranges_overlap(eva, held):
        raise CheckError(f"existing seed range overlaps held-out reserved range {list(held)}")

    allowed_train = set(range(etr[0], etr[1] + 1))
    allowed_val = set(range(eva[0], eva[1] + 1))
    allowed_all = allowed_train | allowed_val

    # Filter manifest strictly to allowed_all so test/reserved entries are never touched
    accepted = {}
    for t in manifest.get("trials", []):
        sd = t.get("seed")
        if t.get("reason") == "accepted" and sd in allowed_all:
            if sd in accepted:
                errors.append(f"existing manifest: seed {sd} accepted twice")
            accepted[sd] = t

    ext_layouts = {}
    ext_layouts_sha = None
    lmode = ex.get("layout_mode", "none")
    if lmode == "layouts_json":
        ext_layouts, ext_layouts_sha = load_layouts_file(resolve(root, ex["layouts_json"]), "p2_cmu_v1_layouts_json")

    rows = []
    prefix = ex["episode_prefix"]
    for split, seeds in (("train", sorted(allowed_train)), ("val", sorted(allowed_val))):
        for sd in seeds:
            if in_range(sd, held):
                errors.append(f"existing: reserved held-out seed {sd} forbidden")
                continue
            m = accepted.get(sd)
            if m is None:
                if ex.get("require_complete", True):
                    errors.append(f"existing {split}: seed {sd} not accepted in manifest")
                continue
            eid = f"{prefix}{sd}"
            fpath = bdir / f"{eid}.json"
            if not fpath.is_file():
                errors.append(f"existing {split}: allowed file missing {fpath}")
                continue
            layout_id = ""
            has_layout = False
            if lmode == "layouts_json":
                if eid not in ext_layouts:
                    errors.append(f"existing {eid}: missing from existing.layouts_json")
                    continue
                layout_id = eid
                has_layout = True
            elif lmode == "manifest_reconstruct":
                try:
                    ext_layouts[eid] = reconstruct_p2_layout(
                        m, ex["room_bounds"], ex["table_half_extents"], float(ex.get("table_aabb_tol_m", 1e-3))
                    )
                    layout_id = eid
                    has_layout = True
                except CheckError as e:
                    errors.append(str(e))
                    continue
            rows.append({
                "source": "p2_cmu_v1",
                "path": fpath.resolve(),
                "seed": sd,
                "split": split,
                "group_id": f"p2_cmu_v1_ep_{sd}",
                "scenario": str(m.get("sequence") or "unknown"),
                "layout_id": layout_id,
                "has_layout": has_layout,
                "manifest_row": m,
            })
    return rows, ext_layouts, {"manifest_sha256": pp.sha256_file(man_path), "manifest_revision": manifest.get("revision"),
                               "layout_mode": lmode, "layouts_json_sha256": ext_layouts_sha}, errors


def run_validator(files, root, cfg, tmp_json):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = vr.main([
            *map(str, files),
            "--require-eligible",
            "--json", str(tmp_json),
            "--allowlist", str(resolve(root, cfg["allowlist"])),
            "--exclusions", str(resolve(root, cfg["exclusions"])),
        ])
    rep = json.loads(Path(tmp_json).read_text(encoding="utf-8"))
    return code, rep, buf.getvalue()


def collect(cfg, root):
    """Read, validate, check and encode explicit allowlist + focus manifest episodes. Raises CheckError on any violation."""
    errors = []
    for key in ("processed_dir", "normalization_path", "metadata_path", "layouts_output_path"):
        _check_not_protected_output(root, cfg[key], key)

    heldout = json.loads(resolve(root, cfg["heldout_plan"]).read_text(encoding="utf-8"))
    hr = heldout["reserved_seed_range"]
    held = (int(hr["first"]), int(hr["last"]))

    entries = []
    layouts = {}
    meta_inputs = {"heldout_reserved_seed_range": list(held)}

    if cfg.get("existing") is not None:
        ex_rows, ex_layouts, ex_info, ex_err = load_existing_allowlist(cfg["existing"], root, held)
        errors.extend(ex_err)
        entries.extend(ex_rows)
        layouts.update(ex_layouts)
        meta_inputs["existing"] = {
            "batch_dir": cfg["existing"]["batch_dir"],
            "manifest": cfg["existing"]["manifest"],
            "train_seeds": cfg["existing"]["train_seeds"],
            "val_seeds": cfg["existing"]["val_seeds"],
            **ex_info,
        }

    if cfg.get("focus") is not None:
        fc = cfg["focus"]
        fbdir = resolve(root, fc["batch_dir"])
        flay_path = resolve(root, fc["layouts_json"])
        fman_path = resolve(root, fc["manifest_jsonl"])
        fc_layouts, flay_sha = load_layouts_file(flay_path, "p5_focus_v1")
        overlap_lids = set(layouts) & set(fc_layouts)
        if overlap_lids:
            errors.append(f"layout_id collision between existing and focus: {sorted(overlap_lids)[:10]}")
        layouts.update(fc_layouts)
        fc_rows, fc_err = load_focus_manifest_jsonl(fman_path, fbdir, root, fc, held, fc_layouts)
        errors.extend(fc_err)
        entries.extend(fc_rows)
        meta_inputs["focus"] = {
            "batch_dir": fc["batch_dir"],
            "manifest_jsonl": fc["manifest_jsonl"],
            "manifest_jsonl_sha256": pp.sha256_file(fman_path),
            "layouts_json": fc["layouts_json"],
            "layouts_json_sha256": flay_sha,
            "train_seeds": fc["train_seeds"],
            "val_seeds": fc["val_seeds"],
        }

    if errors:
        raise CheckError("\n".join(errors))
    if not entries:
        raise CheckError("no episodes selected")

    # Run contract validator on the explicit file list only
    files = [e["path"] for e in entries]
    with tempfile.TemporaryDirectory(prefix="lcwm_p5f_val_") as td:
        vcode, vrep, vtext = run_validator(files, root, cfg, Path(td) / "report.json")
    vby = {str(Path(r["file"]).resolve()): r for r in vrep.get("files", [])}

    eps = []
    seen_id, seen_seed, seen_sha, seen_content = {}, {}, {}, {}
    group_splits = {}
    ref_names = ref_scale = None
    bounds_tol = float(cfg.get("bounds_check_tol_m", 0.05))
    fail_oob = bool(cfg.get("fail_on_out_of_bounds", False))

    for ent in entries:
        p = ent["path"]
        raw = p.read_bytes()
        fsha = pp.sha256_bytes(raw)
        try:
            d = json.loads(raw.decode("utf-8-sig"))
        except Exception as e:  # noqa: BLE001
            errors.append(f"{p.name}: cannot parse JSON ({e})")
            continue
        meta = d.get("meta") or {}
        eid = meta.get("episode_id")
        gen = meta.get("generator") or {}
        seed = gen.get("seed")
        r = vby.get(str(p.resolve())) or {}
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
        if not isinstance(seed, int) or isinstance(seed, bool):
            errors.append(f"{p.name}: meta.generator.seed must be int, got {seed!r}")
        elif seed != ent["seed"]:
            errors.append(f"{p.name}: meta.generator.seed {seed} != manifest seed {ent['seed']}")
        if in_range(seed, held):
            errors.append(f"{p.name}: held-out reserved seed {seed} forbidden")
        if not isinstance(eid, str) or not eid:
            errors.append(f"{p.name}: missing meta.episode_id")
        if ref_names is None:
            ref_names, ref_scale = meta.get("muscle_names"), meta.get("human_scale")
        else:
            if meta.get("muscle_names") != ref_names:
                errors.append(f"{p.name}: muscle_names differ from the first episode")
            if meta.get("human_scale") != ref_scale:
                errors.append(f"{p.name}: human_scale {meta.get('human_scale')} != {ref_scale}")

        # Manifest field consistency
        mrow = ent["manifest_row"]
        if ent["source"] == "p2_cmu_v1":
            if mrow.get("episode_id") != eid:
                errors.append(f"{p.name}: episode_id {eid} != manifest {mrow.get('episode_id')}")
            if mrow.get("sha256") != fsha:
                errors.append(f"{p.name}: sha256 differs from existing manifest")
            if mrow.get("sequence") != gen.get("sequence"):
                errors.append(f"{p.name}: sequence {gen.get('sequence')} != manifest {mrow.get('sequence')}")
            if mrow.get("states") != len(d.get("states", [])):
                errors.append(f"{p.name}: states {len(d.get('states', []))} != manifest {mrow.get('states')}")
        else:
            if mrow.get("episode_id") and mrow["episode_id"] != eid:
                errors.append(f"{p.name}: episode_id {eid} != manifest.jsonl {mrow['episode_id']}")
            if mrow.get("sha256") and mrow["sha256"] != fsha:
                errors.append(f"{p.name}: sha256 differs from manifest.jsonl")
            if mrow.get("states") is not None and mrow["states"] != len(d.get("states", [])):
                errors.append(f"{p.name}: states {len(d.get('states', []))} != manifest.jsonl {mrow['states']}")

        # Duplicates across ALL episodes (train + val, existing + focus)
        for key, table, label in ((eid, seen_id, "episode_id"), (seed, seen_seed, "seed"), (fsha, seen_sha, "file sha256")):
            if key in table:
                errors.append(f"{p.name}: duplicate {label} {key} (also {table[key]})")
            table[key] = p.name

        # Group separation (train vs val)
        gid = ent["group_id"]
        if gid in group_splits and group_splits[gid] != ent["split"]:
            errors.append(f"{p.name}: group_id '{gid}' spans both '{group_splits[gid]}' and '{ent['split']}'")
        else:
            group_splits[gid] = ent["split"]

        # Encode states / actions / env (NEVER reads debug fields)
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
            sv = pp.encode_states(states)
            av = pp.encode_actions(actions)
            ev = pp.encode_env(d["environment"])
            tm = np.array([s["time"] for s in states], np.float64)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{p.name}: cannot encode ({e})")
            continue

        for nm, arr in (("state", sv), ("action", av), ("env", ev), ("time", tm)):
            if not np.all(np.isfinite(arr)):
                errors.append(f"{p.name}: non-finite {nm} value")

        csha = pp.sha256_bytes(np.ascontiguousarray(sv.astype(np.float32)).tobytes())
        if csha in seen_content:
            errors.append(f"{p.name}: identical state content to {seen_content[csha]}")
        seen_content[csha] = p.name

        oob_count = 0
        oob_max_m = 0.0
        chair_obs_warn = False
        if ent["has_layout"]:
            lay = layouts[ent["layout_id"]]
            xmin, zmin, xmax, zmax = lay["bounds"]
            rx, rz = sv[:, 0], sv[:, 2]
            ex_x = np.maximum(0.0, np.maximum(xmin - rx, rx - xmax))
            ex_z = np.maximum(0.0, np.maximum(zmin - rz, rz - zmax))
            ex_any = np.maximum(ex_x, ex_z)
            oob_mask = ex_any > bounds_tol
            oob_count = int(np.sum(oob_mask))
            oob_max_m = float(np.max(ex_any)) if len(ex_any) else 0.0
            if fail_oob and oob_count > 0:
                errors.append(f"{p.name}: {oob_count} state(s) outside layout '{ent['layout_id']}' bounds by up to {oob_max_m:.4f} m")
            if bool(meta.get("chair_enabled")):
                ax, az = float(ev[0]), float(ev[2])
                for cx, cz, hx, hz, _ in lay["obstacles"]:
                    if math.hypot(cx - ax, cz - az) < 0.15 and max(hx, hz) < 0.35:
                        chair_obs_warn = True

        rq = np.array([s["root_rotation"] for s in states], np.float64)
        eps.append({
            "file": p.name,
            "episode_id": eid,
            "seed": seed,
            "split": ent["split"],
            "source": ent["source"],
            "group_id": gid,
            "scenario": ent["scenario"],
            "layout_id": ent["layout_id"],
            "has_layout": ent["has_layout"],
            "sha256": fsha,
            "sequence": gen.get("sequence"),
            "chair_enabled": bool(meta.get("chair_enabled")),
            "states": sv,
            "actions": av,
            "env": ev,
            "time": tm,
            "root_tilt_max": float(np.max(np.abs(rq[:, [0, 2]]))),
            "oob_states": oob_count,
            "oob_max_m": oob_max_m,
            "chair_obstacle_warning": chair_obs_warn,
            "raw_states": states,
            "raw_env": d["environment"],
        })

    # Split non-emptiness, coverage, and per-scenario val coverage checks
    for s in SPLITS:
        sel = [e for e in eps if e["split"] == s]
        if not sel:
            errors.append(f"split {s}: empty")
            continue
        cov = pp.coverage(np.concatenate([e["actions"] for e in sel]))
        if cfg.get("require_coverage", True) and not all(cov.values()):
            errors.append(f"split {s}: missing behaviour {[k for k, v in cov.items() if not v]}")

    if cfg.get("focus") is not None and cfg["focus"].get("require_val_per_scenario", True):
        fc_train_sc = {e["scenario"] for e in eps if e["source"] == "p5_focus_v1" and e["split"] == "train"}
        fc_val_sc = {e["scenario"] for e in eps if e["source"] == "p5_focus_v1" and e["split"] == "val"}
        miss_sc = sorted(fc_train_sc - fc_val_sc)
        if miss_sc:
            errors.append(f"focus val missing scenario(s) present in focus train: {miss_sc}")

    if errors:
        raise CheckError("\n".join(errors))

    used_lids = {e["layout_id"] for e in eps if e["has_layout"]}
    used_layouts = {k: layouts[k] for k in sorted(used_lids)}
    return eps, used_layouts, {
        "validator_exit_code": vcode,
        "validator_text": vtext,
        "heldout": held,
        "muscle_names": ref_names,
        "human_scale": ref_scale,
        "inputs": meta_inputs,
    }


def pack_split(eps):
    base = pp.pack_split(eps)
    base["sources"] = np.array([e["source"] for e in eps])
    base["group_ids"] = np.array([e["group_id"] for e in eps])
    base["scenarios"] = np.array([e["scenario"] for e in eps])
    base["layout_ids"] = np.array([e["layout_id"] for e in eps])
    base["has_layout"] = np.array([e["has_layout"] for e in eps], dtype=bool)
    return base


def _idle_and_sit_stand_stats(eps):
    max_idle = 0
    ep_idle_180 = 0
    total_idle_steps = 0
    total_unocc_idle_steps = 0
    delays = []
    for e in eps:
        a = e["actions"]
        s = e["states"]
        is_idle = np.all(a == 0.0, axis=1)
        is_unocc_idle = is_idle & (s[:-1, -1] < 0.5)
        total_idle_steps += int(is_idle.sum())
        total_unocc_idle_steps += int(is_unocc_idle.sum())
        run_len = 0
        ep_max = 0
        for flag in is_unocc_idle:
            if flag:
                run_len += 1
                if run_len > ep_max:
                    ep_max = run_len
            else:
                run_len = 0
        if ep_max > max_idle:
            max_idle = ep_max
        if ep_max >= 180:
            ep_idle_180 += 1

        sits = np.nonzero(a[:, 3] > 0.5)[0]
        stands = np.nonzero(a[:, 4] > 0.5)[0]
        si = 0
        for t_sit in sits:
            while si < len(stands) and stands[si] <= t_sit:
                si += 1
            if si < len(stands):
                delays.append(int(stands[si] - t_sit))
                si += 1

    delay_summary = {"count": len(delays)}
    if delays:
        arr = np.array(delays, dtype=np.int64)
        delay_summary.update({
            "min": int(arr.min()),
            "p25": float(np.quantile(arr, 0.25)),
            "median": float(np.quantile(arr, 0.50)),
            "p75": float(np.quantile(arr, 0.75)),
            "max": int(arr.max()),
            "count_53_60": int(np.sum((arr >= 53) & (arr <= 60))),
            "count_61_180": int(np.sum((arr >= 61) & (arr <= 180))),
            "count_gt_180": int(np.sum(arr > 180)),
        })
    return {
        "idle_steps": total_idle_steps,
        "unoccupied_idle_steps": total_unocc_idle_steps,
        "max_unoccupied_idle_streak": max_idle,
        "episodes_with_idle_streak_ge_180": ep_idle_180,
        "sit_to_stand_delays_steps": delay_summary,
    }


def focus_split_summary(eps, layouts):
    if not eps:
        return {}
    s = pp.split_summary(eps)
    by_src, by_sc = {}, {}
    for e in eps:
        by_src[e["source"]] = by_src.get(e["source"], 0) + 1
        by_sc[e["scenario"]] = by_sc.get(e["scenario"], 0) + 1
    with_lay = [e for e in eps if e["has_layout"]]
    obs_counts = [len(layouts[e["layout_id"]]["obstacles"]) for e in with_lay]
    s["sources"] = by_src
    s["scenarios"] = dict(sorted(by_sc.items()))
    s["unique_groups"] = len({e["group_id"] for e in eps})
    s["layout_coverage"] = {
        "episodes_with_layout": len(with_lay),
        "fraction": float(len(with_lay) / len(eps)),
        "obstacle_count_min": int(min(obs_counts)) if obs_counts else 0,
        "obstacle_count_max": int(max(obs_counts)) if obs_counts else 0,
        "oob_states_total": int(sum(e["oob_states"] for e in with_lay)),
        "oob_max_m": float(max((e["oob_max_m"] for e in with_lay), default=0.0)),
        "chair_obstacle_warnings": int(sum(e["chair_obstacle_warning"] for e in with_lay)),
    }
    s["focus_diagnostics"] = _idle_and_sit_stand_stats(eps)
    return s


def build_norm(dataset_name, train_eps, train_pack, names, binary):
    smean, sstd, sconst = pp.norm_stats(train_pack["states"], binary)
    emean, estd, econst = pp.norm_stats(train_pack["env"], [False] * 5)
    return {
        "dataset": dataset_name,
        "preprocess_version": PREPROCESS_VERSION,
        "computed_on": "train",
        "train_episodes": [e["episode_id"] for e in train_eps],
        "train_states": int(len(train_pack["states"])),
        "state": {
            "names": names,
            "mean": smean.tolist(),
            "std": sstd.tolist(),
            "binary": binary,
            "constant_channels": [names[i] for i in sconst],
        },
        "env": {
            "names": pp.ENV_NAMES,
            "mean": emean.tolist(),
            "std": estd.tolist(),
            "constant_channels": [pp.ENV_NAMES[i] for i in econst],
        },
        "action": {
            "names": list(pp.ACTION_KEYS),
            "normalized": False,
            "note": "actions are bounded by the contract and kept as recorded",
        },
        "rule": (
            "x_norm = (x - mean) / std. Binary channels: mean 0, std 1 (unchanged). "
            f"Continuous channels with train std < {pp.STD_EPS}: std set to 1 and listed as constant."
        ),
    }


def _verify_pack_offsets(pack):
    so, ao = pack["ep_state_offsets"], pack["ep_action_offsets"]
    if not np.array_equal(np.diff(so), np.diff(ao) + 1):
        raise CheckError("pack_split invariant failed: ep_state_offsets != ep_action_offsets + 1")
    if not np.array_equal(pack["trans_next_state_idx"], pack["trans_state_idx"] + 1):
        raise CheckError("pack_split invariant failed: trans_next_state_idx != trans_state_idx + 1")
    ep = pack["trans_episode"]
    if len(ep) > 0:
        if not np.all(pack["trans_state_idx"] >= so[ep]):
            raise CheckError("pack_split invariant failed: trans_state_idx < ep start")
        if not np.all(pack["trans_next_state_idx"] <= so[ep + 1] - 1):
            raise CheckError("pack_split invariant failed: trans_next_state_idx crosses episode")
        if not np.all(pack["trans_action_idx"] - ao[ep] == pack["trans_state_idx"] - so[ep]):
            raise CheckError("pack_split invariant failed: trans_action_idx offset mismatch")


def write_outputs(cfg, root, eps, layouts, info, command, dry_run=False):
    names, groups, binary = pp.state_layout(info["muscle_names"])
    sort_key = lambda e: (0 if e["source"] == "p2_cmu_v1" else 1, e["seed"])  # noqa: E731
    by = {s: sorted([e for e in eps if e["split"] == s], key=sort_key) for s in SPLITS}
    val_existing = [e for e in by["val"] if e["source"] == "p2_cmu_v1"]
    val_focus = [e for e in by["val"] if e["source"] == "p5_focus_v1"]

    split_lists = {"train": by["train"], "val": by["val"]}
    if val_existing:
        split_lists["val_existing"] = val_existing
    if val_focus:
        split_lists["val_focus"] = val_focus

    packs = {}
    for sname, elist in split_lists.items():
        pk = pack_split(elist)
        _verify_pack_offsets(pk)
        packs[sname] = pk

    norm = build_norm(cfg["dataset"], by["train"], packs["train"], names, binary)

    # Optional layout-bearing subset when only a strict subset has verified layouts (no fake distances!)
    train_lay = [e for e in by["train"] if e["has_layout"]]
    val_lay = [e for e in by["val"] if e["has_layout"]]
    emit_subset = (
        cfg.get("emit_layout_subset_if_partial", True)
        and len(train_lay) > 0
        and len(val_lay) > 0
        and (len(train_lay) < len(by["train"]) or len(val_lay) < len(by["val"]))
    )
    subset_packs = {}
    subset_norm = None
    if emit_subset:
        subset_packs["train_with_layout"] = pack_split(train_lay)
        subset_packs["val_with_layout"] = pack_split(val_lay)
        for pk in subset_packs.values():
            _verify_pack_offsets(pk)
        subset_norm = build_norm(f"{cfg['dataset']}_with_layout", train_lay, subset_packs["train_with_layout"], names, binary)

    rt = pp.roundtrip_errors(eps, groups)
    train_groups = {e["group_id"] for e in by["train"]}
    val_groups = {e["group_id"] for e in by["val"]}
    train_seeds = {e["seed"] for e in by["train"]}
    val_seeds = {e["seed"] for e in by["val"]}

    layouts_doc = {
        "dataset": cfg["dataset"],
        "layout_format": LAYOUT_FORMAT,
        "coordinate_frame": "Unity world XZ metres, Y-up left-handed; yawRad = atan2(fwd.x, fwd.z) CW from +Z viewed from +Y",
        "target_chair_excluded": True,
        "layouts": layouts,
    }

    npz_sha = {}
    subset_npz_sha = {}
    npath = resolve(root, cfg["normalization_path"])
    mpath = resolve(root, cfg["metadata_path"])
    lpath = resolve(root, cfg["layouts_output_path"])
    pdir = resolve(root, cfg["processed_dir"])
    subset_npath = npath.with_name(f"{npath.stem}_with_layout{npath.suffix}")

    if not dry_run:
        pdir.mkdir(parents=True, exist_ok=True)
        for sname, pk in packs.items():
            f = pdir / f"{sname}.npz"
            np.savez(f, **pk)
            npz_sha[sname] = pp.sha256_file(f)
        for sname, pk in subset_packs.items():
            f = pdir / f"{sname}.npz"
            np.savez(f, **pk)
            subset_npz_sha[sname] = pp.sha256_file(f)

        npath.parent.mkdir(parents=True, exist_ok=True)
        npath.write_text(json.dumps(norm, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if emit_subset and subset_norm is not None:
            subset_npath.write_text(json.dumps(subset_norm, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

        lpath.parent.mkdir(parents=True, exist_ok=True)
        lpath.write_text(json.dumps(layouts_doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    tools = {}
    for rel in ("python/preprocess_p5_focus.py", "python/preprocess.py", "python/dataset.py",
                "python/tools/validate_recording.py", "python/tools/motion_source.py"):
        tp = REPO / rel
        if tp.is_file():
            tools[rel] = pp.sha256_file(tp)

    meta = {
        "dataset": cfg["dataset"],
        "preprocess_version": PREPROCESS_VERSION,
        "schema_version": "0.1",
        "representation": "humanpose",
        "dry_run": bool(dry_run),
        "command": command,
        "config": cfg,
        "sample_rate_hz": 30,
        "human_scale": info["human_scale"],
        "state_dim": len(names),
        "env_dim": 5,
        "action_dim": 5,
        "state_channels": names,
        "state_groups": groups,
        "state_binary": binary,
        "env_channels": pp.ENV_NAMES,
        "action_channels": list(pp.ACTION_KEYS),
        "alignment": "transition k: states[trans_state_idx[k]] + actions[trans_action_idx[k]] -> states[trans_next_state_idx[k]], same episode trans_episode[k]",
        "excluded_fields": "every debug object (states[*].debug, actions[*].debug incl. raw_action) is never read",
        "checks": {
            "no_test_split": True,
            "no_reserved_seed_overlap": True,
            "seed_disjoint_train_val": len(train_seeds & val_seeds) == 0,
            "group_disjoint_train_val": len(train_groups & val_groups) == 0,
            "train_only_normalization": True,
            "no_debug_fields_read": True,
            "all_offsets_verified": True,
            "validator_exit_code": info["validator_exit_code"],
        },
        "totals": {
            "episodes": len(eps),
            "states": int(sum(len(e["states"]) for e in eps)),
            "transitions": int(sum(len(e["actions"]) for e in eps)),
            "existing_states": int(sum(len(e["states"]) for e in eps if e["source"] == "p2_cmu_v1")),
            "focus_states": int(sum(len(e["states"]) for e in eps if e["source"] == "p5_focus_v1")),
            "episodes_with_layout": int(sum(e["has_layout"] for e in eps)),
        },
        "splits": {
            sname: {
                "episodes": [e["episode_id"] for e in elist],
                "seeds": [e["seed"] for e in elist],
                "npz": f"{cfg['processed_dir']}/{sname}.npz",
                "npz_sha256": npz_sha.get(sname),
                "summary": focus_split_summary(elist, layouts),
            }
            for sname, elist in split_lists.items()
        },
        "layout_subset": (
            {
                "emitted": True,
                "train_npz": f"{cfg['processed_dir']}/train_with_layout.npz",
                "train_npz_sha256": subset_npz_sha.get("train_with_layout"),
                "val_npz": f"{cfg['processed_dir']}/val_with_layout.npz",
                "val_npz_sha256": subset_npz_sha.get("val_with_layout"),
                "normalization_path": str(subset_npath.relative_to(root)).replace("\\", "/") if not dry_run and subset_npath.is_relative_to(root) else str(subset_npath),
                "train_episodes": len(train_lay),
                "train_states": int(sum(len(e["states"]) for e in train_lay)),
                "val_episodes": len(val_lay),
                "val_states": int(sum(len(e["states"]) for e in val_lay)),
            }
            if emit_subset
            else {"emitted": False, "all_episodes_have_layout": all(e["has_layout"] for e in eps)}
        ),
        "layouts": {
            "path": cfg["layouts_output_path"],
            "sha256": pp.sha256_file(lpath) if not dry_run else None,
            "count": len(layouts),
        },
        "normalization": {
            "path": cfg["normalization_path"],
            "sha256": pp.sha256_file(npath) if not dry_run else None,
            "state_constant_channels": norm["state"]["constant_channels"],
            "env_constant_channels": norm["env"]["constant_channels"],
        },
        "inputs": info["inputs"],
        "roundtrip_max_error": rt,
        "tool_sha256": tools,
    }

    if not dry_run:
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return meta


def main(argv=None, root=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="focus preprocess config JSON (see data/metadata/p5_focus_v1_config.json)")
    ap.add_argument("--dry-run", action="store_true", help="validate and check everything without writing output files")
    args = ap.parse_args(argv)
    root = Path(root) if root else REPO
    command = "python/preprocess_p5_focus.py " + " ".join(argv if argv is not None else sys.argv[1:])
    try:
        cfg = load_config(resolve(root, args.config))
        eps, layouts, info = collect(cfg, root)
        meta = write_outputs(cfg, root, eps, layouts, info, command, dry_run=args.dry_run)
    except CheckError as e:
        print("PREPROCESS_P5_FOCUS REFUSED (nothing written):\n" + str(e), file=sys.stderr)
        return 1

    print(json.dumps({
        "dry_run": args.dry_run,
        "totals": meta["totals"],
        "splits": {
            k: {m: v["summary"].get(m) for m in ("episodes", "states", "transitions", "unique_groups", "sources", "scenarios")}
            for k, v in meta["splits"].items()
        },
        "layout_subset": meta["layout_subset"],
        "checks": meta["checks"],
        "roundtrip_max_error": meta["roundtrip_max_error"],
    }, ensure_ascii=False, indent=1))
    if not args.dry_run:
        print("wrote", cfg["processed_dir"], cfg["normalization_path"], cfg["metadata_path"], cfg["layouts_output_path"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
