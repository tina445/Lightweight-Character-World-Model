#!/usr/bin/env python
"""Offline tests for the provisional motion_source check (R8) and validator regressions.

Standard library only, no Unity and no real recording needed:

    C:/Users/user/miniforge3/python.exe -m unittest python/tools/test_motion_source.py -v

Uses the synthetic fixtures in python/tools/fixtures/ and the allowlist in
data/metadata/motion_source_allowlist.json (built by build_motion_source_allowlist.py).
"""

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))

import validate_recording  # noqa: E402

FIXTURES = HERE / "fixtures"
ALLOWLIST = REPO / "data" / "metadata" / "motion_source_allowlist.json"


def run_validator(episode, *flags):
    """Write episode to a temp file, run the validator CLI, return (exit, file report)."""
    with tempfile.TemporaryDirectory() as d:
        ep = Path(d) / "ep.json"
        rp = Path(d) / "report.json"
        ep.write_text(json.dumps(episode), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            code = validate_recording.main([str(ep), "--json", str(rp), *flags])
        return code, json.loads(rp.read_text(encoding="utf-8"))["files"][0]


def cmu_source(allow, names):
    clips = []
    for n in names:
        c = allow["clips"][n]
        src = allow["sources"][c["source_clip_id"]]
        clips.append({"clip": n, "source_clip_id": c["source_clip_id"],
                      "source_sha256": src["sha256"], "source_frames": list(c["source_frames"])})
    return {"dataset": "cmu", "provider": allow["provider"], "revision": allow["revision"], "clips": clips}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.valid = json.loads((FIXTURES / "synthetic_fixture_valid.json").read_text(encoding="utf-8"))
        cls.invalid = json.loads((FIXTURES / "synthetic_fixture_invalid.json").read_text(encoding="utf-8"),
                                 parse_constant=float)
        cls.allow = json.loads(ALLOWLIST.read_text(encoding="utf-8"))
        cls.AL = ("--allowlist", str(ALLOWLIST))

    def with_source(self, ms, drop=False):
        ep = copy.deepcopy(self.valid)
        if drop:
            ep["meta"].pop("motion_source", None)
        else:
            ep["meta"]["motion_source"] = ms
        return ep

    def good(self):
        return cmu_source(self.allow, ["Idle", "Walk", "Run", "SittingDown", "SittingIdle", "StandingUp"])


class DefaultBehaviourUnchanged(Base):
    def test_valid_fixture_passes_without_allowlist(self):
        code, r = run_validator(self.valid)
        self.assertEqual((code, r["result"], r["failed_rules"]), (0, "PASS", []))
        self.assertNotIn("motion_source", r["stats"])

    def test_invalid_fixture_same_rules_without_allowlist(self):
        code, r = run_validator(self.invalid)
        self.assertEqual(code, 1)
        self.assertEqual(r["failure_counts"], {"R1": 2, "R2": 1, "R3": 2, "R4": 1, "R5": 3, "R6": 1})

    def test_missing_source_is_ignored_without_allowlist(self):
        code, r = run_validator(self.with_source(None, drop=True))
        self.assertEqual(r["result"], "PASS")


class Eligible(Base):
    def test_full_cmu_source_is_eligible(self):
        code, r = run_validator(self.with_source(self.good()), *self.AL, "--require-eligible")
        self.assertEqual((code, r["result"]), (0, "PASS"))
        self.assertTrue(r["stats"]["motion_source"]["training_eligible"])

    def test_every_allowlisted_clip_is_eligible(self):
        ms = cmu_source(self.allow, sorted(self.allow["clips"]))
        code, r = run_validator(self.with_source(ms), *self.AL, "--require-eligible")
        self.assertEqual(code, 0, r)

    def test_debug_clip_frames_inside_ranges_stay_eligible(self):
        ep = self.with_source(self.good())
        ep["states"][0]["debug"].update({"clip": "Walk", "clip_frame": 0, "source_frame": 16})
        ep["states"][1]["debug"].update({"clip": "Walk", "clip_frame": 34, "source_frame": 50})
        code, r = run_validator(ep, *self.AL, "--require-eligible")
        self.assertEqual(code, 0, r)


class MissingIsFail(Base):
    def assertR8Fail(self, ep, *extra):
        code, r = run_validator(ep, *self.AL, *extra)
        self.assertEqual(code, 1, r)
        self.assertEqual(r["failed_rules"], ["R8"], r)
        self.assertFalse(r["stats"]["motion_source"]["training_eligible"])

    def test_missing_motion_source(self):
        self.assertR8Fail(self.with_source(None, drop=True))

    def test_cmu_without_revision(self):
        ms = self.good(); del ms["revision"]
        self.assertR8Fail(self.with_source(ms))

    def test_cmu_with_empty_clips(self):
        ms = self.good(); ms["clips"] = []
        self.assertR8Fail(self.with_source(ms))

    def test_clip_without_sha(self):
        ms = self.good(); del ms["clips"][0]["source_sha256"]
        self.assertR8Fail(self.with_source(ms))

    def test_clip_with_bad_frames(self):
        ms = self.good(); ms["clips"][0]["source_frames"] = [50, 16]
        self.assertR8Fail(self.with_source(ms))


class NotEligible(Base):
    """Reported as not eligible; PASS by default, FAIL with --require-eligible."""

    def assertIneligible(self, ms, reason_part):
        ep = self.with_source(ms)
        code, r = run_validator(ep, *self.AL)
        self.assertEqual((code, r["result"]), (0, "PASS"), r)
        info = r["stats"]["motion_source"]
        self.assertFalse(info["training_eligible"])
        self.assertTrue(any(reason_part in x for x in info["reasons"]), info["reasons"])
        code, r = run_validator(ep, *self.AL, "--require-eligible")
        self.assertEqual((code, r["failed_rules"]), (1, ["R8"]), r)

    def test_synthetic_fixture_itself(self):
        self.assertIneligible(self.valid["meta"]["motion_source"], "dataset='synthetic'")

    def test_mixamo(self):
        self.assertIneligible({"dataset": "mixamo", "clips": []}, "dataset='mixamo'")

    def test_mixed(self):
        ms = self.good(); ms["dataset"] = "mixed"
        ms["clips"].append({"clip": "Y Bot@Walking", "source_clip_id": "mixamo_walking",
                            "source_sha256": "0" * 64, "source_frames": [0, 29]})
        self.assertIneligible(ms, "dataset='mixed'")

    def test_unknown_dataset_token(self):
        self.assertIneligible({"dataset": "somewhere"}, "not a known token")

    def test_cmu_claim_with_wrong_hash(self):
        ms = self.good(); ms["clips"][1]["source_sha256"] = "f" * 64
        self.assertIneligible(ms, "source_sha256 does not match")

    def test_cmu_claim_with_other_revision(self):
        ms = self.good(); ms["revision"] = "0" * 40
        self.assertIneligible(ms, "revision")

    def test_cmu_claim_with_other_provider(self):
        ms = self.good(); ms["provider"] = "huggingface:someone/cmu-copy"
        self.assertIneligible(ms, "provider")

    def test_unused_source_16_55(self):
        ms = self.good()
        ms["clips"][2] = {"clip": "Run", "source_clip_id": "16_55",
                          "source_sha256": "74b738c15feefa1bd1d664f63c882238fc8fbe706e10d136eb180f11b22440c6",
                          "source_frames": [1, 45]}
        self.assertIneligible(ms, "source_clip_id '16_55'")

    def test_old_walk_range(self):
        ms = self.good(); ms["clips"][1]["source_frames"] = [1, 117]
        self.assertIneligible(ms, "source_frames [1, 117]")

    def test_unknown_clip_name(self):
        ms = self.good(); ms["clips"][0]["clip"] = "IdleOld"
        self.assertIneligible(ms, "not in allowlist")

    def test_debug_clip_not_declared(self):
        ms = cmu_source(self.allow, ["Walk"])
        ep = self.with_source(ms)
        ep["states"][3]["debug"].update({"clip": "Run", "clip_frame": 5})
        code, r = run_validator(ep, *self.AL)
        self.assertFalse(r["stats"]["motion_source"]["training_eligible"])
        code, r = run_validator(ep, *self.AL, "--require-eligible")
        self.assertEqual(code, 1)

    def test_debug_clip_frame_out_of_range(self):
        ep = self.with_source(self.good())
        ep["states"][3]["debug"].update({"clip": "Walk", "clip_frame": 35})
        code, r = run_validator(ep, *self.AL)
        self.assertTrue(any("outside Walk" in x for x in r["stats"]["motion_source"]["reasons"]))

    def test_debug_source_frame_inconsistent(self):
        ep = self.with_source(self.good())
        ep["states"][3]["debug"].update({"clip": "Walk", "clip_frame": 2, "source_frame": 20})
        code, r = run_validator(ep, *self.AL)
        self.assertTrue(any("!= 16 + clip_frame 2" in x for x in r["stats"]["motion_source"]["reasons"]))

    def test_unlisted_clips_not_eligible(self):
        ms = self.good(); ms["unlisted_clips"] = ["Y Bot@Walking"]
        self.assertIneligible(ms, "unlisted_clips")


class SchemaVersionGate(Base):
    """R7 (contract 05:30, lead msg_e1039567844e): 0.1-draft and 0.1 are supported,
    anything else fails R7 immediately. 0.1 also requires representation=humanpose."""

    def test_supported_list(self):
        self.assertEqual(validate_recording.SUPPORTED_SCHEMA_VERSIONS, ("0.1-draft", "0.1"))

    def test_unsupported_versions_fail_r7_only(self):
        for v in ("0.1.0", "0.2", "0.1-DRAFT", "", None):
            ep = copy.deepcopy(self.valid); ep["schema_version"] = v
            code, r = run_validator(ep)
            self.assertEqual((code, r["failed_rules"], r["stats"]), (1, ["R7"], {}), v)

    def test_unsupported_version_fails_r7_even_with_allowlist(self):
        ep = self.with_source(self.good()); ep["schema_version"] = "0.2"
        code, r = run_validator(ep, *self.AL, "--require-eligible")
        self.assertEqual((code, r["failed_rules"]), (1, ["R7"]))

    def test_v0_1_requires_humanpose(self):
        ep = make_v01(self.valid, self.good()); ep["representation"] = "bone_local_rotation"
        code, r = run_validator(ep)
        self.assertEqual((code, r["failed_rules"]), (1, ["R7"]))


def make_v01(valid, ms):
    """Turn the synthetic valid fixture into a clean 0.1 episode: exact 1/30 s clock,
    velocities recomputed for it, CMU motion_source. Still a synthetic test input."""
    ep = copy.deepcopy(valid)
    ep["schema_version"] = "0.1"
    ep["meta"]["motion_source"] = ms
    prev = None
    for t, st in enumerate(ep["states"]):
        st["time"] = t / 30.0
        p = st["root_position"]
        st["root_velocity"] = [0.0, 0.0, 0.0] if prev is None else [(b - a) * 30.0 for a, b in zip(prev, p)]
        prev = p
    return ep


class Profile01(Base):
    def v01(self):
        return make_v01(self.valid, self.good())

    def run01(self, ep, *flags):
        return run_validator(ep, *flags)

    def test_clean_v01_passes_strict_with_default_allowlist(self):
        code, r = self.run01(self.v01(), "--require-eligible")
        self.assertEqual((code, r["result"]), (0, "PASS"), r["failures"][:5])
        self.assertEqual(r["stats"]["schema_profile"], "0.1")
        self.assertTrue(r["stats"]["motion_source"]["training_eligible"])

    def test_draft_profile_unchanged(self):
        code, r = run_validator(self.valid)
        self.assertEqual(r["stats"]["schema_profile"], "0.1-draft")
        self.assertNotIn("transition_delays", r["stats"])

    def test_jittered_clock_fails_r2(self):
        ep = self.v01()
        for st, orig in zip(ep["states"], self.valid["states"]):
            st["time"] = orig["time"]  # fixture has +/- 0.5 ms jitter
        code, r = self.run01(ep)
        self.assertIn("R2", r["failed_rules"])
        code, r = run_validator(self.valid)  # same clock under 0.1-draft: PASS
        self.assertEqual(r["result"], "PASS")

    def test_sample_rate_must_be_30(self):
        ep = self.v01(); ep["meta"]["sample_rate_hz"] = 25
        code, r = self.run01(ep)
        self.assertIn("R2", r["failed_rules"])

    def test_muscle_count_must_be_95(self):
        ep = self.v01()
        ep["meta"]["muscle_count"] = 94; ep["meta"]["muscle_names"].pop()
        for st in ep["states"]:
            st["muscles"].pop()
        code, r = self.run01(ep)
        self.assertEqual(r["failed_rules"], ["R4"])

    def test_negative_move_forward_fails_only_in_v01(self):
        ep = self.v01(); ep["actions"][5]["moveForward"] = -0.5
        code, r = self.run01(ep)
        self.assertIn("R5", r["failed_rules"])
        ep["schema_version"] = "0.1-draft"
        code, r = run_validator(ep)
        self.assertNotIn("R5", r["failed_rules"])

    def test_gate_turn_without_forward(self):
        ep = self.v01(); ep["actions"][50]["turn"] = 0.3
        code, r = self.run01(ep)
        self.assertTrue(any(f["rule"] == "R5" and "gate" in f["msg"] for f in r["failures"]))

    def test_gate_run_without_forward(self):
        ep = self.v01(); ep["actions"][50]["run"] = 1
        code, r = self.run01(ep)
        self.assertTrue(any(f["rule"] == "R5" and "gate" in f["msg"] for f in r["failures"]))

    def test_gate_sit_and_stand_together(self):
        ep = self.v01(); ep["actions"][60]["sit"] = 1; ep["actions"][60]["stand"] = 1
        code, r = self.run01(ep)
        self.assertTrue(any("sit and stand both 1" in f["msg"] for f in r["failures"]))

    def test_gate_sit_with_movement(self):
        ep = self.v01(); ep["actions"][30]["moveForward"] = 1.0
        code, r = self.run01(ep)
        self.assertTrue(any("sit=1 with movement" in f["msg"] for f in r["failures"]))

    def test_debug_state_gate_is_warning_only(self):
        ep = self.v01(); ep["states"][80]["debug"]["teacher_state"] = "Locomotion"  # stand at t=80
        code, r = self.run01(ep)
        self.assertEqual(r["result"], "PASS")
        self.assertTrue(any("stand=1 while" in w for w in r["warnings"]))

    def test_missing_motion_source_fails_without_flag(self):
        ep = self.v01(); del ep["meta"]["motion_source"]
        code, r = self.run01(ep)
        self.assertEqual((code, r["failed_rules"]), (1, ["R8"]))

    def test_delays_measured_not_enforced(self):
        # fixture: sit at t=30 -> occupied from state 32 (+2); stand at t=80 -> released at 81 (+1).
        # Not 27/11: the validator must not treat the Play observations as a constant.
        code, r = self.run01(self.v01())
        td = r["stats"]["transition_delays"]
        self.assertEqual(td["sit"], [{"t": 30, "delay_steps": 2, "status": "ok", "before": 0, "after": 1}])
        self.assertEqual(td["stand"], [{"t": 80, "delay_steps": 1, "status": "ok", "before": 1, "after": 0}])
        self.assertEqual(r["result"], "PASS")
        self.assertEqual(r["stats"]["chair_delay_check"]["field"], "absent")

    def test_observed_delays_field_matching(self):
        ep = self.v01()
        ep["meta"]["action_semantics"]["observed_chair_delays_steps"] = {"sit": [2], "stand": [1]}
        code, r = self.run01(ep)
        self.assertEqual(r["result"], "PASS", r["failures"][:3])

    def test_observed_delays_field_mismatch_fails(self):
        ep = self.v01()
        ep["meta"]["action_semantics"]["observed_chair_delays_steps"] = {"sit": [27], "stand": [11]}
        code, r = self.run01(ep)
        self.assertEqual(code, 1)
        self.assertEqual(sum("observed_chair_delays_steps" in f["msg"] for f in r["failures"]), 2)

    def test_observed_delays_field_malformed(self):
        ep = self.v01()
        ep["meta"]["action_semantics"]["observed_chair_delays_steps"] = {"sit": "27"}
        code, r = self.run01(ep)
        self.assertIn("R0", r["failed_rules"])

    def test_before_after_one_step(self):
        ep = self.v01()
        ep["states"][33]["chair_occupied"] = 0  # flips back right after the sit transition at 32
        code, r = self.run01(ep)
        self.assertTrue(any("flips back" in f["msg"] for f in r["failures"]), r["failures"][:3])

    def test_unexplained_transition_fails(self):
        ep = self.v01()
        ep["states"][5]["chair_occupied"] = 1  # no sit accepted before t=5
        code, r = self.run01(ep)
        self.assertTrue(any("not explained" in f["msg"] for f in r["failures"]))

    def test_sit_accepted_while_occupied_fails(self):
        ep = self.v01()
        ep["actions"][50]["sit"] = 1  # seated (occupied) at t=50
        code, r = self.run01(ep)
        self.assertTrue(any("already" in f["msg"] for f in r["failures"]))

    def test_truncated_episode_passes_and_reports(self):
        ep = self.v01()
        ep["states"] = ep["states"][:32]   # last state t=31, occupancy would start at 32
        ep["actions"] = ep["actions"][:31]  # sit accepted at t=30 is kept
        ep["meta"]["action_semantics"]["observed_chair_delays_steps"] = {"sit": [], "stand": []}
        code, r = self.run01(ep)
        self.assertEqual(r["result"], "PASS", r["failures"][:3])
        td = r["stats"]["transition_delays"]["sit"]
        self.assertEqual(td, [{"t": 30, "delay_steps": None, "status": "truncated", "before": None, "after": None}])

    def test_older_recording_without_field_passes(self):
        ep = self.v01()
        ep["meta"]["action_semantics"].pop("observed_chair_delays_steps", None)
        code, r = self.run01(ep)
        self.assertEqual((code, r["stats"]["chair_delay_check"]["field"]), (0, "absent"))

    def test_r9_warnings(self):
        ep = self.v01()
        names = ep["meta"]["muscle_names"]
        names[0], names[1] = "Head Nod Down-Up", "Spine Left-Right"
        ep["states"][10]["muscles"][0] = 2.3   # head channel: under 2.5, no warning
        ep["states"][10]["muscles"][1] = 1.6   # other channel: over 1.5, warning
        code, r = self.run01(ep)
        self.assertEqual(r["result"], "PASS")
        self.assertFalse(any("Head Nod" in w for w in r["warnings"]))
        self.assertTrue(any("Spine Left-Right" in w for w in r["warnings"]))
        ep["states"][10]["muscles"][0] = 2.6
        code, r = self.run01(ep)
        self.assertTrue(any("Head Nod" in w for w in r["warnings"]))

    def test_r9_speed_and_yaw_rate(self):
        ep = self.v01()
        st = ep["states"][20]
        st["root_position"] = [st["root_position"][0] + 0.3, 0.0, st["root_position"][2]]
        for i in (20, 21):
            a, b = ep["states"][i - 1]["root_position"], ep["states"][i]["root_position"]
            ep["states"][i]["root_velocity"] = [(y - x) * 30.0 for x, y in zip(a, b)]
        ep["states"][40]["root_rotation"] = [0.0, 1.0, 0.0, 0.0]
        code, r = self.run01(ep)
        self.assertEqual(r["result"], "PASS", r["failures"][:3])
        self.assertTrue(any("root speed" in w for w in r["warnings"]))
        self.assertTrue(any("yaw rate" in w for w in r["warnings"]))


class ClipFrameRanges(Base):
    """Per-clip debug range regression (contract 0.1: clip_frame from 0 inside the clip,
    source_frame = source_frames[0] + clip_frame; Run labels carry a 0.5 cycle offset)."""

    def ep_with_labels(self, labels):
        ep = make_v01(self.valid, cmu_source(self.allow, sorted(self.allow["clips"])))
        for t, (clip, cf) in enumerate(labels):
            lo = self.allow["clips"][clip]["source_frames"][0]
            ep["states"][t]["debug"].update({"clip": clip, "clip_frame": cf, "source_frame": lo + cf})
        return ep

    def test_every_clip_first_and_last_frame_eligible(self):
        labels = []
        for name, c in sorted(self.allow["clips"].items()):
            labels += [(name, 0), (name, c["frames"] - 1)]
        code, r = run_validator(self.ep_with_labels(labels), "--require-eligible")
        self.assertEqual(code, 0, r["stats"].get("motion_source"))

    def test_every_clip_one_past_end_not_eligible(self):
        for name, c in sorted(self.allow["clips"].items()):
            code, r = run_validator(self.ep_with_labels([(name, c["frames"])]))
            self.assertFalse(r["stats"]["motion_source"]["training_eligible"], name)
            self.assertTrue(any(f"outside {name}" in x for x in r["stats"]["motion_source"]["reasons"]), name)

    def test_run_half_cycle_offset_wrap_stays_in_range(self):
        # phase 0 of the synced locomotion cycle maps to Run frame 11.5 -> 11/12; wrap 21, 22, 0, 1.
        n = self.allow["clips"]["Run"]["frames"]
        self.assertEqual(n, 23)
        seq = [int(((k / 30.0) / (n / 30.0) + 0.5) % 1.0 * n) for k in range(60)]
        self.assertEqual(seq[0], 11)
        self.assertTrue(all(0 <= x <= n - 1 for x in seq))
        self.assertIn(22, seq); self.assertIn(0, seq)
        code, r = run_validator(self.ep_with_labels([("Run", x) for x in seq]), "--require-eligible")
        self.assertEqual(code, 0, r["stats"].get("motion_source"))

    def test_unwrapped_run_label_like_indoor01_not_eligible(self):
        # wave2_indoor01 t=187: clip_frame 23 / source_frame 25 on the 23-frame Run clip.
        code, r = run_validator(self.ep_with_labels([("Run", 21), ("Run", 22), ("Run", 23)]), "--require-eligible")
        self.assertEqual((code, r["failed_rules"]), (1, ["R8"]))


class ExclusionReport(Base):
    """Exclusion list is reported next to, and independently of, training_eligible."""

    def write_list(self, d, entries):
        f = Path(d) / "excl.json"
        f.write_text(json.dumps({"excluded": entries}), encoding="utf-8")
        return str(f)

    def test_listed_episode_reported_excluded_but_still_pass_and_eligible(self):
        ep = make_v01(self.valid, self.good())
        with tempfile.TemporaryDirectory() as d:
            lst = self.write_list(d, {"synthetic_fixture_valid": {"category": "diagnostic", "reason": "test"}})
            code, r = run_validator(ep, "--require-eligible", "--exclusions", lst)
        self.assertEqual((code, r["result"]), (0, "PASS"))
        self.assertTrue(r["stats"]["motion_source"]["training_eligible"])
        self.assertEqual((r["exclusion"]["excluded"], r["exclusion"]["category"]), (True, "diagnostic"))

    def test_unlisted_episode_not_excluded(self):
        with tempfile.TemporaryDirectory() as d:
            lst = self.write_list(d, {"other": {"category": "diagnostic", "reason": "x"}})
            code, r = run_validator(self.valid, "--exclusions", lst)
        self.assertEqual(r["exclusion"]["excluded"], False)

    def test_exclusion_does_not_hide_failures(self):
        with tempfile.TemporaryDirectory() as d:
            lst = self.write_list(d, {"synthetic_fixture_invalid": {"category": "superseded_pre_fix", "reason": "x"}})
            code, r = run_validator(self.invalid, "--exclusions", lst)
        self.assertEqual(code, 1)
        self.assertEqual(r["failure_counts"], {"R1": 2, "R2": 1, "R3": 2, "R4": 1, "R5": 3, "R6": 1})
        self.assertTrue(r["exclusion"]["excluded"])

    def test_disabled_list_reports_unknown(self):
        code, r = run_validator(self.valid, "--exclusions", "")
        self.assertIsNone(r["exclusion"]["excluded"])

    def test_repo_list_categories(self):
        lst = json.loads((REPO / "data" / "metadata" / "recording_exclusions.json").read_text(encoding="utf-8"))["excluded"]
        self.assertEqual(lst["wave2_move01"]["category"], "diagnostic")
        for k in ("wave2_indoor01", "wave2_indoor02", "wave2_seat01", "wave2_seat02"):
            self.assertEqual(lst[k]["category"], "superseded_pre_fix", k)
        for k in ("wave2_indoor03", "wave2_seat03", "wave2_seat04"):
            self.assertEqual(lst[k]["category"], "pre_t6b_calibration", k)
        p1t6b = ("p1t6b_indoor04", "p1t6b_phase_chk_0", "p1t6b_phase_chk_1", "p1t6b_phase_chk_2",
                 "p1t6b_phase_chk_3", "p1t6b_seat_wide01", "p1t6b_seat05")
        for k in p1t6b:
            self.assertEqual(lst[k]["category"], "diagnostic", k)
        self.assertEqual(len(lst), 15)
        for k, v in lst.items():
            self.assertEqual(v.get("scope"), ["training", "model_evaluation"], k)
        # exact-ID matching only: unregistered new IDs (e.g. a future T7 episode) are not excluded
        for k in ("p1t7_seat01", "p1t6b_seat06", "wave2_seat05", "p1t6b_indoor04_b"):
            e = validate_recording.lookup_exclusion(f"{k}.json", {"meta": {"episode_id": k}}, lst)
            self.assertIs(e["excluded"], False, k)
        e = validate_recording.lookup_exclusion("p1t6b_seat05.json", {"meta": {}}, lst)
        self.assertIs(e["excluded"], True)

    def test_v01_ignores_range_options(self):
        ep = make_v01(self.valid, self.good()); ep["actions"][5]["moveForward"] = -0.5
        code, r = run_validator(ep, "--range-min", "-1")
        self.assertIn("R5", r["failed_rules"])
        ep = make_v01(self.valid, self.good()); ep["schema_version"] = "0.1-draft"; ep["actions"][5]["moveForward"] = -0.5
        code, r = run_validator(ep, "--range-min", "0")
        self.assertIn("R5", r["failed_rules"])


class AllowlistContent(Base):
    def test_sources_and_exclusions(self):
        self.assertEqual(sorted(self.allow["sources"]),
                         sorted(["113_21", "16_15", "09_01", "16_17", "16_19", "16_41",
                                 "16_44", "16_08", "16_33", "113_15"]))
        for sid in ("16_55", "140_06", "127_03"):
            self.assertIn(sid, self.allow["excluded_sources"])
        self.assertEqual(self.allow["clips"]["Run"]["source_clip_id"], "09_01")
        self.assertEqual(self.allow["clips"]["Walk"]["source_frames"], [16, 50])

    def test_ranges_inside_source_and_skip_tpose(self):
        for name, c in self.allow["clips"].items():
            n = self.allow["sources"][c["source_clip_id"]]["source_frame_count"]
            lo, hi = c["source_frames"]
            self.assertTrue(1 <= lo <= hi <= n - 1, name)
            self.assertEqual(c["frames"], hi - lo + 1, name)


if __name__ == "__main__":
    unittest.main()
