"""Experiments -> tables, figures and numbers.json (the single source of numbers for the paper).

Each climate is analysed on its own (runs/analysis/<climate>/). numbers.json holds the reference climate's
numbers at the top level, every paper climate under `climates.<id>`, and the spread across paper climates under
`range.<flat key>` (lo, hi and the names of the climates at each end), so the text never has to assume which
climate is extreme.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from . import geometry, metrics, simulate
from . import sky as skymod
from .config import climate, climate_ids, glass_steps, reference_climate, runs_dir, weather_path


def run(cfg: dict, figures: bool = True) -> Path:
    out = runs_dir(cfg) / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    stamp = cfg["study"].get("provisional")
    per, ref_maps = {}, {}
    for cid in climate_ids(cfg):
        per[cid], ref_maps[cid] = climate_run(cfg, cid, out / cid, figures, stamp)
    ref = reference_climate(cfg)
    paper_ids = climate_ids(cfg)
    nums = {
        **per[ref],
        "provisional": bool(stamp),
        "reference_climate": ref,
        "n_climates": len(paper_ids),
        "climate_names": _join([per[cid]["name"] for cid in paper_ids]),
        "climates": {cid: per[cid] for cid in paper_ids},
        "range": ranges({cid: per[cid] for cid in paper_ids}),
        "model": model_numbers(cfg),
    }
    (out / "numbers.json").write_text(json.dumps(nums, indent=2, default=float))
    by_climate(per, paper_ids).to_csv(out / "by_climate.csv", index=False)

    if figures:
        from . import figures as figs
        for f in (out / ref).glob("F*.*"):          # the paper's single-climate figures
            shutil.copy(f, out / f.name)
        sens = next(iter(ref_maps.values()))["sens"]
        figs.climate_plans(cfg, out, sens, {cid: ref_maps[cid]["bwa"] for cid in paper_ids},
                           {cid: per[cid] for cid in paper_ids}, stamp)
    return out


def climate_run(cfg: dict, cid: str, out: Path, figures: bool, stamp: str | None) -> tuple[dict, dict]:
    """The full analysis for one climate -> its numbers (and the reference-glass split for cross-climate figures)."""
    out.mkdir(parents=True, exist_ok=True)
    mask = skymod.analysis_mask(cfg)
    band = tuple(cfg["band"])
    e = cfg["experiments"]
    ref, low = e["glass_reference"], e["glass_low"]
    amb_cfg = cfg["diagnostics"]["ambiguity"]
    dom_thr = cfg["diagnostics"]["dominant_threshold"]

    # ---- glass sweep (museum band)
    rows, splits = [], {}
    for T in glass_steps(cfg):
        E, _, sens = simulate.load(cfg, T, cid)
        bwa = metrics.split(E[:, sens.grid], mask, band)
        splits[T] = bwa
        dom = metrics.dominant(bwa, dom_thr)
        rows.append({"glass_T": T, **metrics.floor_summary(bwa),
                     **{f"dominant_{k}": float((dom == k).mean()) for k in ("below", "within", "above", "mixed")},
                     **metrics.ambiguity(bwa, amb_cfg["udi_tol"], amb_cfg["balance_gap"]),
                     "in_fine_sweep": T in e["glass_sweep_fine"]})
    sweep = pd.DataFrame(rows)
    sweep.to_csv(out / "glass_sweep.csv", index=False)

    # ---- reference glass: probes and band sensitivity
    E, Es, sens = simulate.load(cfg, ref, cid)
    probes = metrics.split(E[:, sens.probes], mask, band)
    pd.DataFrame(probes, columns=metrics.NAMES, index=sens.probe_names).to_csv(out / "probes_reference.csv")
    band_rows, band_splits = [], {}
    for name, b in e["bands"].items():
        bwa = metrics.split(E[:, sens.grid], mask, tuple(b))
        band_splits[name] = (tuple(b), bwa)
        band_rows.append({"band": name, "lo": b[0], "hi": b[1], **metrics.floor_summary(bwa),
                          "share_points_fine": metrics.share_fine(bwa, dom_thr)})
    pd.DataFrame(band_rows).to_csv(out / "band_sensitivity.csv", index=False)

    # ---- numbers for the manuscript
    meta = skymod.epw_meta(weather_path(cfg, cid))
    r_ref = sweep.set_index("glass_T").loc[ref]
    r_low = sweep.set_index("glass_T").loc[low]
    s22 = sweep[sweep["in_fine_sweep"]].sort_values("glass_T")
    zero = float((E[mask][:, sens.grid] <= 0).mean())
    nums = {
        "climate_id": cid, "name": climate(cfg, cid)["name"], "lat": meta["lat"], "lon": meta["lon"],
        "climate": f"{meta['city']}, {meta['country']} ({meta['lat']:.1f} deg)",
        "n_points": int(sens.n_grid), "n_hours": int(mask.sum()),
        "band_lo": band[0], "band_hi": band[1],
        "skylight_ratio": round(geometry.skylight_area_ratio(cfg["room"]), 4),
        "glass_ref": ref, "glass_low": low,
        "ref_below": r_ref["below"], "ref_within": r_ref["within"], "ref_above": r_ref["above"],
        "low_below": r_low["below"], "low_within": r_low["within"], "low_above": r_low["above"],
        "sweep_within_first": float(s22["within"].iloc[0]), "sweep_within_last": float(s22["within"].iloc[-1]),
        "sweep_T_first": float(s22["glass_T"].iloc[0]), "sweep_T_last": float(s22["glass_T"].iloc[-1]),
        "sweep_below_first": float(s22["below"].iloc[0]), "sweep_below_last": float(s22["below"].iloc[-1]),
        "sweep_above_first": float(s22["above"].iloc[0]), "sweep_above_last": float(s22["above"].iloc[-1]),
        "sweep_within_abs_change": float(abs(s22["within"].iloc[-1] - s22["within"].iloc[0])),
        "n_glass_steps": len(sweep), "n_sweep_fine": len(s22), "n_bands": len(band_rows),
        "ref_ambiguity_rate": r_ref["ambiguity_rate"], "ref_udi_equal_pairs": int(r_ref["udi_equal_pairs"]),
        "ref_zero_lux_share": zero,
        "probes": {k: dict(zip(metrics.NAMES, map(float, v))) for k, v in zip(sens.probe_names, probes)},
        "bands": {r["band"]: {"lo": r["lo"], "hi": r["hi"], "below": r["below"], "within": r["within"],
                              "above": r["above"], "share_points_fine": r["share_points_fine"]} for r in band_rows},
    }
    (out / "numbers.json").write_text(json.dumps(nums, indent=2, default=float))
    if figures:
        from . import figures as figs
        figs.make_all(cfg, out, sens, E, mask, band, splits, probes, band_splits, sweep, stamp, nums["name"])
    return nums, {"bwa": splits[ref], "sens": sens}


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _flatten(d: dict, prefix: str = "") -> dict:
    flat = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            flat.update(_flatten(v, key + "_"))
        elif isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
            flat[key] = float(v)
    return flat


def ranges(per: dict[str, dict]) -> dict:
    """Spread of every numeric leaf across climates: range.<flat key> = {lo, hi, lo_name, hi_name}."""
    flats = {cid: _flatten(n) for cid, n in per.items()}
    keys = set.intersection(*(set(f) for f in flats.values()))
    out = {}
    for k in sorted(keys):
        vals = {cid: flats[cid][k] for cid in flats}
        lo_id, hi_id = min(vals, key=vals.get), max(vals, key=vals.get)
        out[k] = {"lo": vals[lo_id], "hi": vals[hi_id], "lo_name": per[lo_id]["name"], "hi_name": per[hi_id]["name"]}
    return out


def by_climate(per: dict[str, dict], ids: list[str]) -> pd.DataFrame:
    cols = ["lat", "ref_below", "ref_within", "ref_above", "ref_ambiguity_rate", "sweep_within_first",
            "sweep_within_last", "low_below", "low_within", "low_above", "ref_zero_lux_share"]
    return pd.DataFrame([{"climate": cid, "name": per[cid]["name"], **{c: per[cid][c] for c in cols}} for cid in ids])


def model_numbers(cfg: dict) -> dict:
    """Model inputs the Method section states (geometry, ray settings, weather), taken from the config so the
    manuscript follows any change to them."""
    room, sk = cfg["room"], cfg["room"]["skylights"]
    sizes = {(s["w"], s["l"]) for s in sk}
    return {
        "width": room["width"], "length": room["length"], "height": room["height"],
        "n_skylights": len(sk),
        "skylight_w": sk[0]["w"] if len(sizes) == 1 else None, "skylight_l": sk[0]["l"] if len(sizes) == 1 else None,
        "well_depth": room["well_depth"],
        "refl": dict(room["reflectance"]),
        "grid_height": room["grid"]["height"], "grid_spacing": room["grid"]["spacing"],
        "analysis_start": cfg["analysis_hours"]["start_hour"], "analysis_end": cfg["analysis_hours"]["end_hour"],
        "amb_udi_tol": cfg["diagnostics"]["ambiguity"]["udi_tol"],
        "amb_balance_gap": cfg["diagnostics"]["ambiguity"]["balance_gap"],
        "dominant_threshold": cfg["diagnostics"]["dominant_threshold"],
        "rad_total": dict(cfg["radiance"]["total"]), "rad_direct_sky": dict(cfg["radiance"]["direct_sky"]),
        "room_rotation_deg": cfg["weather"].get("room_rotation_deg", 0),
        "probes": {k: {"x": v["x"], "y": v["y"]} for k, v in room["probes"].items()},
    }
