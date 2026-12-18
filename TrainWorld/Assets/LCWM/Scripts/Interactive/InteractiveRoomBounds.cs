// LCWM P5-U3 — optional display-only room wall and furniture pass-through prevention for InteractiveScene.
// Default is OFF (raw model output mode). When enabled, this only adjusts the DISPLAYED root XZ transform via
// continuous swept segment checks against actual room walls and active furniture OBBs; it NEVER modifies the model,
// server state, p5-live-1 protocol, InteractiveGate raw input evaluation, or raw prediction logs.
// Display-only clamping is NOT a model accuracy improvement and is logged separately with raw vs display divergence.
using System;
using System.Collections.Generic;
using UnityEngine;

namespace LCWM.Interactive
{
    public sealed class InteractiveRoomBounds
    {
        public struct Obstacle
        {
            public string Name;
            public Vector2 Center;
            public Vector2 HalfExtents;
            public float CosYaw, SinYaw; // world->local rotation (-yaw)
            public bool IsChair;

            public static Obstacle FromWorldBounds(string name, Bounds b, bool isChair = false)
            {
                return new Obstacle
                {
                    Name = name,
                    Center = new Vector2(b.center.x, b.center.z),
                    HalfExtents = new Vector2(Mathf.Max(0.02f, b.extents.x), Mathf.Max(0.02f, b.extents.z)),
                    CosYaw = 1f,
                    SinYaw = 0f,
                    IsChair = isChair
                };
            }

            public static Obstacle FromOrientedTransform(string name, Transform root, Vector2 localHalfExtents, Vector2 localCenterOffset, bool isChair = false)
            {
                float yawRad = root.eulerAngles.y * Mathf.Deg2Rad;
                float c = Mathf.Cos(yawRad);
                float s = Mathf.Sin(yawRad);
                // Rotate local XZ center offset into world XZ (Unity Y-up: x' = c*x + s*z, z' = -s*x + c*z)
                Vector2 worldCenter = new Vector2(
                    root.position.x + c * localCenterOffset.x + s * localCenterOffset.y,
                    root.position.z - s * localCenterOffset.x + c * localCenterOffset.y);
                return new Obstacle
                {
                    Name = name,
                    Center = worldCenter,
                    HalfExtents = new Vector2(Mathf.Max(0.02f, localHalfExtents.x), Mathf.Max(0.02f, localHalfExtents.y)),
                    CosYaw = c,
                    SinYaw = s,
                    IsChair = isChair
                };
            }

            public bool PushOut(ref Vector2 p, float radius)
            {
                // Transform world offset into obstacle local XZ (inverse yaw)
                Vector2 d = p - Center;
                float lx = CosYaw * d.x - SinYaw * d.y;
                float lz = SinYaw * d.x + CosYaw * d.y;
                float hx = HalfExtents.x + radius;
                float hz = HalfExtents.y + radius;
                if (Mathf.Abs(lx) >= hx || Mathf.Abs(lz) >= hz) return false;

                float penX = hx - Mathf.Abs(lx);
                float penZ = hz - Mathf.Abs(lz);
                if (penX < penZ)
                    lx = lx >= 0f ? hx : -hx;
                else
                    lz = lz >= 0f ? hz : -hz;

                // Rotate local point back to world XZ
                p.x = Center.x + CosYaw * lx + SinYaw * lz;
                p.y = Center.y - SinYaw * lx + CosYaw * lz;
                return true;
            }
        }

        public struct StepReport
        {
            public bool Enabled;
            public Vector3 RawRoot;
            public Vector3 DisplayRoot;
            public float StepBlockedM;
            public float CumDivergenceM;
            public string HitObstacle;
            public bool ChairBypass;
            public float RawAnchorDistM;
            public float DisplayAnchorDistM;
            public float ChairMismatchM;
        }

        // Character horizontal collision radius (m) and inner wall margin from floor outer edge (m).
        public float CharacterRadius = 0.25f;
        public float WallInset = 0.45f;
        public float MaxSubStepM = 0.04f;
        public float ChairFrontBypassDistM = 1.15f;

        // Room inner walkable rectangle in world XZ (derived from actual Plane001 floor + Box065 window sill).
        public float RoomMinX { get; private set; } = -5.50f;
        public float RoomMaxX { get; private set; } = 5.46f;
        public float RoomMinZ { get; private set; } = -5.53f;
        public float RoomMaxZ { get; private set; } = 5.53f;

        public bool Enabled { get; set; }
        public Vector2 DisplayXZ => _displayXZ;
        public float LastCumDivergenceM { get; private set; }
        public string LastHitObstacle { get; private set; } = "";
        public int TotalSteps { get; private set; }
        public int EnabledSteps { get; private set; }
        public int ClampedSteps { get; private set; }
        public float MaxCumDivergenceM { get; private set; }
        public float MaxStepBlockedM { get; private set; }
        public float MaxChairMismatchM { get; private set; }
        public readonly Dictionary<string, int> HitCounts = new Dictionary<string, int>(StringComparer.Ordinal);
        public IReadOnlyList<Obstacle> Obstacles => _obstacles;

        readonly List<Obstacle> _obstacles = new List<Obstacle>();
        bool _hasPrev;
        Vector2 _prevRawXZ;
        Vector2 _displayXZ;
        bool _hasAnchor;
        Vector2 _anchorXZ;
        Vector2 _anchorFwdXZ;

        // Local XZ half-extents of Table1 (scaled 0.78) and Chair2 (scaled 0.6660716) measured from InteractiveScene.
        static readonly Vector2 DefaultTableHalfExtents = new Vector2(0.807f, 0.377f);
        static readonly Vector2 DefaultChairHalfExtents = new Vector2(0.194f, 0.217f);
        static readonly Vector2 DefaultChairLocalOffset = new Vector2(0f, 0.010f);

        public void RebuildFromScene(Transform roomRoot, Transform tableRoot, Transform[] decorRoots, Transform chairRoot, Transform sitAnchor)
        {
            _obstacles.Clear();

            // 1. Actual floor and window-sill inner walls from P2IndoorRoom/Interior
            if (roomRoot != null)
            {
                var interior = roomRoot.Find("Interior");
                if (interior != null)
                {
                    var floorTf = interior.Find("Plane001");
                    var floorMr = floorTf != null ? floorTf.GetComponent<MeshRenderer>() : null;
                    if (floorMr != null)
                    {
                        var fb = floorMr.bounds;
                        RoomMinX = fb.min.x + WallInset + CharacterRadius;
                        RoomMaxX = fb.max.x - WallInset - CharacterRadius;
                        RoomMinZ = fb.min.z + WallInset + CharacterRadius;
                        RoomMaxZ = fb.max.z - WallInset - CharacterRadius;
                    }
                    var sillTf = interior.Find("Box065");
                    var sillMr = sillTf != null ? sillTf.GetComponent<MeshRenderer>() : null;
                    if (sillMr != null)
                        RoomMaxX = Mathf.Min(RoomMaxX, sillMr.bounds.min.x - CharacterRadius);
                }
            }

            // 2. Table (oriented XZ box so rotated P2 tables have tight non-inflated footprint)
            if (tableRoot != null && tableRoot.gameObject.activeInHierarchy)
            {
                _obstacles.Add(Obstacle.FromOrientedTransform("Table", tableRoot, DefaultTableHalfExtents, Vector2.zero, false));
            }

            // 3. Decor furniture (7 world-aligned meshes positioned by PlaceRoom)
            if (decorRoots != null)
            {
                for (int i = 0; i < decorRoots.Length; i++)
                {
                    var d = decorRoots[i];
                    if (d == null || !d.gameObject.activeInHierarchy) continue;
                    var mr = d.GetComponentInChildren<Renderer>();
                    if (mr == null) continue;
                    _obstacles.Add(Obstacle.FromWorldBounds(d.name, mr.bounds, false));
                }
            }

            // 4. Chair (solid obstacle from behind/outside, bypassed during front-side seat approach & sitting)
            _hasAnchor = false;
            if (chairRoot != null && chairRoot.gameObject.activeInHierarchy)
            {
                _obstacles.Add(Obstacle.FromOrientedTransform("Chair", chairRoot, DefaultChairHalfExtents, DefaultChairLocalOffset, true));
                if (sitAnchor != null)
                {
                    _hasAnchor = true;
                    _anchorXZ = new Vector2(sitAnchor.position.x, sitAnchor.position.z);
                    var fwd = sitAnchor.forward;
                    Vector2 f2 = new Vector2(fwd.x, fwd.z);
                    _anchorFwdXZ = f2.sqrMagnitude > 1e-6f ? f2.normalized : Vector2.up;
                }
            }
        }

        public void ResetSessionCounters()
        {
            TotalSteps = EnabledSteps = ClampedSteps = 0;
            MaxCumDivergenceM = MaxStepBlockedM = MaxChairMismatchM = 0f;
            LastCumDivergenceM = 0f;
            LastHitObstacle = "";
            HitCounts.Clear();
        }

        public void ResetToRaw(Vector3 rawRoot)
        {
            _prevRawXZ = new Vector2(rawRoot.x, rawRoot.z);
            _displayXZ = _prevRawXZ;
            _hasPrev = true;
            LastCumDivergenceM = 0f;
            LastHitObstacle = "";
        }

        /// <summary>
        /// Toggles bounds at runtime. Turning OFF snaps display back to raw immediately (zero residual offset);
        /// turning ON starts continuous tracking from the current position without teleporting.
        /// </summary>
        public void SetEnabled(bool enabled, Vector3 currentRawRoot)
        {
            Enabled = enabled;
            if (!enabled)
            {
                ResetToRaw(currentRawRoot);
            }
            else if (!_hasPrev)
            {
                ResetToRaw(currentRawRoot);
            }
        }

        public StepReport Resolve(Vector3 rawRoot, InteractiveGate.Phase gatePhase, int chairOccupied, bool sitAvailable)
        {
            Vector2 rawXZ = new Vector2(rawRoot.x, rawRoot.z);
            if (!_hasPrev) ResetToRaw(rawRoot);
            TotalSteps++;

            if (!Enabled)
            {
                _prevRawXZ = rawXZ;
                _displayXZ = rawXZ;
                LastCumDivergenceM = 0f;
                LastHitObstacle = "";
                float anchorD = _hasAnchor ? (rawXZ - _anchorXZ).magnitude : float.NaN;
                return new StepReport
                {
                    Enabled = false,
                    RawRoot = rawRoot,
                    DisplayRoot = rawRoot,
                    StepBlockedM = 0f,
                    CumDivergenceM = 0f,
                    HitObstacle = "",
                    ChairBypass = false,
                    RawAnchorDistM = anchorD,
                    DisplayAnchorDistM = anchorD,
                    ChairMismatchM = 0f
                };
            }

            EnabledSteps++;
            Vector2 delta = rawXZ - _prevRawXZ;
            _prevRawXZ = rawXZ;
            Vector2 start = _displayXZ;
            Vector2 cand = start + delta;

            // Allow unobstructed chair approach/sitting/standing when in any sit phase, occupied, sitAvailable,
            // or standing on the front side of the chair within ChairFrontBypassDistM.
            bool frontApproach = false;
            if (_hasAnchor)
            {
                Vector2 rel = start - _anchorXZ;
                frontApproach = rel.magnitude <= ChairFrontBypassDistM && Vector2.Dot(rel, _anchorFwdXZ) > -0.05f;
            }
            bool chairBypass = gatePhase != InteractiveGate.Phase.Free || chairOccupied == 1 || sitAvailable || frontApproach;

            // Continuous swept segment resolution so fast motion never tunnels through walls or furniture.
            float dist = delta.magnitude;
            int subSteps = Mathf.Max(1, Mathf.CeilToInt(dist / Mathf.Max(0.01f, MaxSubStepM)));
            Vector2 cur = start;
            Vector2 stepDelta = delta / subSteps;
            string hit = "";

            for (int s = 0; s < subSteps; s++)
            {
                cur += stepDelta;
                ResolvePoint(ref cur, chairBypass, ref hit);
            }

            _displayXZ = cur;
            Vector3 displayRoot = new Vector3(cur.x, rawRoot.y, cur.y);
            float stepBlocked = (cand - cur).magnitude;
            float cumDiv = (cur - rawXZ).magnitude;
            bool clamped = !string.IsNullOrEmpty(hit) || stepBlocked > 1e-4f;

            if (clamped)
            {
                ClampedSteps++;
                string key = string.IsNullOrEmpty(hit) ? "wall" : hit;
                HitCounts[key] = HitCounts.TryGetValue(key, out int c) ? c + 1 : 1;
            }
            LastCumDivergenceM = cumDiv;
            LastHitObstacle = hit;
            if (cumDiv > MaxCumDivergenceM) MaxCumDivergenceM = cumDiv;
            if (stepBlocked > MaxStepBlockedM) MaxStepBlockedM = stepBlocked;

            float rawAnc = _hasAnchor ? (rawXZ - _anchorXZ).magnitude : float.NaN;
            float dispAnc = _hasAnchor ? (cur - _anchorXZ).magnitude : float.NaN;
            float chairMis = _hasAnchor ? Mathf.Abs(dispAnc - rawAnc) : 0f;
            if (chairMis > MaxChairMismatchM) MaxChairMismatchM = chairMis;

            return new StepReport
            {
                Enabled = true,
                RawRoot = rawRoot,
                DisplayRoot = displayRoot,
                StepBlockedM = stepBlocked,
                CumDivergenceM = cumDiv,
                HitObstacle = hit,
                ChairBypass = chairBypass,
                RawAnchorDistM = rawAnc,
                DisplayAnchorDistM = dispAnc,
                ChairMismatchM = chairMis
            };
        }

        void ResolvePoint(ref Vector2 p, bool chairBypass, ref string hit)
        {
            ClampWalls(ref p, ref hit);
            for (int iter = 0; iter < 2; iter++)
            {
                bool any = false;
                for (int i = 0; i < _obstacles.Count; i++)
                {
                    var ob = _obstacles[i];
                    if (ob.IsChair && chairBypass) continue;
                    if (ob.PushOut(ref p, CharacterRadius))
                    {
                        any = true;
                        hit = AddHit(hit, ob.Name);
                    }
                }
                if (!any) break;
                ClampWalls(ref p, ref hit);
            }
        }

        void ClampWalls(ref Vector2 p, ref string hit)
        {
            if (p.x < RoomMinX) { p.x = RoomMinX; hit = AddHit(hit, "wall_-X"); }
            else if (p.x > RoomMaxX) { p.x = RoomMaxX; hit = AddHit(hit, "wall_+X"); }
            if (p.y < RoomMinZ) { p.y = RoomMinZ; hit = AddHit(hit, "wall_-Z"); }
            else if (p.y > RoomMaxZ) { p.y = RoomMaxZ; hit = AddHit(hit, "wall_+Z"); }
        }

        static string AddHit(string existing, string name)
        {
            if (string.IsNullOrEmpty(existing)) return name;
            if (existing.IndexOf(name, StringComparison.Ordinal) >= 0) return existing;
            return existing + "+" + name;
        }
    }
}
