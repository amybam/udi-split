"""Render paper/main.tex with numbers from analysis/numbers.json, then compile with tectonic.

Template syntax: {{key}} or {{dotted.key}} with an optional format: {{ref_within|pct}} -> "48\\%",
{{ref_within|pct1}} -> "48.4\\%", {{n_points|int}} -> "800", {{glass_ref|pct2}} -> "78.00\\%",
{{x|f1}} -> "37.6", {{x|f2}} -> "0.27", {{x|g}} -> "1e-05" (shortest form, for ray parameters), {{n|word}} -> "three" (0-10 as
words, for counts in running text). Characters special to LaTeX
(% & _ # $) are escaped in every rendered value. An unknown key is an error, so the text can never
silently drift from the results.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from .config import runs_dir

_TAG = re.compile(r"\{\{\s*([\w.]+)\s*(?:\|\s*(\w+))?\s*\}\}")
_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
_LATEX_SPECIAL = {"%": r"\%", "&": r"\&", "_": r"\_", "#": r"\#", "$": r"\$"}

STATUS_SMOKE = (r"\noindent\fbox{\parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule}{\textbf{Smoke build: "
                r"low-quality run. Numbers are not study results.}}}\par\medskip")


def _get(d: dict, dotted: str):
    cur = d
    for k in dotted.split("."):
        if not isinstance(cur, dict) or k not in cur:
            raise KeyError(f"manuscript references unknown number '{dotted}'")
        cur = cur[k]
    return cur


def _fmt(v, f: str | None) -> str:
    if f is None:
        return str(v)
    if f == "pct":
        return f"{float(v):.0%}"
    if f == "pct1":
        return f"{float(v):.1%}"
    if f == "pct2":
        return f"{float(v):.2%}"
    if f == "int":
        return f"{int(round(float(v))):,}"
    if f == "f1":
        return f"{float(v):.1f}"
    if f == "f2":
        return f"{float(v):.2f}"
    if f == "g":
        return f"{float(v):g}"
    if f == "word":   # small counts in running text: 3 -> "three"; 11 and above stay as digits
        n = int(round(float(v)))
        return _WORDS[n] if 0 <= n < len(_WORDS) else f"{n:,}"
    raise ValueError(f"unknown format '{f}'")


def latex_escape(s: str) -> str:
    return "".join(_LATEX_SPECIAL.get(c, c) for c in s)


def render(template: str, nums: dict, latex: bool = True) -> str:
    def sub(m):
        out = _fmt(_get(nums, m.group(1)), m.group(2))
        return latex_escape(out) if latex else out
    return _TAG.sub(sub, template)


def tectonic() -> str | None:
    """tectonic on PATH, in $TECTONIC, or in ~/tools/tectonic."""
    cands = [shutil.which("tectonic"), os.environ.get("TECTONIC"),
             str(Path.home() / "tools" / "tectonic" / ("tectonic.exe" if os.name == "nt" else "tectonic"))]
    return next((c for c in cands if c and Path(c).exists()), None)


def build(cfg: dict) -> Path:
    root = Path(cfg["_root"])
    analysis = runs_dir(cfg) / "analysis"
    nums = json.loads((analysis / "numbers.json").read_text())
    out = runs_dir(cfg) / "paper"
    (out / "figures").mkdir(parents=True, exist_ok=True)
    for f in [*analysis.glob("F*.pdf"), *analysis.glob("F*.png")]:
        shutil.copy(f, out / "figures" / f.name)
    text = render((root / "paper" / "main.tex").read_text(encoding="utf-8"), nums)
    status = [STATUS_SMOKE] if cfg.get("_smoke") else []
    if cfg["study"].get("provisional"):
        status.append(r"\noindent\fbox{\parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule}{\textbf{"
                      + latex_escape(cfg["study"]["provisional"]) + r"}}}\par\medskip")
    text = text.replace("% STATUS", "\n".join(status))
    (out / "main.tex").write_text(text, encoding="utf-8")
    shutil.copy(root / "paper" / "references.bib", out / "references.bib")
    exe = tectonic()
    if exe:
        p = subprocess.run([exe, "--keep-logs", "main.tex"], cwd=out, capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError(f"tectonic failed:\n{p.stderr[-3000:]}")
    else:
        print("tectonic not found: wrote main.tex only (set TECTONIC or put tectonic on PATH)")
    return out
