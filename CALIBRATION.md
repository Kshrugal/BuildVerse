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

Fribbels rolls the benchmark at 80% of a maximum roll. An average Star Rail roll is 90% and an average Genshin roll is 85%, so matching the ratio to an average roll would give Genshin a 75.6% benchmark. We tried both. With 75.6%, Raiden and Yae scored 5 to 7 points higher, above Star Rail builds with better piece grades. With 80%, builds with similar average piece grades land in the same range in both games:

| Build | Average piece grade | DPS benchmark |
|---|---|---|
| Saber (HSR) | 69.4 | 143.4% |
| Castorice (HSR) | 68.8 | 118.9% |
| Evernight (HSR) | 67.1 | 118.4% |
| Raiden Shogun (Genshin) | 59.6 | 116.6% |
| Yae Miko (Genshin) | 48.8 | 89.2% |

This is a sanity check on a handful of builds, not a proof. Combat systems differ, and a rotation that gives a character more room to scale stretches the scale.

## Artifact and relic grades

Each piece is graded with the [Fribbels relic scorer](https://github.com/fribbels/hsr-optimizer/blob/main/docs/guides/en/stat-score.md):

1. Every substat is converted to maximum rolls, so roll quality counts.
2. Each is multiplied by the character's weight for that stat. Flat HP, ATK and DEF count for 40% of the percentage stat.
3. The total is a percentage of an ideal piece with the same main stat: six maximum rolls in the best stat and one in each of the next three.
4. Every 5% is one grade, from F to WTF+. A piece gets ? when its main stat has no value for the character or it is below five stars.

Star Rail uses Fribbels' character weights. Genshin has no equivalent table, so weights are measured on the 100% reference build: the damage gain from four maximum rolls of each stat, relative to the best stat, in quarter steps. That build is already balanced, so the weights describe the character rather than what your gear lacks. CRIT Rate and CRIT DMG share one weight, as in Fribbels.

## Limits

- Genshin references depend on the gcsim rotation. Pick a rotation that matches how you play the character.
- A build scored on a rotation that gcsim flags (energy or cooldown problems) stays unranked.
- The artifact search can miss the best layout. It errs toward a weaker reference, which would raise your score, so scores near a grade boundary can be a point or two high.
