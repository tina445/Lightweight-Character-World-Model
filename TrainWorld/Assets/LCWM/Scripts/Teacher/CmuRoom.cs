#if UNITY_EDITOR
using System;
using System.Linq;
using System.IO;
using UnityEngine;
using UnityEditor.SceneManagement;
using UnityEngine.Rendering;

namespace LCWM
{
    // Editor Play only. Copy meshes and maps, never the package lighting, scripts or cameras.
    public class CmuRoom : MonoBehaviour
    {
        public const string Source="Assets/Furniture_ges1/scene.unity";
        public static CmuRoom Build(Transform chair,Transform table)
        {
            var room=FindFirstObjectByType<CmuRoom>();
            if(!room)
            {
                room=new GameObject("CMU Studio").AddComponent<CmuRoom>();
                room.Load();
                ConvertMaps(chair);
            }
            ConvertMaps(table);
            return room;
        }

        static void ConvertMaps(Transform root)
        {
            foreach(var r in root.GetComponentsInChildren<MeshRenderer>())
                r.sharedMaterials=r.sharedMaterials.Select(m=>Lit(m)).ToArray();
        }

        static Material Lit(Material m)
        {
            var shader=Shader.Find("Universal Render Pipeline/Lit");
            if(!m || !shader || !shader.isSupported) throw new InvalidDataException("Missing URP material");
            var mat=new Material(shader){name=m.name};
            mat.SetFloat("_Smoothness",.2f);
            if(m.mainTexture)
            {
                mat.mainTexture=m.mainTexture;
                mat.mainTextureScale=m.mainTextureScale;
                mat.mainTextureOffset=m.mainTextureOffset;
            }
            else mat.color=new Color(.58f,.39f,.25f);
            return mat;
        }

        readonly string[] items={"sek1","sek2","sek3","sek4","bed1","bed2","tumba_fur"};
        MeshRenderer[] decor;
        public Bounds[] Place(System.Random rng)
        {
            float Shift()=> (float)rng.NextDouble()-.5f;
            float x=Shift();
            var targets=new[]{new Vector3(x-2,0,5.5f),new Vector3(x-.96f,0,5.5f),
                new Vector3(x+.08f,0,5.5f),new Vector3(x+1.46f,0,5.5f),
                new Vector3(Shift()*3,0,-5.05f),new Vector3(-5.05f,0,Shift()*4),new Vector3(-5.42f,0,-3.65f)};
            var boxes=new Bounds[decor.Length];
            for(int i=0;i<decor.Length;i++)
            {
                var r=decor[i];
                r.transform.position=Vector3.zero;
                var b=r.bounds;
                r.transform.position=targets[i]-new Vector3(b.center.x,b.min.y,b.center.z);
                boxes[i]=r.bounds;
            }
            return boxes;
        }

        void Load()
        {
            var scene=EditorSceneManager.OpenPreviewScene(Source);
            try
            {
                var source=scene.GetRootGameObjects().SelectMany(g=>g.GetComponentsInChildren<MeshRenderer>()).ToArray();
                MeshRenderer Copy(string id,Transform parent)
                {
                    var src=source.First(r=>r.name==id);
                    var go=new GameObject(id);
                    go.transform.SetPositionAndRotation(src.transform.position,src.transform.rotation);
                    go.transform.localScale=src.transform.lossyScale;
                    go.transform.SetParent(parent,true);
                    go.AddComponent<MeshFilter>().sharedMesh=src.GetComponent<MeshFilter>().sharedMesh;
                    var r=go.AddComponent<MeshRenderer>();
                    r.sharedMaterials=src.sharedMaterials.Select(m=>Lit(m)).ToArray();
                    return r;
                }
                var shell=new GameObject("Interior").transform;
                shell.SetParent(transform);
                var floor=Copy("Plane001",shell);
                Copy("Box066",shell);
                Copy("Box065",shell);
                Copy("Plane002",shell);
                Copy("background",shell);
                var ceiling=Copy("Cube (1)",shell);
                ceiling.sharedMaterial.color=new Color(.97f,.95f,.9f);
                shell.localScale=new Vector3(.515f,.44f,.84f);
                shell.position=-new Vector3(floor.bounds.center.x,floor.bounds.max.y,floor.bounds.center.z);
                foreach(var r in shell.GetComponentsInChildren<MeshRenderer>()) r.shadowCastingMode=ShadowCastingMode.Off;
                decor=items.Select(id=>Copy(id,transform)).ToArray();
                foreach(var r in decor) r.transform.localScale*=.38f;
                decor[6].transform.rotation=Quaternion.Euler(0,90,0);
            }
            finally { EditorSceneManager.ClosePreviewScene(scene); }
            GameObject.Find("Replay")?.SetActive(false);
            foreach(var sun in FindObjectsByType<Light>(FindObjectsSortMode.None))
                if(sun.type==LightType.Directional) sun.intensity=.78f;
            foreach(string id in new[]{"Walls","Floor"})
                foreach(var r in GameObject.Find(id).GetComponentsInChildren<Renderer>()) r.enabled=false;
            var light=new GameObject("Window fill").AddComponent<Light>();
            light.transform.SetParent(transform);
            light.transform.position=new Vector3(3,3,0);
            light.type=LightType.Point;
            light.range=12;
            light.intensity=3;
            light.color=new Color(1,.91f,.8f);
        }

        public void Capture(string path,Transform actor,bool wide)
        {
            var c=Camera.main;
            var p=c.transform.position;
            var q=c.transform.rotation;
            var f=c.fieldOfView;
            var old=c.targetTexture;
            var active=RenderTexture.active;
            var rt=RenderTexture.GetTemporary(1280,720,24);
            var tex=new Texture2D(1280,720,TextureFormat.RGB24,false);
            try
            {
                c.transform.position=wide ? new Vector3(4.95f,2.95f,4.7f) : actor.position+Vector3.up*1.47f-actor.forward*1.9f+actor.right*.6f;
                c.transform.LookAt(wide ? new Vector3(-1,.7f,-1.4f) : actor.position+Vector3.up*1.1f+actor.forward*1.1f);
                c.fieldOfView=wide ? 66 : 60;
                c.targetTexture=rt;
                c.Render();
                RenderTexture.active=rt;
                tex.ReadPixels(new Rect(0,0,1280,720),0,0);
                tex.Apply();
                File.WriteAllBytes(path,tex.EncodeToPNG());
            }
            finally
            {
                c.targetTexture=old;
                c.fieldOfView=f;
                c.transform.SetPositionAndRotation(p,q);
                RenderTexture.active=active;
                RenderTexture.ReleaseTemporary(rt);
                Destroy(tex);
            }
        }
    }
}
#endif
