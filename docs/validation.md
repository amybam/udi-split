# Validation

1. **Unit tests** (`python -m pytest -q`): split arithmetic, inclusive band edges, colour corners, ternary
   coordinates, ambiguity on a hand-built case, scene geometry, template rendering.
2. **Engine checks** (`python -m pytest -q -m "radiance or not radiance"`): doubling glass transmittance roughly
   doubles illuminance under a skylight (ratio within 10%); a corner point is darker than a point under a
   skylight; the shared coefficients give less light in Oslo than in Phoenix.
3. **Convergence.** Production settings `-ab 8 -ad 32768 -lw 1e-5`. At glass 0.78 the floor split moved 0.002
   against `-ab 8 -ad 65536` (criterion < 0.01). The lower setting `-ab 7 -ad 8192` failed for this top-lit room
   (floor 0.017; corner probe C 0.15 too dark).
4. **Point-level noise.** Single points are not converged at any level tried: annual illuminance per point
   differs by about ±15% (5–95%) between two runs with identical settings, while the floor split differs by
   0.0014. This is run-to-run Monte Carlo noise in the sky pass that raising `-ad` barely reduces. Probe values
   should be read as indicative; whole-floor values are stable.
5. **Zero-lux artefact.** Between 0.7% and 1.9% of analysis floor-hours, depending on climate, come out at 0 lx
   in daylight: `Ct·S_full − Cd·S_sun` goes negative and is clipped. None are sunlit hours. They are counted as
   below the band. The likely cause is noisy sun-patch coefficients multiplied by large sun radiance.
