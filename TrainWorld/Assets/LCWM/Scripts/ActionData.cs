using System;
using UnityEngine;

namespace LCWM
{
    /// <summary>One step of Teacher input (PROJECT_SPEC Task 4). sit/stand are impulses (1 on the step they are pressed).</summary>
    [Serializable]
    public struct ActionData
    {
        [Range(0f, 1f)] public float moveForward;
        [Range(-1f, 1f)] public float turn;
        public bool run;
        public bool sit;
        public bool stand;

        public static ActionData Idle => default;

        public override string ToString()
        {
            return string.Format("fwd={0:F2} turn={1:F2} run={2} sit={3} stand={4}", moveForward, turn, run ? 1 : 0, sit ? 1 : 0, stand ? 1 : 0);
        }
    }
}
