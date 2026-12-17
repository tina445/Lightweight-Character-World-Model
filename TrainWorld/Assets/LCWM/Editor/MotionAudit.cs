using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Playables;
using UnityEngine.Animations;
using B=UnityEngine.HumanBodyBones;
using V=UnityEngine.Vector3;
using Object=UnityEngine.Object;

namespace LCWM.EditorTools
{
    // Diagnostic paths only. The teacher reference is never passed to the renderer.
    public static class MotionAudit
    {
        static string Dir => Path.GetFullPath(Path.Combine(Application.dataPath,"../../results/roundtrip"));
        static readonly CultureInfo CI=CultureInfo.InvariantCulture;
        static string F(float x)=>x.ToString("G9",CI);
        static string XYZ(V p)=>F(p.x)+","+F(p.y)+","+F(p.z);
        static readonly B[] joints={B.Hips,B.Chest,B.Neck,B.Head,B.LeftUpperArm,B.LeftLowerArm,B.LeftHand,B.RightUpperArm,B.RightLowerArm,B.RightHand,B.LeftUpperLeg,B.LeftLowerLeg,B.LeftFoot,B.RightUpperLeg,B.RightLowerLeg,B.RightFoot};
        class Track:IDisposable
        {
            StreamWriter w;
            Mesh mesh=new Mesh();
            List<(SkinnedMeshRenderer r,int[] indices,int side)> soles=new List<(SkinnedMeshRenderer,int[],int)>();
            public Track(string name,Animator a)
            {
                w=File.CreateText(Path.Combine(Dir,name+"_motion.csv"));
                w.WriteLine("t,clip,frame,rootX,rootY,rootZ,soleL,soleR,tiltHead,tiltChest,"+string.Join(",",joints.Select(b=>b+"X,"+b+"Y,"+b+"Z")));
                if(!a)return;
                foreach(var r in a.GetComponentsInChildren<SkinnedMeshRenderer>())
                {
                    var bones=r.bones; var weights=r.sharedMesh.boneWeights;
                    for(int side=0;side<2;side++){
                        var foot=a.GetBoneTransform(side==0?B.LeftFoot:B.RightFoot);
                        var indices=Enumerable.Range(0,weights.Length).Where(i=>bones[weights[i].boneIndex0].IsChildOf(foot)).ToArray();
                        if(indices.Length>0)soles.Add((r,indices,side));
                    }
                }
            }
            public void Row(int t,string clip,int frame,V root,Func<B,Transform> bone,Quaternion headBase,Quaternion chestBase)
            {
                float[] low={float.PositiveInfinity,float.PositiveInfinity};
                foreach(var group in soles.GroupBy(x=>x.r)){
                    group.Key.BakeMesh(mesh);
                    var m=group.Key.transform.localToWorldMatrix;var verts=mesh.vertices;
                    foreach(var item in group)foreach(int i in item.indices)
                        low[item.side]=Mathf.Min(low[item.side],m.MultiplyPoint3x4(verts[i]).y);
                }
                float Tilt(B b,Quaternion rest)=>V.Angle(V.up,bone(b).rotation*Quaternion.Inverse(rest)*V.up);
                w.WriteLine(t+","+clip+","+frame+","+XYZ(root)+","+(soles.Count>0?F(low[0])+","+F(low[1]):",")+","+F(Tilt(B.Head,headBase))+","+F(Tilt(B.Chest,chestBase))+","+string.Join(",",joints.Select(b=>XYZ(bone(b).position))));
            }
            public void Dispose(){w.Dispose();Object.DestroyImmediate(mesh);}
        }
        static void Capture(CmuRetarget.VrmSession v,string name)
        {
            var go=new GameObject("AuditCamera");
            UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(go,v.Scene);
            var cam=go.AddComponent<Camera>();cam.scene=v.Scene;
            cam.clearFlags=CameraClearFlags.SolidColor;cam.backgroundColor=new Color(.42f,.48f,.53f);
            cam.orthographic=true;cam.orthographicSize=.95f;
            var center=v.Vrm.transform.position+V.up*.78f;
            go.transform.position=center+v.Vrm.transform.rotation*new V(2,0,3);go.transform.LookAt(center);
            var rt=RenderTexture.GetTemporary(224,320,24);
            var old=RenderTexture.active;
            var tex=new Texture2D(224,320,TextureFormat.RGB24,false);
            var baked = new List<(SkinnedMeshRenderer source, GameObject copy, Mesh mesh)>();
            try{
                foreach (var source in v.Vrm.GetComponentsInChildren<SkinnedMeshRenderer>())
                {
                    if (!source.enabled) continue;
                    var mesh = new Mesh();
                    source.BakeMesh(mesh);
                    var copy = new GameObject(source.name + " sample");
                    copy.transform.SetParent(source.transform, false);
                    copy.AddComponent<MeshFilter>().sharedMesh = mesh;
                    copy.AddComponent<MeshRenderer>().sharedMaterials = source.sharedMaterials;
                    baked.Add((source, copy, mesh));
                    source.enabled = false;
                }
                cam.targetTexture=rt;cam.Render();RenderTexture.active=rt;
                tex.ReadPixels(new Rect(0,0,224,320),0,0);tex.Apply();
                File.WriteAllBytes(Path.Combine(Dir,name+".png"),tex.EncodeToPNG());
            }finally{
                foreach (var item in baked)
                {
                    item.source.enabled = true;
                    Object.DestroyImmediate(item.copy);
                    Object.DestroyImmediate(item.mesh);
                }
                cam.targetTexture=null;RenderTexture.active=old;RenderTexture.ReleaseTemporary(rt);Object.DestroyImmediate(tex);Object.DestroyImmediate(go);
            }
        }
        public static void Samples(string label)
        {
            foreach(var spec in CmuClipConverter.Specs.Take(3))
            using(var s=new CmuRetarget.Session(spec.Source))
            using(var v=new CmuRetarget.VrmSession())
            using(var raw=new Track(label+"_"+spec.Name+"_generic",null))
            using(var single=new Track(label+"_"+spec.Name+"_single",v.Animator)){
                var ts=s.Cmu.GetComponentsInChildren<Transform>().ToDictionary(t=>t.name);
                var map=CmuRetarget.Map.Select(m=>m.Split(':')).ToDictionary(m=>(B)Enum.Parse(typeof(B),m[0]),m=>ts[m[1]]);
                s.Sample(0);
                var h=map[B.Head].rotation;var c=map[B.Chest].rotation;
                var vh=v.Bone(B.Head).rotation;var vc=v.Bone(B.Chest).rotation;
                var graph=PlayableGraph.Create("audit");
                try{
                    v.Animator.applyRootMotion=true;
                    graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
                    var output=AnimationPlayableOutput.Create(graph,"clip",v.Animator);
                    var playable=AnimationClipPlayable.Create(graph,AssetDatabase.LoadAssetAtPath<AnimationClip>(CmuClipConverter.OutDir+spec.Name+".anim"));
                    playable.SetApplyFootIK(false);output.SetSourcePlayable(playable);graph.Play();
                    for(int f=spec.First;f<=spec.Last;f++){
                        s.Sample(f);graph.Evaluate(f==spec.First?0:1f/30);
                        if(f-spec.First<4)Capture(v,label+"_"+spec.Name+"_"+f);
                        raw.Row(f-spec.First,spec.Name,f,map[B.Hips].position,b=>map[b],h,c);
                        single.Row(f-spec.First,spec.Name,f,v.Vrm.transform.position,v.Bone,vh,vc);
                    }
                }finally{graph.Destroy();}
            }
        }
        static float Angle(Quaternion a,Quaternion b){
            var d=Quaternion.Inverse(a)*b;
            return 2*Mathf.Rad2Deg*Mathf.Atan2(new V(d.x,d.y,d.z).magnitude,Mathf.Abs(d.w));
        }
        public static void Replay(string id, string captureLabel = null)
        {
            var refs=File.ReadAllLines(Path.Combine(Dir,id+"_teacher_ref.txt"));
            using(var v=new CmuRetarget.VrmSession())
            using(var track=new Track(id,v.Animator))
            using(var csv=File.CreateText(Path.Combine(Dir,id+".csv"))){
                var h=v.Bone(B.Head).rotation;var c=v.Bone(B.Chest).rotation;
                var player=v.Vrm.AddComponent<SequencePlayer>();
                player.poseRenderer=v.Vrm.AddComponent<VRMPoseRenderer>();player.poseRenderer.target=v.Animator;
                player.Load("data/raw/"+id+".json");
                var ep=player.Episode;
                if(v.Animator.enabled||v.Animator.runtimeAnimatorController||refs.Length!=ep.states.Length)throw new InvalidOperationException();
                var names=refs[0].Split(',').Skip(1).Select(x=>x.Split(':')[0]).ToArray();
                csv.WriteLine("t,action,root_m,yaw_deg,hips_m,hips_height_abs_m,mean_deg,max_deg,worst,"+string.Join(",",names));
                foreach(var s in ep.states){
                    player.Seek(s.t);
                    var tr=v.Vrm.transform;
                    var action=s.debug.clip;
                    if(s.t>0 && ep.actions[s.t-1].turn!=0)action+=ep.actions[s.t-1].turn<0?"Left":"Right";
                    if(id.StartsWith("wave2_indoor") && new[]{10,26,80,130,186,220,260,302,323}.Any(i=>s.t>=i&&s.t<i+4))Capture(v,(captureLabel ?? id)+"_"+s.t);
                    track.Row(s.t,action,s.debug.clip_frame,tr.position,v.Bone,h,c);
                    var errors=new List<float>();V hips=V.zero;
                    foreach(var part in refs[s.t].Split(',').Skip(1)){
                        var p=part.Split(':');var b=(B)Enum.Parse(typeof(B),p[0]);
                        var x=p[1].Split(' ').Select(z=>float.Parse(z,CI)).ToArray();
                        if(b==B.Hips)hips=v.Bone(b).position-new V(x[0],x[1],x[2]);
                        errors.Add(Angle(v.Bone(b).rotation,new Quaternion(x[3],x[4],x[5],x[6])));
                    }
                    float yaw=Mathf.Abs(Mathf.DeltaAngle(tr.eulerAngles.y,EpisodeFile.Q(s.root_rotation).eulerAngles.y));
                    csv.WriteLine(s.t+","+action+","+F((tr.position-EpisodeFile.V(s.root_position)).magnitude)+","+F(yaw)+","+F(hips.magnitude)+","+F(Mathf.Abs(hips.y))+","+F(errors.Average())+","+F(errors.Max())+","+names[errors.IndexOf(errors.Max())]+","+string.Join(",",errors.Select(F)));
                }
            }
        }
    }

    /// <summary>
    /// Reproducible Play-mode verification runner for P1-T6b: runs indoor04 (same input as indoor03),
    /// seat05 (same input as seat04), seat_wide01 (expanded 0.65m / 55deg range), 10 sitting boundary cases,
    /// and 4 SittingIdle phase occupancy checks inside one Play session without touching SampleScene.
    /// </summary>
    [InitializeOnLoad]
    public static class P1T6bPlayRunner
    {
        const string JobKey = "LCWM_P1T6B_PLAY_JOB";
        static string OutDir => Path.GetFullPath(Path.Combine(Application.dataPath, "../../results/roundtrip/p1t6b"));
        static int _stage;
        static EpisodeRunner _runner;
        static readonly List<string> _log = new List<string>();
        static int _phaseTestIdx;
        static readonly int[] PhaseHoldSteps = { 54, 69, 84, 99 }; // stand at SittingIdle cf ~1, 16, 31, 3 (4 loop phases)

        static P1T6bPlayRunner()
        {
            EditorApplication.playModeStateChanged += OnPlayState;
            EditorApplication.update += OnUpdate;
        }

        [MenuItem("LCWM/Verify/Run P1-T6b Play Suite")]
        public static void StartSuite()
        {
            Directory.CreateDirectory(OutDir);
            string doneFlag = Path.Combine(OutDir, "play_suite_done.txt");
            if (File.Exists(doneFlag)) File.Delete(doneFlag);
            SessionState.SetString(JobKey, "running");
            EditorSceneManager.playModeStartScene = AssetDatabase.LoadAssetAtPath<SceneAsset>(TeacherSceneBuilder.ScenePath);
            EditorApplication.isPlaying = true;
        }

        static void OnPlayState(PlayModeStateChange change)
        {
            if (SessionState.GetString(JobKey, "") != "running") return;
            if (change == PlayModeStateChange.EnteredPlayMode)
            {
                _stage = 0;
                _phaseTestIdx = 0;
                _log.Clear();
                _runner = Object.FindFirstObjectByType<EpisodeRunner>();
                if (_runner == null)
                {
                    FinishWithError("EpisodeRunner not found in TeacherScene");
                    return;
                }
                RunBoundaryChecks(_runner);
                StartIndoor04(_runner);
                _stage = 1;
            }
            else if (change == PlayModeStateChange.EnteredEditMode)
            {
                SessionState.EraseString(JobKey);
                EditorSceneManager.playModeStartScene = null;
            }
        }

        static void OnUpdate()
        {
            if (!EditorApplication.isPlaying || SessionState.GetString(JobKey, "") != "running" || _runner == null) return;
            if (!_runner.Finished) return;

            if (_stage == 1)
            {
                _log.Add("RECORDED indoor04: " + _runner.SavedPath);
                StartSeat05(_runner);
                _stage = 2;
            }
            else if (_stage == 2)
            {
                _log.Add("RECORDED seat05: " + _runner.SavedPath);
                StartSeatWide01(_runner);
                _stage = 3;
            }
            else if (_stage == 3)
            {
                _log.Add("RECORDED seat_wide01: " + _runner.SavedPath);
                StartPhaseCheck(_runner, _phaseTestIdx);
                _stage = 4;
            }
            else if (_stage == 4)
            {
                // Inspect observed delays directly from the last saved JSON (stored in p1t6b temp, not data/raw)
                _log.Add("PHASE_DONE idx=" + _phaseTestIdx + " path=" + _runner.SavedPath);
                _phaseTestIdx++;
                if (_phaseTestIdx < PhaseHoldSteps.Length)
                {
                    StartPhaseCheck(_runner, _phaseTestIdx);
                }
                else
                {
                    File.WriteAllLines(Path.Combine(OutDir, "play_suite_done.txt"), _log);
                    EditorApplication.isPlaying = false;
                }
            }
        }

        static void FinishWithError(string msg)
        {
            Directory.CreateDirectory(OutDir);
            File.WriteAllText(Path.Combine(OutDir, "play_suite_done.txt"), "ERROR: " + msg);
            EditorApplication.isPlaying = false;
        }

        static EpisodeRunner.Segment Seg(int steps, float fwd = 0f, float turn = 0f, bool run = false, bool sit = false, bool stand = false, bool impulse = false)
        {
            return new EpisodeRunner.Segment
            {
                steps = steps,
                impulseOnFirstStepOnly = impulse,
                action = new ActionData { moveForward = fwd, turn = turn, run = run, sit = sit, stand = stand }
            };
        }

        static void RunBoundaryChecks(EpisodeRunner r)
        {
            var tc = r.teacher;
            var ci = CultureInfo.InvariantCulture;
            var chairPos = new Vector3(0f, 0f, 2.5f);
            float chairYaw = 180f;
            tc.chairEnabled = true;
            tc.ResetEpisode(new Vector3(0f, 0f, 2.0f), 175f, r.chairRoot, chairPos, chairYaw);
            Physics.SyncTransforms();

            // Compute exact ideal start pose to construct controlled boundary offsets
            float idealYaw = TeacherController.YawOf(tc.sitAnchor.rotation) - tc.seatFacingYaw;
            var idealOff = Quaternion.Euler(0, idealYaw, 0) * new Vector3(tc.seatHipsOffset.x, 0f, tc.seatHipsOffset.y);
            var idealPos = new Vector3(tc.sitAnchor.position.x, 0f, tc.sitAnchor.position.z) - idealOff;

            var cases = new (string name, Vector3 pos, float yaw, bool chairOn, bool moveAnchorAway, bool expect)[]
            {
                ("inside_old_0.25m_15deg",   idealPos + new Vector3(0.25f, 0f, 0f), idealYaw + 15f, true,  false, true),
                ("edge_old_0.48m_42deg",     idealPos + new Vector3(0f, 0f, -0.48f), idealYaw - 42f, true,  false, true),
                ("expanded_dist_0.65m_15deg",idealPos + new Vector3(0.30f, 0f, -0.576f), idealYaw + 15f, true, false, true),
                ("expanded_ang_0.25m_56deg", idealPos + new Vector3(-0.25f, 0f, 0f), idealYaw - 56f, true,  false, true),
                ("expanded_both_0.65m_55deg",idealPos + new Vector3(0.35f, 0f, -0.547f), idealYaw + 55f, true, false, true),
                ("outside_dist_0.78m_10deg", idealPos + new Vector3(0f, 0f, -0.78f), idealYaw + 10f, true,  false, false),
                ("outside_ang_0.25m_68deg",  idealPos + new Vector3(0.25f, 0f, 0f), idealYaw + 68f, true,  false, false),
                ("behind_chair_0.55m",       tc.sitAnchor.position + new Vector3(0f, 0f, 0.30f), idealYaw, true, false, false),
                ("chair_disabled",           idealPos, idealYaw, false, false, false),
                ("no_seat_support",          idealPos, idealYaw, true, true, false),
            };

            var sb = new StringBuilder();
            sb.AppendLine("case,expected,actual,pass,dist_m,angle_deg,reason");
            Vector3 savedAnchorLocal = tc.sitAnchor.localPosition;
            foreach (var c in cases)
            {
                tc.chairEnabled = c.chairOn;
                tc.ResetEpisode(c.pos, c.yaw, r.chairRoot, chairPos, chairYaw);
                tc.sitAnchor.localPosition = c.moveAnchorAway ? savedAnchorLocal + new Vector3(2.0f, 0f, 0f) : savedAnchorLocal;
                Physics.SyncTransforms();
                bool ok = tc.SitAllowedDetailed(out float dist, out float ang, out string reason);
                bool pass = ok == c.expect;
                sb.AppendFormat(ci, "{0},{1},{2},{3},{4:F4},{5:F2},{6}\n", c.name, c.expect, ok, pass, dist, ang, reason);
                _log.Add(string.Format(ci, "BOUNDARY {0}: expect={1} got={2} pass={3} dist={4:F3}m ang={5:F1}deg reason={6}", c.name, c.expect, ok, pass, dist, ang, reason));
            }
            tc.sitAnchor.localPosition = savedAnchorLocal;
            tc.chairEnabled = true;
            File.WriteAllText(Path.Combine(OutDir, "sit_boundary_tests.csv"), sb.ToString());
        }

        static void StartIndoor04(EpisodeRunner r)
        {
            r.source = EpisodeRunner.Source.Script;
            r.episodeId = "p1t6b_indoor04";
            r.generatorType = "manual";
            r.generatorNote = "P1-T6b same input as wave2_indoor03";
            r.teacher.chairEnabled = false;
            r.startPosition = new Vector3(3f, 0f, -1.7f);
            r.startYaw = 0f;
            r.chairPosition = new Vector3(0f, 0f, 2.5f);
            r.chairYaw = 180f;
            r.segments = new List<EpisodeRunner.Segment>
            {
                Seg(24),
                Seg(100, fwd: 1f),
                Seg(30, fwd: 1f, turn: -1f),
                Seg(30, fwd: 1f, turn: 1f),
                Seg(64, fwd: 1f, turn: -1f, run: true),
                Seg(48, fwd: 1f, turn: 0f, run: true),
                Seg(25, fwd: 1f, turn: 1f, run: true),
                Seg(30)
            };
            r.StartEpisode();
        }

        static void StartSeat05(EpisodeRunner r)
        {
            r.source = EpisodeRunner.Source.Script;
            r.episodeId = "p1t6b_seat05";
            r.generatorType = "manual";
            r.generatorNote = "P1-T6b same input as wave2_seat04";
            r.teacher.chairEnabled = true;
            r.startPosition = new Vector3(0f, 0f, 2.0f);
            r.startYaw = 175f;
            r.chairPosition = new Vector3(0f, 0f, 2.5f);
            r.chairYaw = 180f;
            r.segments = new List<EpisodeRunner.Segment>
            {
                Seg(41),
                Seg(154, sit: true, impulse: true),
                Seg(70, stand: true, impulse: true),
                Seg(20, fwd: 1f)
            };
            r.StartEpisode();
        }

        static void StartSeatWide01(EpisodeRunner r)
        {
            // Expanded range test: ~0.62 m distance and ~54 deg yaw offset from ideal sitting start
            var tc = r.teacher;
            float idealYaw = TeacherController.YawOf(tc.sitAnchor.rotation) - tc.seatFacingYaw;
            var idealOff = Quaternion.Euler(0, idealYaw, 0) * new Vector3(tc.seatHipsOffset.x, 0f, tc.seatHipsOffset.y);
            var idealPos = new Vector3(tc.sitAnchor.position.x, 0f, tc.sitAnchor.position.z) - idealOff;

            r.source = EpisodeRunner.Source.Script;
            r.episodeId = "p1t6b_seat_wide01";
            r.generatorType = "manual";
            r.generatorNote = "P1-T6b expanded sit range (~0.62m, 54deg)";
            r.teacher.chairEnabled = true;
            r.startPosition = idealPos + new Vector3(0.32f, 0f, -0.53f); // dist = 0.619 m, in front of chair
            r.startYaw = idealYaw + 54f;
            r.chairPosition = new Vector3(0f, 0f, 2.5f);
            r.chairYaw = 180f;
            r.segments = new List<EpisodeRunner.Segment>
            {
                Seg(20),
                Seg(130, sit: true, impulse: true),
                Seg(60, stand: true, impulse: true),
                Seg(15, fwd: 1f)
            };
            r.StartEpisode();
        }

        static void StartPhaseCheck(EpisodeRunner r, int idx)
        {
            r.source = EpisodeRunner.Source.Script;
            r.episodeId = "p1t6b_phase_chk_" + idx;
            r.generatorType = "manual";
            r.generatorNote = "P1-T6b phase occupancy check " + idx;
            r.teacher.chairEnabled = true;
            r.startPosition = new Vector3(0f, 0f, 2.0f);
            r.startYaw = 175f;
            r.chairPosition = new Vector3(0f, 0f, 2.5f);
            r.chairYaw = 180f;
            r.segments = new List<EpisodeRunner.Segment>
            {
                Seg(20),
                Seg(PhaseHoldSteps[idx], sit: true, impulse: true),
                Seg(45, stand: true, impulse: true)
            };
            r.StartEpisode();
        }
    }
}