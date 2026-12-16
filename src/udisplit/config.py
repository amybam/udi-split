"""Load and merge the study configuration."""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "config" / "study.yaml"


def _deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load(path: str | Path | None = None, smoke: bool = False) -> dict[str, Any]:
    """Load config; ``smoke=True`` applies the ``smoke`` block and writes to ``runs_smoke/``."""
    cfg = yaml.safe_load(Path(path or DEFAULT_CONFIG).read_text())
    if smoke:
        cfg = _deep_merge(cfg, {k: v for k, v in cfg.get("smoke", {}).items()})
        cfg["study"]["runs_dir"] = cfg["study"]["runs_dir"] + "_smoke"
    cfg["_root"] = str(ROOT)
    cfg["_smoke"] = smoke
    return cfg


def runs_dir(cfg: dict) -> Path:
    p = Path(cfg["_root"]) / cfg["study"]["runs_dir"]
    p.mkdir(parents=True, exist_ok=True)
    return p


def climates(cfg: dict) -> list[dict]:
    """The paper's climates."""
    return list(cfg["weather"]["climates"])


def climate_ids(cfg: dict) -> list[str]:
    return [c["id"] for c in climates(cfg)]


def climate(cfg: dict, cid: str) -> dict:
    for c in climates(cfg):
        if c["id"] == cid:
            return c
    raise KeyError(f"unknown climate '{cid}'")


def reference_climate(cfg: dict) -> str:
    return cfg["weather"]["reference"]


def weather_path(cfg: dict, cid: str) -> Path:
    return Path(cfg["_root"]) / "data" / "weather" / climate(cfg, cid)["file"]


def glass_steps(cfg: dict) -> list[float]:
    """Every glass transmittance any experiment needs, sorted, de-duplicated."""
    e = cfg["experiments"]
    vals = set(e["glass_sweep_fine"]) | {e["glass_reference"], e["glass_low"]}
    return sorted(float(v) for v in vals)
