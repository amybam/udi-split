# Methods: definitions (source of truth for `metrics.py`)

Notation: P points, T analysis hours (mask: 10:00–16:00 local standard time, every day → 2,190 h),
E(p,t) illuminance in lux, band [L, U] (study band: 200–600 lx).

## The split
For each point p:
- b(p) = |{t ∈ T : E < L}| / |T|  — **below**
- w(p) = |{t ∈ T : L ≤ E ≤ U}| / |T|  — **within** (= UDI for the band; both limits inclusive)
- a(p) = |{t ∈ T : E > U}| / |T|  — **above**
- b + w + a = 1.

Implemented in `metrics.split` (per point) and `metrics.floor_summary` (mean over the grid).

## Colour
Barycentric blend of three corner colours: rgb(p) = b·C_below + w·C_within + a·C_above, with cyan (0,1,1),
white (1,1,1) and red (1,0,0), blended in display sRGB (`colour.space: srgb`; `metrics.ternary_rgb`). An `oklab`
option blends in a perceptual space; the paper uses sRGB. With sRGB, b = a = 0.5 gives mid-grey.

## Diagnostics
- **Balance** β(p) = (a − b) / (a + b) ∈ [−1, 1]: direction of failure; undefined when w = 1 (`metrics.balance`).
- **Dominant class**: below / within / above if that share ≥ 0.5, else mixed (`metrics.dominant`).
- **Ambiguity rate**: among point pairs with |w_i − w_j| ≤ 0.05 (UDI calls them equal), the share with
  |β_i − β_j| ≥ 1.0; pairs with an undefined β are excluded (`metrics.ambiguity`).
- **Share of points fine**: share of grid points with w ≥ 0.5 (`metrics.share_fine`).
- **Area-temporal split**: per hour, the shares of points below / within / above (`metrics.area_temporal`).
- **Exposure** (context only): Σ_t∈T E(p,t) in lux-hours (`metrics.exposure_lux_hours`).

## Simulation
Two-phase daylight coefficients with a separate direct-sun pass, per glass transmittance. Ct and Cd depend only on
room and glass, so they are ray-traced once per glass step and shared by all climates; S_full, S_sun and E_sun
are per climate:

E = 179 · (Ct·S_full − Cd·S_sun) + E_sun

where Ct = total coefficients (`-ab 8 -ad 32768 -lw 1e-5`), Cd = direct-only coefficients in a black scene
(`-ab 1`), S_full / S_sun = `gendaymtx -m 1` (145 Reinhart patches plus ground) with / without the sun in the
patches, and E_sun = explicit suns from `gendaymtx -D` traced with `rcontrib -V -ab 0`. Photopic weighting is
applied once (grey materials and sky). Glass: Radiance `glass` with transmissivity from the normal-incidence
transmittance (`geometry.glass_tn`). Negative E (see `validation.md`) is clipped to 0.
