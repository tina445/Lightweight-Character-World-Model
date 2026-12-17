using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using UnityEngine;

namespace LCWM
{
    /// <summary>
    /// Records states/actions at 30 Hz after the Animator and UniVRM have finished the frame (LateUpdate, last in order).
    /// Alignment: the first LateUpdate after Begin() writes states[0]; every later frame writes actions[t] (the input the
    /// TeacherController accepted this frame) and states[t+1].
    /// </summary>
    [DefaultExecutionOrder(32000)]
    public class StateRecorder : MonoBehaviour
    {
        public const string SchemaVersion = "0.1";
        public const string UniVrmVersion = "0.131.5";

        public TeacherController teacher;
        public Transform chairRoot;
        public string chairPrefabPath = "";
        public TextAsset cmuClips;              // Assets/LCWM/Animations/CMU/cmu_clips.json
        public string avatarAsset = "Assets/Character/character.vrm";

        [Serializable] class ClipEntry { public string clip, source_clip_id, source_file, source_sha256; public int[] source_frames; public bool source_frames_inclusive, loop_pose; }
        [Serializable] class ClipTable { public string dataset, dataset_name, provider, revision; public ClipEntry[] clips; }

        public bool IsRecording { get; private set; }
        public string LastSavedPath { get; private set; }
        public int StateCount => _states.Count;

        readonly List<CharacterState> _states = new List<CharacterState>();
        readonly List<ActionData> _actions = new List<ActionData>(), _rawActions = new List<ActionData>();
        readonly List<string> _refRows = new List<string>();
        HumanoidPoseAdapter _adapter;
        ClipTable _table;
        Dictionary<string, ClipEntry> _byClip;
        double _time;
        string _episodeId, _generatorType, _generatorNote;
        int? _seed;
        static readonly CultureInfo CI = CultureInfo.InvariantCulture;
        static readonly HumanBodyBones[] RefBones = Enum.GetValues(typeof(HumanBodyBones)).Cast<HumanBodyBones>().Where(b => b != HumanBodyBones.LastBone).ToArray();

        public void Begin(string episodeId, string generatorType, string generatorNote, int? seed = null)
        {
            _states.Clear(); _actions.Clear(); _rawActions.Clear(); _refRows.Clear();
            _episodeId = episodeId; _generatorType = generatorType; _generatorNote = generatorNote; _seed = seed;
            _time = 0;
            _adapter?.Dispose();
            _adapter = new HumanoidPoseAdapter(teacher.Animator);
            if (cmuClips != null)
            {
                _table = JsonUtility.FromJson<ClipTable>(cmuClips.text);
                _byClip = _table.clips.ToDictionary(c => c.clip);
            }
            IsRecording = true;
        }

        void LateUpdate()
        {
            if (!IsRecording) return;
            if (_states.Count > 0)
            {
                _actions.Add(teacher.LastAcceptedAction);
                _rawActions.Add(teacher.LastRawAction);
                _time += Time.deltaTime;
            }
            _states.Add(Capture(_states.Count));
        }

        CharacterState Capture(int t)
        {
            var tr = teacher.transform;
            var s = new CharacterState
            {
                t = t,
                time = _time,
                rootPosition = tr.position,
                rootRotation = tr.rotation,
                muscles = new float[HumanTrait.MuscleCount],
                chairOccupied = teacher.ChairOccupied ? 1 : 0
            };
            _adapter.Read(out s.bodyPosition, out s.bodyRotation, s.muscles);
            if (t > 0)
            {
                var prev = _states[t - 1];
                double dt = s.time - prev.time;
                s.rootVelocity = dt > 0 ? (s.rootPosition - prev.rootPosition) / (float)dt : Vector3.zero;
            }
            teacher.DominantClip(out s.teacherState, out s.clip, out s.clipTime);
            s.clipFrame = Mathf.RoundToInt(s.clipTime * 30f);
            var hips = teacher.Animator.GetBoneTransform(HumanBodyBones.Hips);
            s.hipsWorldPosition = hips.position;
            // reference bones for round-trip (results/roundtrip, not part of the contract)
            var sb = new StringBuilder();
            sb.Append(t);
            foreach (var b in RefBones)
            {
                var bt = teacher.Animator.GetBoneTransform(b);
                if (bt == null) continue;
                var p = bt.position; var q = bt.rotation;
                sb.Append(',').Append(b).Append(':').Append(F(p.x)).Append(' ').Append(F(p.y)).Append(' ').Append(F(p.z)).Append(' ')
                  .Append(F(q.x)).Append(' ').Append(F(q.y)).Append(' ').Append(F(q.z)).Append(' ').Append(F(q.w));
            }
            _refRows.Add(sb.ToString());
            return s;
        }

        /// <summary>Stops and writes data/raw/&lt;episode_id&gt;.json (+ results/roundtrip/&lt;episode_id&gt;_teacher_ref.txt).</summary>
        public string End(string actionSemanticsJson, string batch = "", bool diagnostic = false)
        {
            IsRecording = false;
            var root = Path.GetFullPath(Path.Combine(Application.dataPath, "../.."));
            var dir = diagnostic ? Path.Combine(root,"results/roundtrip",batch,"raw") : Path.Combine(root, "data/raw", batch);
            Directory.CreateDirectory(dir);
            var path = Path.Combine(dir, _episodeId + ".json");
            try
            {
                string json = ToJson(actionSemanticsJson);
                if (batch.Length == 0) File.WriteAllText(path, json, new UTF8Encoding(false));
                else
                {
                    File.WriteAllText(path+".tmp", json, new UTF8Encoding(false));
                    File.Move(path+".tmp",path); // Never replace an existing batch episode.
                }
            }
            finally
            {
                _adapter?.Dispose();
                _adapter = null;
            }
            var refDir = Path.Combine(root, "results/roundtrip", batch);
            Directory.CreateDirectory(refDir);
            File.WriteAllLines(Path.Combine(refDir, _episodeId + "_teacher_ref.txt"), _refRows);
            LastSavedPath = path;
            return path;
        }

        static string F(float v)
        {
            if (float.IsNaN(v) || float.IsInfinity(v))
                throw new InvalidDataException("LCWM recording contains a non-finite value.");
            return v.ToString("G9", CI);
        }

        string WithObservedDelays(string semantics)
        {
            var sit = new List<int>();
            var stand = new List<int>();
            int sitAt = -1, standAt = -1;
            for (int t = 0; t < _actions.Count; t++)
            {
                if (_actions[t].sit) sitAt = t;
                if (_actions[t].stand) standAt = t;
                int change = _states[t + 1].chairOccupied - _states[t].chairOccupied;
                if (change > 0 && sitAt >= 0)
                {
                    sit.Add(t + 1 - sitAt);
                    sitAt = -1;
                }
                if (change < 0 && standAt >= 0)
                {
                    stand.Add(t + 1 - standAt);
                    standAt = -1;
                }
            }
            return semantics.Substring(0, semantics.Length - 1) +
                ", \"observed_chair_delays_steps\": {\"sit\": [" + string.Join(", ", sit) +
                "], \"stand\": [" + string.Join(", ", stand) + "]}}";
        }
        static string V(Vector3 v) { return "[" + F(v.x) + ", " + F(v.y) + ", " + F(v.z) + "]"; }
        static string Q(Quaternion q)
        {
            float n = Mathf.Sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w);
            if (n > 0) { q.x /= n; q.y /= n; q.z /= n; q.w /= n; }
            return "[" + F(q.x) + ", " + F(q.y) + ", " + F(q.z) + ", " + F(q.w) + "]";
        }
        static string S(string s) { return "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"") + "\""; }

        string ToJson(string actionSemanticsJson)
        {
            var a = teacher.Animator;
            var sb = new StringBuilder(1 << 20);
            sb.Append("{\n");
            sb.Append("  \"schema_version\": ").Append(S(SchemaVersion)).Append(",\n");
            sb.Append("  \"representation\": \"humanpose\",\n");
            sb.Append("  \"meta\": {\n");
            sb.Append("    \"episode_id\": ").Append(S(_episodeId)).Append(",\n");
            sb.Append("    \"created_at\": ").Append(S(DateTimeOffset.Now.ToString("yyyy-MM-ddTHH:mm:sszzz", CI))).Append(",\n");
            sb.Append("    \"scene\": ").Append(S(gameObject.scene.name)).Append(",\n");
            sb.Append("    \"unity_version\": ").Append(S(Application.unityVersion)).Append(",\n");
            sb.Append("    \"univrm_version\": ").Append(S(UniVrmVersion)).Append(",\n");
            sb.Append("    \"avatar_asset\": ").Append(S(avatarAsset)).Append(",\n");
            sb.Append("    \"sample_rate_hz\": 30,\n");
            sb.Append("    \"human_scale\": ").Append(F(a.humanScale)).Append(",\n");
            sb.Append("    \"muscle_count\": ").Append(HumanTrait.MuscleCount).Append(",\n");
            sb.Append("    \"muscle_names\": [").Append(string.Join(", ", HumanTrait.MuscleName.Select(S).ToArray())).Append("],\n");
            sb.Append("    \"action_semantics\": ").Append(WithObservedDelays(actionSemanticsJson)).Append(",\n");
            sb.Append("    \"chair_enabled\": ").Append(teacher.chairEnabled ? "true" : "false").Append(",\n");
            sb.Append("    \"generator\": {\"type\": ").Append(S(_generatorType)).Append(", \"seed\": ").Append(_seed.HasValue ? _seed.Value.ToString(CI) : "null")
              .Append(", \"sequence\": ").Append(S(_generatorNote)).Append("},\n");
            sb.Append("    \"motion_source\": ");
            if (_table == null) sb.Append("null");
            else
            {
                var used = teacher.UsedClips.Where(c => _byClip.ContainsKey(c)).OrderBy(c => c).Select(c => _byClip[c]).ToList();
                sb.Append("{\"dataset\": ").Append(S(_table.dataset)).Append(", \"dataset_name\": ").Append(S(_table.dataset_name))
                  .Append(", \"provider\": ").Append(S(_table.provider)).Append(", \"revision\": ").Append(S(_table.revision)).Append(", \"clips\": [");
                for (int i = 0; i < used.Count; i++)
                {
                    var c = used[i];
                    if (i > 0) sb.Append(", ");
                    sb.Append("{\"clip\": ").Append(S(c.clip)).Append(", \"source_clip_id\": ").Append(S(c.source_clip_id))
                      .Append(", \"source_file\": ").Append(S(c.source_file)).Append(", \"source_sha256\": ").Append(S(c.source_sha256))
                      .Append(", \"source_frames\": [").Append(c.source_frames[0]).Append(", ").Append(c.source_frames[1]).Append("]")
                      .Append(", \"source_frames_inclusive\": true, \"loop_pose\": ").Append(c.loop_pose ? "true" : "false").Append("}");
                }
                var unknown = teacher.UsedClips.Where(c => !_byClip.ContainsKey(c)).ToArray();
                sb.Append("], \"unlisted_clips\": [").Append(string.Join(", ", unknown.Select(S).ToArray())).Append("]}");
            }
            sb.Append("\n  },\n");
            sb.Append("  \"environment\": {\n");
            var anchor = teacher.sitAnchor;
            bool chairOn = teacher.chairEnabled && chairRoot != null && chairRoot.gameObject.activeInHierarchy && anchor != null;
            sb.Append("    \"chair_prefab\": ").Append(chairOn ? S(chairPrefabPath) : "null").Append(",\n");
            sb.Append("    \"sit_anchor_position\": ").Append(chairOn ? V(anchor.position) : "[0, 0, 0]").Append(",\n");
            sb.Append("    \"sit_anchor_rotation\": ").Append(chairOn ? Q(anchor.rotation) : "[0, 0, 0, 1]").Append("\n");
            sb.Append("  },\n");
            sb.Append("  \"states\": [\n");
            for (int i = 0; i < _states.Count; i++)
            {
                var s = _states[i];
                string srcFrame = "null";
                if (_byClip != null && !string.IsNullOrEmpty(s.clip) && _byClip.TryGetValue(s.clip, out var ce)) srcFrame = (ce.source_frames[0] + s.clipFrame).ToString(CI);
                sb.Append("    {\"t\": ").Append(s.t).Append(", \"time\": ").Append(s.time.ToString("R", CI))
                  .Append(", \"root_position\": ").Append(V(s.rootPosition)).Append(", \"root_rotation\": ").Append(Q(s.rootRotation))
                  .Append(", \"root_velocity\": ").Append(V(s.rootVelocity))
                  .Append(", \"body_position\": ").Append(V(s.bodyPosition)).Append(", \"body_rotation\": ").Append(Q(s.bodyRotation))
                  .Append(", \"muscles\": [").Append(string.Join(", ", s.muscles.Select(F).ToArray())).Append("]")
                  .Append(", \"chair_occupied\": ").Append(s.chairOccupied)
                  .Append(", \"debug\": {\"teacher_state\": ").Append(S(s.teacherState)).Append(", \"clip\": ").Append(S(s.clip))
                  .Append(", \"clip_time\": ").Append(F(s.clipTime)).Append(", \"clip_frame\": ").Append(s.clipFrame)
                  .Append(", \"source_frame\": ").Append(srcFrame)
                  .Append(", \"hips_world_position\": ").Append(V(s.hipsWorldPosition)).Append("}}")
                  .Append(i < _states.Count - 1 ? ",\n" : "\n");
            }
            sb.Append("  ],\n");
            sb.Append("  \"actions\": [\n");
            for (int i = 0; i < _actions.Count; i++)
            {
                var x = _actions[i]; var r = _rawActions[i];
                sb.Append("    {\"t\": ").Append(i).Append(", \"moveForward\": ").Append(F(x.moveForward)).Append(", \"turn\": ").Append(F(x.turn))
                  .Append(", \"run\": ").Append(x.run ? 1 : 0).Append(", \"sit\": ").Append(x.sit ? 1 : 0).Append(", \"stand\": ").Append(x.stand ? 1 : 0)
                  .Append(", \"debug\": {\"raw_action\": {\"moveForward\": ").Append(F(r.moveForward)).Append(", \"turn\": ").Append(F(r.turn))
                  .Append(", \"run\": ").Append(r.run ? 1 : 0).Append(", \"sit\": ").Append(r.sit ? 1 : 0).Append(", \"stand\": ").Append(r.stand ? 1 : 0).Append("}}}")
                  .Append(i < _actions.Count - 1 ? ",\n" : "\n");
            }
            sb.Append("  ]\n}\n");
            return sb.ToString();
        }

        void OnDestroy() { _adapter?.Dispose(); }
    }
}
