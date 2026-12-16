"""Below / within / above split of UDI. Pure numpy; definitions mirror docs/methods.md.

Shapes: hourly E is (T, P) lux; mask is (T,) bool; a split ``bwa`` is (P, 3) with columns
(below, within, above) summing to 1 per point.
"""
from __future__ import annotations

import numpy as np

BELOW, WITHIN, ABOVE = 0, 1, 2
NAMES = ("below", "within", "above")


def hourly_state(E: np.ndarray, band: tuple[float, float]) -> np.ndarray:
    """(T, P) int8: 0 below lo, 1 within [lo, hi] (both inclusive), 2 above hi."""
    lo, hi = band
    s = np.ones(E.shape, np.int8)
    s[E < lo] = BELOW
    s[E > hi] = ABOVE
    return s


def split(E: np.ndarray, mask: np.ndarray, band: tuple[float, float]) -> np.ndarray:
    """Share of analysis hours each point spends below / within / above the band -> (P, 3)."""
    s = hourly_state(E[np.asarray(mask, bool)], band)
    n = s.shape[0]
    return np.stack([(s == k).sum(0) / n for k in (BELOW, WITHIN, ABOVE)], axis=1)


def udi(bwa: np.ndarray) -> np.ndarray:
    """Classic UDI for the band = the 'within' share."""
    return bwa[:, WITHIN]


def balance(bwa: np.ndarray) -> np.ndarray:
    """Direction of failure, (above - below) / (above + below) in [-1, 1]; NaN where never outside."""
    b, a = bwa[:, BELOW], bwa[:, ABOVE]
    tot = a + b
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(tot > 0, (a - b) / tot, np.nan)


def floor_summary(bwa: np.ndarray) -> dict[str, float]:
    m = bwa.mean(0)
    return {"below": float(m[BELOW]), "within": float(m[WITHIN]), "above": float(m[ABOVE])}


def dominant(bwa: np.ndarray, threshold: float = 0.5) -> np.ndarray:
    """Label per point: 'below' / 'within' / 'above' if that share >= threshold, else 'mixed'."""
    idx = bwa.argmax(1)
    lab = np.array(NAMES, dtype=object)[idx]
    return np.where(bwa.max(1) >= threshold, lab, "mixed")


def share_fine(bwa: np.ndarray, threshold: float = 0.5) -> float:
    """Share of points that are within the band for at least `threshold` of hours."""
    return float((bwa[:, WITHIN] >= threshold).mean())


def ambiguity(bwa: np.ndarray, udi_tol: float = 0.05, balance_gap: float = 1.0) -> dict[str, float]:
    """How often UDI calls two points equal while they fail in opposite directions.

    Among point pairs with |UDI_i - UDI_j| <= udi_tol, the share whose balances differ by >= balance_gap
    (gap 1.0 = one mostly too dark, the other mostly too bright, on the [-1, 1] balance scale).
    """
    w = bwa[:, WITHIN]
    bal = balance(bwa)
    iu = np.triu_indices(w.size, 1)
    dw = np.abs(w[:, None] - w[None, :])[iu]
    db = np.abs(bal[:, None] - bal[None, :])[iu]
    same = (dw <= udi_tol) & np.isfinite(db)
    n_same = int(same.sum())
    opp = int((same & (db >= balance_gap)).sum())
    return {"udi_equal_pairs": n_same, "opposite_pairs": opp,
            "ambiguity_rate": opp / n_same if n_same else float("nan")}


def area_temporal(E: np.ndarray, band: tuple[float, float]) -> np.ndarray:
    """Per hour, share of points below / within / above -> (T, 3).

    The temporal dual of `split`; Kleindienst & Andersen (2012) colour this with a triangular key.
    """
    s = hourly_state(E, band)
    return np.stack([(s == k).mean(1) for k in (BELOW, WITHIN, ABOVE)], axis=1)


def exposure_lux_hours(E: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Annual daylight exposure over the analysis hours (lux-hours) per point; conservation context."""
    return E[np.asarray(mask, bool)].sum(0)


# ---------------------------------------------------------------- colour and geometry of the triangle

def _srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _linear_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)


_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]])
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]])


def _to_oklab(rgb):
    lms = _srgb_to_linear(rgb) @ _M1.T
    return np.cbrt(lms) @ _M2.T


def _from_oklab(lab):
    lms = (lab @ np.linalg.inv(_M2).T) ** 3
    return _linear_to_srgb(lms @ np.linalg.inv(_M1).T)


def ternary_rgb(bwa: np.ndarray, below=(0, 1, 1), within=(1, 1, 1), above=(1, 0, 0), space: str = "srgb") -> np.ndarray:
    """Barycentric colour per point. 'srgb' blends display values linearly;
    'oklab' blends in a perceptual space so equal share changes read as equal colour changes."""
    corners = np.array([below, within, above], float)
    if space == "srgb":
        return np.clip(bwa @ corners, 0, 1)
    if space == "oklab":
        return np.clip(_from_oklab(bwa @ _to_oklab(corners)), 0, 1)
    raise ValueError(space)


def ternary_xy(bwa: np.ndarray) -> np.ndarray:
    """2-D position in an equilateral triangle: below (0, 0), above (1, 0), within (0.5, sqrt(3)/2)."""
    return np.column_stack([bwa[:, ABOVE] + 0.5 * bwa[:, WITHIN], bwa[:, WITHIN] * np.sqrt(3) / 2])
