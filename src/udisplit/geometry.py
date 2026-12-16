"""Skylit test room -> Radiance scene text and sensors.

Frame: x across (0..width), y along (0..length), z up. Skylights are axis-aligned openings in the
ceiling at z = height, each with a well of `well_depth` and glass at the top of the well.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

SKY_GLOW = """void glow skyglow
0
0
4 1 1 1 0

skyglow source skydome
0
0
4 0 0 1 360
"""


def glass_tn(T: float) -> float:
    """Radiance glass transmissivity from normal-incidence visible transmittance T."""
    if T <= 0:
        return 0.0
    return (math.sqrt(0.8402528435 + 0.0072522239 * T * T) - 0.9166530661) / 0.0036261119 / T


def _plastic(name: str, r: float) -> str:
    return f"void plastic {name}\n0\n0\n5 {r:.4f} {r:.4f} {r:.4f} 0 0\n"


def _poly(mod: str, name: str, pts) -> str:
    coords = "\n".join(f"  {x:.4f} {y:.4f} {z:.4f}" for x, y, z in pts)
    return f"{mod} polygon {name}\n0\n0\n{3 * len(pts)}\n{coords}\n"


def _openings(room: dict) -> list[tuple[float, float, float, float]]:
    """Skylight rectangles as (x0, x1, y0, y1); validated to sit inside the ceiling and not overlap."""
    out = []
    for s in room["skylights"]:
        x0, x1 = s["cx"] - s["w"] / 2, s["cx"] + s["w"] / 2
        y0, y1 = s["cy"] - s["l"] / 2, s["cy"] + s["l"] / 2
        if x0 <= 0 or y0 <= 0 or x1 >= room["width"] or y1 >= room["length"]:
            raise ValueError(f"skylight {s} touches or crosses the room edge")
        out.append((x0, x1, y0, y1))
    for i, a in enumerate(out):
        for b in out[i + 1:]:
            if a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]:
                raise ValueError("skylights overlap")
    return out


def skylight_area_ratio(room: dict) -> float:
    return sum((x1 - x0) * (y1 - y0) for x0, x1, y0, y1 in _openings(room)) / (room["width"] * room["length"])


def _ceiling_cells(room: dict) -> list[tuple[float, float, float, float]]:
    """Ceiling minus openings, as rectangles on the grid of all opening edges."""
    ops = _openings(room)
    xs = sorted({0.0, room["width"], *[v for o in ops for v in o[:2]]})
    ys = sorted({0.0, room["length"], *[v for o in ops for v in o[2:]]})
    cells = []
    for xa, xb in zip(xs[:-1], xs[1:]):
        for ya, yb in zip(ys[:-1], ys[1:]):
            mx, my = (xa + xb) / 2, (ya + yb) / 2
            if not any(o[0] < mx < o[1] and o[2] < my < o[3] for o in ops):
                cells.append((xa, xb, ya, yb))
    return cells


def scene(cfg: dict, glass_T: float, direct: bool) -> str:
    """Materials + geometry (no sky). direct=True -> opaque surfaces black (direct-only scene)."""
    room = cfg["room"]
    r = room["reflectance"]
    W, L, H, d = room["width"], room["length"], room["height"], room["well_depth"]
    mats = {k: (0.0 if direct else r[k]) for k in ("floor", "walls", "ceiling", "well")}
    s = [_plastic(f"{k}_mat", v) for k, v in mats.items()]
    tn = glass_tn(glass_T)
    s.append(f"void glass glazing\n0\n0\n3 {tn:.5f} {tn:.5f} {tn:.5f}\n")
    s.append(_poly("floor_mat", "floor", [(0, 0, 0), (0, L, 0), (W, L, 0), (W, 0, 0)]))
    s.append(_poly("walls_mat", "wall_s", [(0, 0, 0), (W, 0, 0), (W, 0, H), (0, 0, H)]))
    s.append(_poly("walls_mat", "wall_n", [(0, L, 0), (0, L, H), (W, L, H), (W, L, 0)]))
    s.append(_poly("walls_mat", "wall_w", [(0, 0, 0), (0, 0, H), (0, L, H), (0, L, 0)]))
    s.append(_poly("walls_mat", "wall_e", [(W, 0, 0), (W, L, 0), (W, L, H), (W, 0, H)]))
    for i, (xa, xb, ya, yb) in enumerate(_ceiling_cells(room)):
        s.append(_poly("ceiling_mat", f"ceiling_{i}", [(xa, ya, H), (xb, ya, H), (xb, yb, H), (xa, yb, H)]))
    for i, (x0, x1, y0, y1) in enumerate(_openings(room)):
        z0, z1 = H, H + d
        if d > 0:
            s.append(_poly("well_mat", f"well{i}_s", [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]))
            s.append(_poly("well_mat", f"well{i}_n", [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)]))
            s.append(_poly("well_mat", f"well{i}_w", [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)]))
            s.append(_poly("well_mat", f"well{i}_e", [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]))
        s.append(_poly("glazing", f"skylight_{i}", [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]))
    return "\n".join(s)


@dataclass
class Sensors:
    points: np.ndarray        # (N, 6)
    nx: int
    ny: int
    probe_names: list[str]

    @property
    def n_grid(self) -> int:
        return self.nx * self.ny

    @property
    def grid(self) -> slice:
        return slice(0, self.n_grid)

    @property
    def probes(self) -> slice:
        return slice(self.n_grid, self.points.shape[0])

    def as_image(self, v: np.ndarray) -> np.ndarray:
        """(n_grid, ...) -> (ny, nx, ...) with row 0 at y = offset (plot with origin='lower')."""
        return v.reshape(self.ny, self.nx, *v.shape[1:])


def sensors(cfg: dict) -> Sensors:
    room = cfg["room"]
    g = room["grid"]
    z = max(g["height"], 0.01)
    xs = np.arange(g["offset"], room["width"] - g["offset"] + 1e-9, g["spacing"])
    ys = np.arange(g["offset"], room["length"] - g["offset"] + 1e-9, g["spacing"])
    X, Y = np.meshgrid(xs, ys)
    n = X.size
    grid = np.column_stack([X.ravel(), Y.ravel(), np.full(n, z), np.zeros(n), np.zeros(n), np.ones(n)])
    names = list(room["probes"])
    probes = np.array([[room["probes"][k]["x"], room["probes"][k]["y"], z, 0, 0, 1] for k in names], float)
    return Sensors(np.vstack([grid, probes]), xs.size, ys.size, names)
