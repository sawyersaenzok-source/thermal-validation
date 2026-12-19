# Thermal Validation

Tests whether free Landsat thermal imagery can measure how hard US fossil
power plants are running, scored against EPA hourly load.

**PAPER RESEARCH ONLY.** No trading, no live signals, no orders of any kind,
unless the user explicitly asks.

Read `PLAN.md` before proposing or running an analysis. Put results in
`FINDINGS.md` (create it with the first result), including failures.

## Status

- **Done:** 3-plant pilot on 2023-2024 (see `FINDINGS.md`).
- **Now:** stage 2, the other 15 plants on 2023-2024, with the method changes
  listed in `PLAN.md`. The user approved the downloads on 2026-12-19.
- **Waiting:** downloads are done. Outlines are drawn
  (`thermal_validation/outlines_stage2.py`, sheets in `data/review2/`).
- **Gate:** the user must approve the new outlines before any load is joined to
  imagery for those 15 plants.
- **Frozen:** pilot outlines. Never move an outline after seeing results.
- **Locked:** 2025 is the final test. Don't download its imagery or score it
  until the method is frozen.

## Domain rules (easy to get wrong)

- **CAMPD hours are local standard time all year.** Hour h covers h:00-h:59.
  Landsat times are UTC. Always convert with `timeutil.campd_hour()`.
- **Blank gross load means the unit was off**, so treat it as 0. A missing
  *row* is missing data, not zero.
- **Gross load is per unit.** Sum the units for a plant total. Some combined-cycle
  plants may not report steam-turbine output, so compare load within a plant,
  not raw MW across plants.
- **Landsat ST scaling:** Kelvin = DN * 0.00341802 + 149.0; DN 0 is no data.
  Planetary Computer calls the Landsat 8/9 band `lwir11`.
- **TIRS measures at 100 m**, resampled to 30 m. Neighboring 30 m pixels are
  not independent.
- **Cloud:** drop a pass if the background or the target is under 80% clear.
  This loses some running hours when steam is flagged as cloud, so always report
  how many on- and off-passes were dropped.
- **Adjacent rows on one path image a plant twice in one pass.** Keep one
  observation per plant per pass.
- **Never choose hotspot pixels using test-period load.** See `PLAN.md`.

## Development

Windows, Python 3.14, virtual environment in `.venv`.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
```

- Pin dependency versions in `requirements.txt`.
- Secrets go in `.env` (gitignored; see `.env.example`), loaded with `python-dotenv`.
- Downloads and derived tables go in `data/` (gitignored).
- Tests must not hit live APIs. Use fixtures.
- `python -m thermal_validation.select_plants` reruns the plant ranking.
- `python -m thermal_validation.campd 2023 2024 -- <ids>` downloads hourly load.
- `python -m thermal_validation.imagery <start> <end> -- <ids>` downloads cropped scenes.
- `python -m thermal_validation.outlines` redraws the review images.
- `python -m thermal_validation.pilot` runs the pilot; `pilot_diagnostics` runs the follow-ups.
