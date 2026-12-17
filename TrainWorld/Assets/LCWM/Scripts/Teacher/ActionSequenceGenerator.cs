#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;

namespace LCWM
{
    [DefaultExecutionOrder(-110)]
    public class ActionSequenceGenerator : MonoBehaviour
    {
        const string TablePath = "Assets/Tables and Chairs/Prefabs/Table1.prefab";
        const string Base = "Assets/LCWM/";
        [Serializable] class Layout
        {
            public string episode_id, sequence, reason, sha256;
            public int seed, attempt, states;
            public Vector3 start, chair, table;
            public float yaw, chairYaw, tableYaw;
            public Bounds[] decor;
            public Bounds chairBounds, tableBounds;
        }
        [Serializable] class Manifest
        {
            public string revision = "T6b-CMU/T7-v3", tablePrefab = TablePath;
            public string policy = "System.Random(seed), sequential retries. Room +/-5.95 m; world AABBs; root +/-0.22 m walls/table, chair-local +/-0.12 m except intended seat contact. Side walk then 60 degree arc toward seat facing. Reserve seeds 7200..7299 with fresh layouts.";
            public List<string> sha256 = new List<string>();
            public List<Layout> trials = new List<Layout>();
        }
        Manifest manifest = new Manifest();
        readonly List<ActionData> plan = new List<ActionData>();
        TeacherController t;
        StateRecorder rec;
        Transform chair, table;
        CmuRoom room;
        Bounds localChair;
        System.Random rng;
        Layout row;
        string batch, report;
        int seed, last, step, attempt;
        const string Production = "p2_cmu_v1";
        bool phase2, replay;
        static int SeedAt(int i) => i<240 ? 8100+i : i<270 ? 8400+i-240 : 7200+i-270;

        public static void Phase2(int total=300, string replayBatch="")
        {
            if(total<1 || total>300 || (replayBatch!="" &&
                !System.Text.RegularExpressions.Regex.IsMatch(replayBatch,@"^p2_replay_[a-z0-9_]+$")))
                throw new ArgumentException();
            Launch(replayBatch=="" ? Production : replayBatch,0,total,true);
        }

        public static void Generate(string batchName = "p1t7_v3", int first = 7101, int count = 12)
            => Launch(batchName,first,count,false);

        static void Launch(string batchName,int first,int count,bool phase2)
        {
            var runner = FindFirstObjectByType<EpisodeRunner>();
            if (!Application.isPlaying || !runner || runner.gameObject.scene.name != "TeacherScene" ||
                runner.recorder.IsRecording || FindFirstObjectByType<ActionSequenceGenerator>() ||
                !phase2 && (count < 1 || count > 20 || !System.Text.RegularExpressions.Regex.IsMatch(batchName, @"^p1t7[a-z0-9_]*$")))
                throw new InvalidOperationException("Requires idle TeacherScene Play and a new batch.");
            var root = Path.GetFullPath(Path.Combine(Application.dataPath, "../.."));
            var report = Path.Combine(root,"results/roundtrip",batchName);
            if (batchName!=Production && (Directory.Exists(report) || Directory.Exists(Path.Combine(root,"data/raw",batchName))))
                throw new IOException("Batch exists");
            Directory.CreateDirectory(report);
            var g = runner.gameObject.AddComponent<ActionSequenceGenerator>();
            g.batch = batchName;
            g.phase2 = phase2;
            g.replay = phase2 && batchName!=Production;
            g.report = report;
            g.seed = first;
            g.last = first + count;
            g.t = runner.teacher;
            g.rec = runner.recorder;
            g.chair = runner.chairRoot;
        }

        static string Hash(string file)
        {
            using var sha = SHA256.Create();
            using var stream = File.OpenRead(file);
            return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
        }

        void Start()
        {
            enabled = false;
            foreach (string path in Directory.GetFiles(Base+"Animations/CMU","*.anim").Concat(new[]{
                Base+"Animation/TeacherController.controller", Base+"Scenes/TeacherScene.unity",
                Base+"Scripts/TeacherController.cs", Base+"Scripts/Teacher/ActionSequenceGenerator.cs",
                Base+"Scripts/StateRecorder.cs", Base+"Editor/CmuClipConverter.cs", TablePath, rec.chairPrefabPath}))
                manifest.sha256.Add(Hash(path)+"  "+path.Replace((char)92,'/'));
            if(phase2)
            {
                manifest.revision="T6b-CMU corrected / P2 v1 / Furniture_ges1 studio v1 (sek1-4,bed1,bed2,tumba_fur) / schema 0.1";
                manifest.policy="System.Random(seed), sequential retries. Train 8100-8339, validation 8400-8429, test 7200-7229. Room +/-5.95m (east window 5.7m), furniture AABBs, root +/-0.22m walls/table, chair-local +/-0.12m except contact, seat support and access. No full-body collision test.";
                foreach(var path in new[]{CmuRoom.Source,Base+"Scripts/Teacher/CmuRoom.cs",Base+"Animations/CMU/cmu_clips.json",Base+"Scripts/HumanoidPoseAdapter.cs",Base+"Scripts/EpisodeRunner.cs"})
                    manifest.sha256.Add(Hash(path)+"  "+path);
                manifest.sha256.Sort(StringComparer.Ordinal);
                string checkpoint=Path.Combine(report,"manifest.json");
                if(File.Exists(checkpoint))
                {
                    var old=JsonUtility.FromJson<Manifest>(File.ReadAllText(checkpoint));
                    if(old.revision!=manifest.revision || !old.sha256.SequenceEqual(manifest.sha256))
                        throw new IOException("Generator inputs changed");
                    manifest=old;
                }
                var raw=Path.GetFullPath(Path.Combine(Application.dataPath,"../../data/raw",batch));
                foreach(var x in manifest.trials.Where(x=>x.reason=="accepted"))
                {
                    if(x.seed!=SeedAt(seed++) || x.episode_id!=batch+"_"+x.seed ||
                        Hash(Path.Combine(raw,x.episode_id+".json"))!=x.sha256)
                        throw new IOException("Invalid checkpoint");
                }
                if(Directory.Exists(raw) && Directory.GetFiles(raw,"*.json").Length!=seed)
                    throw new IOException("Unexpected raw episode");
                if(seed>=last){Destroy(this);return;}
                last=SeedAt(last-1)+1;
                seed=SeedAt(seed);
            }
            Controls();
            chair.SetPositionAndRotation(Vector3.zero,Quaternion.identity);
            Physics.SyncTransforms();
            localChair=Footprint(chair);
            table = Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(TablePath)).transform;
            if(phase2)
            {
                table.localScale*=.78f;
                room=CmuRoom.Build(chair,table);
            }
            Time.captureDeltaTime = 1f/30;
            Next();
        }

        Vector3 Target()
        {
            var a = t.sitAnchor;
            return new Vector3(a.position.x,0,a.position.z) - Quaternion.Euler(0,a.eulerAngles.y-t.seatFacingYaw,0)
                * new Vector3(t.seatHipsOffset.x,0,t.seatHipsOffset.y);
        }

        void Controls()
        {
            var a = t.sitAnchor;
            var target = Target();
            t.transform.SetPositionAndRotation(target + a.forward*.55f,Quaternion.Euler(0,a.eulerAngles.y-t.seatFacingYaw,0));
            var seat = chair.GetComponentInChildren<Collider>();
            var block = new GameObject("T7Block").AddComponent<BoxCollider>();
            block.size = Vector3.one*.08f;
            block.transform.position = target + a.forward*.27f + Vector3.up*.55f;
            var csv = new List<string>{"case,accepted,distance_m,angle_deg,front_m,reason"};
            try
            {
                foreach (var expected in new[]{"ok","no_seat_support","obstacle:T7Block"})
                {
                    seat.enabled = expected!="no_seat_support";
                    block.enabled = expected.StartsWith("obstacle");
                    Physics.SyncTransforms();
                    bool ok = t.SitAllowedDetailed(out float d,out float angle,out string why);
                    float front = Vector3.Dot(t.transform.position-a.position,a.forward);
                    csv.Add(FormattableString.Invariant($"{expected},{ok},{d},{angle},{front},{why}"));
                    File.WriteAllLines(Path.Combine(report,"isolated_controls.csv"),csv);
                    if (why!=expected || ok!=(expected=="ok") || front<0) throw new Exception(why);
                }
            }
            finally { seat.enabled=true; block.enabled=false; Destroy(block.gameObject); }
        }

        float Range(float lo,float hi) => Mathf.Lerp(lo,hi,(float)rng.NextDouble());
        Vector3 Point(float r) => new Vector3(Range(-r,r),0,Range(-r,r));
        void Add(int n,float speed=0,float turn=0,bool run=false)
        {
            for(int i=0;i<n;i++) plan.Add(new ActionData{moveForward=speed,turn=turn,run=run});
        }

        void Plan()
        {
            plan.Clear();
            if(phase2)
            {
                float speed=Range(.65f,1);
                Add(rng.Next(12,32));
                int side=seed%6<3 ? 1 : -1;
                if(seed%3==0)
                {
                    row.sequence="IdleWalkRunStop";
                    Add(rng.Next(20,43),speed);
                    Add(rng.Next(20,51),Range(.76f,1),0,true);
                    if(rng.Next(2)==1) Add(rng.Next(8,24),Range(.55f,.9f));
                }
                else if(seed%3==1)
                {
                    row.sequence=side>0 ? "WalkRightWalkStop" : "WalkLeftWalkStop";
                    Add(rng.Next(20,43),speed);
                    Add(rng.Next(24,47),speed,side*Range(.62f,1));
                    Add(rng.Next(20,43),Range(.6f,1));
                }
                else
                {
                    row.sequence="WalkApproachSitStand";
                    row.start=chair.TransformPoint(new Vector3(side*Range(1.15f,1.25f),0,Range(.58f,.64f)));
                    row.yaw=row.chairYaw+side*Range(-107,-103);
                    speed=Range(.82f,1);
                    Add(rng.Next(18,22),speed);
                    Add(20,speed,side);
                    plan.Add(new ActionData{sit=true});
                    Add(rng.Next(60,116));
                    plan.Add(new ActionData{stand=true});
                    Add(50);
                }
                Add(rng.Next(16,31));
                return;
            }
            float walk=Range(.82f,1);
            Add(rng.Next(12,24));
            switch(seed%3)
            {
                case 0:
                    row.sequence="IdleWalkRunStop";
                    Add(rng.Next(23,36),walk);
                    Add(rng.Next(21,34),Range(.89f,1),0,true);
                    break;
                case 1:
                    int sign=seed%2==0 ? 1 : -1;
                    row.sequence=sign>0 ? "WalkRightWalkStop" : "WalkLeftWalkStop";
                    Add(rng.Next(22,35),walk);
                    Add(rng.Next(24,39),walk,sign*Range(.72f,1));
                    Add(rng.Next(24,40),walk);
                    break;
                default:
                    row.sequence="WalkApproachSitStand";
                    row.start=chair.TransformPoint(new Vector3(Range(1.15f,1.25f),0,Range(.58f,.64f)));
                    row.yaw=row.chairYaw+Range(-107,-103);
                    Add(rng.Next(18,22),walk);
                    Add(20,walk,1);
                    plan.Add(new ActionData{sit=true});
                    Add(rng.Next(70,94));
                    plan.Add(new ActionData{stand=true});
                    Add(50);
                    break;
            }
            Add(rng.Next(17,25));
        }

        static Bounds Footprint(Transform tr)
        {
            var b = tr.GetComponentsInChildren<Renderer>().Select(r=>r.bounds)
                .Concat(tr.GetComponentsInChildren<Collider>().Select(c=>c.bounds))
                .Aggregate((x,y)=>{x.Encapsulate(y);return x;});
            return new Bounds(new Vector3(b.center.x,0,b.center.z),new Vector3(b.size.x,2,b.size.z));
        }
        bool Inside(Bounds b) => (!phase2 || b.max.x<5.7f) && Mathf.Abs(b.center.x)+b.extents.x<5.95f && Mathf.Abs(b.center.z)+b.extents.z<5.95f;
        string Collision(Vector3 p,bool contact)
        {
            var b=new Bounds(p,new Vector3(.44f,2,.44f));
            if(!Inside(b)) return "wall";
            if(phase2 && row.decor.Any(box=>box.Intersects(b))) return "decor";
            if(b.Intersects(row.tableBounds)) return "table";
            var localRoot = new Bounds(chair.InverseTransformPoint(p),new Vector3(.24f,2,.24f));
            if(!contact && localRoot.Intersects(localChair)) return "chair";
            return null;
        }

        string Place()
        {
            row=new Layout{seed=seed,attempt=++attempt,episode_id=batch+"_"+seed,
                chair=Point(4),chairYaw=Range(0,360),table=Point(5),tableYaw=Range(0,360),
                start=Point(2),yaw=Range(0,360)};
            if(phase2)
            {
                row.decor=room.Place(rng);
                row.chair=Point(3.45f);
                row.chairYaw=rng.Next(4)*90+Range(-6,6);
                row.tableYaw=row.chairYaw;
                row.table=row.chair+Quaternion.Euler(0,row.chairYaw,0)*new Vector3(Range(-.2f,.2f),0,Range(1.58f,1.82f));
            }
            manifest.trials.Add(row);
            chair.SetPositionAndRotation(row.chair,Quaternion.Euler(0,row.chairYaw,0));
            table.SetPositionAndRotation(row.table,Quaternion.Euler(0,row.tableYaw,0));
            table.position-=Vector3.up*table.GetComponentsInChildren<Renderer>().Min(r=>r.bounds.min.y);
            row.table=table.position;
            Plan();
            Physics.SyncTransforms();
            row.tableBounds=Footprint(table);
            row.chairBounds=Footprint(chair);
            if(!Inside(row.chairBounds)||!Inside(row.tableBounds)) return "furniture_wall";
            if(row.tableBounds.Intersects(row.chairBounds)) return "overlap";
            if(phase2)
            {
                for(int i=0;i<row.decor.Length;i++)
                {
                    var b=row.decor[i];
                    if(!Inside(b) || b.Intersects(row.tableBounds) || b.Intersects(row.chairBounds)) return "decor_overlap";
                    for(int j=0;j<i;j++) if(b.Intersects(row.decor[j])) return "decor_pair";
                }
            }
            var target=Target();
            t.transform.SetPositionAndRotation(target+t.sitAnchor.forward*.4f,Quaternion.Euler(0,row.chairYaw-t.seatFacingYaw,0));
            if(!t.SitAllowedDetailed(out _,out _,out var why)) return why;
            for(int k=0;k<=(phase2?6:10);k++)
                if(Collision(target+t.sitAnchor.forward*(k*.1f),true)!=null) return "access";
            return Collision(row.start,false);
        }

        void Next()
        {
            enabled=false;
            if(attempt==0) rng=new System.Random(seed);
            do
            {
                if(attempt>=60) { Save(); throw new Exception("Retry limit "+seed); }
                var rejection=Place();
                row.reason=rejection;
            } while(row.reason!=null);
            t.ResetEpisode(row.start,row.yaw,chair,row.chair,row.chairYaw);
            rec.Begin(row.episode_id,"seeded",row.sequence,seed);
            step=0;
            enabled=true;
        }

        void Save()
        {
            string path=Path.Combine(report,"manifest.json");
            File.WriteAllText(path+".tmp",JsonUtility.ToJson(manifest,true));
            if(File.Exists(path)) File.Replace(path+".tmp",path,null);
            else File.Move(path+".tmp",path);
        }

        void Update()
        {
            // Start() and retries share one reset frame before the first input.
            if(rec.StateCount==0) return;
            var why=Collision(t.transform.position,t.CurrentPhase!=TeacherController.Phase.Locomotion || t.Animator.IsInTransition(0));
            if(step>0 && (plan[step-1].sit!=t.LastAcceptedAction.sit || plan[step-1].stand!=t.LastAcceptedAction.stand))
                why="impulse_rejected";
            if(step<plan.Count && plan[step].sit && !t.SitAllowedDetailed(out _,out _,out string gate)) why=gate;
            if(why!=null){row.reason=why+"@"+step; Next();return;}
            if(phase2 && seed<8106 && step==30)
                room.Capture(Path.Combine(report,seed+(seed%2==0?"_wide":"_actor")+"_30.png"),t.transform,seed%2==0);
            if(step<plan.Count){t.Apply(plan[step++]);return;}
            enabled=false;
            row.states=rec.StateCount;
            row.sha256=Hash(rec.End(ActionSemantics.Json(t),batch,replay));
            row.reason="accepted";
            Save();
            if(++seed==last){
                Debug.Log("Complete "+batch);
                if(phase2){Destroy(table.gameObject);Destroy(this);}
                return;
            }
            if(phase2 && seed==8340) seed=8400;
            if(phase2 && seed==8430) seed=7200;
            attempt=0;
            Next();
        }
    }
}
#endif
