"""P5-M8: static layouts of the p2_cmu_v1 test episodes (seeds 7200-7229) for FocusC test evaluation.

    C:/Users/user/miniforge3/envs/lcwm/python.exe python/tools/p5_test_layouts.py [--check]

Same rule as P5-D4 (preprocess_p5_focus.reconstruct_p2_layout with the P5-D4 room bounds, table half extents and
AABB tolerance from data/metadata/p5_focus_v1_m5_config.json). Inputs (lead_P5-test-protocol 4.2, approved):
  - results/roundtrip/p2_cmu_v1/manifest.json: only the reason=accepted trials with seed 7200-7229, and of each
    only the fields seed, reason, episode_id, decor, tableBounds, tableYaw
  - data/metadata/p5_focus_v1_m5_config.json: existing.room_bounds, existing.table_half_extents,
    existing.table_aabb_tol_m
  - python/preprocess_p5_focus.py: reconstruct_p2_layout
Never read: data/processed/p2_cmu_v1/test.npz, data/raw/p2_cmu_v1/*.json (no GT state of any test episode).

Output data/metadata/p2_cmu_v1_test_layouts.json (p5-focus-layouts-1). "dataset" is p5_focus_v1 so the FocusC
normalization check (model_p5_focus.split_env) passes; "source_dataset" p2_cmu_v1 and "split" test say what it covers.
Link rule: layout_id = episode_id = "p2_cmu_v1_<seed>" (same as p2 train/val in p5_focus_v1_layouts.json).

Before writing, the same code path re-derives the 270 p2 train/val layouts from the same manifest (train/val rows
only) and requires them to equal p5_focus_v1_layouts.json exactly (proves the rule is the D4 rule).
An existing output is never overwritten unless it is byte-identical (--check only compares).
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "python"))
import preprocess_p5_focus as PF  # noqa: E402

CONFIG = "data/metadata/p5_focus_v1_m5_config.json"
MANIFEST = "results/roundtrip/p2_cmu_v1/manifest.json"
CODE = "python/preprocess_p5_focus.py"
TRAIN_LAYOUTS = "data/metadata/p5_focus_v1_layouts.json"
OUT = "data/metadata/p2_cmu_v1_test_layouts.json"
TEST_SEEDS = (7200, 7229)
FIELDS = ("seed", "reason", "episode_id", "decor", "tableBounds", "tableYaw")
PREFIX = "p2_cmu_v1_"
# approved input hashes (lead_P5-test-protocol 4.2, msg_a167d4ef9a39); a different file is refused
EXPECTED_SHA256 = {
    CONFIG: "aadce625e9afb27d95fc50460f805fb0bb3988ec2e2d4e31bbad073a131b1b12",
    MANIFEST: "01d3d737aa7f0698230ef11a33aae372947b0d99edd8af1e5500095da01685cd",
    CODE: "6e89d436166fb7e43f1afce55c6c0925919ac9693b5c90ec395216662a18c880",
}


def sha256(rel):
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def accepted_rows(manifest, lo, hi):
    """seed -> trial projected to FIELDS, reason=accepted only, seeds lo..hi; one accepted trial per seed."""
    rows = {}
    for t in manifest["trials"]:
        sd = t.get("seed")
        if isinstance(sd, int) and lo <= sd <= hi and t.get("reason") == "accepted":
            if sd in rows:
                raise ValueError(f"seed {sd} accepted twice in the manifest")
            rows[sd] = {k: t[k] for k in FIELDS if k in t}
    return rows


def layout_for(row, ex):
    eid = f"{PREFIX}{row['seed']}"
    if row.get("episode_id") != eid:
        raise ValueError(f"seed {row['seed']}: manifest episode_id {row.get('episode_id')!r} != {eid!r}")
    return eid, PF.reconstruct_p2_layout(row, ex["room_bounds"], ex["table_half_extents"],
                                         float(ex.get("table_aabb_tol_m", 1e-3)))


def build():
    for rel, h in EXPECTED_SHA256.items():
        if sha256(rel) != h:
            raise RuntimeError(f"{rel} sha256 {sha256(rel)} differs from the approved input {h}")
    cfg = json.loads((ROOT / CONFIG).read_text(encoding="utf-8"))
    ex = cfg["existing"]
    if ex["layout_mode"] != "manifest_reconstruct" or ex["manifest"] != MANIFEST:
        raise RuntimeError("config is not the P5-D4 manifest_reconstruct setup")
    manifest = json.loads((ROOT / MANIFEST).read_text(encoding="utf-8-sig"))

    # 1) same rule reproduces the D4 p2 train/val layouts exactly (train/val rows only)
    d4 = json.loads((ROOT / TRAIN_LAYOUTS).read_text(encoding="utf-8"))["layouts"]
    n_tv = 0
    for key in ("train_seeds", "val_seeds"):
        lo, hi = ex[key]
        for sd, row in sorted(accepted_rows(manifest, lo, hi).items()):
            eid, lay = layout_for(row, ex)
            if d4.get(eid) != lay:
                raise RuntimeError(f"{eid}: re-derived layout differs from {TRAIN_LAYOUTS}")
            n_tv += 1

    # 2) test layouts
    rows = accepted_rows(manifest, *TEST_SEEDS)
    want = list(range(TEST_SEEDS[0], TEST_SEEDS[1] + 1))
    if sorted(rows) != want:
        raise RuntimeError(f"accepted test seeds {sorted(rows)} != {TEST_SEEDS[0]}..{TEST_SEEDS[1]}")
    layouts = dict(layout_for(rows[sd], ex) for sd in want)
    if set(layouts) & set(d4):
        raise RuntimeError("a test layout id is already in the training layouts file")

    doc = {
        "dataset": "p5_focus_v1",
        "source_dataset": "p2_cmu_v1",
        "split": "test",
        "layout_format": PF.LAYOUT_FORMAT,
        "coordinate_frame": "Unity world XZ metres, Y-up left-handed; yawRad = atan2(fwd.x, fwd.z) CW from +Z viewed from +Y",
        "target_chair_excluded": True,
        "_note": ("P5-M8 test layouts (lead_P5-test-protocol 4.2). 'dataset' = p5_focus_v1 so the FocusC normalization "
                  "check passes; the episodes are p2_cmu_v1 test (seeds 7200-7229). Link rule: layout_id = episode_id = "
                  "p2_cmu_v1_<seed>. No GT state was read (test.npz and raw episode files not opened)."),
        "link_rule": "layout_id = episode_id = p2_cmu_v1_<seed>",
        "rule": "preprocess_p5_focus.reconstruct_p2_layout (P5-D4), 7 decor AABBs + 1 table OBB, target chair excluded",
        "inputs": {
            "code": {"path": CODE, "sha256": EXPECTED_SHA256[CODE], "function": "reconstruct_p2_layout"},
            "config": {"path": CONFIG, "sha256": EXPECTED_SHA256[CONFIG],
                       "used": {"room_bounds": ex["room_bounds"], "table_half_extents": ex["table_half_extents"],
                                "table_aabb_tol_m": ex["table_aabb_tol_m"]}},
            "manifest": {"path": MANIFEST, "sha256": EXPECTED_SHA256[MANIFEST], "rows": "reason=accepted, seed 7200-7229",
                         "fields": list(FIELDS), "n_rows": len(rows)},
            "not_read": ["data/processed/p2_cmu_v1/test.npz", "data/raw/p2_cmu_v1/p2_cmu_v1_72xx.json"],
        },
        "rule_check": {"train_val_layouts_rederived": n_tv, "equal_to": TRAIN_LAYOUTS,
                       "equal_to_sha256": sha256(TRAIN_LAYOUTS)},
        "layouts": layouts,
    }
    return (json.dumps(doc, ensure_ascii=False, indent=1) + "\n").encode("utf-8"), doc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="only rebuild and compare with the existing output")
    a = ap.parse_args(argv)
    data, doc = build()
    out = ROOT / OUT
    if out.exists():
        same = out.read_bytes() == data
        if a.check or same:
            print(json.dumps({"out": OUT, "identical": same, "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}))
            return 0 if same else 1
        raise SystemExit(f"{OUT} exists and differs; not overwritten")
    if a.check:
        raise SystemExit(f"{OUT} does not exist")
    out.write_bytes(data)
    print(json.dumps({"out": OUT, "sha256": hashlib.sha256(data).hexdigest(), "n_layouts": len(doc["layouts"]),
                      "rule_check": doc["rule_check"], "inputs_sha256": {k: v for k, v in EXPECTED_SHA256.items()}},
                     indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
