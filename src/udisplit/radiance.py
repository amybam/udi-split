"""Thin wrappers around the Radiance binaries bundled with pyradiance."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np

PHOTOPIC = np.array([0.265, 0.670, 0.065])
LUX_PER_WM2 = 179.0


def _pyradiance_dir() -> Path | None:
    try:
        import pyradiance
    except ImportError:
        return None
    return Path(pyradiance.__file__).parent


def bin_dir() -> Path | None:
    p = _pyradiance_dir()
    return p / "bin" if p else None


def lib_dir() -> Path | None:
    p = _pyradiance_dir()
    return p / "lib" if p else None


def available() -> bool:
    b = bin_dir()
    exe = "rcontrib.exe" if sys.platform == "win32" else "rcontrib"
    return bool(b and (b / exe).exists())


def env() -> dict:
    e = dict(os.environ)
    if bin_dir():
        e["PATH"] = str(bin_dir()) + os.pathsep + e.get("PATH", "")
        e["RAYPATH"] = os.pathsep.join([".", str(lib_dir())])
    return e


def run(args: list[str], input: bytes | None = None, cwd: str | Path | None = None) -> bytes:
    """Run a Radiance command; raise with stderr on failure."""
    p = subprocess.run(args, input=input, capture_output=True, env=env(), cwd=cwd, check=False)
    if p.returncode != 0:
        raise RuntimeError(f"{' '.join(map(str, args))} failed ({p.returncode}):\n{p.stderr.decode(errors='replace')[-2000:]}")
    return p.stdout


def params_to_args(params: dict) -> list[str]:
    out = []
    for k, v in params.items():
        out += [f"-{k}", str(v)]
    return out


def oconv(text: str, out: Path) -> Path:
    out.write_bytes(run(["oconv", "-"], input=text.encode()))
    return out


def _sensor_bytes(points: np.ndarray) -> bytes:
    return "\n".join(" ".join(f"{v:.5f}" for v in row) for row in points).encode() + b"\n"


def _nproc_args(nproc: int) -> list[str]:
    return ["-n", str(nproc)] if nproc > 1 and sys.platform != "win32" else []


def rcontrib_sky(octree: Path, points: np.ndarray, params: dict, mf: int = 1, nproc: int = 1) -> np.ndarray:
    """Sky-patch irradiance coefficients, photopic-weighted. -> (N, nbins) float32.

    Multiply by sky radiance (W/sr/m^2) per patch and by 179 for lux.
    """
    nb = 144 * mf * mf + 1 + 1  # MF:1 -> 146 (ground + 145)
    args = ["rcontrib", "-I+", "-h", "-faf", *_nproc_args(nproc), *params_to_args(params),
            "-e", f"MF:{mf}", "-f", "reinhart.cal", "-b", "rbin", "-bn", "Nrbins", "-m", "skyglow", str(octree)]
    raw = run(args, input=_sensor_bytes(points))
    a = np.frombuffer(raw, dtype="<f4").reshape(points.shape[0], nb, 3)
    return (a @ PHOTOPIC).astype(np.float32)


def rcontrib_suns(octree: Path, points: np.ndarray, modfile: Path, params: dict, nproc: int = 1) -> np.ndarray:
    """Direct-sun irradiance contributions (with actual sun radiance, -V). -> (N, n_suns) W/m^2 photopic."""
    n_mod = sum(1 for line in modfile.read_text().splitlines() if line.strip())
    args = ["rcontrib", "-I+", "-h", "-faf", "-V", *_nproc_args(nproc), *params_to_args(params),
            "-M", str(modfile), str(octree)]
    raw = run(args, input=_sensor_bytes(points), cwd=modfile.parent)
    a = np.frombuffer(raw, dtype="<f4").reshape(points.shape[0], n_mod, 3)
    return (a @ PHOTOPIC).astype(np.float32)


def read_matrix(raw: bytes) -> np.ndarray:
    """Parse a Radiance float matrix with header -> (NROWS, NCOLS, NCOMP)."""
    i = raw.index(b"\n\n") + 2
    head = raw[:i].decode(errors="replace")
    def _get(key: str) -> int:
        return int(head.split(f"{key}=")[1].split()[0])
    nr, nc, ncomp = _get("NROWS"), _get("NCOLS"), _get("NCOMP")
    if "FORMAT=float" not in head:
        raise ValueError("expected float matrix")
    return np.frombuffer(raw[i:], dtype="<f4").reshape(nr, nc, ncomp)
