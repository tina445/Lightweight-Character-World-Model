#!/usr/bin/env python
"""Write SYNTHETIC FIXTURES (합성 픽스처) for testing validate_recording.py.

These files are NOT a dataset and NOT Unity output. Values are made up:
muscle names/count are placeholders, poses are not anatomical.

    C:/Users/user/miniforge3/python.exe python/tools/make_sample_recording.py [--out python/tools/fixtures]

Writes:
  synthetic_fixture_valid.json    should PASS every rule
  synthetic_fixture_invalid.json  injected violations, see INJECTED below
"""

import argparse
import copy
import json
import math
from pathlib import Path

RATE = 30
T = 120  # actions; states = T + 1
FIXTURE_MUSCLE_COUNT = 95  # placeholder, NOT HumanTrait.MuscleCount

# rule -> list of (where, description). Used by the log / manual check.
INJECTED = {
    "R1": [("actions[-1]", "last action removed -> len(states) != len(actions)+1"),
           ("states[100].t", "t=101 instead of 100")],
    "R2": [("states[40].time", "time goes backwards (character is seated, so R6 is unaffected)")],
    "R3": [("states[50].root_rotation", "quaternion scaled to norm 1.1"),
           ("states[55].muscles[3]", "NaN")],
    "R4": [("states[60].muscles", "one muscle dropped (94 != 95)")],
    "R5": [("actions[15].run", "run=2"),
           ("actions[16].moveForward", "moveForward=1.5"),
           ("states[70].chair_occupied", "chair_occupied=0.5")],
    "R6": [("states[10].root_velocity", "+0.5 m/s on x")],
}


def yaw_quat(yaw):
    """Unity Y-up quaternion [x, y, z, w] for a rotation of `yaw` rad around Y."""
    return [0.0, math.sin(yaw / 2), 0.0, math.cos(yaw / 2)]


def build_valid():
    dt = 1.0 / RATE
    # Script: walk 0..29, sit impulse at 30, seated 32..80, stand impulse at 80,
    # walk 82.., run from 95.
    actions = []
    for t in range(T):
        a = {"t": t, "moveForward": 0.0, "turn": 0.0, "run": 0, "sit": 0, "stand": 0}
        if t < 30:
            a["moveForward"] = 1.0
            a["turn"] = 0.2
        elif t == 30:
            a["sit"] = 1
        elif t == 80:
            a["stand"] = 1
        elif t >= 82:
            a["moveForward"] = 1.0
            a["run"] = 1 if t >= 95 else 0
        actions.append(a)

    states = []
    pos = [0.0, 0.0, 0.0]
    yaw = 0.0
    prev_pos = None
    for t in range(T + 1):
        # Small deterministic jitter on the clock (+/- 0.5 ms) to exercise dt stats.
        time = t * dt + 0.0005 * math.sin(t * 1.7)
        if t > 0:
            a = actions[t - 1]
            speed = 1.4 * a["moveForward"] * (2.5 if a["run"] else 1.0)
            yaw += a["turn"] * 1.5 * dt
            step_dt = time - states[-1]["time"]
            pos = [pos[0] + math.sin(yaw) * speed * step_dt, 0.0, pos[2] + math.cos(yaw) * speed * step_dt]
            vel = [(b - c) / step_dt for b, c in zip(pos, prev_pos)]
        else:
            vel = [0.0, 0.0, 0.0]
        seated = 32 <= t <= 80
        q = yaw_quat(yaw)
        states.append({
            "t": t,
            "time": time,
            "root_position": list(pos),
            "root_rotation": q,
            "root_velocity": vel,
            "body_position": [pos[0], 0.5 if seated else 0.95, pos[2]],
            "body_rotation": q,
            "muscles": [round(0.5 * math.sin(0.1 * t + 0.3 * m), 6) for m in range(FIXTURE_MUSCLE_COUNT)],
            "chair_occupied": 1 if seated else 0,
            "debug": {"teacher_state": "SittingIdle" if seated else ("Run" if t >= 96 else "Locomotion"),
                      "hips_world_position": [pos[0], 0.5 if seated else 0.95, pos[2]]},
        })
        prev_pos = list(pos)

    return {
        "schema_version": "0.1-draft",
        "representation": "humanpose",
        "meta": {
            "episode_id": "synthetic_fixture_valid",
            "created_at": "2026-12-17T00:00:00+09:00",
            "scene": "SYNTHETIC_FIXTURE",
            "unity_version": None,
            "univrm_version": None,
            "avatar_asset": None,
            "sample_rate_hz": RATE,
            "human_scale": None,
            "muscle_count": FIXTURE_MUSCLE_COUNT,
            "muscle_names": [f"fixture_muscle_{m:03d}" for m in range(FIXTURE_MUSCLE_COUNT)],
            "action_semantics": {"sit": "impulse", "stand": "impulse"},
            "chair_enabled": True,
            "generator": {"type": "synthetic_fixture", "seed": None, "sequence": "make_sample_recording.py"},
            # Synthetic fixtures are their own source: never training-eligible.
            "motion_source": {"dataset": "synthetic", "dataset_name": "make_sample_recording.py", "clips": []},
            "note": "합성 픽스처 (synthetic fixture): validate_recording.py 테스트용. 데이터셋이 아니며 Unity 기록이 아니다. muscle 이름·개수는 자리표시자다.",
        },
        "environment": {
            "chair_prefab": None,
            "sit_anchor_position": [0.0, 0.0, 1.2],
            "sit_anchor_rotation": yaw_quat(math.pi),
        },
        "states": states,
        "actions": actions,
    }


def build_invalid(valid):
    d = copy.deepcopy(valid)
    d["meta"]["episode_id"] = "synthetic_fixture_invalid"
    d["meta"]["note"] = ("합성 픽스처 (synthetic fixture), 규칙 위반을 일부러 넣었다: "
                         + "; ".join(f"{r}: {w} {desc}" for r, items in INJECTED.items() for w, desc in items))
    s, a = d["states"], d["actions"]
    a.pop()                                            # R1
    s[100]["t"] = 101                                  # R1
    s[40]["time"] = s[39]["time"] - 0.01               # R2
    s[50]["root_rotation"] = [x * 1.1 for x in s[50]["root_rotation"]]  # R3
    s[55]["muscles"][3] = float("nan")                 # R3
    s[60]["muscles"].pop()                             # R4
    a[15]["run"] = 2                                   # R5
    a[16]["moveForward"] = 1.5                         # R5
    s[70]["chair_occupied"] = 0.5                      # R5
    s[10]["root_velocity"][0] += 0.5                   # R6
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "fixtures"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    valid = build_valid()
    invalid = build_invalid(valid)
    for name, d in (("synthetic_fixture_valid.json", valid), ("synthetic_fixture_invalid.json", invalid)):
        with open(out / name, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)  # NaN is written as the JSON extension token NaN
        print(f"wrote {out / name}")


if __name__ == "__main__":
    main()
