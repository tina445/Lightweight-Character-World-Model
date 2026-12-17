#!/usr/bin/env python
"""Build data/metadata/motion_source_allowlist.json from the current CMU clip list.

Standard library only. Run from the repository root:

    C:/Users/user/miniforge3/python.exe python/tools/build_motion_source_allowlist.py [--hf-check]

Inputs (read only):
  TrainWorld/Assets/LCWM/Animations/CMU/cmu_clips.json     clips actually used (unity-teacher)
  results/roundtrip/cmu_convert/frame_map.json             converted frame mapping (unity-teacher)
  results/roundtrip/cmu_analysis/sha256_vs_hf.txt          unity-teacher hash comparison
  TrainWorld/Assets/LCWM/Sandbox/CMU/<id>.fbx               local original FBX files

Independent checks done here:
  - SHA-256 and size of every used local FBX, compared with cmu_clips.json and
    sha256_vs_hf.txt (must be MATCH there).
  - --hf-check: HEAD on the pinned HF revision, compare X-Linked-ETag / X-Linked-Size.
  - Source frame count parsed from the FBX itself (AnimationCurve KeyTime, 30 Hz grid),
    then 1 <= first <= last <= count-1 (frame 0 is the T-pose and is excluded),
    frame_map.json first/last/frames agree, and the 30 Hz grid has no missing key.
The allowlist is written only when every check passes. Exit 1 otherwise.
"""

import argparse
import datetime
import hashlib
import http.client
import json
import struct
import sys
import zlib
from pathlib import Path

FBX_TICKS_PER_SECOND = 46186158000
RATE = 30


# ---------------------------------------------------------------- FBX (binary) key times

def _read_props(buf, pos, n):
    """Parse n FBX properties; return (list of values or None for unneeded, new pos)."""
    out = []
    for _ in range(n):
        tc = chr(buf[pos]); pos += 1
        if tc in "YCIFDL":
            size = {"Y": 2, "C": 1, "I": 4, "F": 4, "D": 8, "L": 8}[tc]
            out.append(None); pos += size
        elif tc in "fdlib":
            length, enc, clen = struct.unpack_from("<III", buf, pos); pos += 12
            raw = buf[pos:pos + clen]; pos += clen
            if tc == "l":
                data = zlib.decompress(raw) if enc == 1 else raw
                out.append(struct.unpack(f"<{length}q", data))
            else:
                out.append(None)
        elif tc in "SR":
            (ln,) = struct.unpack_from("<I", buf, pos); pos += 4
            out.append(bytes(buf[pos:pos + ln]) if tc == "S" else None); pos += ln
        else:
            raise ValueError(f"unknown FBX property type {tc!r} at {pos - 1}")
    return out, pos


def fbx_key_times(path):
    """Return a list of KeyTime arrays (ticks) from every AnimationCurve node."""
    buf = Path(path).read_bytes()
    if not buf.startswith(b"Kaydara FBX Binary  \x00"):
        raise ValueError("not a binary FBX")
    (version,) = struct.unpack_from("<I", buf, 23)
    wide = version >= 7500
    hdr = struct.Struct("<QQQB" if wide else "<IIIB")
    curves = []

    def walk(pos, end, parent):
        while pos < end:
            end_off, nprops, _plen, nlen = hdr.unpack_from(buf, pos)
            if end_off == 0:
                return
            name = bytes(buf[pos + hdr.size: pos + hdr.size + nlen]).decode("ascii", "replace")
            p = pos + hdr.size + nlen
            props, p = _read_props(buf, p, nprops)
            if name == "KeyTime" and parent == "AnimationCurve" and props and props[0] is not None:
                curves.append(props[0])
            if p < end_off:
                walk(p, end_off, name)
            pos = end_off

    walk(27, len(buf), None)
    return curves


def fbx_frame_info(path):
    curves = fbx_key_times(path)
    if not curves:
        raise ValueError("no AnimationCurve KeyTime found")
    step = FBX_TICKS_PER_SECOND / RATE
    frames, off_grid = set(), 0
    for kt in curves:
        for tk in kt:
            f = tk / step
            r = round(f)
            if abs(f - r) > 1e-3:
                off_grid += 1
            frames.add(r)
    lo, hi = min(frames), max(frames)
    missing = [f for f in range(lo, hi + 1) if f not in frames]
    return {"curves": len(curves), "first_frame": lo, "last_frame": hi,
            "frame_count": hi - lo + 1, "missing_frames": len(missing), "off_grid_keys": off_grid}


# ---------------------------------------------------------------- hashes / HF

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sha_report(path):
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split(None, 3)
        if len(parts) >= 4:
            out[parts[0]] = {"size": int(parts[1]), "sha256": parts[2], "status": parts[3]}
    return out


def hf_head(provider, revision, source_file):
    repo = provider.split(":", 1)[1]
    conn = http.client.HTTPSConnection("huggingface.co", timeout=30)
    conn.request("HEAD", f"/datasets/{repo}/resolve/{revision}/{source_file}",
                 headers={"User-Agent": "lcwm-allowlist-check"})
    r = conn.getresponse()
    etag = (r.getheader("X-Linked-ETag") or "").strip('"')
    size = r.getheader("X-Linked-Size")
    conn.close()
    return r.status, etag, int(size) if size else None


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clips", default="TrainWorld/Assets/LCWM/Animations/CMU/cmu_clips.json")
    ap.add_argument("--frame-map", default="results/roundtrip/cmu_convert/frame_map.json")
    ap.add_argument("--sha-report", default="results/roundtrip/cmu_analysis/sha256_vs_hf.txt")
    ap.add_argument("--source-dir", default="TrainWorld/Assets/LCWM/Sandbox/CMU")
    ap.add_argument("--out", default="data/metadata/motion_source_allowlist.json")
    ap.add_argument("--hf-check", action="store_true", help="HEAD each used file on the pinned HF revision")
    args = ap.parse_args()

    problems = []
    cc = json.loads(Path(args.clips).read_text(encoding="utf-8"))
    fm = json.loads(Path(args.frame_map).read_text(encoding="utf-8"))
    rep = parse_sha_report(args.sha_report)

    if cc.get("dataset") != "cmu":
        problems.append(f"cmu_clips.json dataset={cc.get('dataset')!r}, expected 'cmu'")
    for k in ("provider", "revision"):
        if cc.get(k) != fm.get(k):
            problems.append(f"{k}: cmu_clips.json {cc.get(k)!r} != frame_map.json {fm.get(k)!r}")
    if fm.get("sample_rate_hz") != RATE:
        problems.append(f"frame_map sample_rate_hz={fm.get('sample_rate_hz')!r} != {RATE}")
    fm_clips = {c["clip"]: c for c in fm.get("clips", [])}

    sources, clips = {}, {}
    print(f"provider={cc['provider']} revision={cc['revision']}")
    for c in cc["clips"]:
        name, sid = c["clip"], c["source_clip_id"]
        first, last = c["source_frames"]
        if not c.get("source_frames_inclusive", False):
            problems.append(f"{name}: source_frames_inclusive is not true")
        if sid not in sources:
            fbx = Path(args.source_dir) / f"{sid}.fbx"
            if not fbx.exists():
                problems.append(f"{sid}: local file {fbx} missing")
                continue
            size, sha = fbx.stat().st_size, sha256_file(fbx)
            info = fbx_frame_info(fbx)
            r = rep.get(sid)
            entry = {"source_file": c["source_file"], "size_bytes": size, "sha256": sha,
                     "source_frame_count": info["frame_count"],
                     "frame_count_evidence": f"FBX AnimationCurve KeyTime parse: {info['curves']} curves, "
                                             f"frames {info['first_frame']}..{info['last_frame']} at {RATE} Hz, "
                                             f"missing {info['missing_frames']}, off-grid keys {info['off_grid_keys']}",
                     "unity_report": f"sha256_vs_hf.txt: {r['status']}" if r else "sha256_vs_hf.txt: absent"}
            if r is None or r["status"] != "MATCH" or r["sha256"] != sha or r["size"] != size:
                problems.append(f"{sid}: sha256_vs_hf.txt entry {r} does not match local {size} {sha}")
            if info["first_frame"] != 0 or info["missing_frames"] or info["off_grid_keys"]:
                problems.append(f"{sid}: FBX key grid not clean ({entry['frame_count_evidence']})")
            if args.hf_check:
                status, etag, hsize = hf_head(cc["provider"], cc["revision"], c["source_file"])
                entry["hf_linked_etag"] = etag
                entry["hf_linked_size"] = hsize
                entry["hf_head_status"] = status
                if etag != sha or hsize != size:
                    problems.append(f"{sid}: HF X-Linked-ETag/Size {etag} {hsize} != local {sha} {size}")
            sources[sid] = entry
            print(f"  source {sid:7s} {size:7d} B sha256 {sha} frames {info['frame_count']}"
                  + (f" HF {status} {'MATCH' if etag == sha and hsize == size else 'MISMATCH'}" if args.hf_check else ""))
        src = sources[sid]
        if c["source_sha256"] != src["sha256"]:
            problems.append(f"{name}: cmu_clips.json sha256 != local {sid}")
        if c["source_file"] != src["source_file"]:
            problems.append(f"{name}: source_file differs between clips of the same source")
        n = src["source_frame_count"]
        if not (1 <= first <= last <= n - 1):
            problems.append(f"{name}: source_frames [{first}, {last}] outside [1, {n - 1}] (frame 0 = T-pose)")
        m = fm_clips.get(name)
        if m is None:
            problems.append(f"{name}: not in frame_map.json")
        elif (m["source"], m["source_first_frame"], m["source_last_frame"], m["frames"]) != (sid, first, last, last - first + 1):
            problems.append(f"{name}: frame_map.json {m['source']} {m['source_first_frame']}-{m['source_last_frame']} "
                            f"({m['frames']}f) != cmu_clips.json {sid} {first}-{last} ({last - first + 1}f)")
        clips[name] = {"source_clip_id": sid, "source_frames": [first, last], "source_frames_inclusive": True,
                       "frames": last - first + 1, "loop_pose": bool(c.get("loop_pose", False))}
        print(f"  clip   {name:12s} {sid:7s} f{first}-{last} ({last - first + 1}f){' loop_pose' if c.get('loop_pose') else ''}")

    # Shared inclusive boundaries between consecutive segments of one source (e.g. 113_15).
    shared = []
    by_src = {}
    for name, c in clips.items():
        by_src.setdefault(c["source_clip_id"], []).append((c["source_frames"][0], c["source_frames"][1], name))
    for sid, segs in by_src.items():
        segs.sort()
        for (a0, a1, an), (b0, b1, bn) in zip(segs, segs[1:]):
            if a1 == b0:
                shared.append(f"{sid}: {an} last frame f{a1} == {bn} first frame f{b0}")
            elif a1 > b0:
                problems.append(f"{sid}: {an} f{a0}-{a1} overlaps {bn} f{b0}-{b1} by more than one frame")
    for s in shared:
        print(f"  note: shared inclusive boundary {s}")

    excluded = {sid: f"listed in sha256_vs_hf.txt ({r['status']}) but not used by current cmu_clips.json"
                for sid, r in rep.items() if sid not in sources}

    if problems:
        print("\nFAILED, allowlist not written:")
        for p in problems:
            print(f"  - {p}")
        return 1

    out = {
        "_note": "PROVISIONAL until state_contract v0.1 fixes meta.motion_source. Built by "
                 "python/tools/build_motion_source_allowlist.py; edit by re-running it, not by hand.",
        "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "inputs": {"clips": args.clips, "frame_map": args.frame_map, "sha_report": args.sha_report,
                   "source_dir": args.source_dir, "hf_check": args.hf_check},
        "dataset": "cmu",
        "dataset_name": cc.get("dataset_name"),
        "provider": cc["provider"],
        "revision": cc["revision"],
        "sample_rate_hz": RATE,
        "sources": sources,
        "clips": clips,
        "shared_boundaries": shared,
        "excluded_sources": excluded,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nOK: {len(sources)} sources, {len(clips)} clips, excluded {sorted(excluded)} -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
