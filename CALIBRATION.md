# How scores are calibrated

[HP follow-up](HP_CHECK.md) · The v0.13 search reduced the original HP gap from 5.94 to 4.84 points. A separate check with matched stat allocations measured 0.86 points. The original audit below describes v0.12.

The games share a benchmark scale. At 140%, the lead has covered 40% of the damage interval from the reference to the estimated ceiling. This definition does not imply equal resources, time or rarity.

[Expanded validation](MIXED_GEAR.md) — The updated controlled grid reached 140% at an estimated 6.45 useful rolls per artifact and 6.53 per relic. This small ATK/CRIT comparison uses the best of five tested splits. Mixed gear and other roles can differ substantially.

## DPS benchmark

A build's damage is placed on a scale between three reference builds of the same character, with the same level, talents, eidolons or constellations, weapon, team and rotation. Only the gear changes.

| Score | Reference build |
|---|---|
| 0% | Main stats only, no substats |
| 100% | A well-invested build: 8 rolls per piece at 80% roll quality |
| 200% | Estimated ceiling using maximum rolls in a legal layout |

Between the anchors the score is linear in damage, as in Fribbels' [`calculateScorePercent`](https://github.com/fribbels/hsr-optimizer/blob/56c2d970d4a260047a5aa11bc257174734efb879/src/lib/scoring/scoringConfig.ts). Both games use the Fribbels grade table.

**Star Rail** runs Fribbels' own benchmark code. Nothing is reimplemented. Your Saber scores 143.4% here and in Fribbels.

**Genshin** runs [gcsim](https://github.com/genshinsim/gcsim) with Fribbels' benchmark parameters ([`simScoringUtils.ts`](https://github.com/fribbels/hsr-optimizer/blob/56c2d970d4a260047a5aa11bc257174734efb879/src/lib/scoring/simScoringUtils.ts)), mapped from six relics to five artifacts. Both games allow at most 9 rolls per piece (4 starting lines and 5 upgrades).

| Fribbels (6 relics) | Genshin (5 artifacts) |
|---|---|
| 100%: 48 of 54 rolls, 8 per relic | 40 of 45 rolls, 8 per artifact |
| 80% of a maximum roll | 80% of a maximum roll |
| 2 rolls locked into every substat | 2 rolls locked into each of the 10 substats |
| At most 30 rolls in one stat, less 5 per matching main stat | At most 25, less 5 per matching main stat |
| Diminishing returns past 12 rolls, less 2 per matching main stat, exponent 0.25 | Past 10 rolls, less 2 per matching main stat, exponent 0.25 |
| 200%: 54 maximum rolls, legal layout | 45 maximum rolls, legal layout |

The remaining 20 rolls of the 100% build go wherever they add the most damage. BuildVerse starts from a weighted estimate and then moves one roll at a time between stats while gcsim says the damage improves. Main stats for the references are searched the same way. Candidate screens use repeatable seeds. Final trials use separate batches, and simulation noise can still affect close comparisons.

### Why 80% roll quality in both games

The 100% reference retains Fribbels’ 80% roll quality. Changing it to 75.6% would lower the Genshin reference. No multiplier is fitted to any player. The 200% search explores up to three rounds of single-upgrade transfers and checks finalists with fresh seeds. It then tests alternative starting lines, redistributes upgrades, and compares the best challenger with the original winner on the same 1,000 final draws. The stronger ceiling wins. This is a local search, so a better legal layout may exist.

When the main-stat-only reference fails the rotation check, BuildVerse also tries Energy Recharge sands for that anchor. All five main stats normally stay fixed across references. This one exception is disclosed on the card. It cannot change either high-end reference or give the player extra recharge. Resource waits over 5% of the rotation or overlapping targets in a final simulation still prevent a grade.

## Artifact and relic grades

Each piece is graded with the [Fribbels relic scorer](https://github.com/fribbels/hsr-optimizer/blob/main/docs/guides/en/stat-score.md):

1. Every substat is converted to maximum rolls, so roll quality counts.
2. Each is multiplied by the character's weight for that stat. Flat HP, ATK and DEF count for 40% of the percentage stat.
3. The total is a percentage of an ideal piece with the same main stat: six maximum rolls in the best stat and one in each of the next three.
4. Every 5% is one grade, from F to WTF+. A piece gets ? when its main stat has no value for the character or it is below five stars.

Star Rail uses Fribbels' character weights. Genshin has no equivalent table, so weights are measured on the 100% reference build: the damage gain from four maximum rolls of each stat, relative to the best stat, in quarter steps. That build is already balanced, so the weights describe the character rather than what your gear lacks. CRIT Rate and CRIT DMG share one weight, as in Fribbels. We also probe the loss from removing two allocated Energy Recharge rolls, scaled to the effective size of the probe. This can detect a rotation that already has enough energy but would miss bursts with less. The additional weight is capped at the strongest other forward gain. This affects individual grades only.

When an imported artifact includes roll IDs, the piece grader and simulator both check the reconstructed value against the displayed stat. Missing, inconsistent or unknown IDs fall back to the displayed value.

## Historical cross-game parity audit

The results below predate the stricter rotation checks and expanded ceiling search in v0.11. Treat them as historical diagnostics. The real-build sample cannot establish parity near 140%. The audit now deduplicates account-character pairs, translates Genshin main-stat names to display labels, reports tail counts and withholds extrapolated fits.

A grade should mean the same thing in both games. `audit_parity.py` and `audit_parity.js` check this in two ways:

- **Simulated drops.** Random maxed five-star pieces rolled with each game's real substat odds and roll tiers (Genshin 70/80/90/100%, Star Rail 80/90/100%, one in five starting with four substats), graded with the same weights. This shows how rare each grade is when the only difference is the game's RNG.
- **Real builds.** Public showcases sampled at random UIDs on Enka.Network (Genshin, 27 accounts) and Mihomo (Star Rail, 66 accounts), January 2027: 324 artifacts, 307 relics, 38 Genshin and 39 Star Rail DPS builds with a benchmark. Genshin leads count as DPS when they deal at least 40% of team damage. Star Rail presets are DPS only.

### Piece grades

Same weights, random drops:

| Weights | Game | Mean | 99th pct | ≥ S | ≥ SS | ≥ SSS | ≥ WTF |
|---|---|---|---|---|---|---|---|
| CRIT + ATK% | Star Rail | 23.3 | 67.3 | 7.89% | 2.58% | 0.69% | 0.08% |
| CRIT + ATK% | Genshin | 25.6 | 66.3 | 8.43% | 2.52% | 0.51% | 0.05% |
| CRIT + ATK% + ER/SPD | Star Rail | 25.6 | 67.7 | 9.38% | 3.13% | 0.64% | 0.07% |
| CRIT + ATK% + ER/SPD | Genshin | 29.5 | 67.3 | 10.84% | 3.20% | 0.57% | 0.05% |
| CRIT only | Star Rail | 14.8 | 65.7 | 6.22% | 2.37% | 0.57% | 0.14% |
| CRIT only | Genshin | 17.1 | 65.7 | 6.05% | 2.51% | 0.70% | 0.09% |

Each sampled character's own weights, random drops:

| Game | Characters | Mean | ≥ S | ≥ SS | ≥ SSS | ≥ WTF |
|---|---|---|---|---|---|---|
| Star Rail | 40 | 22.3 | 7.79% | 2.77% | 0.74% | 0.11% |
| Genshin | 51 | 26.4 | 8.88% | 2.80% | 0.56% | 0.05% |

| Grade | Star Rail score | Genshin score, same rarity |
|---|---|---|
| S | 50 | 51.2 |
| SS | 60 | 60.0 |
| SSS | 70 | 68.5 |
| WTF | 80 | 76.9 |

The same investment gets the same score in both games: a substat is measured in maximum rolls and the ideal piece is 9 rolls in both, so six CRIT rolls at 90% quality score identically. The grades are also equally rare from S to SSS, within about 1.5 points. WTF is slightly rarer in Genshin (a 77 there is as rare as an 80 in Star Rail), because a Genshin roll can land on 70% and a perfect roll is 1 in 4 instead of 1 in 3. Genshin's smaller substat pool pulls the other way, so mid grades are a little easier there.

We tested two corrections for the WTF gap and kept neither. Scaling Genshin rolls to Star Rail's average roll (×0.90/0.85), or mapping a 70% roll to 80%, both lifted Genshin S rates from about 8.4% to about 11%, well above Star Rail's 7.9%. Both make Genshin easier overall while fixing half a grade at the very top. Keeping rolls in maximum-roll units matches Fribbels and keeps the same investment scoring the same.

The other inputs are already equal. The flat-stat factor of 0.4 matches both games: the median flat roll is worth 0.41 to 0.45 of a percentage roll in Genshin and 0.44 to 0.47 in Star Rail, measured on the sampled characters' base stats. Five versus six pieces does not matter, because the build score is the average piece score.

### DPS benchmark

| Game | Builds | Benchmark at avg piece 40 | at 50 | at 60 |
|---|---|---|---|---|
| Star Rail | 39 | 63.4% | 82.6% | 101.8% |
| Genshin | 38 | 59.1% | 80.6% | 102.1% |

These are fitted averages from 77 builds, with differences up to 4.3 points in this table. A fit near 100% cannot demonstrate agreement at 140%.

### Real builds

| Game | Pieces | Mean piece | ≥ S | ≥ SS | ≥ SSS | ≥ WTF | DPS builds | Median benchmark | ≥ 100% |
|---|---|---|---|---|---|---|---|---|---|
| Star Rail | 307 | 40.0 | 30.6% | 15.0% | 4.2% | 0.3% | 39 | 71.9% | 15% |
| Genshin | 324 | 46.8 | 45.1% | 27.8% | 9.6% | 1.5% | 38 | 84.9% | 29% |

The two samples differ. The data cannot separate selection effects, gear investment, character mix and scoring differences.

Run it again with `python3 audit_parity.py SAMPLE_DIR builds.jsonl` on saved Enka and Mihomo responses, then `node audit_parity.js builds.jsonl`.

## Limits

- Genshin references depend on the gcsim rotation. Pick a rotation that matches how you play the character.
- The search can miss the best gear and overstate the score. Sampling intervals exclude this uncertainty. Generated and manual rotations are previews. Extended resource waits or insufficient constellations prevent a grade.
