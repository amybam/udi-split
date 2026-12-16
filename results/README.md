# Results

The results the paper was built from (Radiance `-ab 8 -ad 32768`, production settings), copied from
`runs/analysis/` after `python -m udisplit analyze`.

- `numbers.json`: every number the paper prints, unrounded. Top-level keys are the reference climate
  (San Francisco); `climates.<id>` holds each climate; `range.<key>` the spread across climates; `model` the inputs.
- `by_climate.csv`: the whole-floor results by climate (Table 2).
- `<climate>/glass_sweep.csv`: the whole-floor split for each glass transmittance (Figure 4).
- `<climate>/probes_reference.csv`: the probes A, B, C at the reference glass.
- `<climate>/band_sensitivity.csv`: the split for each band at the reference glass (Table 3).
