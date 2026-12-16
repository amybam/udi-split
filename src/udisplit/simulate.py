"""Hourly illuminance for each glass transmittance and climate: E = 179 (Ct S_full - Cd S_sun) + E_sun.

The sky coefficients Ct and Cd depend only on geometry and glass, so they are ray-traced once per glass step
(runs/coeff/T#####.npz) and shared by every climate. Only the explicit-sun pass and the sky matrices are
climate-specific (runs/hourly/<climate>/T#####.npz).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from . import geometry, radiance
from . import sky as skymod
from .config import runs_dir
from .radiance import LUX_PER_WM2


def _tag(T: float) -> str:
    return f"T{T * 10000:05.0f}"   # 0.7625 -> T07625


def coeff_path(cfg: dict, glass_T: float) -> Path:
    return runs_dir(cfg) / "coeff" / f"{_tag(glass_T)}.npz"


def result_path(cfg: dict, glass_T: float, cid: str) -> Path:
    return runs_dir(cfg) / "hourly" / cid / f"{_tag(glass_T)}.npz"


def coefficients(cfg: dict, glass_T: float, nproc: int = 1, force: bool = False) -> Path:
    """Ray-trace the total and direct-only sky coefficients for one glass transmittance (climate-independent)."""
    out = coeff_path(cfg, glass_T)
    if out.exists() and not force:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    sens = geometry.sensors(cfg)
    work = out.parent / _tag(glass_T)
    work.mkdir(exist_ok=True)
    timings = {}
    t0 = time.time()
    oct_t = radiance.oconv(geometry.scene(cfg, glass_T, False) + "\n" + geometry.SKY_GLOW, work / "total.oct")
    Ct = radiance.rcontrib_sky(oct_t, sens.points, cfg["radiance"]["total"], nproc=nproc)
    timings["Ct"] = round(time.time() - t0, 2)
    t0 = time.time()
    oct_d = radiance.oconv(geometry.scene(cfg, glass_T, True) + "\n" + geometry.SKY_GLOW, work / "direct.oct")
    Cd = radiance.rcontrib_sky(oct_d, sens.points, cfg["radiance"]["direct_sky"], nproc=nproc)
    timings["Cd"] = round(time.time() - t0, 2)
    np.savez_compressed(out, Ct=Ct, Cd=Cd, points=sens.points.astype(np.float32))
    for f in work.glob("*.oct"):
        f.unlink()
    (work / "meta.json").write_text(json.dumps({"glass_T": glass_T, "timings_s": timings, "radiance": cfg["radiance"],
                                                "room": cfg["room"]}, indent=2))
    return out


def simulate(cfg: dict, glass_T: float, cid: str, sky: skymod.Sky | None = None, nproc: int = 1,
             force: bool = False) -> Path:
    """Hourly lux (8760, N) float32 for one glass step in one climate; ray-traces the coefficients if missing."""
    out = result_path(cfg, glass_T, cid)
    if out.exists() and not force:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    z = np.load(coefficients(cfg, glass_T, nproc=nproc))
    Ct, Cd = z["Ct"], z["Cd"]
    sky = sky or skymod.build(cfg, cid)
    sens = geometry.sensors(cfg)
    work = out.parent / _tag(glass_T)
    work.mkdir(exist_ok=True)

    t0 = time.time()
    oct_s = radiance.oconv(geometry.scene(cfg, glass_T, True) + "\n" + sky.suns_rad.read_text(), work / "sun.oct")
    Cs = radiance.rcontrib_suns(oct_s, sens.points, sky.suns_mod, cfg["radiance"]["direct_sun"], nproc=nproc)
    t_sun = round(time.time() - t0, 2)

    T = sky.S_full.shape[1]
    Es = np.zeros((T, sens.points.shape[0]), np.float32)
    Es[sky.sun_hours] = (LUX_PER_WM2 * Cs).T
    E = LUX_PER_WM2 * (Ct @ sky.S_full - Cd @ sky.S_sun).T + Es
    np.maximum(E, 0, out=E)
    np.savez_compressed(out, E=E.astype(np.float32), E_sun=Es, points=sens.points.astype(np.float32),
                        nx=sens.nx, ny=sens.ny, probe_names=np.array(sens.probe_names))
    for f in work.glob("*.oct"):
        f.unlink()
    (work / "meta.json").write_text(json.dumps({"glass_T": glass_T, "climate": cid, "timings_s": {"Cs": t_sun},
                                                "coefficients": str(coeff_path(cfg, glass_T)),
                                                "weather": cfg["weather"]}, indent=2))
    return out


def load(cfg: dict, glass_T: float, cid: str) -> tuple[np.ndarray, np.ndarray, geometry.Sensors]:
    z = np.load(result_path(cfg, glass_T, cid))
    sens = geometry.Sensors(z["points"], int(z["nx"]), int(z["ny"]), [str(s) for s in z["probe_names"]])
    return z["E"], z["E_sun"], sens
