"""Paper figures. Every figure is written to runs/<...>/analysis/ as PNG (and PDF for the paper)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon, Rectangle

from . import metrics

SQ3 = np.sqrt(3) / 2
CYAN, RED = (0.0, 0.75, 0.85), (0.85, 0.15, 0.15)
WITHIN_EDGE = (0.55, 0.55, 0.55)


def _save(fig, out: Path, name: str, stamp: str | None) -> None:
    if stamp:
        fig.text(0.5, 0.005, stamp, ha="center", va="bottom", fontsize=8, color="0.4")
    fig.savefig(out / f"{name}.png", dpi=200, bbox_inches="tight")
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def _colours(cfg):
    c = cfg["colour"]
    return dict(below=c["below"], within=c["within"], above=c["above"], space=c["space"])


def _plan(ax, cfg, sens, rgb, title=None, probes=None, probe_vals=None):
    room = cfg["room"]
    img = sens.as_image(rgb)
    ax.imshow(img, origin="lower", extent=(0, room["width"], 0, room["length"]), interpolation="nearest")
    for s in room["skylights"]:
        ax.add_patch(Rectangle((s["cx"] - s["w"] / 2, s["cy"] - s["l"] / 2), s["w"], s["l"],
                               fill=False, ec="0.2", lw=0.8, ls="--"))
    if probes is not None:
        for name, (x, y) in probes.items():
            ax.plot(x, y, "o", ms=5, mfc="none", mec="k", mew=1.0)
            label = name
            if probe_vals is not None:
                b, w, a = probe_vals[name]
                label = f"{name}  {b:.0%}/{w:.0%}/{a:.0%}"
            ax.annotate(label, (x, y), xytext=(4, 4), textcoords="offset points", fontsize=7,
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_aspect("equal")
    if title:
        ax.set_title(title, fontsize=9)


def ternary_key(ax, cols, n=120, points=None):
    """Filled triangle legend; optional points dict name -> (b, w, a)."""
    ii = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            ii.append((i, j, n - i - j))
    bwa = np.array(ii, float) / n
    xy = metrics.ternary_xy(bwa)
    rgb = metrics.ternary_rgb(bwa, **cols)
    ax.scatter(xy[:, 0], xy[:, 1], c=rgb, s=6, marker="h", linewidths=0)
    ax.add_patch(Polygon([(0, 0), (1, 0), (0.5, SQ3)], fill=False, ec="0.3", lw=0.8))
    ax.text(0, -0.06, "all below", ha="center", va="top", fontsize=8)
    ax.text(1, -0.06, "all above", ha="center", va="top", fontsize=8)
    ax.text(0.5, SQ3 + 0.04, "all within", ha="center", va="bottom", fontsize=8)
    if points:
        for name, v in points.items():
            x, y = metrics.ternary_xy(np.array([v]))[0]
            ax.plot(x, y, "o", ms=5, mfc="none", mec="k")
            ax.annotate(name, (x, y), xytext=(4, 3), textcoords="offset points", fontsize=8)
    ax.set_xlim(-0.12, 1.12); ax.set_ylim(-0.15, SQ3 + 0.12)
    ax.set_aspect("equal"); ax.axis("off")


def make_all(cfg, out, sens, E, mask, band, splits, probes, band_splits, sweep, stamp=None, label="") -> None:
    ph = stamp
    lead = f"{label}, glass" if label else "Glass"
    cols = _colours(cfg)
    e = cfg["experiments"]
    ref, low = e["glass_reference"], e["glass_low"]
    room = cfg["room"]
    probe_xy = {k: (v["x"], v["y"]) for k, v in room["probes"].items()}
    probe_vals = {k: tuple(v) for k, v in zip(sens.probe_names, probes)}
    bwa = splits[ref]
    fs = metrics.floor_summary(bwa)

    # F1 key
    fig, ax = plt.subplots(figsize=(3.4, 3.2))
    ternary_key(ax, cols, points=probe_vals)
    _save(fig, out, "F1_ternary_key", ph)

    # F2 plan + F3 UDI-only vs split
    fig, axs = plt.subplots(1, 2, figsize=(6.4, 6.2))
    w = metrics.udi(bwa)
    axs[0].imshow(sens.as_image(w), origin="lower", extent=(0, room["width"], 0, room["length"]),
                  cmap="Greys_r", vmin=0, vmax=1, interpolation="nearest")
    for s in room["skylights"]:
        axs[0].add_patch(Rectangle((s["cx"] - s["w"] / 2, s["cy"] - s["l"] / 2), s["w"], s["l"], fill=False, ec="C1", lw=0.8, ls="--"))
    for name, (x, y) in probe_xy.items():
        axs[0].plot(x, y, "o", ms=5, mfc="none", mec="C1")
        axs[0].annotate(f"{name}  UDI {probe_vals[name][1]:.0%}", (x, y), xytext=(4, 4), textcoords="offset points", fontsize=7,
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))
    axs[0].set_xticks([]); axs[0].set_yticks([]); axs[0].set_title(f"UDI {band[0]:g}–{band[1]:g} lx (one number)", fontsize=9)
    _plan(axs[1], cfg, sens, metrics.ternary_rgb(bwa, **cols), "Below / within / above", probe_xy, probe_vals)
    fig.suptitle(f"{lead} {ref:.0%}: floor {fs['below']:.0%} below, {fs['within']:.0%} within, {fs['above']:.0%} above", fontsize=9)
    _save(fig, out, "F3_udi_vs_split", ph)

    fig, ax = plt.subplots(figsize=(3.4, 6.2))
    _plan(ax, cfg, sens, metrics.ternary_rgb(bwa, **cols), None, probe_xy, probe_vals)
    _save(fig, out, "F2_plan_split", ph)

    # F4 simplex scatter, reference vs low glass
    fig, axs = plt.subplots(1, 2, figsize=(7, 3.4))
    for ax, T in zip(axs, (ref, low)):
        b = splits[T]
        xy = metrics.ternary_xy(b)
        ax.add_patch(Polygon([(0, 0), (1, 0), (0.5, SQ3)], fill=False, ec="0.3", lw=0.8))
        ax.scatter(xy[:, 0], xy[:, 1], c=metrics.ternary_rgb(b, **cols), s=9, edgecolors="0.35", linewidths=0.2)
        f = metrics.floor_summary(b)
        ax.set_title(f"Glass {T:.0%}: {f['below']:.0%} / {f['within']:.0%} / {f['above']:.0%}", fontsize=9)
        ax.text(0, -0.06, "below", ha="center", va="top", fontsize=8)
        ax.text(1, -0.06, "above", ha="center", va="top", fontsize=8)
        ax.text(0.5, SQ3 + 0.04, "within", ha="center", fontsize=8)
        ax.set_xlim(-0.1, 1.1); ax.set_ylim(-0.12, SQ3 + 0.12); ax.set_aspect("equal"); ax.axis("off")
    _save(fig, out, "F4_simplex_points", ph)

    # F5 glass sweep stacked bars
    sw = sweep.sort_values("glass_T")
    fig, ax = plt.subplots(figsize=(6, 0.35 * len(sw) + 1.2))
    y = np.arange(len(sw))
    ax.barh(y, sw["below"], color=CYAN, label="below")
    ax.barh(y, sw["within"], left=sw["below"], color="white", edgecolor=WITHIN_EDGE, label="within")
    ax.barh(y, sw["above"], left=sw["below"] + sw["within"], color=RED, label="above")
    for yi, (_, r) in zip(y, sw.iterrows()):
        ax.text(r["below"] + r["within"] / 2, yi, f"{r['within']:.1%}", ha="center", va="center", fontsize=7)
    ax.set_yticks(y, [f"{t:.2%}" + (" *" if r else "") for t, r in zip(sw["glass_T"], sw["in_fine_sweep"])])
    ax.set_xlim(0, 1); ax.set_xlabel("Share of floor-hours"); ax.set_ylabel("Glass transmittance (* = fine sweep)")
    ax.legend(ncol=3, fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.15))
    _save(fig, out, "F5_glass_sweep", ph)

    # F6 band small multiples
    n = len(band_splits)
    fig, axs = plt.subplots(1, n, figsize=(1.9 * n, 4.6))
    for ax, (name, (b, s)) in zip(np.atleast_1d(axs), band_splits.items()):
        f = metrics.floor_summary(s)
        _plan(ax, cfg, sens, metrics.ternary_rgb(s, **cols),
              f"{cfg['experiments'].get('band_labels', {}).get(name, name)}\n{b[0]:g}–{b[1]:g} lx\n{f['below']:.0%}/{f['within']:.0%}/{f['above']:.0%}")
    _save(fig, out, "F6_band_sensitivity", ph)

    # F7 probe years (day x hour states, analysis hours outlined)
    st = metrics.hourly_state(E[:, sens.probes], band)            # (T, n_probes)
    pal = np.array([cols["below"], cols["within"], cols["above"]], float)
    a = cfg["analysis_hours"]
    fig, axs = plt.subplots(1, len(sens.probe_names), figsize=(2.4 * len(sens.probe_names), 4.2), sharey=True)
    for ax, k, name in zip(np.atleast_1d(axs), range(st.shape[1]), sens.probe_names):
        img = pal[st[:, k]].reshape(365, 24, 3)
        img = np.where((E[:, sens.probes][:, k] <= 0).reshape(365, 24, 1), 0.15, img)   # night
        ax.imshow(img, aspect="auto", origin="upper", extent=(0, 24, 365, 0), interpolation="nearest")
        ax.axvline(a["start_hour"], color="k", lw=0.6); ax.axvline(a["end_hour"], color="k", lw=0.6)
        b, w, ab = probe_vals[name]
        ax.set_title(f"{name}: {b:.0%} / {w:.0%} / {ab:.0%}", fontsize=8)
        ax.set_xlabel("Hour"); ax.set_xticks([0, 6, 12, 18, 24])
    np.atleast_1d(axs)[0].set_ylabel("Day of year")
    _save(fig, out, "F7_probe_years", ph)

    # F8 area-temporal dual (Kleindienst & Andersen style), analysis hours only
    at = metrics.area_temporal(E[:, sens.grid], band)               # (T, 3)
    rgb = metrics.ternary_rgb(at, **cols).reshape(365, 24, 3)[:, a["start_hour"]:a["end_hour"]]
    fig, ax = plt.subplots(figsize=(3.2, 4.2))
    ax.imshow(rgb, aspect="auto", origin="upper", extent=(a["start_hour"], a["end_hour"], 365, 0), interpolation="nearest")
    ax.set_xlabel("Hour"); ax.set_ylabel("Day of year"); ax.set_title("Whole floor, each hour", fontsize=9)
    _save(fig, out, "F8_area_temporal", ph)


def climate_plans(cfg, out, sens, bwa_by_climate, nums_by_climate, stamp=None) -> None:
    """F9: the split at the reference glass in each paper climate, side by side (same coefficients, own sky)."""
    cols = _colours(cfg)
    n = len(bwa_by_climate)
    fig, axs = plt.subplots(1, n, figsize=(1.9 * n, 3.9))
    for ax, (cid, bwa) in zip(np.atleast_1d(axs), bwa_by_climate.items()):
        nm = nums_by_climate[cid]
        f = metrics.floor_summary(bwa)
        lat = nm["lat"]
        _plan(ax, cfg, sens, metrics.ternary_rgb(bwa, **cols),
              f"{nm['name']}\n{abs(lat):.1f}°{'N' if lat >= 0 else 'S'}\n{f['below']:.0%}/{f['within']:.0%}/{f['above']:.0%}")
    _save(fig, out, "F9_climates", stamp)
