# How scores are calibrated

BuildVerse grades builds the way the [Fribbels HSR Optimizer](https://github.com/fribbels/hsr-optimizer) does, and uses the same scale in Genshin so a percentage means the same amount of investment in both games.

## DPS benchmark

A build's damage is placed on a scale between three reference builds of the same character, with the same level, talents, eidolons or constellations, weapon, team and rotation. Only the gear changes.

| Score | Reference build |
|---|---|
| 0% | Main stats only, no substats |
| 100% | A well-invested build: 8 rolls per piece at 80% roll quality |
| 200% | Theoretical perfection: every roll maximum, in a legal layout |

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

The remaining 20 rolls of the 100% build go wherever they add the most damage. BuildVerse starts from a weighted estimate and then moves one roll at a time between stats while gcsim says the damage improves. Main stats for the references are searched the same way. Every run uses the same random seeds, so small differences between builds are not noise.

### Why 80% roll quality in both games

Fribbels rolls the benchmark at 80% of a maximum roll. An average Star Rail roll is 90% and an average Genshin roll is 85%, so matching the ratio to an average roll would give Genshin a 75.6% benchmark. Both were tested. The parity audit below settles it: at 80%, builds with the same average piece score get the same benchmark in both games (within 0 to 4 points across 77 real DPS builds). A 75.6% benchmark would put Genshin builds several points higher than Star Rail builds with the same pieces.

## Artifact and relic grades

Each piece is graded with the [Fribbels relic scorer](https://github.com/fribbels/hsr-optimizer/blob/main/docs/guides/en/stat-score.md):

1. Every substat is converted to maximum rolls, so roll quality counts.
2. Each is multiplied by the character's weight for that stat. Flat HP, ATK and DEF count for 40% of the percentage stat.
3. The total is a percentage of an ideal piece with the same main stat: six maximum rolls in the best stat and one in each of the next three.
4. Every 5% is one grade, from F to WTF+. A piece gets ? when its main stat has no value for the character or it is below five stars.

Star Rail uses Fribbels' character weights. Genshin has no equivalent table, so weights are measured on the 100% reference build: the damage gain from four maximum rolls of each stat, relative to the best stat, in quarter steps. That build is already balanced, so the weights describe the character rather than what your gear lacks. CRIT Rate and CRIT DMG share one weight, as in Fribbels.

## Cross-game parity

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

At the same average piece score, the benchmark lands within 0 to 4 points in both games. So the 80% roll quality keeps the DPS scale in line with the piece grades, and neither game is inflated.

### Real builds

| Game | Pieces | Mean piece | ≥ S | ≥ SS | ≥ SSS | ≥ WTF | DPS builds | Median benchmark | ≥ 100% |
|---|---|---|---|---|---|---|---|---|---|
| Star Rail | 307 | 40.0 | 30.6% | 15.0% | 4.2% | 0.3% | 39 | 71.9% | 15% |
| Genshin | 324 | 46.8 | 45.1% | 27.8% | 9.6% | 1.5% | 38 | 84.9% | 29% |

Real Genshin pieces score higher than real Star Rail relics. Random drops show the scorer is not the cause, so this comes from the accounts: Genshin players have farmed artifacts for longer, and public showcases favor finished builds. The benchmark moves with the piece scores (see above), so it reflects the same difference.

Run it again with `python3 audit_parity.py SAMPLE_DIR builds.jsonl` on saved Enka and Mihomo responses, then `node audit_parity.js builds.jsonl`.

## Limits

- Genshin references depend on the gcsim rotation. Pick a rotation that matches how you play the character.
- The artifact search can miss the best layout. It errs toward a weaker reference, which would raise your score, so scores near a grade boundary can be a point or two high.
