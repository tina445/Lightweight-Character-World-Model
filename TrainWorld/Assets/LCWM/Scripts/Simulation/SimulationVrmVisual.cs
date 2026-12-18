using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace LCWM.Simulation
{
    /// <summary>
    /// Visual helpers for SimulationScene VRMs:
    /// - Enforces Animator Controller non-use on every VRM instance.
    /// - Applies/restores instance-only translucent tint materials for Comparison overlay & Imagination clones
    ///   without ever modifying character.vrm assets.
    /// - Bakes posed SkinnedMeshRenderers after VRMPoseRenderer.Show() for Imagination 0.5/1/2s ghost snapshots
    ///   and Edit-mode clean captures.
    /// - Creates floor indicator rings and trajectory LineRenderers.
    /// </summary>
    public static class SimulationVrmVisual
    {
        static readonly Dictionary<int, Dictionary<Renderer, Material[]>> OriginalMaterials =
            new Dictionary<int, Dictionary<Renderer, Material[]>>();

        static readonly List<Material> RuntimeMaterials = new List<Material>();

        public static bool EnforceNoAnimatorController(GameObject vrmRoot, out string summary)
        {
            if (vrmRoot == null)
            {
                summary = "null";
                return false;
            }
            var anims = vrmRoot.GetComponentsInChildren<Animator>(true);
            bool ok = anims.Length > 0;
            foreach (var a in anims)
            {
                a.runtimeAnimatorController = null;
                a.applyRootMotion = false;
                a.enabled = false;
                if (a.runtimeAnimatorController != null || a.enabled) ok = false;
            }
            summary = vrmRoot.name + ": animators=" + anims.Length + ", controller=null, enabled=false";
            return ok;
        }

        public static void CacheOriginalMaterials(GameObject vrmRoot)
        {
            if (vrmRoot == null) return;
            int id = vrmRoot.GetInstanceID();
            if (OriginalMaterials.ContainsKey(id)) return;
            var map = new Dictionary<Renderer, Material[]>();
            foreach (var r in vrmRoot.GetComponentsInChildren<Renderer>(true))
                map[r] = r.sharedMaterials;
            OriginalMaterials[id] = map;
        }

        public static void RestoreOriginalMaterials(GameObject vrmRoot)
        {
            if (vrmRoot == null) return;
            int id = vrmRoot.GetInstanceID();
            if (!OriginalMaterials.TryGetValue(id, out var map)) return;
            foreach (var kv in map)
            {
                if (kv.Key != null) kv.Key.sharedMaterials = kv.Value;
            }
        }

        public static Material CreateUrpMaterial(Color color, float alpha, Texture mainTex = null)
        {
            var shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null) shader = Shader.Find("Sprites/Default");
            var mat = new Material(shader);
            mat.name = "SimRuntime_" + ColorUtility.ToHtmlStringRGBA(color);
            bool transparent = alpha < 0.99f;
            color.a = alpha;
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", color);
            mat.color = color;
            if (mainTex != null)
            {
                if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", mainTex);
                mat.mainTexture = mainTex;
            }
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 0.15f);
            if (transparent)
            {
                if (mat.HasProperty("_Surface")) mat.SetFloat("_Surface", 1f); // Transparent
                if (mat.HasProperty("_Blend")) mat.SetFloat("_Blend", 0f);     // Alpha
                if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
                if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
                if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
                if (mat.HasProperty("_AlphaClip")) mat.SetFloat("_AlphaClip", 0f);
                mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                mat.renderQueue = (int)RenderQueue.Transparent;
                mat.SetOverrideTag("RenderType", "Transparent");
            }
            RuntimeMaterials.Add(mat);
            return mat;
        }

        public static Material CreateUnlitLineMaterial(Color color)
        {
            var shader = Shader.Find("Universal Render Pipeline/Unlit");
            if (shader == null) shader = Shader.Find("Sprites/Default");
            var mat = new Material(shader);
            mat.name = "SimLine_" + ColorUtility.ToHtmlStringRGBA(color);
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", color);
            mat.color = color;
            RuntimeMaterials.Add(mat);
            return mat;
        }

        public static void ApplyTranslucentTint(GameObject vrmRoot, Color tint, float alpha, bool preserveTextures = false)
        {
            if (vrmRoot == null) return;
            CacheOriginalMaterials(vrmRoot);
            int id = vrmRoot.GetInstanceID();
            var origMap = OriginalMaterials[id];
            foreach (var kv in origMap)
            {
                var r = kv.Key;
                if (r == null) continue;
                var origMats = kv.Value;
                var next = new Material[origMats.Length];
                for (int i = 0; i < origMats.Length; i++)
                {
                    Texture tex = null;
                    if (preserveTextures && origMats[i] != null)
                    {
                        if (origMats[i].HasProperty("_MainTex")) tex = origMats[i].GetTexture("_MainTex");
                        else if (origMats[i].HasProperty("_BaseMap")) tex = origMats[i].GetTexture("_BaseMap");
                    }
                    next[i] = CreateUrpMaterial(tint, alpha, tex);
                }
                r.sharedMaterials = next;
                r.shadowCastingMode = alpha < 0.99f ? ShadowCastingMode.Off : ShadowCastingMode.On;
            }
        }

        /// <summary>
        /// Creates a static baked snapshot of a VRM already posed via VRMPoseRenderer.Show().
        /// Works identically in Edit mode and Play mode with zero Animator dependency.
        /// </summary>
        public static GameObject CreateBakedPoseClone(
            GameObject posedVrm,
            Transform parent,
            string cloneName,
            Color tint,
            float alpha,
            bool useOriginalMaterials = false)
        {
            var root = new GameObject(cloneName);
            if (parent != null) root.transform.SetParent(parent, false);
            root.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);

            Material sharedGhostMat = useOriginalMaterials ? null : CreateUrpMaterial(tint, alpha, null);

            foreach (var smr in posedVrm.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (!smr.gameObject.activeInHierarchy || !smr.enabled) continue;
                var mesh = new Mesh { name = smr.name + "_Baked" };
                smr.BakeMesh(mesh, true);
                mesh.RecalculateBounds();

                var part = new GameObject(smr.name);
                part.transform.SetParent(root.transform, false);
                part.transform.SetPositionAndRotation(smr.transform.position, smr.transform.rotation);
                part.transform.localScale = Vector3.one;

                var mf = part.AddComponent<MeshFilter>();
                mf.sharedMesh = mesh;
                var mr = part.AddComponent<MeshRenderer>();

                if (useOriginalMaterials)
                {
                    mr.sharedMaterials = smr.sharedMaterials;
                    mr.shadowCastingMode = ShadowCastingMode.On;
                }
                else
                {
                    var mats = new Material[Mathf.Max(1, smr.sharedMaterials.Length)];
                    for (int i = 0; i < mats.Length; i++) mats[i] = sharedGhostMat;
                    mr.sharedMaterials = mats;
                    mr.shadowCastingMode = ShadowCastingMode.Off;
                }
            }
            return root;
        }

        public static LineRenderer CreateTrajectoryLine(
            Transform parent,
            string lineName,
            Vector3[] points,
            Color color,
            float width = 0.045f,
            float yLift = 0.03f)
        {
            var go = new GameObject(lineName);
            if (parent != null) go.transform.SetParent(parent, false);
            var lr = go.AddComponent<LineRenderer>();
            lr.useWorldSpace = true;
            lr.loop = false;
            lr.startWidth = width;
            lr.endWidth = width;
            lr.numCapVertices = 4;
            lr.numCornerVertices = 4;
            lr.shadowCastingMode = ShadowCastingMode.Off;
            lr.receiveShadows = false;
            lr.sharedMaterial = CreateUnlitLineMaterial(color);
            lr.startColor = color;
            lr.endColor = color;
            if (points != null && points.Length > 0)
            {
                lr.positionCount = points.Length;
                for (int i = 0; i < points.Length; i++)
                    lr.SetPosition(i, new Vector3(points[i].x, points[i].y + yLift, points[i].z));
            }
            return lr;
        }

        public static LineRenderer CreateFloorRing(Transform parent, string ringName, Color color, float radius = 0.38f, float width = 0.025f)
        {
            const int segs = 36;
            var go = new GameObject(ringName);
            if (parent != null) go.transform.SetParent(parent, false);
            var lr = go.AddComponent<LineRenderer>();
            lr.useWorldSpace = false;
            lr.loop = true;
            lr.startWidth = width;
            lr.endWidth = width;
            lr.shadowCastingMode = ShadowCastingMode.Off;
            lr.receiveShadows = false;
            lr.sharedMaterial = CreateUnlitLineMaterial(color);
            lr.startColor = color;
            lr.endColor = color;
            lr.positionCount = segs;
            for (int i = 0; i < segs; i++)
            {
                float a = i * Mathf.PI * 2f / segs;
                lr.SetPosition(i, new Vector3(Mathf.Cos(a) * radius, 0.018f, Mathf.Sin(a) * radius));
            }
            return lr;
        }

        public static GameObject CreateMarkerDot(Transform parent, string dotName, Vector3 pos, Color color, float scale = 0.11f)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            go.name = dotName;
            if (parent != null) go.transform.SetParent(parent, false);
            go.transform.position = new Vector3(pos.x, pos.y + 0.045f, pos.z);
            go.transform.localScale = new Vector3(scale, scale * 0.45f, scale);
            var col = go.GetComponent<Collider>();
            if (col != null) Object.DestroyImmediate(col);
            var mr = go.GetComponent<MeshRenderer>();
            mr.sharedMaterial = CreateUnlitLineMaterial(color);
            mr.shadowCastingMode = ShadowCastingMode.Off;
            return go;
        }

        public static void CleanupRuntimeMaterials()
        {
            foreach (var m in RuntimeMaterials)
                if (m != null) Object.DestroyImmediate(m);
            RuntimeMaterials.Clear();
        }
    }
}
