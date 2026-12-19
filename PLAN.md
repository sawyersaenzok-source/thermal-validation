# Plan (approved 2026-12-18)

Question: does plant hotspot temperature minus nearby background, on clear
Landsat 8/9 passes, track the plant's gross load in that hour?

## Plants

18 plants in `config/plants.csv`, chosen on 2025 load only, before looking at
any imagery. Selection used CAMPD daily load, a 56-day hourly sample (two weeks
each in Jan, Apr, Jul, Oct 2025), EIA-860 2025 cooling type, and scene-level
cloud cover. They are grouped by cooling type, because waste heat leaves each
type differently:

- cooling lake (7): warm discharge water
- coal/steam with wet tower (5): boiler house, stack, tower
- dry-cooled combined cycle (3): large air-cooled condenser
- wet-cooled combined cycle (3): the hard case; evaporation hides the heat

Known confounders: Wolf Hollow II is 0.3 km from Wolf Hollow I (analyze as one
site with summed load). Apex is 1.1 km from Silverhawk (keep Silverhawk out of
Apex's target and background, and check its load as a covariate).

## Data

- Load: CAMPD hourly, 2023-2025, only these plants and the two neighbors.
- Imagery: Landsat 8/9 C2 L2, small windows only: `lwir11`, `qa_pixel`, `qa`
  (ST uncertainty), `cdist`, and optical bands for drawing masks.

## Measurement

1. Draw target polygons by hand from optical imagery and the EIA cooling type
   (boiler/turbine block, condenser or tower, lake discharge), without
   looking at load. The background is a nearby ring of similar land, or
   for lakes, lake water far from the discharge.
2. dT = 90th percentile of target ST minus median of background ST.
3. Keep a pass only if background and target are each >= 80% clear (changed for
   stage 2; see below).

Pilot outlines (`thermal_validation/outlines.py`) were drawn before any load was
joined to imagery. Two differences from the text above: a load-blind mean
thermal image was also used to find Sooner's discharge side, and backgrounds are
boxes on stable open land or water rather than rings, because solar arrays
(Higgins) and irrigated fields (New Harquahala) surround the plants. Sooner has two
pairs; **lake discharge is primary**, power block is secondary.

## Tests

Development: 2023-2024. Locked test: 2025, scored once.

1. **On/off.** Within-plant AUC of dT, off = 0 MW in the overpass hour and the
   3 hours before. Drop passes where the plant switched in that window.
2. **MW.** Within-plant Spearman correlation of dT with load, running hours
   only, so it can't pass on the on/off difference alone.

Controls, since sun and season move both dT and load:
- Season-adjust dT using day of year and background temperature.
- Compare against a season-and-weather-only model with no plant heat.
- Placebo: the same dT on a similar-sized non-plant site nearby.
- Shuffle load within plant and season to get the null distribution.
- Test load averaged over the previous 3, 6 and 24 hours (lakes respond slowly).

Proposed pass marks on 2025, set now: on/off works for a cooling group if its
median plant AUC is >= 0.80 and beats both the season-only model and the
placebo. MW works if median Spearman is >= 0.40 with a bootstrap 95% interval
above 0. Report every plant and group, including failures.

## Stage 2 changes (fixed 2026-12-19, before any new plant was analyzed)

1. **Cloud rule.** Drop a pass if the target is under 80% clear. The pilot kept
   these, which let real cloud in. Steam flagged as cloud is now lost too, so
   report dropped on- and off-passes per plant.
2. **Main hypothesis: cooling lakes.** The 2025 pass marks are judged on the
   7-plant lake group. Also report it without Sooner, since Sooner suggested the
   hypothesis. The other three groups are secondary.
3. **Switch check (secondary test).** For consecutive on/off passes at most 24
   days apart where the plant changed state, dT should rise on start-up and fall
   on shutdown. Mark: at least 75% in the right direction, pooled over the lake
   group, and the placebo site does worse.

Load handling (updated 2026-12-19, before results): Wolf Hollow II uses its own
load, because aerial photos show plant I is about 700 m away, not 0.3 km. Wolf
Hollow I is tested as a covariate for II, and Silverhawk for Apex: dT is adjusted
for season and the neighbor's MW, then rescored.

Reporting rules: an on/off AUC needs at least 5 on- and 5 off-passes, and a MW
correlation at least 10 running passes. Sooner's power block is reported but not
counted in any group. Group intervals resample the same calendar months for every
plant.

## Locked test (frozen 2026-12-19, before any test data was downloaded)

- **Period:** 2025-01-01 to 2026-09-30, scored once. Extended past 2025 because
  Coleto Creek and Seminole would have had too few off-passes. 2025 load was used
  only to choose plants; 2026 has not been used at all.
- **Frozen:** outlines, placebo sites, dT definition, cloud rule, on/off rule,
  minimum counts, pass marks. Code: `thermal_validation/final.py`.
- **Season model:** all coefficients fitted on 2023-2024 and applied unchanged.
- **Main test, 7 lake plants:**
  1. On/off passes if the median AUC is >= 0.80 and is above both the median
     season-only AUC and the median placebo AUC.
  2. MW passes if the median Spearman is >= 0.40 and its 95% interval is above 0.
  3. Switch check (secondary) passes if >= 75% are in the right direction and the
     placebo does worse.
- Also reported: lakes without Sooner, the other groups, neighbor covariates,
  the interval on the AUC gap over season, and dropped passes.
- Any analysis added after scoring is labeled exploratory and can't change a verdict.

## Stages

1. Pilot: 3 plants (Sooner, Higgins, New Harquahala), 2023-2024. Check the
   pipeline and look at images. Stop and report.
2. All 18 plants, 2023-2024. Freeze the method.
3. Score 2025 once. Write `FINDINGS.md`.

## Known limits

- Passes are every 8 days (more often where paths overlap), always around
  10-11 AM standard time, so this can't see evening peaks.
- Daytime sun heats roofs, coal piles and pavement whether or not a plant runs.
- With 3 to 7 plants per group, group results are suggestive, not general.

# Phase 2: monthly signal (started 2026-12-19)

Still paper research: no trading and no orders.

## 2.1 Monthly aggregation, US lake plants (EXPLORATORY)

All 2023-01 to 2026-09 data has been seen at pass level, so nothing here can be a
confirmed result. Rules written before running it:

- **Estimate:** per plant-month, the mean dT over usable passes (same outlines,
  cloud rule and dT as the locked test). Also a season-adjusted version (pass dT
  minus the season design fitted on that plant's passes).
- **Truth:** EPA generation averaged over every hour of the month (MW).
- **Score:** correlation after removing each plant's own mean and scaling by its
  own standard deviation, pooled over plants. Plants with under 8 months are
  skipped. Intervals resample calendar months.
- **How many passes:** (a) score by actual pass count; (b) from months with at
  least 4 passes, draw k = 1, 2, 3, 4 at random and rescore; (c) the same draws
  using true MW at the overpass hour in place of dT. (c) is the ceiling for a perfect
  sensor, so it separates sampling error from sensor error.
- **"Usable"** means a pooled within-plant correlation of at least 0.70 (about half
  the variance). If no k reaches it, extrapolate and say so.
- **Baselines:** the plant's average for that calendar month in other years, and
  last month's generation. A signal has to add to these.
- **Fleet:** average the plants' scaled estimates into one monthly index and compare
  it with their average scaled generation.

## 2.2 China scoping sample (rule fixed before viewing any image)

- Candidates: coal plants of 1 GW or more, operating in the tracker, with at least
  0.5 km2 of permanent water (JRC occurrence >= 75%) within 2 km: 140 plants.
- Sample: 12 drawn at random (seed 0), 8 least cloudy Tier 1 scenes each, 2023-2025.
- Water pixels at least 90 m from land only, to avoid mixed pixels. Anomaly = mean over scenes of
  pixel temperature minus that scene's median water temperature.
- **Visible plume:** a connected patch of at least 0.1 km2, within 4 km of the plant,
  averaging at least 1.0 C above the median. Tidal flats and shallow ponds can pass
  this by accident, so each hit is also judged by eye.

## 2.3 China index: PROPOSAL, not approved, nothing downloaded

Work in gates. Each must pass before the next download.

- **Gate A, plume list.** Apply the 2.2 rule to all 140 candidates using 2018-2022
  images, then confirm by eye. Merge plants sharing a plume. Draw plume and same-water
  background boxes without looking at any generation data.
- **Gate B, precision (still blind to generation).** Download 2018-2022 for the
  confirmed plants. Split them at random into two halves and correlate the halves'
  monthly indexes, after subtracting each plant's placebo-water signal. Continue only
  if the implied correlation of the full index with its own noise-free version is >= 0.50.
- **Gate C, validation.** Index = capacity-weighted average of each plant's change
  in dT from the same month a year earlier. Target = year-on-year growth in NBS
  thermal generation. January and February are one observation, as NBS publishes
  them. Develop on 2018-2022; lock 2023-01 to 2026-10 (about 42 observations)
  and score once. Pass: correlation >= 0.40, 95% interval above 0, and better
  out-of-sample error than last month's growth plus weather.
- **Gate D, market test, only if C passes.** Use only scenes that would have been
  published by the day before the release. Free analyst consensus for thermal
  generation was not found, so surprise = first-printed growth minus a forecast
  fixed beforehand. Test (1) index vs. surprise, (2) price move from
  the close before to the close after vs. surprise, (3) the same move vs. index. Coal miners'
  shares are measured net of their local stock index.

## 2.4 Shutdown detection, US lake plants (EXPLORATORY, rules written before running)

- **Shut month-long window:** 30 days with zero plant load in every hour. **Running
  window:** load above 0 in at least 80% of hours. Others are ignored. Windows are
  consecutive, non-overlapping 30-day blocks from 2023-01-01.
- **Score:** mean dT of the window's passes, minus the plant's median dT over running
  windows in other blocks, divided by the spread (SD) of single running passes.
- Report AUC (shut vs. running, within plant) by number of passes, and the share of
  shut windows caught at a threshold that falsely flags 5% of running windows.
- Same for placebo water. Season is a known confounder, so also use
  season-adjusted dT.

## 2.5 Fallback: extended-shutdown detection. Step 1 approved 2026-12-19; steps 2-3 not

Step 1 passed (FINDINGS.md section 5). Step 3 (China watch list) is on hold at the user's request.

Replaces the 2.3 index, which stays on hold: clear passes fall short of 3 a month.

- **Step 1, does ECOSTRESS work here?** Crop ECOSTRESS passes for the 7 US lake plants,
  2023-01 to 2026-09 (exploratory: these plants and dates are used up). Same boxes
  and dT; score on/off separately for day and night. Continue only if night AUC >= 0.75
  and above placebo.
- **Step 2, locked US test.** New once-through US plants, none of the 7, chosen from load
  history for having 30-day shutdowns. Freeze a rule that flags a plant as shut, then
  score once. Pass: at least 70% of shutdowns caught, at most 2% of running windows
  falsely flagged, and placebo no better than chance.
- **Step 3, China watch list.** Only plants with a clear, unshared plume and at least
  2 clear passes a month. Flag only whole-plant shutdowns of 30 days or more, and
  check flags against public outage or company reports. No national index.

## 2.6 ECOSTRESS at the 7 US lake plants (EXPLORATORY, rules written before download)

- **Data:** ECO_L2T_LSTE v002 (70 m), 2023-01 to 2026-09, surface temperature and cloud
  layers, 12 km windows. One map tile per plant, latest processing build.
- **Location quality:** uncorrected scenes can be kilometers off. Main result uses only
  scenes NASA flags Best or Good and not on its obstruction list. Scenes with no flag are
  left out; a secondary run includes every scene.
- One observation per plant per orbit: the scene covering more of the outlines.
- Same outlines, placebo, dT, on/off rule, 80% cloud rule and minimum counts as the
  locked test. Pixels are 70 m, so the smallest targets have only about 14-20.
- **Night** = sun below the horizon at the plant; **day** = the rest. Scored separately.
- Season-only model: day of year, background temperature and hour of day (pass times
  vary), leaving out one calendar month at a time.
- **Gate (from 2.5):** group median night AUC >= 0.75 and above the placebo's. Also report
  whether it beats season alone, MW correlation, and dropped on- and off-passes.

## 2.7 Quarterly aggregation, US lake plants (EXPLORATORY, rules written before running)

- As 2.1 but by calendar quarter, Landsat passes only, 2023Q1 to 2026Q3 (15 quarters).
  Truth: EPA generation averaged over every hour of the quarter.
- Same within-plant correlation, 0.70 "usable" mark and baselines (same quarter in other
  years; last quarter). Intervals resample quarters.
- Draw k = 1 to 8 passes at random from quarters with at least 8; the focus is **k = 6**.
  Repeat with true MW at the pass hour (perfect sensor).
- **Year-on-year change** is the harder test, since that is what company reports give as
  news: the change in dT against the change in generation, same quarter a year earlier.
- Fleet: capacity-weighted 7-plant sum against a capacity-weighted dT index, as a stand-in
  for a company total.
