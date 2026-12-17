"""Window dataset over the Phase 2 NPZ (numpy only; works with torch DataLoader's default collate).

    from dataset import load_split, WindowDataset
    split = load_split("data/processed/p2_cmu_v1/train.npz", "data/normalization/p2_cmu_v1.json")
    ds = WindowDataset(split, context=8, horizon=8)
    item = ds[0]   # dict of float32 arrays

A window covers states[i .. i+context+horizon] and actions[i .. i+context+horizon-1] of one
episode, so it never crosses an episode boundary. States and env are normalized with the
train-split statistics given; actions are returned as recorded (contract-bounded).
Item keys:
  states   [context+horizon+1, 113]  normalized; states[k+1] is the result of actions[k]
  actions  [context+horizon, 5]
  env      [5]                        normalized
  episode  int, start int             index into the split and first state index in the episode
"""
import json
from pathlib import Path

import numpy as np


def load_norm(path):
    n = json.loads(Path(path).read_text(encoding="utf-8"))
    return {"state_mean": np.asarray(n["state"]["mean"], np.float32), "state_std": np.asarray(n["state"]["std"], np.float32),
            "env_mean": np.asarray(n["env"]["mean"], np.float32), "env_std": np.asarray(n["env"]["std"], np.float32),
            "raw": n}


def load_split(npz_path, norm_path):
    z = np.load(npz_path, allow_pickle=False)
    d = {k: z[k] for k in z.files}
    d["norm"] = load_norm(norm_path)
    return d


def normalize_states(x, norm):
    return (np.asarray(x, np.float32) - norm["state_mean"]) / norm["state_std"]


def denormalize_states(x, norm):
    return np.asarray(x, np.float32) * norm["state_std"] + norm["state_mean"]


def normalize_env(c, norm):
    return (np.asarray(c, np.float32) - norm["env_mean"]) / norm["env_std"]


def transitions(split):
    """(state, action, next_state, episode) arrays, raw values, never crossing episodes."""
    return (split["states"][split["trans_state_idx"]], split["actions"][split["trans_action_idx"]],
            split["states"][split["trans_next_state_idx"]], split["trans_episode"])


class WindowDataset:
    def __init__(self, split, context=8, horizon=8, stride=1):
        self.s = normalize_states(split["states"], split["norm"])
        self.a = split["actions"].astype(np.float32)
        self.c = normalize_env(split["env"], split["norm"])
        self.so, self.ao = split["ep_state_offsets"], split["ep_action_offsets"]
        self.L = context + horizon
        self.index = []
        for e in range(len(self.so) - 1):
            n_act = int(self.ao[e + 1] - self.ao[e])
            for i in range(0, n_act - self.L + 1, stride):
                self.index.append((e, i))

    def __len__(self):
        return len(self.index)

    def __getitem__(self, k):
        e, i = self.index[k]
        s0, a0 = int(self.so[e]) + i, int(self.ao[e]) + i
        return {"states": self.s[s0:s0 + self.L + 1], "actions": self.a[a0:a0 + self.L],
                "env": self.c[e], "episode": e, "start": i}
