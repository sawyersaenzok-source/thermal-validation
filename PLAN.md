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

## 2.8 China plant test. STOPPED 2026-12-19 at the blind checks: fewer than 4 plants left

**Question:** do satellite estimates track the quarterly generation that Huadian Power
International and Shanghai Electric Power publish for named plants?

**Plants.** Ten candidates have their own line in the filings. Four already look weak:

| Candidate | Known problem |
|---|---|
| Laizhou, Qingdao, Wuhu, Changde (Huadian); Caojing, Binhai (Shanghai Electric) | none yet |
| Changsha (Huadian) | no plume in the 2.2 sample; dropped |
| Shantou Fengsheng (Huadian) | 3 km from the 4.1 GW Haimen plant; may share its plume |
| Wujing (Shanghai Electric) | 0.5 km from Wujing-2 |
| Waigaoqiao (Shanghai Electric) | its line covers only part of a 5.2 GW site |

**Split.** Develop on 2019-2022. Lock 2023Q1 to 2026Q3 and score once. 2026Q4 isn't
published until about January-February 2027, so it becomes a separate live forecast: the
only fully unseen quarter.

### Schedule
| When | What |
|---|---|
| From 2026-12-19 | Gate 0, then Gate A. **Stop: the user checks every candidate's plume images.** |
| Next few days, if approved | Gate B, freeze and push the method, then Gate C (2023Q1 to 2026Q3, once) |
| Early January 2027 | Download October-December passes, frozen method, no tuning |
| **By January 10, 2027 (US time)** | Compute, freeze and **push** 2026Q4 estimates, with the list of scenes used |
| About January 11-21 | Shanghai Electric publishes 2026 Q4 |
| About January 19 - February 8 | Huadian publishes 2026 Q4 |

January 10, not 11: filings are posted the evening before the listing date, and the earliest
listing date so far is January 12. Evening of January 11 in China is that morning in the US.

Delays measured 2026-12-19 from catalogs, scenes since mid-August near the candidates:

| Source | Median | 90% within | Slowest | For a January 10 freeze |
|---|---|---|---|---|
| Landsat from USGS | 5 days | 11 days | 14 days | nearly all of December |
| Landsat from Planetary Computer (used so far) | 12.5 days | 24 days | 67 days | **loses much of December** |
| ECOSTRESS v002 | 1.3 days | 4 days | 5 days | all of December |
| ECOSTRESS location-flag file | reached December 6 | | about 2 weeks behind | **would drop late December nights** |

- Before January: get late-December Landsat from USGS (needs a free login), and read
  location flags from each scene's own L1B file. Test both on November scenes.
- Scenes that arrive after the freeze are not added. The forecast is made whatever Gate C
  says, reported separately, and can't change Gate C's verdict.

**Already seen, so the lock is not perfectly clean:** while scoping on 2026-12-19, plant
figures were displayed for Huadian (2025Q3 and 2025 Jan-Sep in full, a few lines of 2026Q1
and 2019) and Shanghai Electric (2026 Jan-Sep in full, a few from 2026 Jan-Jun and 2020),
plus company totals. None was compared with imagery. Hence the numeric rules below.

### Gate 0: US rehearsal, data already on disk (exploratory)
Run the combined estimate below on the 7 US lake plants by quarter. Continue only if it
scores at least as well as Landsat alone (0.64 level, 0.51 year on year).

Details fixed before running: z-scores use each plant and sensor's 2023-2024 passes; score
all of 2023Q1-2026Q3; at least 3 passes a quarter; both numbers must be met. Because
the 3-pass rule could flatter the combination, also report Landsat alone and ECOSTRESS
night alone on the same plant-quarters, the placebo, and the interval on the difference.

### Gate A: plumes, blind to generation
- No generation table is opened until plant list, outlines and code are committed.
- Landsat scenes from 2019-2022 only, the 12 clearest Tier 1 daytime scenes per plant.
- **Plume:** the 2.2 rule (at least 0.1 km2 of connected water, within 4 km, averaging 1.0 C
  or more above the scene's water median). It must also appear in at least two thirds
  of scenes, including some in each half-year, since tides move plumes.
- Details fixed before download: one satellite path and row per plant; the 12 clearest by
  scene cloud score, with at least 4 each from April-September and October-March. Water
  is at least 90 m from land. The patch comes from the average over scenes; a scene counts as
  showing it if the patch averages 1.0 C or more above that scene's water median, and is
  only counted if 80% of the patch is clear. At least 6 countable scenes are needed.
- Changsha is included as a check on its earlier rejection.
- Then judge by eye. Drop a plant if another plant or factory could be heating the same
  water, or if its published line covers only part of what heats the plume.
- Draw target, same-water background and placebo water. Target: at least 10 ECOSTRESS pixels,
  90 m or more from land. If the plume is missing at night, drop the ECOSTRESS part.
- From public records, list each unit's start date. Use a plant only from its second full
  quarter at constant capacity; a later expansion starts a new series.
- **Stop if fewer than 4 plants remain.** At the 5-in-12 rate seen so far, stopping here
  is a real possibility.

### Gate A amendment (approved 2026-12-19, written before its single rerun)
Made after seeing the first images, but before any generation data. Reason: the satellite's
per-date water flag calls muddy water land or snow. In Binhai's sea area it says "water" on
only 46% of clear looks. Only the flags were examined to choose this, not temperatures.

- **The one change:** water is a fixed area per plant: pixels that are greener than
  near-infrared (NDWI above 0) on at least 75% of cloud-free looks over the 12 dates, then
  90 m in from its edge. On each date every cloud-free pixel inside it counts, whatever the
  per-date water or snow flag says. The 75% matches the water standard in 2.2 and is meant to
  leave out flats that are often dry.
- Everything else is unchanged: same 120 scenes, all 10 plants, same thresholds.
- **Qualifies** = passes the numeric rule, has an unshared plume, and looks like an outflow by
  eye. Waigaoqiao and Fengsheng stay out, since no mask fixes a shared plume. **A doubtful
  plant does not count.** A warm strip along the whole shore is not an outflow.
- Rerun once. Fewer than 4 qualify: the China plant test stops for good.

### Blind checks for the four plants (approved 2026-12-19, written before outlining or night download)
Plants: Laizhou, Qingdao, Binhai, Changsha. No generation data is opened.

**Outlines**, from the Gate A Landsat average only, before any ECOSTRESS image is viewed:
- Target: inside the Gate A patch, the connected area at or above half of the patch's 95th
  percentile warmth, never below 1.0 C. If that holds fewer than 10 ECOSTRESS pixels
  (0.049 km2), use the whole patch. One rule for all four, no hand adjustment.
- Background: same fixed water area, 2 to 6 km from the target's edge, where the average is
  within 0.5 C of the water median.
- Placebo: same size as the target, from the background area, choosing water about as far from
  land as the target and at least 2 km from it. It is removed from the background.

**Night check**, ECOSTRESS v002, 2019-2022, sun below the horizon, not obstructed, location flag
Best or Good, 80% cloud rule on target and background, one pass per orbit:
- A night shows the plume if the target's mean is 1.0 C or more above the background median.
- Passes if at least 6 nights are usable, at least two thirds show it, with at least one in
  each half-year, and the median target excess beats the placebo's.
- If it fails, or has under 6 usable nights, that plant loses its ECOSTRESS part (as above).
- Also report usable passes per quarter, Landsat and night together. A plant that can't
  reach 3 passes in most quarters isn't testable, whatever its plume looks like.

**Unit dates** from public records, using the constant-capacity rule above. Gas units on the
same site count, because they may use the same cooling water.

### Combined estimate
- Landsat 8/9 by day plus ECOSTRESS v002 by night (sun below the horizon, location flag Best
  or Good, not obstructed). ECOSTRESS by day is left out: it barely beat season in 2.6.
- Same dT, 80% cloud rule and one observation per plant per pass.
- The two sensors read differently, so each pass becomes a z-score: dT minus that plant and
  sensor's 2019-2022 mean, divided by its 2019-2022 spread. Frozen for the locked period.
- Plant-quarter estimate = mean z-score over all passes. A quarter needs at least 3.
- Also report each sensor alone, and scores by number of passes.

Expected passes, from catalogs only (median of the 10 candidates, per quarter):

| | 2019-2022 | 2023-2026 |
|---|---|---|
| Landsat scenes under 20% cloud | about 2 | about 3-4 |
| ECOSTRESS night passes, before cloud and location checks | about 3-4 | about 6 |

Landsat 9 only started in late 2021 and ECOSTRESS was sparse in southern China, so **many
2019-2022 quarters may fall short of 3 passes.** Laizhou, Qingdao, Wuhu and Binhai are
best covered. Report how many quarters are lost.

### Gate B: development, 2019-2022
- Truth: generation (not sales) as first printed, divided by hours in the quarter. Quarterly
  column where given; otherwise the difference between cumulative filings.
- Tables are opened only for 2019-2022. The 2023-2026 filings stay closed.
- Set only the season adjustment here. Continue if the pooled within-plant correlation is
  at least 0.40 and above placebo water. Then freeze and push the code.

### Gate C: locked test, 2023Q1 to 2026Q3, scored once
1. **Main:** pooled within-plant correlation of year-on-year changes >= 0.40, 95% interval
   above 0 (resampling quarters), and above placebo water. US lakes scored 0.51.
2. **Adds information:** lower out-of-sample error than the plant's same-quarter average plus
   its last published quarter, with weights fitted on 2019-2022.
3. Also report level correlation, each plant, each company and dropped quarters.

"Works" needs 1 and 2. With 4-6 plants and 15 quarters sharing the same weather and
demand, only a strong signal will pass; a miss could mean "undecided", not "disproven".

Download size: Gate A about 200 MB; all gates roughly 2-3 GB, nearly all of it Landsat.

## 2.9 Follow-on market test. SKETCH, only if 2.8 passes

Paper research only: no trading, no orders, no live signals.

**When the numbers come out** (exchange listing dates, 2019 to 2026, titles only):

| Quarter | Huadian (600027, 1071.HK) | Shanghai Electric (600021) |
|---|---|---|
| Q1 | Apr 18-24 | Apr 9-17 |
| Q2 (half-year filing) | Jul 15 - Aug 23 | Jul 10-25 |
| Q3 (Jan-Sep filing) | Oct 14-24 | Oct 10-22 |
| Q4 (full-year filing) | Jan 20 - Feb 8 | Jan 12-21 |

- Dates move each year, so use the actual one. Huadian's Q1 2020 and full-year 2019 filings
  didn't match the title search; Hong Kong copies appear to be dated 2020-04-23 and
  2020-01-20. Confirm both.
- Recent filings were posted at about 15:30-18:30 China time, the evening before the listing
  date. Shanghai is closed by then (15:00), but **Hong Kong trades until 16:00**, so a
  15:30 posting can move 1071.HK the same day. Exact times were found only from mid-2025.
- Both companies published extra part-year totals in 2023 (Huadian Jan-Aug, Shanghai Electric
  Jan-Aug and Jan-Nov). Treat those quarters' news as partly known already.

**Steps**
1. **Estimate before the filing.** Use only passes that would have been available by the day
   before. Where old publication dates are lost, assume a fixed delay set beforehand from
   current ones. Turn plant z-scores into TWh with 2019-2022 fits, and store them dated.
2. **Estimate vs. reported.** First the covered plants' sum, then the company total. Coverage
   limits the second: candidates are about a third of Huadian's tracked coal before any
   plume is confirmed, and the companies also run gas, hydro, wind or solar.
3. **Surprise.** No free analyst forecast of generation was found. Surprise = reported
   year-on-year growth minus a forecast fixed beforehand (last quarter's growth plus
   national thermal growth already published). Test whether our estimate predicts it.
4. **Stock reaction.** Last close before posting to the next close, minus a local index fund
   (510300 for Shanghai, 2800.HK for Hong Kong) and an average of other coal power
   companies. Test reaction vs. surprise, then reaction vs. our estimate.
5. Also check the drift from quarter end to the filing, in case the news leaks out earlier.

**Limits to state up front**
- 16 quarters x 2 companies = 32 events at most. That can reliably detect only a correlation of
  about 0.5; real effects are likely smaller, so expect "undecided".
- Profit depends on coal costs and power prices as much as volume. The same filings give
  the average power price, and earnings sometimes come out close by: flag those events.
- Huadian's two share lines are one event, not two.
- Prices come from an unofficial free feed (Yahoo). Check dividends and trading halts.

## 2.10 Plan B: provincial test. Own track. RULES LOCKED 2026-12-19, nothing downloaded or opened

**CLOSED 2026-12-19 by the user, after stopping at Gate 2:** correlation 0.12 against 0.40. Gate 3 won't run. See `FINDINGS.md` 6.

**Question:** do satellite estimates of big waterside plants track a province's fossil
generation? Provinces: **Jiangsu and Zhejiang**. Others only as a new, separately written test.

### Answer key
- Ember's free monthly provincial file, series **Fossil**, divided by hours in the quarter. Not
  coal, because the coal and gas split is estimated. Coal is reported as a secondary number.
- It is an estimate built on NBS data, not raw statistics, and it gets revised. Save one copy,
  record its date and SHA-256, and use only that copy.
- The loader prints and returns 2019-2022 only, until Gate 3. It refuses later dates otherwise.
- **Already seen:** only column names, provinces, fuels and dates of this file. Ember's national
  series and some 2025-2026 figures for single plants were seen earlier (2.3, 2.8).

### Split
Develop 2019-2022. Lock 2023Q1 to 2026Q3, scored once. Year-on-year for 2023 uses 2022.

### Gate 1: plumes, blind
- Candidates: all 36 tracker plants of 1 GW or more with at least 0.5 km2 of water within 2 km
  (23 Jiangsu, 13 Zhejiang). Same 12-scene choice, fixed water area and numeric rule as
  the amended Gate A. The rule is not amended again.
- **Shared plumes are allowed** if every coal plant sharing the water is in the same
  province. Overlapping patches are one site, with capacities added.
- By eye, drop a site only if the patch is a whole-shore strip, another kind of factory's
  outflow, or not water. Record each reason. The user checks the images before Gate 2.
- **A province continues with at least 5 sites holding at least 25% of its tracked coal capacity.**
  If neither does, stop. If one does, continue with that one and say so.

### Estimate
- Outlines by the 2.8 rule, from Landsat only, committed before any other use.
- Landsat 8/9 by day for every site. ECOSTRESS by night only at sites passing the 2.8 night
  check on 2019-2022. Same dT, 80% cloud rule, and one observation per site per pass.
- Each pass becomes a z-score against that site and sensor's own 2019-2022 mean and spread.
  At least 8 passes in 2019-2022 are needed, or that site and sensor is left out.
- Site-quarter = mean z-score, at least 2 passes. Province-quarter = average over sites weighted
  by tracked capacity, needing at least 4 sites holding half the province's site weight.
- New units need no new series: they are part of the province's total too.
- Placebo: the same calculation on each site's placebo water.

### Amendment 1 (2026-12-19, user's request, written before any plan B download)
Replaces the matching parts above. The only one allowed before Gate 1 is scored. **Not fully
blind:** Ligang, Ninghai and Lanxi were in the 2.2 sample and Binhai in Gate A, so four of 36
candidates had been seen. The river rule was tried on five Gate A windows outside plan B.

**Each plant's water type is set beforehand** in `thermal_validation/plan_b.py`, with no second try under
another type:

| Type | Plants |
|---|---|
| River | Yangtze above Jiangyin (Nanre, Jinling, Datang Nanjing, Jurong, Zhenjiang, Yangzhou, Jianbi, Taizhou); Lanxi |
| Tidal river | Yangtze from Ligang down (Ligang, Sulong, Jingjiang, Shazhou, Nantong, Changshu 1 and 2, three Taicang plants); Chenjiagang, Sheyanggang, Wenzhou, Taizhou-1 |
| Open water | all others: sea, Hangzhou Bay, and Xutang inland |

**1. River rule, instead of area.** Strip = innermost 150 m of usable water along the plant's own
bank (already 90 m from land), averaged every 100 m along the river. River lines and bridges
come from OpenStreetMap; water within 150 m of a bridge is masked.
- Plume: a run starting within 2 km of the plant and going downstream, at least 1.0 C warmer than the
  same bank 1-4 km upstream, with gaps of at most 200 m. **Minimum 600 m**, six thermal pixels.
- Tidal river: the run may go both ways, judged against the same bank 2-5 km away on both sides.
- Dry-season tides can reverse the Yangtze as far up as Zhenjiang, so "upstream" can carry some
  plume there. That makes the rule stricter, not looser.
- Tried on old windows: Waigaoqiao (2 km) and Changsha (600 m) keep their strips; Changde and Wujing
  have none. **Wuhu still fails**: its strip is 100-300 m. Wuhu's bank also has a 900 m warm
  stretch far from the plant, so this rule can be fooled and the eye check matters.

**2. Tides.** On tidal rivers and open water the target sits around the outfall on both sides:
all usable water within 400 m of the hottest point (tidal river: 400 m of bank each way). A
river target is the first 1.5 km of the run. On tidal sites a date shows the plume if the
target's 90th percentile is 1.0 C or more above the background median and also 1.0 C or
more above the placebo's 90th percentile, so either side can be the warm one.
- Open water must still show a 0.1 km2 patch in the average. A plume that changes sides is
  diluted there, so some real ones may be missed.
- This date check is looser than Gate A's: on old images Caojing goes from fail to pass. The
  2.8 plant test stays stopped.

**3. Background from the same water body.** Bodies are split where the channel is narrower than
about 360 m. Anomalies, background and placebo all use the target's own body. On rivers the
background is the same-bank reference strip; its farthest third is the placebo.

**4. Steam and heat.** Public sources show industrial steam supply at 15 of 36 plants (FINDINGS.md 6);
the rest are "not found", not "no". Industrial steam is year-round and growing: it cuts waste
heat per MWh, which would make estimates drift low. Not corrected, reported as a limit.
- Home heating is only known in Xuzhou. **Term, fixed now:** for Xutang, Chenjiagang, Binhai and
  Sheyanggang, z-scores use separate means inside and outside November 21 - March 10 (Xuzhou's
  legal season), each needing 4 passes in 2019-2022; otherwise one mean. It mostly cancels
  in year-on-year changes, so it matters mainly for levels and months.

**5. Live forecast, 2026Q4.** Ember's file dated November 3 ended in September; November data was out by
December 18, days after the national release. The national December release is expected
about January 18-20, 2027 (calendar not yet posted), so Ember should follow between about
January 20 and February 3.
- **Freeze and push both provinces' 2026Q4 year-on-year estimates by January 10, 2027**, with the scene
  list. Passes arriving later are not added. It needs Gate 2 passed and the method frozen by
  then, and the USGS login (2.11) for late December.
- Score against the first Ember file that contains December. Benchmark: each province's 2026Q3 growth.
  Two numbers prove little: it is reported separately and can't change Gate 3.

### Amendment 2 (2026-12-19, user's request): Zhejiang alone, rules for the locked test
Jiangsu stopped at Gate 1. Written before the night check and before any Ember value is opened.
Where this differs from Gates 2-3 below, this wins. Sites: Beilun, Yueqing, Yuhuan, Ninghai,
Wushashan, Liuheng.

**1. Verdict on the 15 locked quarters.** r = correlation of year-on-year changes. The mark rises from
0.40 to 0.50, the level 15 points need to beat chance.

| Verdict | Rule |
|---|---|
| **Pass** | all of: r >= 0.50; 95% interval above 0; r above placebo; lower error than national fossil growth alone; at least 12 usable quarters |
| **Fail** | r < 0.20, or r no higher than placebo |
| **Undecided** | everything else |

- Fail is checked first. Interval: resample blocks of 4 quarters, 2,000 times, seed 0.
- What to expect, if quarters were independent (they aren't quite, so reality is worse):

| True correlation | Chance r >= 0.50 | Chance r < 0.20 |
|---|---|---|
| 0 (nothing there) | 3% | 76% |
| 0.5 (like the US lakes) | 50% | 11% |
| 0.6 | 69% | 4% |
| 0.8 | 97% | under 1% |

- So even a real signal of US strength has at most an even chance of passing. Undecided means
  undecided: no rescoring and no softer marks. Later quarters would need a new written test.
- Gate 2 keeps its 0.40 mark (up to 12 quarters): it decides whether to go on, not whether it works.

**2. Beilun** stays in the main index. Pre-registered secondary S1: the same index without Beilun.

**3. Plants that started selling steam.** Dates from public reports:

| Plant | Steam began | Treatment |
|---|---|---|
| Yuhuan | August 2020 (year inferred from the article's sequence) | 2020Q3 |
| Wushashan | August 2022 | 2022Q3 |
| Liuheng | about January 2023 (a small network; year inferred) | 2023Q1 |
| Beilun, Ninghai | 2009 and 2016 | none. Ninghai ordered a second steam link in late 2024; no start date found |
| Yueqing | network due October 2018; start not confirmed | none |

- **Decided: the main index has no correction.** Wushashan's 438,000 tonnes a year is about 40 MW of
  heat, roughly 1-3% of what the plant puts in the sea, well below the noise of one quarter.
- Pre-registered secondary S2, the step term: in year-on-year changes a step matters only where the
  start falls between the two quarters, so S2 drops that plant's changes for the start quarter and
  the next four.

**4. Weights: capacity online in each quarter**, averaged over its days. Tracker capacity, plus:

| Plant | GW before | New units |
|---|---|---|
| Beilun | 5.10 | +1.0 on 2025-07-06, +1.0 on 2025-11-03 (old units 1 and 2 assumed still open) |
| Yueqing | 2.52 | +1.0 on 2023-04-27, +1.0 on 2023-06-13 |
| Liuheng | 2.00 | +1.0 on 2024-07-11 (reported July 12), +1.0 on 2024-11-18 |
| Yuhuan, Ninghai, Wushashan | 4.20, 4.40, 2.40 | none found |

- **Year-on-year index:** for each plant measured in both quarters, the change in its mean z-score;
  then the average weighted by its mean capacity over the two. Comparing a plant only with itself
  stops a change of weights from looking like a change in output. At least 4 plants holding half
  the capacity. Levels use each quarter's own weights.
- All 6 GW of new units fall inside the locked period. They may discharge outside an
  outline drawn from 2019-2022 images; outlines don't change, so this is a known risk.

**Details fixed here**
- Ember growth = log change in fossil generation per hour against the same quarter a year earlier.
- "National fossil growth alone": growth fitted on national fossil growth, 2020Q1-2022Q4, against the same
  with the index added. Error = root mean square over the usable locked quarters.
- Night check: usable nights as in 2.8, but a night shows the plume by amendment 1's tidal rule,
  because targets now sit on both sides of the outfall.
- S1 and S2 are reported beside the main result and can't change the verdict.

### Amendment 3 (2026-12-19, approved by the user): one clear pass is enough
- A site-quarter now needs **1 usable pass, not 2**. Nothing else changes: still at least 4 sites holding
  half the capacity, in both quarters compared.
- Chosen after seeing image counts (1 of 12 development quarters usable at 2 passes, 10 at 1),
  before any Ember value was opened. Cost: each site's quarter is noisier.
- Night data is out at all six sites (FINDINGS.md 6), so the index is Landsat by day.

### Gate 2: development, 2019-2022
- Continue if the pooled correlation of year-on-year changes is at least 0.40 and above placebo
  (up to 12 quarters per province), and at least 75% of province-quarters are usable.
- Allowed choices here: none, apart from fitting the weights for mark 2 below. Then freeze
  and push code, outlines, site list and the file's SHA-256.

### Gate 3: locked test, once
1. **Main:** pooled within-province correlation of year-on-year changes >= 0.40, 95% interval
   above 0 (resampling quarters, both provinces together), above placebo, and positive in
   each province.
2. **Adds information:** lower out-of-sample error than national fossil growth alone in the same
   quarter, with weights fitted on 2019-2022. Two provinces can follow the country without
   the satellite knowing anything local.
3. Report only: levels, monthly (January and February joined), coal, each sensor, each
   province, dropped quarters.

"Works" needs 1 and 2. With one province, the same marks apply to it alone.

### Limits stated up front
- 15 locked quarters, with two provinces sharing weather and demand: only a strong signal
  will pass, and a miss may mean "undecided".
- Gas plants, small plants and plants without plumes are in the total but not in the estimate.
  Plumes were seen at about half of earlier candidates.
- The night signal was weak at Qingdao and Binhai, so this may be mostly a daytime test.
- Tracker capacity is an undated snapshot, so weights are approximate.

**Downloads, not yet approved:** Gate 1 about 0.9 GB. Later gates about 2 GB more, keeping only
the thermal and cloud layers.

## 2.11 USGS login for late-December Landsat

1. At https://ers.cr.usgs.gov choose **Create New Account** and fill in the forms (they ask for
   address, phone and how you use the data).
2. Click the link in the confirmation email and enter the username to activate it.
3. Sign in, open the profile, choose **Request Access**, then **M2M API**, and answer the
   questions. Review takes "24 to 48 business hours", so apply before the holidays.
4. Create an **application token** in the profile. The old password login was due to be
   retired in February 2025, so scripts need the token.
5. Add `USGS_USERNAME` and `USGS_TOKEN` to `.env`. Never paste them in chat.
6. Test on November scenes before January.

- USGS data portals are down Monday 2026-12-21, about 7:00 AM to 2:00 PM Central.
- A passkey is optional. Not confirmed: the exact token menu, and whether step 3 is needed
  for manual downloads through EarthExplorer, which is the fallback if approval is late.

## 2.12 Saudi crude burn. PROPOSAL, not approved, nothing downloaded
**Question:** do plumes at Saudi Red Sea oil plants add to what season, temperature and last month's figure
already say about monthly crude burn? Scoping: `FINDINGS.md` 7.

| Gate | Work | Continue only if |
|---|---|---|
| 0. Paper, free | Settle fuel, cooling and unit dates per site from GEM (the user fills in its form) and project documents; estimate what share of crude is burned on the coast | at least 4 once-through sites of 1 GW or more burn mainly **crude**, and they hold at least 40% of crude-burning capacity |
| 1. Plumes, about 0.2 GB | 12 clear Landsat scenes a site, 2019-2022; same blind rule and drawing method as 2.8 | at least 4 sites show a plume |
| 2. Development, about 0.5 GB | All Landsat and ECOSTRESS 2019-2022 (48 months); outlines frozen first | the index correlates at least 0.35 with the benchmark's misses, beats placebo, and 75% of months are usable |
| 3. Locked, once | 2023-01 to 2025-12 (36 months) | see marks |
| 4. Market | Brent on release days; rules written only after Gate 3 passes | - |

- **Benchmark:** season + temperature + JODI values already published, fitted on earlier months only.
  Two versions: at month end (value 2 months back) and the eve of release (last month's value). The main
  test is month end, where a satellite has about a 7-week lead.
- **Gate 3 marks:** pass = the index cuts the benchmark's error by at least 10%, its correlation with the misses has
  a 95% interval above 0 (blocks of 3 months), and it beats placebo. Fail = no error cut, or placebo does as
  well. Otherwise undecided. 36 months give an 80% chance of detecting a true correlation of about 0.45.
- **Main target:** crude direct use. Secondary, can't rescue it: crude plus fuel oil demand.
- **2026 is left out of the main test** (war, fuel switching, some values already seen) and reported separately.
- **Conversions:** a site leaves the index from the month its gas conversion starts; dates fixed at Gate 0.
- **Desalination:** steam sent to water plants changes the plume without changing fuel burn. Flag those sites and
  report the index without them.
- **Limits:** today's JODI file holds revised values, so the test isn't what a reader would have known
  on the day. Inland crude plants are invisible.
- **Free now:** save JODI's file on each release date from December 21, 2026 to build first-release history.

## 2.13 Data center switch-on. CLOSED 2026-12-22 after Gate 1 failed (`FINDINGS.md` 8)
**Question:** can free satellite heat data tell when a large US data center starts running, and how fast it ramps?
Paper research only. Sites: `config/datacenters.csv` (63 campuses from Epoch AI, CC BY 4.0). DC03, DC52 and the
Goodyear warehouse were used for the Gate 0 sanity check and are out of any test.

**Gate 0 says the plain version of this won't work.** Neither the day nor the night signal showed operation at a
site running since 2023, and a finished but unpowered building shifted as much as the running one. So Gate 1 below
asks first whether *any* site shows heat, before any timing test.

### Truth: what "go-live" means and how wrong it can be
| Grade | Source | Likely error |
|---|---|---|
| A, reported | operator, utility or regulator names a date of first workload or energization (7 of 63) | weeks; announcements can trail energization by 1-3 months (Fairwater WI: equipment online in April, announced June 23; Epoch says May 15) |
| B, seen | Epoch saw operation in optical or drone images: vapor plumes, turning fans (3 of 63) | about 1 month, but only an upper bound: it was already running |
| C, estimated | Epoch's rule of thumb, e.g. roof complete + 5 months (53 of 63) | Epoch's own figure: 80% within 6 months |
- **Heat starts before go-live.** Commissioning runs load banks at full power for weeks. The true heat event is a window from
  first energization to go-live, not a date.
- Campuses come up a building at a time: the event list is per building (`events` column), not per campus.
- **Circularity:** grade B uses images. Optical imagery isn't thermal, but plumes and fans are the same physics, so B
  dates count as truth only in a secondary run.
- Grade C dates can't test timing, only "before vs. well after". Main timing test: grade A only.

### Signal and background (proposed)
- **Night first** (ECOSTRESS, 70 m): no sun on roofs. Landsat by day (100 m TIRS) is secondary; Gate 0 showed roofs
  and cleared land dominate it.
- Target: Epoch cooling outlines (towers, chillers) and the 30 m pixels touching them. Report pixel counts; a site needs
  at least 10 ECOSTRESS pixels in its target (Muskogee's cooling yard is 1).
- dT = mean target minus median background (not the 90th percentile, which reads about +0.6 to +0.9 K over a bare
  field at night; see Gate 0). Background: 250-1000 m ring, same land cover, away from every outlined feature,
  other data centers, power plants and roads with heavy traffic.
- One observation per site per orbit or Landsat pass; 80% clear target and background; report off-swath separately
  from cloud (ECOSTRESS catalog hits include orbits that missed the site).

### Season baseline
- The baseline is the **built but unpowered** phase (roof complete to first energization), not bare land: building
  alone can move night dT as much as running: +0.3 K at the unpowered Muskogee shell, the same as at running Goodyear.
  Bare-land years are a second baseline.
- Season model: day of year, background temperature, hour of night; fitted on baseline passes only, applied unchanged after.
- Gas turbines: score sites with on-site or adjacent gas (11 of 63) as a separate group; mask the turbine block
  out of the target and also report it as its own signal.

### Placebos
- Space: for each site, the largest OpenStreetMap warehouse 3-15 km away, built before the site's construction, same scenes.
- Time: the same test at fake go-live dates 12 and 24 months before the real one (baseline only). Gives the false alarm rate.
- Unpowered: sites in their built-but-unpowered window are negatives.

### Gates (each must pass before the next download)
1. **Any heat at all? (development, 2018-07 to 2026-11, half the operational campuses, drawn at random)**
   Night dT of the running phase vs. built-unpowered phase, season-adjusted, within site. Continue only if
   the median AUC is at least 0.70, at least a third of sites pass 0.75, and both beat the warehouse placebo.
2. **Timing on history (the other half, scored once).** Change-point on season-adjusted night dT; the estimate is the
   first date after which a 60-day rolling mean stays above the baseline 90th percentile. Pass: for grade A events,
   at least 60% within 90 days of the reported date; fake dates flag at most 20%.
3. **Ramp.** Within site, Spearman of adjusted dT with Epoch's operational IT MW at the pass date, sites with at
   least 2 building steps. Pass: median at least 0.40, interval above 0, warehouse placebo near 0. Epoch MW is itself
   estimated, so this can show at best "more buildings, more heat".
4. **Live test (locked before any of these switch on).** The 15 campuses under construction (2027-2028 events).
   Freeze the rule; one prediction per building of "running by date X"; score after the reported dates appear.

### Limits stated up front
- Evaporative cooling (towers) dumps heat as vapor, which hid heat at wet-cooled power plants (`FINDINGS.md` 3). Most
  of these campuses don't say which they use (34 of 63 not stated).
- Old halls, bitcoin mines and factories on or next to 15 sites were already hot before the AI buildings.
- Dense clusters (Northern Virginia, New Albany, Phoenix West Valley) leave no clean background.
- Epoch dates for 53 of 63 sites are Epoch's own estimates, so a failure may be the answer key's fault.

### Gate 1, LOCKED 2026-12-22 before any image of these sites was downloaded (user approved; replaces the Gate 1 sketch above)
**Question:** does any running campus show night heat at all? Code: `thermal_validation/dc_gate1.py` (`select`, `fetch`, `score`).
- **Sites:** half of the 47 running campuses (DC03 out), rounded up: 24. Only campuses with first power by 2026-06-01
  (so there is running time after the guard). Order, at the user's request: on-site or nearby gas now (New Albany,
  Colossus 1, Abilene, Colossus 2), then by planned MW. List: `config/dc_gate1_sites.csv`. The other 23 are held back.
- **Placebo per site:** the largest OpenStreetMap building tagged warehouse, industrial, commercial, retail or
  manufacture, 3-15 km away, at least 2 ha, not a data center, at least 1.5 km from any campus outline. Chosen from
  tags only (`config/dc_gate1_placebos.geojson`). Its build date wasn't checked.
- **Data:** ECOSTRESS L2T LSTE v002, 2018-07-01 to 2026-11-30, night (sun below horizon), location flag Best or Good,
  newest build; one observation per orbit (the tile covering most clear target and background).
- **Measurement:** target = Epoch building and cooling outlines; background = 250-1000 m from the target, more than 60 m
  from any campus outline (and from the placebo itself). Kept if target and background are each at least 80% imaged
  and 80% clear. **dT = mean target minus median background.** A target needs at least 10 ECOSTRESS pixels.
- **Phases:** pre-operation = before first power minus 60 days; running = from first power plus 90 days. Each needs at
  least 8 usable passes. First power = Epoch's campus date (`date_kind` says how good it is).
- **Season adjustment:** fitted on pre-operation passes only: day of year (sine, cosine), background temperature, and
  local solar hour (sine, cosine) if at least 30 passes; with under 15, subtract the pre-operation median instead.
- **Per target:** AUC of adjusted dT, running vs. pre-operation; bootstrap 95% interval (1,000); one-sided permutation
  p (2,000; seed 0). Also reported, not counted: AUC against the last pre-operation year only, and a separate
  "generators" target at sites with Epoch generator outlines.
- **Gate passes if all hold:** at least 6 scored sites; median site AUC >= 0.70; at least a third of sites >= 0.75;
  median site AUC above the median placebo AUC; more sites than placebos at >= 0.75.
- **A site "shows heat"** if AUC >= 0.75, p < 0.05 divided by the number of scored sites, and its placebo's AUC is under 0.60.
- **Outcomes:** gate passes: write the Gate 2 rules. Gate fails and no site shows heat: **close the track** in
  `FINDINGS.md`. Gate fails but a site shows heat: stop and report those sites to the user.
- Scored once; `score` refuses to run again. Known bias: pre-operation includes construction, which raised night dT
  at Muskogee, so this test leans toward finding heat.
- **Scored 2026-12-22: gate FAILS** (median AUC 0.56; 2 of 24 sites at >= 0.75). Two sites show heat (Canton,
  Colossus 1), so the track stops for the user's decision, as written. Correction found after scoring: the bias note
  above is backwards. Warm construction ground raises the pre-operation baseline, which works against finding heat.
- **Closed 2026-12-22 (user):** 2 hits in 24 is not a usable tracker. Gates 2-4 will not run.
