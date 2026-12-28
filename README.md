# Thermal validation

**Can free satellite heat images show how hard a power plant is running? For plants cooled by a lake, yes, imperfectly.
For every other type I tested, no.**

Paper research only. No trading.

## Question

A running power plant dumps waste heat. Landsat satellites measure surface temperature for free. Does the heat they see
track the plant's actual output?

## Why it matters for investing

Plant output drives fuel demand and utility revenue. In the US it is published by the hour, but in places like China
plant-level figures are scarce. A satellite signal would only be useful there if it first worked where the
answer is known. So I tested it on US plants before trying anything else.

## Data

| Source | Used for |
|---|---|
| Landsat 8/9 surface temperature (USGS/NASA, via Microsoft Planetary Computer) | Heat by day |
| ECOSTRESS (NASA) | Heat at night |
| EPA hourly generation (CAMPD) | The answer key |
| Ember monthly generation by province | China answer key |
| Epoch AI data center list; OpenStreetMap | Data center sites and comparison sites |

## Method

- **18 US plants**, grouped by cooling type. The measure is the temperature of the plant's outfall or equipment minus its
  surroundings.
- **Develop on 2023–2024, test on January 2025 to September 2026.** Rules and pass marks were frozen in commit
  `1265c7c` before any test data was downloaded. The test was scored once, and the script refuses a second run.
- **Two controls:** a model that knows only the season, and a nearby site with no plant. The signal had to beat both.

## Results

**Locked test, 7 lake-cooled plants (group medians)**

| Measure | Pass mark | Result |
|---|---|---|
| Telling on from off (AUC: 0.5 is a coin flip, 1.0 is perfect) | 0.80 | **0.83** (season alone 0.65, no-plant site 0.45) |
| Correlation with output while running | 0.40 | **0.50** (95% interval 0.24 to 0.69) |
| Moved the right way when a plant switched on or off | 75% | **78%** (73 of 93; no-plant site 34 of 93) |

**Everything else failed**

| Test | Needed | Result |
|---|---|---|
| Coal and steam plants with cooling towers (5) | AUC 0.80 | 0.74 |
| Dry-cooled gas plants (3) | AUC 0.80 | 0.48 |
| Wet-cooled gas plants (3) | AUC 0.80 | 0.38 |
| Coal output in Zhejiang, China, year on year | Correlation 0.40 | 0.12 |
| Spotting 24 US data centers switching on | AUC 0.70 | 0.56 (2 sites showed heat) |

## What failed, and why

- **Only lakes concentrate the heat.** Cooling towers lose it by evaporation, and some equipment is narrower than one
  thermal pixel (100 m).
- **China: too few clear images.** Clouds left 206 of 547 passes usable. With 10 quarters, the test couldn't tell "no
  signal" from a moderate one. It is "not shown", not "disproved".
- **Data centers: no general signal.** A finished but unpowered building shifted night temperature as much as a
  running one.
- **The lake result has limits.** It covers 7 plants in Texas and Oklahoma that switch on and off often, chosen using
  2025 output. Without the strongest plant, the output correlation is 0.39, just under the mark. It ranks
  output within one plant and does not give megawatts. Expect 1 to 4 usable images a month.

## Next steps

- Repeat the lake test on new plants, including ones that run steadily and ones in other climates, with the rules
  fixed first.
- Confirm the night signal. ECOSTRESS scored 0.80 on the same 7 plants, but on data already used, so it is only a lead.

## Run it

Windows, Python 3.14:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest                                                        # offline, no keys needed

# Example: one lake plant (Sooner, EPA ID 6095), 2023-2024
python -m thermal_validation.campd 2023 2024 -- 6095
python -m thermal_validation.imagery 2023-01-01 2024-12-31 -- 6095
```

Copy `.env.example` to `.env` for the free keys. After downloading all 18 plants in `config/plants.csv`,
`python -m thermal_validation.stage2` runs the development analysis. Downloads are not included. Full results are in
[FINDINGS.md](FINDINGS.md) and the rules are in [PLAN.md](PLAN.md).

## License

MIT for the code. Data files in `config/` keep their source's terms: data center sites and outlines are from Epoch AI,
"AI data centers" (CC BY 4.0), and comparison outlines are © OpenStreetMap contributors (ODbL).
