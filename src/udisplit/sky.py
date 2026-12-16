"""EPW -> hourly sky matrices and explicit suns (cached), plus the analysis-hours mask."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import radiance
from .config import runs_dir, weather_path
from .radiance import PHOTOPIC

T_HOURS = 8760
_SUN_RE = re.compile(r"solar(\d+)\s+source\s+sun\d+\s+0\s+0\s+4\s+(\S+)\s+(\S+)\s+(\S+)")


@dataclass
class Sky:
    S_full: np.ndarray     # (146, T) photopic sky + smeared-sun radiance
    S_sun: np.ndarray      # (146, T) smeared sun only
    suns_rad: Path
    suns_mod: Path
    sun_hours: np.ndarray  # (n_suns,) hour index per modifier, in modifier order
    sun_dir: np.ndarray    # (T, 3) room-frame sun vector, zeros when down


def epw_meta(path: Path) -> dict:
    loc = path.read_text(errors="replace").splitlines()[0].split(",")
    return {"city": loc[1], "country": loc[3], "lat": float(loc[6]), "lon": float(loc[7]), "tz": float(loc[8])}


def analysis_mask(cfg: dict, T: int = T_HOURS) -> np.ndarray:
    """Hour index h covers [h, h+1) local standard time. Default 10-16 -> 2,190 h/yr."""
    h = np.arange(T) % 24
    a = cfg["analysis_hours"]
    return (h >= a["start_hour"]) & (h < a["end_hour"])


def hour_of_day(T: int = T_HOURS) -> np.ndarray:
    return np.arange(T) % 24


def day_of_year(T: int = T_HOURS) -> np.ndarray:
    return np.arange(T) // 24


def _gendaymtx(wea: Path, rot: float, extra: list[str]) -> np.ndarray:
    raw = radiance.run(["gendaymtx", "-m", "1", "-r", f"{rot:g}", "-of", *extra, str(wea)])
    return (radiance.read_matrix(raw) @ PHOTOPIC).astype(np.float32)


def build(cfg: dict, cid: str) -> Sky:
    """Sky matrices and suns for one climate (cached under runs/sky/<epw stem>_r<rotation>)."""
    epw = weather_path(cfg, cid)
    if not epw.exists():
        raise FileNotFoundError(f"{epw} missing; download it from the climate's url in config/study.yaml")
    rot = float(cfg["weather"].get("room_rotation_deg", 0))
    d = runs_dir(cfg) / "sky" / f"{epw.stem}_r{rot:g}"
    d.mkdir(parents=True, exist_ok=True)
    wea = d / "site.wea"
    if not wea.exists():
        radiance.run(["epw2wea", str(epw), str(wea)])
    f_full, f_sun, suns_rad, suns_mod = d / "S_full.npy", d / "S_sun.npy", d / "suns.rad", d / "suns.mod"
    if not f_full.exists():
        np.save(f_full, _gendaymtx(wea, rot, []))
        np.save(f_sun, _gendaymtx(wea, rot, ["-d"]))
        radiance.run(["gendaymtx", "-m", "1", "-r", f"{rot:g}", "-D", str(suns_rad), "-M", str(suns_mod), str(wea)])
    S_full, S_sun = np.load(f_full), np.load(f_sun)
    parsed = {int(m.group(1)): np.array([float(m.group(i)) for i in (2, 3, 4)]) for m in _SUN_RE.finditer(suns_rad.read_text())}
    mods = [ln.strip() for ln in suns_mod.read_text().splitlines() if ln.strip()]
    T = S_full.shape[1]
    sun_hours = np.empty(len(mods), int)
    sun_dir = np.zeros((T, 3), np.float32)
    for i, name in enumerate(mods):
        minute = int(re.sub(r"\D", "", name))
        h = (minute - 30) // 60
        sun_hours[i] = h
        v = parsed[minute]
        sun_dir[h] = v / np.linalg.norm(v)
    return Sky(S_full, S_sun, suns_rad, suns_mod, sun_hours, sun_dir)
