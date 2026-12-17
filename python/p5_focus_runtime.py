"""P5-M6: one checkpoint-driven environment path for evaluation and the live server.

A P5 C checkpoint is either the 5-channel model_p5 model (env = normalized chair anchor [B,5]) or
model_p5_focus.FocusC (env = packed static layout [B, 9+6N]: the same 5 anchor channels, then wall bounds and
obstacles; the 16 clockwise ranges are recomputed inside FocusC.step from the PREDICTED pos/yaw at every step,
so no future GT reaches the model). This module only decides which env to hand to the unchanged rollout_p5 /
model.step code:

    ck = peek(path)                          checkpoint dict without building the model
    is_focus(ck)                             model_class == "FocusC"
    load(path, norm_path=None)               (model, norm, ck); FocusC checks of model_p5_focus.load_checkpoint
    Layouts.for_checkpoint(ck)               the D4 layouts file the checkpoint was trained with (+ sha256)
    lay.split_env(split)                     np [n_episodes, 9+6N]; first 5 columns == dataset.normalize_env
    lay.episode_env(anchor_norm[5], episode_id, layout_id=None)  -> torch [1, 9+6N] for one episode

5-channel checkpoints never touch this module's packing: callers keep their original anchor arrays, so the
5-channel path stays bit-identical (python/tools/test_p5_focus_runtime.py checks it).
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import model_p5_focus as MF  # noqa: E402

ENV_MODE_ANCHOR = "anchor5"
ENV_MODE_FOCUS = "focus21"


def rpath(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def peek(path):
    return torch.load(path, map_location="cpu", weights_only=False)


def is_focus(ck):
    return ck.get("model_class") == "FocusC"


def env_mode(ck):
    return ENV_MODE_FOCUS if is_focus(ck) else ENV_MODE_ANCHOR


def load(path, map_location="cpu", norm_path=None):
    """(model, norm, ck) for FocusC (same checks as model_p5_focus.load_checkpoint) or any other model_p5 checkpoint.

    model_p5_focus.load_checkpoint reads with weights_only=True, which refuses the real training checkpoints
    (train_config holds torch.torch_version.TorchVersion); this loads like model_p5.load_checkpoint
    (weights_only=False, local trusted files only) and leaves model_p5_focus.py untouched while P5-T3 trains."""
    ck = torch.load(path, map_location="cpu", weights_only=False)
    if not is_focus(ck):
        return MF.base.load_checkpoint(path, map_location, norm_path)
    if ck["format"] != MF.base.CKPT_FORMAT or ck["model_config"].get("sensor_version") != 1:
        raise ValueError("expected focus sensor checkpoint v1")
    norm = MF.base.load_norm_torch(norm_path or ck["norm_path"])
    if norm["sha256"] != ck["norm_sha256"]:
        raise ValueError("normalization hash mismatch")
    model = MF.build_model(ck["kind"], norm, ck["model_config"])
    model.load_state_dict(ck["state_dict"])
    return model.to(map_location), norm, ck


def same_norm(np_norm, torch_norm):
    """dataset.load_norm dict vs model.load_norm_torch dict: identical statistics (data normalized as the model expects)."""
    return all(np.array_equal(np.asarray(np_norm[k], np.float32), torch_norm[k].numpy())
               for k in ("state_mean", "state_std", "env_mean", "env_std"))


class Layouts:
    """Parsed D4 layouts JSON (p5-focus-layouts-1)."""

    def __init__(self, path):
        self.path = rpath(path)
        b = self.path.read_bytes()
        self.sha256 = hashlib.sha256(b).hexdigest()
        self.doc = json.loads(b.decode("utf-8"))
        if self.doc.get("layout_format") != "p5-focus-layouts-1" or self.doc.get("target_chair_excluded") is not True:
            raise ValueError(f"{self.path}: not a p5-focus-layouts-1 file with the target chair excluded")
        self.dataset = self.doc["dataset"]

    @classmethod
    def for_checkpoint(cls, ck, path=None):
        if path is None:
            path = ck["train_config"]["config"].get("layouts")
            if not path:
                raise ValueError("FocusC checkpoint has no train_config.config.layouts; pass the layouts path")
        return cls(path)

    def layout(self, layout_id):
        if layout_id not in self.doc["layouts"]:
            raise KeyError(f"layout {layout_id} not in {self.path.name}")
        return self.doc["layouts"][layout_id]

    def split_env(self, split):
        """dataset.load_split dict -> np.float32 [n_ep, 9+6N] (model_p5_focus.split_env, the training path)."""
        return MF.split_env(split, self.doc).numpy()

    def episode_env(self, anchor_norm, episode_id, layout_id=None):
        """One episode: normalized anchor [5] + its static layout -> torch [1, 9+6N] (pack_env, the training path).
        layout_id defaults to the episode id (p2_cmu_v1 episodes in p5_focus_v1 use their own id as layout id)."""
        return MF.pack_env(np.asarray(anchor_norm, np.float32)[None], [self.layout(layout_id or episode_id)])

    def info(self):
        return {"layouts": str(self.path.relative_to(ROOT)).replace("\\", "/") if self.path.is_relative_to(ROOT)
                else str(self.path), "layouts_sha256": self.sha256, "layouts_dataset": self.dataset}


def layout_id_map(npz_path):
    """episode_id -> layout_id from a p5_focus_v1 split NPZ (reads only those two arrays)."""
    z = np.load(npz_path, allow_pickle=False)
    if "layout_ids" not in z.files:
        raise ValueError(f"{npz_path} has no layout_ids")
    return {str(e): str(l) for e, l in zip(z["episode_ids"], z["layout_ids"])}
