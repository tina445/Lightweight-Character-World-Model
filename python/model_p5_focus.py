"""P5 focus C. Pass packed static env [B,9+6*N] to rollout_p5 / model_p5.compute_loss.
Only five normalized anchor channels and sixteen current ranges reach the GRU.
"""
import math
import torch
import model_p5 as base
from model_p5 import save_checkpoint, compute_loss


def pack_env(anchor, layouts):
    """CPU setup once per split or server scene. Layout order must match anchor rows."""
    anchor = torch.as_tensor(anchor, dtype=torch.float32, device="cpu")
    if not layouts or anchor.shape != (len(layouts), 5):
        raise ValueError("expected one layout per normalized anchor")
    n = max(len(row["obstacles"]) for row in layouts)
    rows = []
    for row in layouts:
        xmin, zmin, xmax, zmax = row["bounds"]
        if not (xmin < xmax and zmin < zmax):
            raise ValueError("invalid wall bounds")
        values = [xmin, zmin, xmax, zmax]
        for x, z, hx, hz, angle in row["obstacles"]:
            if not (hx > 0 and hz > 0):
                raise ValueError("invalid obstacle half extents")
            values.extend((x, z, hx, hz, math.sin(angle), math.cos(angle)))
        rows.append(values + [0.] * (6 * (n - len(row["obstacles"]))))
    packed = torch.cat((anchor, torch.tensor(rows, dtype=anchor.dtype)), -1)
    if not torch.isfinite(packed).all():
        raise ValueError("nonfinite environment")
    return packed


def split_env(split, layouts_doc):
    """dataset.load_split + parsed D4 *_layouts.json -> static tensor indexed by episode."""
    from dataset import normalize_env
    if layouts_doc["target_chair_excluded"] is not True or layouts_doc["dataset"] != split["norm"]["raw"]["dataset"]:
        raise ValueError("layout metadata mismatch")
    return pack_env(normalize_env(split["env"], split["norm"]),
                    [layouts_doc["layouts"][key] for key in split["layout_ids"]])


def _slab(origin, direction, half):
    parallel = direction.abs() < 1e-6
    safe = direction.masked_fill(parallel, 1.)
    a, b = (-half - origin) / safe, (half - origin) / safe
    near = torch.minimum(a, b).masked_fill(parallel, -torch.inf)
    far = torch.maximum(a, b).masked_fill(parallel, torch.inf)
    return near, far.masked_fill(parallel & (origin.abs() > half), -torch.inf)


def ranges(env, pos, yaw, angles=None):
    """Clockwise from Unity +Z. Outside room or inside solid -> zero clearance."""
    if env.ndim != 2 or env.size(1) < 9 or (env.size(1)-9) % 6:
        raise ValueError("expected packed static layout")
    if pos.shape != (len(env), 3) or yaw.shape != (len(env),):
        raise ValueError("pose batch mismatch")
    if angles is None:
        angles = torch.arange(16, device=yaw.device, dtype=yaw.dtype) * (math.pi / 8)
    theta = yaw[:, None] + angles
    dx, dz = theta.sin(), theta.cos()
    x, z = pos[:, 0:1], pos[:, 2:3]
    xmin, zmin, xmax, zmax = env[:, 5:9].split(1, -1)
    inside = (x >= xmin) & (x <= xmax) & (z >= zmin) & (z <= zmax)

    def wall(p, d, lo, hi):
        parallel = d.abs() < 1e-6
        t = (torch.where(d > 0, hi, lo) - p) / d.masked_fill(parallel, 1.)
        return t.masked_fill(parallel, torch.inf)

    dist = torch.minimum(wall(x, dx, xmin, xmax), wall(z, dz, zmin, zmax))
    if env.size(1) > 9:
        cx, cz, hx, hz, s, c = env[:, 9:].reshape(len(env), -1, 6).split(1, -1)
        rx, rz = x[:, None] - cx, z[:, None] - cz
        dx, dz = dx[:, None], dz[:, None]
        nx, fx = _slab(c*rx - s*rz, c*dx - s*dz, hx)
        nz, fz = _slab(s*rx + c*rz, s*dx + c*dz, hz)
        enter = torch.maximum(nx, nz).clamp_min(0.)
        hit = (hx > 0) & (enter <= torch.minimum(fx, fz))
        dist = torch.minimum(dist, enter.masked_fill(~hit, torch.inf).amin(1))
    return dist.masked_fill(~inside, 0.).clamp(0., 5.) / 5.


class FocusC(base.LatentDeltaModel):
    def __init__(self, norm, kind="C", env_dim=21, sensor_version=1, **kwargs):
        if (kind, env_dim, sensor_version) != ("C", 21, 1) or norm["env_mean"].numel() != 5:
            raise ValueError("expected C with focus sensor v1 and five anchor statistics")
        super().__init__(norm, kind=kind, env_dim=21, **kwargs)
        self.config["sensor_version"] = sensor_version
        self.register_buffer("angles", torch.arange(16) * (math.pi / 8), persistent=False)

    def rel_env(self, c, pos, yaw):
        return super().rel_env(c[:, :5], pos, yaw)

    def step(self, x, h, a, c, pos, yaw):
        features = torch.cat((c[:, :5], ranges(c, pos, yaw, self.angles)), -1)
        return super().step(x, h, a, features, pos, yaw)


def build_model(kind, norm, config=None):
    cfg = dict(config or {})
    if cfg.pop("kind", kind) != kind:
        raise ValueError("model kind mismatch")
    return FocusC(norm, kind=kind, **cfg)


def load_checkpoint(path, map_location="cpu", norm_path=None):
    # Trust boundary: weights_only=False runs pickle code from the file, so only load checkpoints this repository's
    # training wrote (checkpoints/** or copies of them). Real FocusC checkpoints need it: train_config holds
    # torch.torch_version.TorchVersion, which weights_only=True refuses (same as model_p5.load_checkpoint and
    # p5_focus_runtime.load).
    ck = torch.load(path, map_location=map_location, weights_only=False)
    if ck["format"] != base.CKPT_FORMAT or ck["model_class"] != "FocusC" or ck["model_config"].get("sensor_version") != 1:
        raise ValueError("expected focus sensor checkpoint v1")
    norm = base.load_norm_torch(norm_path or ck["norm_path"])
    if norm["sha256"] != ck["norm_sha256"]:
        raise ValueError("normalization hash mismatch")
    model = build_model(ck["kind"], norm, ck["model_config"])
    model.load_state_dict(ck["state_dict"])
    return model.to(map_location), norm, ck


def load_any_checkpoint(path, map_location="cpu", norm_path=None):
    """Server/eval dispatch: FocusC checkpoints -> this module, everything else -> model_p5.load_checkpoint.
    FocusC expects the packed env from pack_env/split_env; base models keep the [B,5] anchor."""
    ck = torch.load(path, map_location="cpu", weights_only=False)
    if ck.get("model_class") == "FocusC":
        return load_checkpoint(path, map_location, norm_path)
    return base.load_checkpoint(path, map_location, norm_path)
