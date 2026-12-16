*work was completed from March 2022 to October 2022. It was updated and made public in Dec 2026 for documentation purposes only.*



# UDI split: below, within, above

Code, model inputs and results for the paper *Below, Within, Above: Making the Direction of Daylight Failure
Visible in Useful Daylight Illuminance* (working draft).

Useful Daylight Illuminance (UDI) reports, for each point, the share of analysis hours in which daylight falls
within a useful band. This study keeps the hours below and above the band as separate shares, so each point
carries three shares that sum to one, and draws them as one barycentric colour on the plan (cyan / white / red).
Definitions are in [`docs/methods.md`](docs/methods.md); checks and known limits in
[`docs/validation.md`](docs/validation.md).

## What is here

| Path | What |
| --- | --- |
| `config/study.yaml` | Every model input: room, skylights, grid, band, analysis hours, glass steps, climates, Radiance settings |
| `src/udisplit/` | Radiance simulation (`simulate.py`, `sky.py`, `geometry.py`), the metric (`metrics.py`), analysis (`analyze.py`), figures, paper rendering |
| `tests/` | Unit tests (hand-computed cases) and Radiance engine checks |
| `paper/` | Manuscript source. It contains no typed results: every number is a tag filled from `numbers.json` |
| `results/` | The results the paper was built from: `numbers.json` and the per-climate tables |
| `data/weather/` | The San Francisco weather file; the other three are downloaded (below) |

## Reproduce

Requires Python 3.10+. Radiance comes with the `pyradiance` package.

```
python -m pip install -e ".[dev]"
python -m pytest -q                     # unit tests, seconds
```

Download the other three weather files into `data/weather/` from the `url` given for each climate in
`config/study.yaml` (Phoenix from the EnergyPlus repository; Singapore and Oslo from Climate.OneBuilding.Org,
as .zip files to unzip). Then:

```
python -m pytest -q -m "radiance or not radiance"   # adds the Radiance engine checks
python -m udisplit simulate                          # coefficients once per glass step, then each climate
python -m udisplit analyze                           # runs/analysis/: numbers.json, tables, figures
python -m udisplit paper                             # runs/paper/main.pdf (needs tectonic for the PDF)
```

`make install`, `make test`, `make study` and `make paper` do the same where `make` is available. `--smoke`
(e.g. `python -m udisplit --smoke simulate`) runs a low-quality version in about a minute.

The production simulation took about 30 minutes on one core (eight glass steps; Radiance ray-traces the
coefficients once per step, and the four climates reuse them). Compare your `runs/analysis/numbers.json` with
`results/numbers.json`.

**Expect small differences.** Radiance's ambient calculation is stochastic. Whole-floor shares agree between
repeated runs to within 0.002; single-point values (including the probes A, B, C) vary more. See
`docs/validation.md`.

## Weather data

| Climate | File | Source |
| --- | --- | --- |
| Singapore | `SGP_SG_Singapore-Changi.Intl.AP.486980_TMYx.2009-2023.epw` | Climate.OneBuilding.Org (TMYx) |
| Phoenix | `USA_AZ_Phoenix-Sky.Harbor.Intl.AP.722780_TMY3.epw` | EnergyPlus weather data (TMY3) |
| San Francisco | `USA_CA_San.Francisco.Intl.AP.724940_TMY3.epw` | EnergyPlus weather data (TMY3); included |
| Oslo | `NOR_AK_Oslo.AP-Gardermoen.013840_TMYx.2009-2023.epw` | Climate.OneBuilding.Org (TMYx) |

Weather files remain under their providers' terms.

## Licence

The code, model inputs and results are released under the MIT licence ([`LICENSE`](LICENSE)). The weather
files are not covered by it: they remain under their providers' terms, as above.
