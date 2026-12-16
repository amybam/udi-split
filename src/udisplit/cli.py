"""python -m udisplit <command>"""
from __future__ import annotations

import argparse
import sys
import time

from . import analyze, config, paper, radiance, simulate
from . import sky as skymod


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="udisplit")
    p.add_argument("--config", default=None)
    p.add_argument("--smoke", action="store_true", help="low-quality settings, writes to runs_smoke/")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("simulate", help="Radiance runs for every glass step (resumable)")
    s.add_argument("--glass", type=float, nargs="*", help="limit to these transmittances")
    s.add_argument("--climate", nargs="*", help="limit to these climate ids (default: all)")
    s.add_argument("--nproc", type=int, default=2)
    s.add_argument("--force", action="store_true")
    a = sub.add_parser("analyze", help="tables, figures, numbers.json")
    a.add_argument("--no-figures", action="store_true")
    sub.add_parser("paper", help="render paper/main.tex from numbers.json; compile with tectonic if available")
    sub.add_parser("all", help="simulate + analyze + paper")
    args = p.parse_args(argv)
    cfg = config.load(args.config, smoke=args.smoke)

    if args.cmd in ("simulate", "all"):
        if not radiance.available():
            sys.exit("Radiance binaries not found; `pip install pyradiance`")
        ids = getattr(args, "climate", None) or config.climate_ids(cfg)
        skies = {cid: skymod.build(cfg, cid) for cid in ids}
        steps = args.glass if getattr(args, "glass", None) else config.glass_steps(cfg)
        nproc, force = getattr(args, "nproc", 2), getattr(args, "force", False)
        for T in steps:
            t0 = time.time()
            simulate.coefficients(cfg, T, nproc=nproc, force=force)      # ray-traced once, shared by all climates
            t1 = time.time()
            for cid in ids:
                simulate.simulate(cfg, T, cid, skies[cid], nproc=nproc, force=force)
            print(f"glass {T:.4f}: coefficients {t1 - t0:.0f}s, {len(ids)} climates {time.time() - t1:.0f}s", flush=True)
    if args.cmd in ("analyze", "all"):
        out = analyze.run(cfg, figures=not getattr(args, "no_figures", False))
        print(out)
    if args.cmd in ("paper", "all"):
        print(paper.build(cfg))



if __name__ == "__main__":
    main()
