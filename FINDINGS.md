# Findings

## 8. Data center switch-on: Gate 0 scoping and Gate 1 (2026-12-22)
**TRACK CLOSED 2026-12-22 (user's decision).** Gate 1 failed, and 2 heat signals in 24 campuses, one of them a
converted factory with gas turbines parked around it, is not a usable tracker. No further gates.

**On a first look, no heat from operation shows up.** At a campus running since 2023 (Goodyear, AZ), neither Landsat
by day nor ECOSTRESS at night shows operation. A finished but unpowered building (Muskogee, OK) shifted night
temperature as much as the running one. Coverage is fine; the signal is the problem. Proposal: `PLAN.md` 2.13.
Nothing was scored. Paper research only.

### 1. Sites (`config/datacenters.csv`, outlines in `config/datacenter_outlines.geojson`)
- Source: Epoch AI, "AI data centers" (CC BY 4.0), saved 2026-12-21, hashes in `config/epoch_sha256.txt`. It gives
  building, cooling, substation and generator outlines, plus a dated timeline per site. Rule fixed before counting
  scenes: US, planned power of at least 100 MW, entries less than 1.5 km apart merged into one campus.
- **63 campuses**, 3 over the asked-for 30-60. Raising the cut to 125 MW would leave 59. 48 are running (by Epoch's
  dates), 15 under construction, with first power due 2026-12 to 2028.
- First power by year: 2021: 1, 2023: 4, 2024: 12, 2025: 14, 2026: 21, 2027: 6, 2028: 5.
- **Gas at or next to the site (11):** on-site now at Colossus 1, Stargate Abilene and New Albany (Meta's Socrates
  plants); planned at Bowling Green, Goodnight, Shackelford and Stargate New Mexico (fuel cells since 2026); adjacent
  or nearby at Colossus 2 (Southaven), Hyperion and Eagle Mountain (both planned), and Abernathy (an existing gas
  plant). Checked by hand with a source each (`gas_source` column).
- **Old heat on site (15):** bitcoin mines (Lake Mariner, Denton, Helios, Barber Lake), factories (Colossus 1,
  Lordstown), warehouse retrofits, older halls. Epoch tracks only the new AI buildings, so older running halls at
  The Dalles, Council Bluffs, Los Lunas or Eagle Mountain are not outlined.
- Cooling type is stated in Epoch's notes for only 29 of 63.

### 2. How good are the dates?
| Grade | Sites | What it is |
|---|---|---|
| Reported | 7 | company, utility or regulator date with a link |
| Seen | 3 | Epoch saw vapor plumes or turning fans in images |
| Estimated | 53 | Epoch's rule of thumb, e.g. "roof complete + 5 months"; Epoch says 80% within 6 months |
- Reports disagree by 1-3 months even for the best-known sites: Fairwater WI (equipment on in April 2026, Epoch May 15,
  announced June 23); Stargate Abilene (Sept 26 vs. Sept 30 vs. "October").
- A timing test is possible only on the 7 reported dates, plus new events after the rules are locked.

### 3. Scenes (catalogs only; `dc_coverage`)
| Per site, median | Landsat 8/9, scene cloud under 20% | ECOSTRESS nights, catalog hits |
|---|---|---|
| Per year | 16 (13 before 2022, 24 since Landsat 9) | 86 (2019-2025) |
| Year before first power (running sites) | 22 | 55 with a Best or Good location flag |
| Lowest site | 6.6 a year (Columbus and New Albany, OH) | 63 |
- **ECOSTRESS catalog hits overstate a lot.** A hit means the site's tile was touched, not the site itself. At the three
  sanity sites only 11-46% of night hits imaged the site with both target and background 80% clear: about 7 a year at
  Goodyear, 9 at the warehouse, 21 at Muskogee.
- Real cloud (NASA flag) was about 5% of imaged pixels at Goodyear; most losses there were off-swath.
- The 15 sites under construction get 7.6-31.8 clear Landsat passes a year (median 17), enough for a baseline.

### 4. Sanity check: 3 sites, all now out of any test (`dc_sanity`)
Picked before opening any image: Microsoft Goodyear + Stream Phoenix (running since 2023, Epoch estimate);
CoreWeave Muskogee (shell finished June 2026, not running); the largest OpenStreetMap warehouse 3-10 km from Goodyear
(8.9 ha, 3.3 km). Target = building + cooling outlines; background 250-1000 m; dT = 90th percentile minus median.

| Site, phase | Landsat day dT (passes) | ECOSTRESS night dT (passes) |
|---|---|---|
| Goodyear, before construction | -0.09 (45) | 0.84 (25) |
| Goodyear, construction | 1.40 (47) | 0.91 (13) |
| Goodyear, running | -0.05 (119) | 1.12 (26) |
| Muskogee, before construction | 1.65 (168) | 0.60 (133) |
| Muskogee, construction | 1.57 (53) | 0.40 (32) |
| Muskogee, built, not running | 0.89 (16) | 0.91 (13) |
| Warehouse, 2019-2026 | -2.51 (161) | 0.04 (78) |

- **Running vs. before construction, Goodyear:** night AUC 0.58 (+0.28 K); day 0.45 (+0.04 K).
- **Not running vs. before construction, Muskogee:** night AUC 0.64 (+0.31 K). So building alone matches the running
  site's shift.
- By day the roofs are bright and look like the ground; construction (bare soil) is the warmest phase.
- The statistic reads +0.6 to +0.9 K over bare fields at night, because the 90th percentile of a small target sits
  above a background median by chance. Use a mean.
- **Variant tried after seeing the above:** target = cooling outlines only. Goodyear night AUC 0.47 (+0.01 K); day 2.75 K
  *cooler* (shaded equipment on concrete replacing desert). Muskogee's cooling yard is 1 ECOSTRESS pixel, too small.
- Limits: one running site, an estimated go-live date, 26 running night passes. It doesn't prove there's no signal,
  but it gives no reason to expect a strong one.

### Gate 1: night heat at 24 running campuses (scored once, 2026-12-22)
**Gate fails; two sites show heat, so the track stops for the user's decision rather than closing.** Rules and sites
locked in `1dcbee7` before download (`PLAN.md` 2.13, Gate 1). ECOSTRESS nights, 2018-07 to 2026-11.

| Mark | Needed | Result |
|---|---|---|
| Median site AUC (running vs. pre-operation, season-adjusted) | >= 0.70 | **0.56** FAIL |
| Sites at >= 0.75 | at least a third (8) | **2** FAIL |
| Above placebo median | yes | 0.56 vs. 0.43, yes |
| More sites than placebos at >= 0.75 | yes | 2 vs. 0, yes |

| Site | AUC (95% interval) | Shift | Running passes | Placebo AUC | Date grade |
|---|---|---|---|---|---|
| **Amazon Madison Mega Site (Canton, MS)** | 0.80 (0.67-0.91) | +0.71 K | 20 | 0.48 | estimated |
| **Colossus 1 (Memphis)** | 0.76 (0.66-0.86) | +0.75 K | 30 | 0.43 | reported |
| Google Columbus | 0.68 (0.59-0.77) | +0.31 K | 59 | 0.58 | estimated |
| Fairwater Wisconsin | 0.68 (0.47-0.85) | +0.30 K | 13 | 0.34 | reported |
| New Carlisle (Project Rainier) | 0.65 (0.52-0.77) | +0.14 K | 22 | 0.54 | estimated |
| 14 more | 0.46-0.64 | | | | |
| Stargate Abilene | 0.36 (0.22-0.52) | -0.32 K | 27 | too small | reported |
| Papillion, QTS Richmond | 0.33 | -0.26 to -0.27 K | 55-99 | 0.51, 0.33 | seen |

- **The two hits** pass the locked per-site rule (AUC >= 0.75, permutation p < 0.002, placebo under 0.60). Both are
  also >= 0.72 against the last pre-operation year alone, so construction alone doesn't explain them.
  - Colossus 1 is a closed Electrolux factory refitted in 2024, with gas turbines parked around it. A cold empty
    building turned into the densest GPU hall in the set, so it is the easiest case there is. The turbines can't be
    separated from the building: their outline is under 10 pixels.
  - Canton: date estimated by Epoch (roofs + 5 months), 20 running passes.
- **Five sites run cooler after start-up** (AUC under 0.40), including Abilene, Papillion and Richmond. Pre-operation
  includes construction, and disturbed ground is warm at night, so the test likely understates heat. `PLAN.md` said
  the bias leaned toward finding heat; that was backwards.
- Gas sites: on-site turbines didn't help as a group (New Albany 0.58, Colossus 2 0.46, Abilene 0.36). Generator
  outlines alone: New Albany 0.68, Colossus 2 0.60.
- Passes: 4,607 usable, 3,064 dropped for cloud, 3,960 not imaged (off-swath). 2-6 crops failed to download at 11 sites.
- Placebos scored at 17 sites: 5 were under 10 pixels and 2 sites had none.
- Caveats: placebos were picked from map tags; Storey County's is the Tesla Gigafactory, and Bristow and NVA02 share
  a shopping mall. Pre-operation and running windows differ in years, so slow climate or land-use drift isn't removed.

**Reading:** free night thermal data does not, in general, show a large data center switching on. It did at two
sites, one of them an unusual retrofit. The track is closed (see the top of this section).
Reproduce: `dc_gate1 fetch`, then `score` (refuses a second run).
Output: `data/datacenters/gate1/results.csv`, `score_output.txt`.

### Verdict
Not worth a scored test as proposed. If continued, Gate 1 (`PLAN.md` 2.13) asks only "does any campus show night
heat against its own unpowered phase?", on half the running sites, before any timing or ramp test.
Reproduce: `dc_sites`, `dc_coverage`, `dc_sanity`. Epoch's dates and outlines are their estimates; cite "Epoch AI, 'AI data centers'".

## 7. Saudi crude burn: scoping (2026-12-19, metadata and web only)
**Feasible on images, weak on the link.** Skies are clear and the answer key is free, but a plume
shows output, not fuel; much crude is burned inland; and season plus last month's figure already
explain most of crude burn. No satellite images were downloaded. Proposal: `PLAN.md` 2.12.

**Opened:** Saudi JODI crude direct use and fuel oil demand, 2009-2022 only (KAPSARC copy).
**Already seen by accident:** news summaries quoted direct burn for February-May and August 2026, May 2025 and
summer 2025 averages. Those months can't be called unseen.

### 1. Answer key (JODI)
- Crude: primary table, flow `DIRECUSE`, product `CRUDEOIL`. Monthly, free, no gaps in 2009-2022; zero or
  empty before 2009. "Direct use" isn't only power. All 2009-2022 months are coded "not assessed".
- Fuel oil: secondary table, `RESFUEL`, `TOTDEMO`. Same span, but it is all demand, including ships and
  industry. No flow isolates power plants.
- **Lag:** month M appears about the 20th of M+2, noon London. Next: Monday, December 21, 2026 (October data).
- **First releases:** JODI overwrites its files and no archive was found. The Wayback Machine has 2014-2015
  files, then per-year files only from October 2026. Monthly news reports quote the headline first figure, so a
  partial history could be typed by hand. Otherwise, save our own copy from December 21 on. Revision size: unknown.

### 2. Plants (coastal, 1 GW or more)
| Site | About GW | Fuel reported | Desalination on site | Cooling |
|---|---|---|---|---|
| Shoaiba | 5.6 + 1.4 at the water plants | crude; heavy fuel oil as backup | yes, large | once-through, confirmed |
| Rabigh (several plants) | 6-9 | oil steam, plus a 2.1 GW gas unit; 2.8 GW nearing gas conversion | yes | likely |
| Jeddah South | 2.6-2.9 | crude (GEM) or fuel oil (trade reports) | no, not found | likely |
| Shuqaiq (steam + IWPP) | 2.6 + 0.85 | IWPP heavy crude; steam plant oil, type disputed | yes | likely |
| Yanbu 3 + Yanbu 2 | 2.5-3.1 + 0.8 | oil; one list says gas | yes | Yanbu 3 open seawater, confirmed |
| Yanbu 1 | 1.2 | oil | yes | likely |
| Jazan IGCC | 3.6-3.8 | refinery residue, not crude | no, not found | unknown |
| Ghazlan, Qurayyah, Jubail, Ras Al-Khair | 2.4-10 each site | mainly gas | Jubail, Ras Al-Khair | unknown |

- So 5-6 oil sites, all on the Red Sea; the Gulf sites are gas and would serve only as controls.
- **Inland crude burners no plume can show:** Riyadh 9, 10 and 11 and Qassim, about 10 GW listed as oil.
- GEM's tracker needs its download form, so it wasn't used. Sources: OpenStreetMap, WRI's 2018-era database,
  EIA, trade press. Capacities and fuels conflict between them.
- **Fuel switching is the biggest threat.** The 22.3 GW oil-to-gas program converted 20 of Riyadh 10's
  40 turbines in 2025; Rabigh 2 is nearly done; Jeddah South and Shuqaiq orders came in July 2026. The
  regional war from February 28, 2026 also pushed plants between crude, fuel oil and gas.

### 3. Images (scene cloud under 20%; Landsat by day)
| Site | Clear passes a month, 2019-2021 | Same, 2022 to 2026-09 | ECOSTRESS nights a month, 2019-22 / 2023-26 |
|---|---|---|---|
| Shoaiba | 3.2 | 5.3 | 2.5 / 3.5 |
| Rabigh | 1.7 | 3.1 | 3.4 / 4.1 |
| Jeddah South | 1.7 | 2.8 | 2.8 / 3.6 |
| Shuqaiq | 2.8 | 5.2 | 1.9 / 3.5 |
| Yanbu (both) | 1.6-1.7 | 3.3-3.4 | 2.8 / 3.6 |
| Jazan | 1.5 | 2.8 | 2.0 / 3.6 |

- Months with no clear pass: 0-8% before 2022, 0-2% after. Far better than Zhejiang.
- ECOSTRESS counts are before any cloud or location check; in Zhejiang only a small share survived.

### 4. What the satellite must beat (crude, thousand barrels a day)
Each month forecast using earlier months only. Own calculation; temperature is NASA POWER, five cities, base 22 C.
No published regression was found.

| Model | R2 2014-2022 | Typical miss | R2 2019-2022 | Typical miss |
|---|---|---|---|---|
| Cooling degree days | 0.65 | 98 | 0.48 | 98 |
| Month of year | 0.66 | 97 | 0.54 | 92 |
| Season + temperature + value 2 months back | 0.71 | 89 | 0.61 | 85 |
| **Same, with last month's value (eve of release)** | **0.79** | **75** | **0.73** | **70** |

- Temperature explains 75% in sample, but mostly the seasons: year-on-year changes in temperature explain only 13%
  of year-on-year changes in crude burn. So there is something left to measure.
- With the season removed, crude and fuel oil move oppositely (-0.37): plants swap one for the other.
  A plume looks the same either way. Temperature explains 7% of fuel oil demand.

### 5. Market link
- EIA Brent spot (`RBRTE`) is free and daily, updated about weekly. JODI lands at noon London, within the trading day.
- No study was found isolating Brent's reaction to JODI. A 70 thousand barrel surprise is under 0.1% of world
  demand, and the release also carries Saudi exports and output, which matter more. Expect no detectable effect:
  45 releases can only show a correlation of about 0.4 or more.
- Reproduce: `saudi_benchmark`, `saudi_coverage`.

### Verdict
Worth a free paper check (Gate 0), not yet worth images.

## 6. China plant test (2.8)

### Gate 0: US rehearsal, Landsat day + ECOSTRESS night by quarter (EXPLORATORY, 2026-12-19)
**Passed, narrowly on year-on-year change.** 105 plant-quarters, 77 year-on-year pairs.

| | Median passes | Level (mark 0.64) | Year on year (mark 0.51) |
|---|---|---|---|
| **Combined** | 13 | **0.69** (0.45-0.82) | **0.53** (0.21-0.70) |
| Landsat alone | 6 | 0.64 | 0.51 |
| ECOSTRESS night alone | 7 | 0.47 | 0.22 |
| Placebo water, combined | | 0.14 | 0.03 |

- The gain over Landsat alone is small and uncertain: level -0.10 to 0.18, year on year
  -0.22 to 0.18. ECOSTRESS mainly helps by filling quarters with few Landsat passes.
- Rules fixed before running. Reproduce: `python -m thermal_validation.gate0`.

### Gate A: plumes at the 10 named candidates, 2019-2022 Landsat (2026-12-19)
**First run (superseded by the amended rerun below). Likely stop: 5 pass the numeric rule, but by eye only 2 are clear and unshared, plus 1
doubtful. The plan needs 4.** Awaiting the user's check of the images. No generation data
opened. 120 scenes, none failed.

| Candidate | Rule | Patch km2 | Warm on | By eye |
|---|---|---|---|---|
| Laizhou | pass | 3.73 | 9 of 10 | **Clear**: hot core at the outfall |
| Qingdao | pass | 1.52 | 9 of 9 | **Clear**: hot core at the outfall |
| Caojing | pass | 0.79 | 5 of 7 | **Doubtful**: much of the shore is warm too; on 2020-12-22 the heat was east of the jetty, outside the patch |
| Waigaoqiao | pass | 1.66 | 9 of 9 | Clear plume, but Shanghai Electric's line covers only part of the site: drop |
| Shantou Fengsheng | pass | 0.64 | 10 of 10 | The patch is at Haimen, the 4.1 GW plant next door: drop |
| Binhai | fail | 0.04 | 5 of 6 | Real hot outflow (up to 7.8 C), but on tidal flats that are rarely clear water |
| Changsha | fail | 0.17 | 1 of 4 | Warm patch on several dates, mostly autumn and winter, often masked. "No plume" in section 4 was too strong |
| Wuhu, Changde, Wujing | fail | 0.02-0.03 | | No plume; only shoreline warmth |

- Not done yet: outlines, the night check (needs ECOSTRESS) and unit start dates.
- Images: `data/china/gate_a/`. Reproduce: `python -m thermal_validation.china_gate_a download`,
  `score`, then `python -m thermal_validation.china_gate_a_sheets`.

### Gate A rerun with the fixed water area (2026-12-19)
**Exactly 4 qualify, the minimum, so the test does not stop.** Rule written in `78b554f` and
run once, after seeing the first images but with no generation data. Awaiting the user's check.

| Candidate | Rule | Patch km2 | Warm on | Qualifies |
|---|---|---|---|---|
| Laizhou | pass | 3.83 | 10 of 11 | **Yes** |
| Qingdao | pass | 1.45 | 9 of 10 | **Yes** |
| Binhai | pass | 1.69 | 9 of 11 | **Yes**: hot core where the outfall canal meets the sea |
| Changsha | pass | 0.15 | 9 of 11 | **Yes, weakest**: strong October-December, faint in April, only 1 warm April-September date |
| Waigaoqiao | pass | 1.66 | 11 of 11 | No: published line covers part of the site |
| Fengsheng | pass | 0.53 | 10 of 10 | No: the plume is Haimen's |
| Caojing | fail | 0.40 | 7 of 12 | No |
| Wuhu, Changde, Wujing | fail | 0.01-0.03 | | No |

- **Not hot mud:** counting only pixels that were wet that day, on dates when at least 80% of
  the patch was clear and wet, Binhai is warm on 7 of 9 and Changsha on 9 of 11. This
  check was added after the rerun.
- The tracker shows no other operating coal plant within 8 km of the four. Other factories
  aren't in it.
- **No slack.** Outlines, night plumes and unit start dates are unchecked, and losing one
  plant stops the test. Binhai is adding units, so its series may need splitting.
- Images: `data/china/gate_a_amended/`. Reproduce: `china_gate_a rescore` (refuses a second run),
  then `china_gate_a_sheets amended`.

### Blind checks on the four plants (2026-12-19)
**Fewer than 4 plants survive, so the China plant test stops under its own rule.** No
generation data was opened. Rules `fe38259`, outlines `0d492e2`, both before any night image.

| Plant | Usable nights | Plume shown | Median excess (placebo) | Night check | Quarters of 2019-2022 with 3+ passes |
|---|---|---|---|---|---|
| Laizhou | 34 | 26 | +2.5 C (0.0) | **pass** | 12 of 16 with nights |
| Qingdao | 48 | 23 | +0.8 C (+0.3) | fail | 7 of 16, Landsat only |
| Binhai | 25 | 13 | +1.2 C (-0.1) | fail | 14 of 16, Landsat only |
| Changsha | 5 | 3 | +2.0 C (0.0) | fail (too few) | 5 of 16, Landsat only |

Pass counts assume Landsat scenes under 20% cloud are usable. That is a stand-in, not a
measurement. Allowing up to 50% cloud, the most generous case, gives Qingdao 13 and Changsha 9.

**Unit dates** (news reports and an environment notice; the tracker's wiki blocked reading)

| Plant | What changed | Usable series |
|---|---|---|
| Laizhou | Units 3 and 4 passed trial runs in August and about November 2019 | from 2020Q2 |
| Qingdao | Two 505 MW gas units on the same site: 2023-12-25 and 2024-06-01. Whether they share the outfall is unknown | to 2023Q3, then new from 2024Q4 |
| Binhai | First two units 2017. **Guoxin's separate plant was built directly west**: its unit 3 started 2024-12-11, unit 4 planned for 2025. Binhai's own units 5 and 6 started July and August 2026 | to 2024Q3 |
| Changsha | Both units since 2007, no later change found | all |

- **Binhai is out:** another owner's 2 GW may be heating the same water for 8 of the 15 locked
  quarters. Its outfall location was not found, but the rule is "could be". This alone
  leaves 3, whatever cloud cutoff is used.
- **Changsha is nearly out too:** few clear passes. On 2020-01-06 the warm water also
  stretched far upstream, so that night's heat was not only the plant.
- **Qingdao, Binhai at night:** real outflows on some nights, nothing on others. The plume
  may move, or the plant may have been running low. That can't be told apart blind.
- The tracker copy puts "Yancheng Binhai Port" near Jiangyin. That entry appears to be Guoxin
  Jingjiang, mislabeled; the position fits Jingjiang.
- Images: `data/china/blind/`. Reproduce: `china_blind nights`, then `china_blind_sheets`.

### Plan B scoping: provincial generation as the answer key (metadata only)
- **Free data exists:** Ember's China file has monthly generation for every province by fuel,
  complete for all 5 provinces from 2016-01 to 2026-11, 6 MB, updated 2026-12-18. Only its
  province, date and fuel columns were read; no values were shown or saved.
- It is NBS data, corrected and rescaled. Thermal totals come from NBS; the coal and gas split is
  estimated, and so is the January-February split. NBS's own site publishes monthly
  provincial data but did not resolve from this computer, so its thermal series is unchecked.
- "Big" means 1 GW or more with large water within 2 km (tracker mirror):

| Province | Coal GW | Big plants near water | Their GW | Share of coal GW | Clear Landsat a month per plant |
|---|---|---|---|---|---|
| Shanghai | 15.7 | 6 | 15.2 | 97% | 1.0 |
| Zhejiang | 45.3 | 13 | 39.2 | 86% | 1.0 |
| Guangdong | 70.1 | 23 | 52.3 | 75% | 0.6 |
| Jiangsu | 75.6 | 23 | 49.9 | 66% | 1.3 |
| Shandong | 102.0 | 11 | 21.0 | 21% | 1.7 |

- **Only about half will have a visible plume** (5 of 10 here, 5 of 12 in section 4), so halve
  those shares: roughly 10% for Shandong and 33-49% for the rest.

### Plan B: which candidates supply heat (public reports, 2026-12-19)
| Evidence | Plants |
|---|---|
| Supplies steam or heat to outside users | Taizhou, Taicanggang, Huaneng Taicang, Guohua Taicang, Chenjiagang (after a retrofit, since end 2022), Beilun, Ninghai (since 2016), Wushashan (since August 2022), Taizhou-1, Jiaxing |
| Named as a heat source, or network built or planned | Nanre, Jinling, Sulong, Yueqing, Zhenhai |
| Electricity only as of a 2024 plan | Taizhou-2 |
| Not found | the other 20 |

- Almost all of it is industrial steam. No candidate was confirmed heating homes. Xutang was chosen to heat
  Pizhou's homes, but that was put on hold.
- Chenjiagang and Wushashan started in 2022, between the development and locked periods, so their
  waste heat per MWh may be lower in the test period.

### Plan B Gate 1: plumes in Jiangsu and Zhejiang (2026-12-19)
**Zhejiang continues. Jiangsu stops.** Awaiting the user's check of the images. No generation data or
Ember values were opened. Amendment committed in `56f37f5`, before the download.

| Province | Sites passing | Capacity | Share of coal | Needed |
|---|---|---|---|---|
| Zhejiang | 6 | 22.6 GW | **50%** | 5 sites, 25% |
| Jiangsu | 4 (5 plants) | 9.1 GW | **12%** | 5 sites, 25% |

| Passing site | GW | Plume dates | By eye |
|---|---|---|---|
| Yueqing | 4.5 | 8 of 10 | clear |
| Yuhuan | 4.2 | 8 of 10 | clear |
| Ninghai | 4.4 | 9 of 10 | clear, switches sides |
| Wushashan | 2.4 | 9 of 10 | clear |
| Liuheng | 2.0 | 11 of 11 | clear, strongest |
| Beilun | 5.1 | 8 of 12 | **weakest**: just passes, on a busy industrial shore |
| Binhai | 2.0 | 10 of 10 | clear |
| Lusigang | 2.6 | 7 of 7 | clear |
| Taicanggang + Guohua Taicang | 2.6 | 9 of 9 | clear, also shared with a paper mill's coal plant |
| Huaneng Taicang | 1.9 | 8 of 8 | clear but thin |

- **Bug found after the first scoring.** The bank strip included ponds and reservoirs, against the
  same-water rule. Fixed without changing any threshold, and scored again. One result changed:
  Huaneng Taicang, fail to pass. Neither province's verdict changed. The first output is kept in
  `data/china/plan_b_first*`.
- **The river rule kept only 4.5 GW, 6% of Jiangsu's coal**, all of it near the river mouth at Taicang. None
  of the 9 plants typed "river" passed; Yangtze strips above Jiangyin were 200-700 m and faint.
  Counting area alone, without the date check, would have kept 35%.
- **Near misses:** Changshu 1 and 2 (3 km strip) and Ligang (1.4 km) show a plume on 5 of 5 countable dates
  but need 6. They look real. Adding them would give Jiangsu 6 sites and 24.3%, still short.
- Jiaxing (5.0 GW) showed a plume on 6 of 12 dates, sometimes outside the target.
- Without Beilun, Zhejiang still qualifies: 5 sites, 39%.
- One Sheyanggang image failed to download; it was judged on 11.
- Images: `data/china/plan_b/`. Reproduce: `plan_b score`, then `plan_b_sheets`.

**What one province means:** 12 development and 15 locked quarters. At 15 points, a correlation must
be about 0.5 or more to be told from zero, so the real bar is higher than 0.40.

### Plan B, Zhejiang: night check and coverage, 2019-2022 (2026-12-19)
**As written, the method can't pass Gate 2: only 1 of 12 development quarters is usable, and 9
are needed.** No Ember value was opened. Rules `3bfa92f` and code `b0f09a8` came first.

- **Night data is out at all six sites.** Only 2-6 usable nights each in four years. Ninghai,
  Wushashan and Liuheng showed the plume on every usable night (3, 3, 2), but the rule needs 6.
  Yuhuan, the one site with 6, showed it on 2. The index is Landsat by day only.
- **Cause: cloud, not a code fault.** 206 of 547 Landsat passes were usable (23-59 per site); most of the
  rest were cloudy over both target and background. One Landsat 8 site-quarter often has a
  single clear pass, and the rule needs 2, at 4 sites, in both quarters compared.

| Minimum passes per site-quarter | Development quarters usable (of 12) | Locked quarters expected usable (of 15) |
|---|---|---|
| 2 (as written) | 1 | about 12 (9 to 14) |
| 1 | 10 | about 15 (13 to 15) |

- The locked estimate uses catalog cloud scores and 2019-2022 usable rates; no locked image was
  opened. It is better because Landsat 9 doubled the passes from 2022.
- Placebo comparison on year-on-year changes: 0 of 12 usable as written.
- Reproduce: `zhejiang_index passes`, `night`, `coverage`.

### Plan B, Zhejiang: Gate 2 says STOP (2026-12-19)
**Correlation 0.12 against a mark of 0.40, so plan B ends here. Gate 3 won't run.** Run once, after
amendment 3 and the Ember file hash were pushed. Ember values from 2023 on remain unopened.

| Check | Result | Needed |
|---|---|---|
| Correlation, year-on-year | 0.12 (block interval -0.45 to 0.59) | at least 0.40 |
| Placebo | 0.03 | below the main index: met |
| Usable quarters | 10 of 12 | at least 9: met |

- This is "not shown", not "shown absent": 10 quarters can't separate 0 from about 0.6.
- Looked at afterwards, can't change the result: without Beilun 0.42 (8 quarters); steam version 0.45
  (9 quarters). Both use fewer, different quarters, and both were named in advance as unable to rescue it.
- Likely cause: noise. 82% of the variance in single-pass z-scores is between passes of the same site
  in the same quarter, and a year-on-year pair rests on 14-41 passes across all sites and both quarters.
- National fossil growth alone correlates 0.88 with Zhejiang's in the 12 quarters, so even a working
  index would have had little left to add.
- The outfall check for new units was only needed for Gate 3, so it was not done.

### Scoping a pooled test: Fujian, Shandong, Hebei (2026-12-19, metadata only)
**Only Fujian has enough coastal coal. Pooling these three doesn't fix the 15-quarter problem.**
No images or generation values opened for this.

| | Fujian | Shandong | Hebei |
|---|---|---|---|
| Coastal plants of 1 GW or more | 11 | 8 | 4 |
| Their capacity, GW | 25.5 | 16.1 | 8.0 |
| Share of provincial coal capacity | 86% | 16% | 17% |
| Expected usable passes per site-quarter, 2019-2021 | 1.7-3.8 | 2.5-5.1 | 2.6-5.3 |
| Same, 2022 to 2026Q3 | 3.3-7.1 | 4.6-9.9 | 5.3-11.5 |
| Leanest quarter of the year, 2022 on | Q2, 3.8 | Q3, 4.9 | Q2, 6.4 |
| Heating season | none | about mid-November to March 20 or April 5 | about mid-November to mid-March (not looked up) |

- Passes are catalog cloud scores times Zhejiang's 2019-2022 usable rates, so rough outside Zhejiang.
- Shares are upper limits: no outlines, plumes or cooling types were checked. Some plants may use towers
  (Cangdong, Caofeidian and Qinhuangdao-2 unconfirmed). Wangtan is reported as once-through seawater.
- Shandong's 8 include Nanshan Donghai, a smelter's own plant. Qingdao and Huangdao supply city heat.
  In heating months part of the waste heat goes to homes, so output can rise while the plume shrinks.
- Fujian's issue is steam sold to industry (Meizhou Wan, Hongshan), not winter heating, plus 3.9 GW being
  built or permitted at Jiangyin, Kemen and Songyu in the tracker, which is itself dated.
- Luoyuan Bay's plume is modeled to merge with Kemen's, so some of the 11 sites aren't independent.
- **Power:** a true correlation of 0.5 needs about 30 independent quarters for an 80% chance of
  detection. Fujian alone gives 15. Provinces share national swings, so extra provinces add less than
  15 each, and Shandong and Hebei cover too little of their coal to represent it.

## 5. Phase 2: ECOSTRESS, quarterly totals, listed companies (EXPLORATORY, 2026-12-19)

### ECOSTRESS at the 7 US lake plants, 2023-01 to 2026-09
**Step 1 gate passed: night AUC 0.80, against a mark of 0.75 and a placebo of 0.52.** Its
interval (0.74-0.87) just reaches below the mark. Rules fixed in `d11ab6e` before download.

| Group median | Night | Day |
|---|---|---|
| Usable passes a month per plant | 2.0 | 2.9 |
| **On/off AUC** | **0.80** (0.74-0.87) | 0.75 (0.69-0.79) |
| Season-and-hour-only AUC | 0.64 | 0.74 |
| Placebo AUC | 0.52 | 0.54 |
| MW correlation, running | 0.40 (0.11-0.51) | 0.30 (0.14-0.41) |
| Placebo MW correlation | 0.01 | 0.15 |

| Plant | Night on/off passes | Night AUC | Season | Placebo | Day AUC |
|---|---|---|---|---|---|
| Graham | 42 / 51 | 0.88 | 0.79 | 0.53 | 0.69 |
| Sooner | 34 / 48 | 0.86 | 0.64 | 0.57 | 0.81 |
| Lake Hubbard | 46 / 44 | 0.81 | 0.64 | 0.45 | 0.75 |
| Coleto Creek | 60 / 17 | 0.80 | 0.59 | 0.52 | 0.61 |
| Stryker Creek | 39 / 52 | 0.80 | 0.57 | 0.65 | 0.76 |
| Handley | 28 / 61 | 0.79 | 0.69 | 0.42 | 0.79 |
| Seminole | 58 / 32 | 0.63 | 0.68 | 0.32 | 0.75 |

- **Night adds something real; day barely beats season** (0.75 vs. 0.74).
- Night beats season at 6 of 7 plants. Seminole fails; its target is only 13 pixels.
- Location flags matter: using every scene lowers night AUC to 0.76. 4,041 of 4,923
  scenes were flagged Best or Good and unobstructed.
- Cloud dropped 96 on- and 113 off-passes at night, 191 and 203 by day, so steam isn't
  biasing it much. Another 390 and 551 orbits didn't image the plant.
- Same plants, outlines and years as before, so this is not a confirmed result.

### Quarterly aggregation, US lake plants, 2023Q1 to 2026Q3
Landsat only, 105 plant-quarters, median 6 usable passes, none empty. Within-plant
correlation with EPA generation. Rules fixed in `d11ab6e`.

| | Level | Year-on-year change (77) |
|---|---|---|
| **Satellite dT** | **0.64** (0.39-0.82) | **0.51** (0.26-0.71) |
| Season-adjusted dT | 0.36 (0.01-0.60) | 0.50 (0.22-0.71) |
| Placebo water | 0.27 (0.06-0.49) | 0.20 (0.05-0.32) |
| Perfect sensor, same passes | 0.79 (0.59-0.89) | 0.50 (0.20-0.69) |
| Same quarter in other years | 0.66 (0.45-0.79) | |

- **About 6 passes is borderline against the 0.70 "usable" mark.** Random draws of 6
  score 0.59, and never reach 0.70 even at 8 (0.61). But quarters that really had 5-7
  passes score 0.76 (0.47-0.94, 35 quarters; this cut was added after seeing results).
  The draws come mostly from three plants, two of them the weakest.
- No better than the same-quarter average alone, but it adds to it: R2 0.44 to 0.59 with
  last quarter included (gain 0.05-0.28).
- The year-on-year draws look high (0.82 at 6) but rest on only 23 pairs, 9 from Sooner.
- **7 plants as a stand-in company:** level 0.86 (same-quarter average 0.89), year on year
  0.78 over 11 quarters. Not evidence of plant heat: placebo water scores 0.74.

### Chinese listed companies: what they publish
All were checked in original filings except where marked.

| Company | Frequency | Detail |
|---|---|---|
| **Huadian Power Intl** (600027, 1071.HK) | Quarterly | **Named plant companies**, generation and sales |
| **Shanghai Electric Power** (600021) | Quarterly | **Named plants**, cumulative |
| Huaneng Power Intl (600011, 0902.HK) | Quarterly | Province by fuel |
| GD Power (600795) | Quarterly | Province by fuel |
| Datang Intl (601991, 0991.HK) | Quarterly, cumulative | Province by fuel |
| China Shenhua (601088) | Monthly | Company total |
| China Resources Power (0836.HK) | Monthly | By fuel (news reports; plant list not confirmed) |
| Guangdong Electric Power (000539) | Cumulative; Q1 and half-year seen | By fuel |
| Zheneng Electric (600023) | Not found | Only in broker notes on its reports |

- Filings come about 2-4 weeks after quarter end. Both plant tables exist back to at
  least 2019-2020.
- **This gives plant-level truth in China, which we thought didn't exist.** Candidates with
  their own line: Laizhou, Qingdao, Wuhu, Changsha, Changde, Shantou (Huadian), and
  Waigaoqiao, Caojing, Wujing, Binhai (Shanghai Electric). Huadian's Xiangyang is hidden
  inside a Hubei total. Waigaoqiao's line is only part of the site, whose other units
  belong to other companies.

### Their plants among the 140 candidates
Largest-owner match from the GEM tracker mirror, so approximate.

| Company | Candidates | GW | Share of its tracked coal | Clear Landsat passes a month |
|---|---|---|---|---|
| Huaneng Power Intl | 19 | 45.8 | 49% | 1.3 |
| Zheneng Electric | 10 | 29.4 | 77% | 1.0 |
| China Shenhua | 8 | 21.3 | 48% | 1.3 |
| Datang Intl | 8 | 17.8 | 35% | 1.2 |
| China Resources Power | 9 | 17.2 | 39% | 1.3 |
| Huadian Power Intl | 7 | 14.2 | 33% | 1.5 |
| Guangdong Electric Power | 7 | 14.1 | 78% | 0.6 |
| GD Power | 8 | 12.4 | 32% | 1.2 |
| Shanghai Electric Power | 3 (+Binhai) | 4.5 | 79% | 1.0 |

- **Candidates are not confirmed plumes.** If the 5-in-12 clear share from section 4 holds,
  Huaneng's visible plants are about 20% of its coal capacity, too few to stand for the total.
- Landsat alone gives about 3-4 clear passes a quarter here, not 6. ECOSTRESS would be
  needed to reach 6-7.

### Stock prices
Free daily prices load from Yahoo Finance for all 9 companies, Shanghai, Shenzhen and
Hong Kong lines tried, to 2026-12-17: from 2005 for most, 2013 for Zheneng. It is an
unofficial feed with no guarantee. CSI 300 history did not load (one row). Only
availability was checked: no returns were computed and nothing was saved. The Hang Seng and
Shanghai Composite indexes and a CSI 300 fund (510300) do load, as benchmarks.

Reproduce: `python -m thermal_validation.ecostress`, then `ecostress_score` and `quarterly` the
same way, and `python scripts/china_owners.py`.

## 4. Phase 2 scoping (EXPLORATORY, 2026-12-19)

### Monthly activity at the 7 US lake plants, 2023-01 to 2026-09
Within-plant correlation with EPA monthly generation.

| Usable passes in month | Months | Satellite | Perfect sensor, same passes |
|---|---|---|---|
| 1 | 81 | 0.34 | 0.53 |
| 2 | 77 | 0.51 | 0.55 |
| 3 | 62 | 0.74 | 0.86 |
| 4 or more | 64 | 0.75 | 0.82 |

- All months with a pass: 0.52 (0.41-0.64). Placebo 0.16. 31 of 315 months had none.
- Random draws from months with 4+ passes: 0.47, 0.59, 0.67, 0.72 for 1-4 passes.
  About **4 passes** reach the 0.70 "usable" mark.
- Much of this is season. The plant's usual level for that calendar month scores 0.65
  alone. Season-adjusted dT scores 0.31 and would need about 17 passes (extrapolated).
- dT does add to calendar month plus last month: R2 0.54 to 0.63 (gain 0.04-0.16).
- 7-plant index: 0.60 in level, 0.43 year on year (33 months); calendar alone 0.83.

### China
- Tracker (open KAPSARC mirror of GEM, CC BY 4.0): 432 operating plants of 1 GW or
  more, 815 GW. It has no cooling field. 140 plants (313 GW) have big water within
  2 km: candidates, not confirmed once-through.
- Random sample of 12: **8 pass the numeric rule.** By eye, 5 are clear (Shanwei,
  Xisaishan, Shidongkou, Ninghai, Dagang), Baoshan shares Shidongkou's warm shore,
  and Zhuhai and Meizhou Wan are doubtful. 4 show none. Clear share 5/12 (95%
  roughly 15-72%), so about 58 of 140 plants, very uncertain.
- Clear passes: median 1.2 a month (scenes under 20% cloud; this count matched
  actual usable passes at the US plants). Guangdong 0.6, Zhejiang 1.0, Jiangsu 1.3.
- Precision estimate for 58 plants at 1.2 passes: year-on-year noise of 6-10 points
  of capacity factor, against real year-on-year swings of about 2-4. Assumes US
  noise carries over.

### More satellites for China (metadata only, 12 sampled plants, 2023-01 to 2026-11)
- ECOSTRESS adds 2.0-6.3 passes a month at 11 plants (13 at Tianjin), about 60% at
  night. Its catalog has no cloud data, so clear share (34%) is estimated from hourly
  reanalysis cloud calibrated to Landsat's scene scores. That calibration is
  daytime only and weak (82% agreement; catches 65% of clear scenes).
- **Clear passes per month, median plant: Landsat 1.1, with ECOSTRESS 2.0-2.3.** Only
  39% of plant-months reach 3, and 18% still have none. Tianjin is the outlier.
- ASTER thermal ended 2026-01-16. Landsat 7 imagery over these plants ends in 2023.
- SDGSAT-1 actual acquisitions could not be checked without an account.

### Shutdown detection at US lake plants (EXPLORATORY)
Ten 30-day shutdowns with a usable pass, at 4 plants or fewer, vs. 61 running windows.
- dT: AUC 0.87; catches 5 of 10 at 5% false alarms. Placebo AUC 0.36.
- Season-adjusted dT: AUC 0.82, catches 0 of 10. Too few events to settle it.

## 3. Locked test: 2025-01 to 2026-09 (scored once, 2026-12-19)

Method frozen and pushed in commit `1265c7c` before any test data was downloaded.
1,930 scenes and all unit-hours were present. The season model was fitted on
2023-2024 and applied unchanged.

**The 7 cooling-lake plants pass all three marks as a group. No other cooling type
passes any.**

| Lakes, group median | Mark | All 7 | Without Sooner (6) |
|---|---|---|---|
| On/off AUC | >= 0.80 | **0.83** (0.74-0.92) PASS | 0.803 (0.72-0.92) PASS, barely |
| ...above season-only AUC | | 0.65 | 0.68 |
| ...above placebo AUC | | 0.45 | 0.41 |
| MW correlation, running | >= 0.40, interval > 0 | **0.50** (0.24-0.69) PASS | 0.39 (0.17-0.64) **FAIL** |
| Switches, right direction | >= 75%, above placebo | **73/93 (78%)** PASS | 56/68 (82%) PASS |
| ...placebo switches | | 34/93 | 24/68 |

The official verdict is on all 7. "Without Sooner" is secondary, reported because
Sooner suggested the lake hypothesis. The median AUC gap over season is 0.20
(0.07-0.32), wider than in development.

| Lake plant | On/off passes | AUC | Running passes | MW correlation | Switches |
|---|---|---|---|---|---|
| Graham | 12 / 27 | 0.91 | 13 | 0.01 (-0.46-0.63) | 10/11 |
| Seminole | 26 / 10 | 0.90 | 27 | 0.56 (0.20-0.81) | 8/8 |
| Sooner | 38 / 25 | 0.89 | 41 | 0.85 (0.67-0.92) | 17/25 |
| Lake Hubbard | 36 / 27 | 0.83 | 43 | 0.65 (0.31-0.81) | 13/18 |
| Stryker Creek | 25 / 28 | 0.77 | 26 | 0.50 (0.22-0.79) | 11/14 |
| Coleto Creek | 14 / 6 | 0.76 | 14 | -0.10 (-0.59-0.39) | 5/5 |
| Handley | 9 / 30 | 0.74 | 11 | 0.28 (-0.48-0.90) | 9/12 |

### What this does and doesn't show
- **On/off at lake plants is real but imperfect.** All 7 beat or tie season. An AUC
  of 0.83 means a running pass looks warmer than an off pass about 83% of the
  time, so single passes will often mislead.
- **MW is proven at some plants, not all.** Four of 7 have correlations of 0.50 or
  more with intervals above 0. The other three had only 11-14 running passes,
  so they are undecided rather than disproven.
- **Scores fell from development** (AUC 0.89 to 0.83, MW 0.63 to 0.50), as expected
  when outlines were tuned to 2023-2024.
- It ranks output within one plant. It does not give MW in absolute terms.
- It sees 10-11 AM standard time only, on clear days: about 1 to 4 usable passes
  a month per plant.
- 7 plants in TX and OK, picked for frequent cycling. Baseload or other-climate
  lake plants are untested. 2025 load was used to choose plants.

### Other groups (secondary): all fail all marks
| | Coal/steam, tower (5) | Dry-cooled (3) | Wet-cooled (3) |
|---|---|---|---|
| AUC | 0.74 | 0.48 | 0.38 |
| Season-only AUC | 0.66 | 0.57 | 0.85 |
| MW correlation | 0.23 | 0.21 | 0.00 |
| Switches (placebo) | 21/37 (21/37) | 19/30 (13/30) | 21/39 (19/39) |

- **Redbud didn't hold up:** AUC 0.68 vs. 0.69 for season.
- **Apex half held up:** season-adjusted AUC 0.88 (0.97 before), 0.83 after also
  removing Silverhawk's MW, switches 11/16 (placebo 4/16). But raw AUC is 0.57 and
  MW runs backwards (-0.50).
- Wolf Hollow II with I's MW removed: MW 0.41 (season-adjusted 0.51).

Reproduce: output is in `data/final_output.txt` and `data/final_results.csv`.
`final.py` refuses to score twice.

## 2. Stage 2: all 18 plants, 2023-2024 (2026-12-19)

Development data, so nothing here is a formal pass or fail. 2025 imagery has not
been downloaded or scored. Outlines, placebo sites and rules were committed
before the run.

**Cooling-lake plants show the signal in all seven cases. The other groups don't
show it consistently.**

Group medians:

| | Lakes (7) | Lakes without Sooner (6) | Coal/steam, tower (5) | Dry-cooled (3) | Wet-cooled (3) |
|---|---|---|---|---|---|
| On/off AUC | **0.89** (0.82-0.93) | **0.89** (0.82-0.94) | 0.62 (0.49-0.79) | 0.53 (0.40-0.68) | 0.35 (0.22-0.54) |
| Season-only AUC | 0.78 | 0.77 | 0.60 | 0.53 | 0.69 |
| Placebo AUC | 0.61 | 0.60 | 0.51 | 0.53 | 0.36 |
| MW correlation, running | **0.63** (0.43-0.76) | **0.62** (0.39-0.75) | 0.04 | -0.23 | 0.21 |
| Same, season-adjusted | 0.52 | 0.47 | 0.18 | 0.00 | 0.14 |
| Season-only MW correlation | 0.14 | 0.12 | -0.04 | 0.13 | 0.38 |
| Switches in right direction | **71/82** | 50/61 | 23/48 | 13/23 | 28/43 |
| Placebo switches | 49/82 | 34/61 | 16/48 | 15/23 | 25/43 |

Brackets are 95% intervals from resampling calendar months. Coronado and Wolf
Hollow II had too few off-passes (3 and 2) for an on/off score.

Lake plants:

| | On/off passes | AUC | Season-only | MW correlation | Switches right |
|---|---|---|---|---|---|
| Graham | 26 / 17 | 0.92 | 0.88 | 0.45 | 7/9 |
| Seminole | 27 / 17 | 0.92 | 0.68 | 0.68 | 9/11 |
| Lake Hubbard | 41 / 28 | 0.89 | 0.75 | 0.63 | 12/13 |
| Coleto Creek | 29 / 7 | 0.89 | 0.68 | 0.62 | 6/7 |
| Sooner | 32 / 49 | 0.88 | 0.82 | 0.79 | 21/21 |
| Stryker Creek | 22 / 32 | 0.83 | 0.78 | 0.65 | 9/10 |
| Handley | 13 / 28 | 0.80 | 0.81 | 0.26 | 7/11 |

### Cautions
- **The on/off margin over season is modest.** Raw dT beats the season-only model
  at 6 of 7 lakes; the median gap is 0.06 (0.00-0.19), or 0.10 (0.03-0.21)
  without Sooner (exploratory). Season-adjusted AUC is 0.73, below the 0.80 mark.
  MW is the stronger evidence: season explains little of it.
- **Lake targets favor change.** Some were placed where temperature varied most in
  these same two years. That was load-blind, but 2025 is the fair test.
- **Handley is weak**, as its low-confidence outline suggested: no better than
  season, and AUC fell from 0.94 in 2023 to 0.60 in 2024.

### Leads outside lakes (not conclusions; picked out of many scores)
- **Redbud:** AUC 0.82 vs. 0.50 for season; MW 0.53; switches 20/22 (placebo 14/22).
- **Apex:** season-adjusted AUC 0.97 (placebo 0.60) and switches 8/9, but raw AUC
  only 0.62, 14 off-passes and no MW signal.
- **Hugo:** AUC 0.87, but its placebo scores 0.81, so probably season.

### Neighbor covariates
- Apex with Silverhawk's MW removed: adjusted AUC 0.96 (was 0.97). Silverhawk
  doesn't explain it.
- Wolf Hollow II with I's MW removed: MW correlation -0.23 (was -0.14). Plant I
  wasn't masking a signal.

### Cloud rule
Target cloud dropped few lake passes (about 11 on, 18 off), so steam isn't
biasing the lake result. It cost Sooner's power block 11 on and 37 off.

Reproduce: `python -m thermal_validation.stage2`, then
`python -m thermal_validation.stage2_checks`.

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
