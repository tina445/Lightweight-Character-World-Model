// LCWM P5-U4 — Deterministic seed/group/scenario specification, room/OBB layout model, and JSON/JSONL serializers
// for the focused data augmentation dataset (data/raw/p5_focus_v1/).
// Separate mode compatible with existing TeacherScene / TeacherController / StateRecorder / CmuRoom; does NOT modify
// ActionSequenceGenerator, P1/P2/U3 scripts, or existing datasets.
// Limitation: TeacherController has no physical wall/furniture collision response (sliding/blocking); obstacle_stop
// episodes generate collision-free approach, deceleration, stopping, and optional turn-away trajectories only.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using UnityEngine;

namespace LCWM
{
    public static class P5FocusSpec
    {
        public const string BatchName = "p5_focus_v1";
        public const string PilotBatchName = "p5_focus_v1_pilot";
        public const string SpecRevision = "P5-U4-v1 / T6b-CMU / Furniture_ges1 studio v1 / schema 0.1";
        public const string TablePrefabPath = "Assets/Tables and Chairs/Prefabs/Table1.prefab";
        public const float TableScaleFactor = 0.78f;

        // Seed boundaries (inclusive) per P5-focus.md; strictly disjoint from 7101..7112, 7200..7299, 8100..8429.
        public const int TrainSeedMin = 91000;
        public const int TrainSeedMax = 94999;
        public const int ValSeedMin = 95000;
        public const int ValSeedMax = 95999;
        public const int PilotTrainSeedBase = 94900;
        public const int PilotValSeedBase = 95900;

        // Distance-sensor inner-wall bounds [xmin, zmin, xmax, zmax] in Unity world meters.
        // Unified with InteractiveScene P2IndoorRoom/Interior (Plane001 inset 0.45 m, Box065 min.x cap, before
        // CharacterRadius subtraction; furniture OBBs before radius expansion). MaxDiff(InteractiveScene vs CmuRoom) = 0.00000000 m.
        public const float WallInsetM = 0.45f;
        public const float RoomMinX = -5.752563f;
        public const float RoomMinZ = -5.782439f;
        public const float RoomMaxX = 5.711513f;
        public const float RoomMaxZ = 5.782439f;

        // Generator static-decor placement envelope (matches CmuRoom/P2 Inside() so wall-backed decor such as tumba_fur
        // at min.x=-5.7575 m fits cleanly along the wall; separated from sensor bounds written to layouts.json).
        public const float GenPlacementMinX = -5.95f;
        public const float GenPlacementMinZ = -5.95f;
        public const float GenPlacementMaxX = 5.70f;
        public const float GenPlacementMaxZ = 5.95f;

        // Measured from Table1.prefab at scale 0.78 in Unity (matches p2_cmu_v1 manifest tableBounds to 0.000001 m).
        public const float TableLocalCenterX = -0.000027f;
        public const float TableLocalCenterZ = 0.000141f;
        public const float TableHalfX = 0.807084f;
        public const float TableHalfZ = 0.376832f;

        // Minimum root-to-wall / root-to-obstacle clearance (m) for collision-free verification.
        public const float RootClearanceM = 0.24f;
        public const float FurnitureMarginM = 0.06f;

        // TeacherController sit->stand acceptance contract: SittingIdle starts at states[t_sit+53], so earliest
        // accepted stand action is actions[t_sit+53] (delta = t_stand - t_sit >= 53).
        public const int EarliestStandDelta = 53;
        public const int EarlyStandMaxDelta = 60;
        public const int VariedLongMinDelta = 61;
        public const int VariedLongMaxDelta = 180;

        // Scenarios
        public const string ScenLongIdle = "long_idle";
        public const string ScenChairFrontNoSit = "chair_front_no_sit";
        public const string ScenSitEarlyStand = "sit_early_stand";
        public const string ScenSitVariedLong = "sit_varied_long";
        public const string ScenSitRepeat = "sit_repeat";
        public const string ScenLocoRepeat = "loco_repeat";
        public const string ScenObstacleStop = "obstacle_stop";

        public static readonly string[] AllScenarios =
        {
            ScenLongIdle,
            ScenChairFrontNoSit,
            ScenSitEarlyStand,
            ScenSitVariedLong,
            ScenSitRepeat,
            ScenLocoRepeat,
            ScenObstacleStop
        };

        public static readonly string[] DecorNames =
        {
            "sek1", "sek2", "sek3", "sek4", "bed1", "bed2", "tumba_fur"
        };

        public const string CoordinateSystem = "unity_world_m_y_up";
        public const string YawConvention = "unity_euler_y_rad: local_to_world x=cx+cos(y)*lx+sin(y)*lz, z=cz-sin(y)*lx+cos(y)*lz; world_to_local lx=cos(y)*(wx-cx)-sin(y)*(wz-cz), lz=sin(y)*(wx-cx)+cos(y)*(wz-cz)";

        public struct Obb2D
        {
            public string name;
            public float cx, cz, halfX, halfZ, yawRad;

            public static Obb2D FromWorldAabb(string name, Bounds b)
            {
                return new Obb2D
                {
                    name = name,
                    cx = b.center.x,
                    cz = b.center.z,
                    halfX = b.extents.x,
                    halfZ = b.extents.z,
                    yawRad = 0f
                };
            }

            public static Obb2D FromTable(Vector3 tablePos, float tableYawDeg)
            {
                float yawRad = WrapYawRad(tableYawDeg * Mathf.Deg2Rad);
                float c = Mathf.Cos(yawRad), s = Mathf.Sin(yawRad);
                return new Obb2D
                {
                    name = "table",
                    cx = tablePos.x + c * TableLocalCenterX + s * TableLocalCenterZ,
                    cz = tablePos.z - s * TableLocalCenterX + c * TableLocalCenterZ,
                    halfX = TableHalfX,
                    halfZ = TableHalfZ,
                    yawRad = yawRad
                };
            }

            public Bounds ToWorldAabb(float height = 2f)
            {
                float c = Mathf.Abs(Mathf.Cos(yawRad));
                float s = Mathf.Abs(Mathf.Sin(yawRad));
                float ex = c * halfX + s * halfZ;
                float ez = s * halfX + c * halfZ;
                return new Bounds(new Vector3(cx, height * 0.5f, cz), new Vector3(ex * 2f, height, ez * 2f));
            }
        }

        public sealed class LayoutRecord
        {
            public string layoutId;
            public float[] bounds = { RoomMinX, RoomMinZ, RoomMaxX, RoomMaxZ };
            public List<Obb2D> obstacles = new List<Obb2D>(); // static furniture OBBs only; target chair excluded
            public Vector3 chairPos;
            public float chairYawDeg;
            public Vector3 tablePos;
            public float tableYawDeg;
        }

        public sealed class EpisodePlanSpec
        {
            public int seed;
            public string split;       // "train" or "val"
            public string groupId;     // shared across prefix variants; strictly single-split
            public string layoutId;    // key in layouts.json
            public string scenario;    // one of AllScenarios
            public string subMode;     // scenario sub-variant (idle zone, approach angle, obstacle target, etc.)
            public int groupSeed;      // deterministic RNG seed shared by group for layout & prefix
            public int memberIndex;    // index within group (0, 1, 2)
            public int targetSitDelta; // exact sit->stand delta when applicable (0 if none)
            public int targetSitDelta2;// second sit->stand delta for sit_repeat (0 if none)
            public int targetIdleSteps;// target idle duration for long_idle (0 if none)
            public int estimatedStates;
        }

        public sealed class GroupPlanSpec
        {
            public string groupId;
            public string layoutId;
            public string split;
            public int groupSeed;
            public string kind; // "chair_fork", "long_idle", "sit_early", "sit_repeat", "loco_pair", "loco_single", "obstacle_stop"
            public List<EpisodePlanSpec> members = new List<EpisodePlanSpec>();
        }

        public sealed class ManifestRow
        {
            public int seed;
            public string split;
            public string groupId;
            public string scenario;
            public string file;        // relative to output directory ("p5_focus_v1_<seed>.json")
            public string layoutId;
            public string episodeId;
            public string subMode;
            public int states;
            public int actions;
            public string sha256;
            public int attempt;
            public bool chairEnabled;
            public int sitAccepted;
            public int standAccepted;
            public List<int> sitToStandDeltas = new List<int>();
            public int occupiedSteps;
            public int maxIdleRun;
            public float minObstacleClearanceM;
            public float maxIdleDriftM;
            public float maxSeatedDriftM;
            public int rejectedActionSteps;
        }

        public static float WrapYawRad(float rad)
        {
            const float twoPi = Mathf.PI * 2f;
            float r = (rad + Mathf.PI) % twoPi;
            if (r < 0f) r += twoPi;
            return r - Mathf.PI;
        }

        public static float SignedDistanceToObb(Vector2 p, in Obb2D ob)
        {
            float dx = p.x - ob.cx;
            float dz = p.y - ob.cz;
            float c = Mathf.Cos(ob.yawRad);
            float s = Mathf.Sin(ob.yawRad);
            float lx = c * dx - s * dz;
            float lz = s * dx + c * dz;
            float qx = Mathf.Abs(lx) - ob.halfX;
            float qz = Mathf.Abs(lz) - ob.halfZ;
            if (qx > 0f || qz > 0f)
            {
                float ox = Mathf.Max(qx, 0f);
                float oz = Mathf.Max(qz, 0f);
                return Mathf.Sqrt(ox * ox + oz * oz);
            }
            return Mathf.Max(qx, qz);
        }

        public static float WallClearance(Vector2 p)
        {
            return Mathf.Min(
                Mathf.Min(p.x - RoomMinX, RoomMaxX - p.x),
                Mathf.Min(p.y - RoomMinZ, RoomMaxZ - p.y));
        }

        public static float MinClearanceToLayout(Vector2 p, LayoutRecord layout, out string nearestName)
        {
            float best = p.x - RoomMinX; nearestName = "wall_-X";
            float d = RoomMaxX - p.x; if (d < best) { best = d; nearestName = "wall_+X"; }
            d = p.y - RoomMinZ; if (d < best) { best = d; nearestName = "wall_-Z"; }
            d = RoomMaxZ - p.y; if (d < best) { best = d; nearestName = "wall_+Z"; }
            if (layout != null && layout.obstacles != null)
            {
                for (int i = 0; i < layout.obstacles.Count; i++)
                {
                    var ob = layout.obstacles[i];
                    float od = SignedDistanceToObb(p, ob);
                    if (od < best) { best = od; nearestName = ob.name; }
                }
            }
            return best;
        }

        public static bool IsInsidePlacementEnvelope(Bounds b, float margin = 0f)
        {
            return b.min.x >= GenPlacementMinX + margin && b.max.x <= GenPlacementMaxX - margin &&
                   b.min.z >= GenPlacementMinZ + margin && b.max.z <= GenPlacementMaxZ - margin;
        }

        public static bool IsInsideSensorRoom(Bounds b, float margin = 0f)
        {
            return b.min.x >= RoomMinX + margin && b.max.x <= RoomMaxX - margin &&
                   b.min.z >= RoomMinZ + margin && b.max.z <= RoomMaxZ - margin;
        }

        /// <summary>
        /// Builds the deterministic group & episode schedule.
        /// Production (pilot=false): 188 train (91000..91187) + 22 val (95000..95021) = 210 episodes (~46,200 states).
        /// Pilot (pilot=true): 7 train (94900..94906) + 7 val (95900..95906) = 14 episodes covering all 7 scenarios.
        /// </summary>
        public static List<GroupPlanSpec> BuildSchedule(bool pilot)
        {
            var groups = new List<GroupPlanSpec>();
            if (pilot)
            {
                BuildPilotSplit(groups, "train", PilotTrainSeedBase);
                BuildPilotSplit(groups, "val", PilotValSeedBase);
                return groups;
            }
            BuildProductionSplit(groups, "train", TrainSeedMin,
                chairForks: 27, extraEarlySit: 9, longIdle: 34, sitRepeat: 18, locoPairs: 8, locoSingles: 7, obstacleStop: 23);
            BuildProductionSplit(groups, "val", ValSeedMin,
                chairForks: 3, extraEarlySit: 1, longIdle: 4, sitRepeat: 2, locoPairs: 1, locoSingles: 1, obstacleStop: 3);
            return groups;
        }

        static void BuildPilotSplit(List<GroupPlanSpec> groups, string split, int seedStart)
        {
            string tag = split == "train" ? "tr" : "va";
            int s = seedStart;

            // 1. Chair fork triplet (chair_front_no_sit + sit_early_stand + sit_varied_long) sharing group_id & layout_id
            var cg = NewGroup($"pilot_grp_chair_{tag}_000", $"pilot_lay_chair_{tag}_000", split, s, "chair_fork");
            cg.members.Add(new EpisodePlanSpec
            {
                seed = s++, split = split, groupId = cg.groupId, layoutId = cg.layoutId,
                scenario = ScenChairFrontNoSit, subMode = "arc_left_pause", groupSeed = cg.groupSeed,
                memberIndex = 0, estimatedStates = 180
            });
            cg.members.Add(new EpisodePlanSpec
            {
                seed = s++, split = split, groupId = cg.groupId, layoutId = cg.layoutId,
                scenario = ScenSitEarlyStand, subMode = "arc_left_early", groupSeed = cg.groupSeed,
                memberIndex = 1, targetSitDelta = split == "train" ? 53 : 56, estimatedStates = 185
            });
            cg.members.Add(new EpisodePlanSpec
            {
                seed = s++, split = split, groupId = cg.groupId, layoutId = cg.layoutId,
                scenario = ScenSitVariedLong, subMode = "arc_left_long", groupSeed = cg.groupSeed,
                memberIndex = 2, targetSitDelta = split == "train" ? 135 : 150, estimatedStates = 250
            });
            groups.Add(cg);

            // 2. long_idle
            var ig = NewGroup($"pilot_grp_idle_{tag}_000", $"pilot_lay_idle_{tag}_000", split, s, "long_idle");
            ig.members.Add(new EpisodePlanSpec
            {
                seed = s++, split = split, groupId = ig.groupId, layoutId = ig.layoutId,
                scenario = ScenLongIdle, subMode = split == "train" ? "chair_front" : "near_obstacle",
                groupSeed = ig.groupSeed, memberIndex = 0, targetIdleSteps = 210, estimatedStates = 211
            });
            groups.Add(ig);

            // 3. sit_repeat
            var sg = NewGroup($"pilot_grp_sitrep_{tag}_000", $"pilot_lay_sitrep_{tag}_000", split, s, "sit_repeat");
            sg.members.Add(new EpisodePlanSpec
            {
                seed = s++, split = split, groupId = sg.groupId, layoutId = sg.layoutId,
                scenario = ScenSitRepeat, subMode = "arc_right_repeat", groupSeed = sg.groupSeed,
                memberIndex = 0, targetSitDelta = 55, targetSitDelta2 = 85, estimatedStates = 315
            });
            groups.Add(sg);

            // 4. loco_repeat
            var lg = NewGroup($"pilot_grp_loco_{tag}_000", $"pilot_lay_loco_{tag}_000", split, s, "loco_single");
            lg.members.Add(new EpisodePlanSpec
            {
                seed = s++, split = split, groupId = lg.groupId, layoutId = lg.layoutId,
                scenario = ScenLocoRepeat, subMode = split == "train" ? "multi_left_first" : "multi_right_first",
                groupSeed = lg.groupSeed, memberIndex = 0, estimatedStates = 220
            });
            groups.Add(lg);

            // 5. obstacle_stop
            var og = NewGroup($"pilot_grp_obs_{tag}_000", $"pilot_lay_obs_{tag}_000", split, s, "obstacle_stop");
            og.members.Add(new EpisodePlanSpec
            {
                seed = s++, split = split, groupId = og.groupId, layoutId = og.layoutId,
                scenario = ScenObstacleStop, subMode = split == "train" ? "table_decel_turn" : "wall_decel_stop",
                groupSeed = og.groupSeed, memberIndex = 0, estimatedStates = 185
            });
            groups.Add(og);
        }

        static void BuildProductionSplit(
            List<GroupPlanSpec> groups, string split, int seedStart,
            int chairForks, int extraEarlySit, int longIdle, int sitRepeat,
            int locoPairs, int locoSingles, int obstacleStop)
        {
            string tag = split == "train" ? "tr" : "va";
            int s = seedStart;
            string[] approachModes = { "arc_left", "arc_right", "wide_arc_left", "wide_arc_right", "diag_left", "diag_right" };
            string[] idleZones = { "chair_front", "chair_front", "open_room", "chair_near", "near_obstacle" };
            string[] obsTargets = { "wall_decel_stop", "table_decel_turn", "decor_decel_stop", "wall_decel_turn", "table_decel_stop", "decor_decel_turn" };

            // 1. Chair approach prefix-fork triplets (3 scenarios sharing exact layout + start + approach prefix)
            for (int i = 0; i < chairForks; i++)
            {
                string mode = approachModes[i % approachModes.Length];
                var g = NewGroup($"grp_chair_{tag}_{i:D3}", $"lay_chair_{tag}_{i:D3}", split, s, "chair_fork");
                int earlyDelta = EarliestStandDelta + (i % (EarlyStandMaxDelta - EarliestStandDelta + 1)); // 53..60 evenly
                // Spread varied/long deltas evenly across [61, 180]
                int longDelta = chairForks > 1
                    ? Mathf.RoundToInt(Mathf.Lerp(VariedLongMinDelta, VariedLongMaxDelta, i / (float)(chairForks - 1)))
                    : 120;
                g.members.Add(new EpisodePlanSpec
                {
                    seed = s++, split = split, groupId = g.groupId, layoutId = g.layoutId,
                    scenario = ScenChairFrontNoSit, subMode = mode + (i % 2 == 0 ? "_pause" : "_leave"),
                    groupSeed = g.groupSeed, memberIndex = 0, estimatedStates = 180
                });
                g.members.Add(new EpisodePlanSpec
                {
                    seed = s++, split = split, groupId = g.groupId, layoutId = g.layoutId,
                    scenario = ScenSitEarlyStand, subMode = mode + "_early",
                    groupSeed = g.groupSeed, memberIndex = 1, targetSitDelta = earlyDelta, estimatedStates = 185
                });
                g.members.Add(new EpisodePlanSpec
                {
                    seed = s++, split = split, groupId = g.groupId, layoutId = g.layoutId,
                    scenario = ScenSitVariedLong, subMode = mode + "_long",
                    groupSeed = g.groupSeed, memberIndex = 2, targetSitDelta = longDelta, estimatedStates = 165 + longDelta
                });
                groups.Add(g);
            }

            // 2. Extra concentrated +53..+60 early-stand episodes (diverse approaches)
            for (int i = 0; i < extraEarlySit; i++)
            {
                string mode = approachModes[(i + 2) % approachModes.Length];
                var g = NewGroup($"grp_sitearly_{tag}_{i:D3}", $"lay_sitearly_{tag}_{i:D3}", split, s, "sit_early");
                int earlyDelta = EarliestStandDelta + ((i + chairForks) % (EarlyStandMaxDelta - EarliestStandDelta + 1));
                g.members.Add(new EpisodePlanSpec
                {
                    seed = s++, split = split, groupId = g.groupId, layoutId = g.layoutId,
                    scenario = ScenSitEarlyStand, subMode = mode + "_early_direct",
                    groupSeed = g.groupSeed, memberIndex = 0, targetSitDelta = earlyDelta, estimatedStates = 185
                });
                groups.Add(g);
            }

            // 3. Long pure zero-input idle (180..300f) across 4 zones
            for (int i = 0; i < longIdle; i++)
            {
                string zone = idleZones[i % idleZones.Length];
                int dur = longIdle > 1
                    ? Mathf.RoundToInt(Mathf.Lerp(180f, 300f, i / (float)(longIdle - 1)))
                    : 240;
                var g = NewGroup($"grp_idle_{tag}_{i:D3}", $"lay_idle_{tag}_{i:D3}", split, s, "long_idle");
                g.members.Add(new EpisodePlanSpec
                {
                    seed = s++, split = split, groupId = g.groupId, layoutId = g.layoutId,
                    scenario = ScenLongIdle, subMode = zone,
                    groupSeed = g.groupSeed, memberIndex = 0, targetIdleSteps = dur, estimatedStates = dur + 1
                });
                groups.Add(g);
            }

            // 4. Repeated sit/stand transitions (2x sit->stand per episode)
            for (int i = 0; i < sitRepeat; i++)
            {
                string mode = approachModes[i % approachModes.Length];
                int d1 = i % 2 == 0
                    ? EarliestStandDelta + (i % (EarlyStandMaxDelta - EarliestStandDelta + 1)) // 53..60
                    : 64 + ((i * 7) % 32);                                                    // 64..95
                int d2 = i % 2 == 1
                    ? EarliestStandDelta + ((i + 3) % (EarlyStandMaxDelta - EarliestStandDelta + 1)) // 53..60
                    : 68 + ((i * 11) % 53);                                                          // 68..120
                var g = NewGroup($"grp_sitrep_{tag}_{i:D3}", $"lay_sitrep_{tag}_{i:D3}", split, s, "sit_repeat");
                g.members.Add(new EpisodePlanSpec
                {
                    seed = s++, split = split, groupId = g.groupId, layoutId = g.layoutId,
                    scenario = ScenSitRepeat, subMode = mode + "_repeat",
                    groupSeed = g.groupSeed, memberIndex = 0,
                    targetSitDelta = d1, targetSitDelta2 = d2, estimatedStates = 175 + d1 + d2
                });
                groups.Add(g);
            }

            // 5. Locomotion repeat prefix-fork pairs (2 branches sharing layout + start + initial walk)
            for (int i = 0; i < locoPairs; i++)
            {
                string dir = i % 2 == 0 ? "left_first" : "right_first";
                var g = NewGroup($"grp_loco_{tag}_{i:D3}", $"lay_loco_{tag}_{i:D3}", split, s, "loco_pair");
                g.members.Add(new EpisodePlanSpec
                {
                    seed = s++, split = split, groupId = g.groupId, layoutId = g.layoutId,
                    scenario = ScenLocoRepeat, subMode = dir + "_stop_walk",
                    groupSeed = g.groupSeed, memberIndex = 0, estimatedStates = 215
                });
                g.members.Add(new EpisodePlanSpec
                {
                    seed = s++, split = split, groupId = g.groupId, layoutId = g.layoutId,
                    scenario = ScenLocoRepeat, subMode = dir + "_run_turn",
                    groupSeed = g.groupSeed, memberIndex = 1, estimatedStates = 225
                });
                groups.Add(g);
            }

            // 6. Standalone locomotion start-stop / turn / run repeat episodes
            for (int i = 0; i < locoSingles; i++)
            {
                string dir = i % 2 == 0 ? "right_first" : "left_first";
                var g = NewGroup($"grp_locos_{tag}_{i:D3}", $"lay_locos_{tag}_{i:D3}", split, s, "loco_single");
                g.members.Add(new EpisodePlanSpec
                {
                    seed = s++, split = split, groupId = g.groupId, layoutId = g.layoutId,
                    scenario = ScenLocoRepeat, subMode = dir + "_multi_stop",
                    groupSeed = g.groupSeed, memberIndex = 0, estimatedStates = 225
                });
                groups.Add(g);
            }

            // 7. Near-obstacle deceleration, stop & optional turn-away episodes
            for (int i = 0; i < obstacleStop; i++)
            {
                string target = obsTargets[i % obsTargets.Length];
                var g = NewGroup($"grp_obs_{tag}_{i:D3}", $"lay_obs_{tag}_{i:D3}", split, s, "obstacle_stop");
                g.members.Add(new EpisodePlanSpec
                {
                    seed = s++, split = split, groupId = g.groupId, layoutId = g.layoutId,
                    scenario = ScenObstacleStop, subMode = target,
                    groupSeed = g.groupSeed, memberIndex = 0, estimatedStates = 185
                });
                groups.Add(g);
            }
        }

        static GroupPlanSpec NewGroup(string gid, string lid, string split, int gseed, string kind)
        {
            return new GroupPlanSpec
            {
                groupId = gid,
                layoutId = lid,
                split = split,
                groupSeed = gseed,
                kind = kind
            };
        }

        // ---- Serialization helpers (strict InvariantCulture, no BOM, contract-safe finite checks) ----

        static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        static string F(float v)
        {
            if (float.IsNaN(v) || float.IsInfinity(v))
                throw new InvalidOperationException("Non-finite float in P5Focus serialization.");
            return v.ToString("G9", CI);
        }

        static string S(string s) => "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"";

        public static string SerializeManifestRow(ManifestRow r)
        {
            var sb = new StringBuilder(384);
            sb.Append("{\"seed\":").Append(r.seed)
              .Append(",\"split\":").Append(S(r.split))
              .Append(",\"group_id\":").Append(S(r.groupId))
              .Append(",\"scenario\":").Append(S(r.scenario))
              .Append(",\"file\":").Append(S(r.file))
              .Append(",\"layout_id\":").Append(S(r.layoutId))
              .Append(",\"episode_id\":").Append(S(r.episodeId))
              .Append(",\"sub_mode\":").Append(S(r.subMode))
              .Append(",\"states\":").Append(r.states)
              .Append(",\"actions\":").Append(r.actions)
              .Append(",\"sha256\":").Append(S(r.sha256))
              .Append(",\"attempt\":").Append(r.attempt)
              .Append(",\"chair_enabled\":").Append(r.chairEnabled ? "true" : "false")
              .Append(",\"sit_accepted\":").Append(r.sitAccepted)
              .Append(",\"stand_accepted\":").Append(r.standAccepted)
              .Append(",\"sit_to_stand_deltas\":[").Append(string.Join(",", r.sitToStandDeltas.Select(x => x.ToString(CI)))).Append("]")
              .Append(",\"occupied_steps\":").Append(r.occupiedSteps)
              .Append(",\"max_idle_run\":").Append(r.maxIdleRun)
              .Append(",\"min_obstacle_clearance_m\":").Append(F(r.minObstacleClearanceM))
              .Append(",\"max_idle_drift_m\":").Append(F(r.maxIdleDriftM))
              .Append(",\"max_seated_drift_m\":").Append(F(r.maxSeatedDriftM))
              .Append(",\"rejected_action_steps\":").Append(r.rejectedActionSteps)
              .Append("}");
            return sb.ToString();
        }

        public static string SerializeLayoutsJson(IDictionary<string, LayoutRecord> layouts)
        {
            var sb = new StringBuilder(1 << 16);
            sb.Append("{\n");
            var keys = layouts.Keys.OrderBy(k => k, StringComparer.Ordinal).ToList();
            for (int k = 0; k < keys.Count; k++)
            {
                var lay = layouts[keys[k]];
                sb.Append("  ").Append(S(lay.layoutId)).Append(": {\n");
                sb.Append("    \"bounds\": [")
                  .Append(F(lay.bounds[0])).Append(", ").Append(F(lay.bounds[1])).Append(", ")
                  .Append(F(lay.bounds[2])).Append(", ").Append(F(lay.bounds[3])).Append("],\n");
                sb.Append("    \"obstacles\": [\n");
                for (int i = 0; i < lay.obstacles.Count; i++)
                {
                    var ob = lay.obstacles[i];
                    sb.Append("      [")
                      .Append(F(ob.cx)).Append(", ").Append(F(ob.cz)).Append(", ")
                      .Append(F(ob.halfX)).Append(", ").Append(F(ob.halfZ)).Append(", ")
                      .Append(F(ob.yawRad)).Append("]")
                      .Append(i < lay.obstacles.Count - 1 ? ",\n" : "\n");
                }
                sb.Append("    ],\n");
                sb.Append("    \"obstacle_names\": [")
                  .Append(string.Join(", ", lay.obstacles.Select(o => S(o.name)))).Append("],\n");
                sb.Append("    \"coordinate_system\": ").Append(S(CoordinateSystem)).Append(",\n");
                sb.Append("    \"yaw_convention\": ").Append(S(YawConvention)).Append("\n");
                sb.Append("  }").Append(k < keys.Count - 1 ? ",\n" : "\n");
            }
            sb.Append("}\n");
            return sb.ToString();
        }
    }
}
