# Thermal Validation

Tests whether free Landsat thermal imagery can measure how hard US fossil
power plants are running, scored against EPA hourly load.

**PAPER RESEARCH ONLY.** No trading, no live signals, no orders of any kind,
unless the user explicitly asks.

Read `PLAN.md` before proposing or running an analysis. Put results in
`FINDINGS.md` (create it with the first result), including failures.

## Status

Planning. The plant list (`config/plants.csv`) and `PLAN.md` await the user's
approval. **Do not download imagery or multi-year hourly load until they
approve.**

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
- **Steam plumes can be flagged as cloud.** Judge clear sky from the background
  ring, not the plant's own pixels, or running hours get dropped.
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
