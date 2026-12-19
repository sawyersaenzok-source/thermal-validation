# Findings

## 1. Pilot: 3 plants, 2023-2024 (2026-12-19)

Development data only. 2025 is untouched. Outlines, placebo sites and code were
committed before the first run. Pass marks in `PLAN.md` apply to group medians on
2025, so nothing here is a formal pass or fail.

**One of three plants shows a convincing signal: Sooner's cooling lake.**

| | Sooner lake | Sooner power block | Higgins | New Harquahala |
|---|---|---|---|---|
| Cooling | lake | lake | dry | wet tower |
| Passes on / off | 33 / 53 | 40 / 56 | 40 / 23 | 69 / 71 |
| On/off AUC | **0.89** | 0.70 | 0.49 | 0.28 |
| 95% interval | 0.82-0.96 | 0.56-0.83 | 0.36-0.64 | 0.16-0.41 |
| Season-only AUC | 0.80 | 0.79 | 0.76 | 0.95 |
| Placebo AUC | 0.65 | 0.71 | 0.67 | 0.32 |
| Season-adjusted AUC | 0.73 | 0.74 | 0.79* | 0.50 |
| MW rank correlation, running only | **0.79** | -0.10 | -0.02 | 0.15 |
| 95% interval | 0.58-0.90 | -0.34-0.17 | -0.34-0.33 | -0.20-0.39 |

\* Inflated by a cloud over the plant on an off day; 0.73 without
cloud-flagged targets. Raw dT has no skill, and the follow-ups below show none.

Intervals resample calendar months.

### Sooner lake
- The discharge side is a median 4.3 C warmer than the main lake when running,
  1.1 C when off.
- Its on/off AUC beats the season-only model by 0.09, but the 95% interval on
  that gap is -0.01 to 0.19. One plant can't settle it.
- MW: season alone gives 0.14; adding dT gives 0.73 (leave-one-month-out).
  Season-adjusted dT alone gives 0.60 (0.22-0.79).
- The lake has memory: correlation is slightly higher with load averaged over
  the previous 6 h (0.84) than with the overpass hour (0.79).
- The placebo basin also tracks MW somewhat (0.54), so some of the signal is
  season or whole-lake warming.

### Exploratory (added after seeing results)
- Across on/off switches between passes <= 24 days apart, Sooner's dT rose 11 of
  11 times on start-up and fell 11 of 11 on shutdown. Higgins: right direction
  5 of 15. New Harquahala: 4 of 7.
- Within-quarter AUC: Sooner lake 0.90, Higgins 0.50, New Harquahala 0.37.
- Sooner's correlation peaks at load 0-24 h before the pass and fades within a
  week either way, as real heat should.

### Why the others fail
- **New Harquahala** ran almost only in summer (8 on/off spells in two years), so
  load and season can't be separated. The plant sits cooler relative to the
  desert in summer, which makes the AUC run backwards.
- **Higgins** is 4-8 C cooler than the desert on most passes. Its condenser is
  narrower than one thermal pixel.
- **Sooner's power block** doesn't track MW and does no better than its placebo.

### Method problem found
Keeping passes with cloud-flagged plant pixels (to save steam plumes) also lets
in real cloud: one Higgins pass reads -23 C. Dropping cloud-flagged targets
leaves the Sooner lake result unchanged (AUC 0.88, MW 0.79). The rule needs
fixing before all 18 plants are run.

These numbers come from commit `dde5883`, before the stage 2 cloud rule.
Reproduce there with: `python -m thermal_validation.pilot`, then
`python -m thermal_validation.pilot_diagnostics`.
