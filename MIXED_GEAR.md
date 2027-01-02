# How close is 140%?

[HP follow-up](HP_CHECK.md) · The v0.13 search reduced the original HP gap from 5.94 to 4.84 points. A separate check with matched stat allocations measured 0.86 points. The original audit below describes v0.12.

In the controlled ATK/CRIT grid, the median score reached 140% at about **6.45 useful rolls per Genshin artifact** and **6.53 per Star Rail relic**. These crossings are linear estimates between two measured budgets. A score of 140% still means 40% of the damage gap between the reference and the estimated ceiling in the selected setup.

| Best tested split per character, then median | Six useful rolls | Seven useful rolls |
|---|---:|---:|
| Genshin, initial search | 130.4% | 156.0% |
| Genshin, expanded search | 130.0% | 152.0% |
| Native Fribbels | 126.5% | 151.9% |

The [initial grid](HIGH_END_PARITY.md) included six Genshin and five Star Rail damage dealers, plus a separate Saber E6 check. The replay verifies that the old Genshin anchors, main stats and presets match, then recomputes scores from the same damage samples using the expanded ceilings. The search tests alternative starting substats and retains the previous candidate. For example, Raiden's estimated ceiling rose from 34,049 to 35,247 DPS. No factor was fitted to these numbers.

## Mixed gear

Of 2,560 mixed builds, 2,240 received scores. The remaining 320 are retained with exclusion reasons. This stress test uses 64 seeded gear layouts for each of 24 Genshin characters and 16 Star Rail characters. Each piece has eight or nine rolls with four distinct lines. Starting lines exclude the main stat. Upgrade tiers vary from 70–100% in Genshin and 80–100% in Star Rail. These are nominal tiers, with small differences from exact in-game values. Each piece targets 5.5, 6, 6.5 or 7 useful rolls, rounded randomly and limited by slot legality. The random CRIT split and filler stats can leave caps or breakpoints unmet.

For damage dealers the targeted pool consists of both CRIT stats and one of ATK%, HP%, DEF% or Elemental Mastery. Break cases use Break Effect, SPD and ATK%. Flat stats, other scaling and secondary gains still affect the engine's damage. Each Genshin preset uses its own gear sets, teammates, talents and weapon. Noelle and Sucrose are C6. Chiori is off-field. Star Rail uses native default teams at E0/S1. Character IDs, presets and main-stat choices are in [the generator](audit_mixed.py).

### Comparison method

We grouped builds by nominal maximum-roll equivalents per piece, calculated before looking at DPS. For each game we took the median score per character in each band, then the median across characters. Each character needs at least three valid observations in that band and each game needs at least three qualifying characters. The held-out ATK group excludes the original eleven characters. It tests different characters on the same engines, so it cannot validate the engines independently.

### What the tests show

| Targeted rolls in max-roll equivalents | Genshin median | HSR median | Difference in points |
|---|---:|---:|---:|
| ATK/CRIT, 5.4 to under 5.8 | 122.35% | 125.72% | −3.37 |
| ATK/CRIT, 5.8 to under 6.2 | 133.43% | 132.48% | +0.95 |
| Held-out ATK/CRIT, 5.4 to under 5.8 | 125.08% | 129.63% | −4.55 |
| Held-out ATK/CRIT, 5.8 to under 6.2 | 135.72% | 134.41% | +1.31 |
| HP/CRIT, 5.4 to under 5.8 | 122.82% | 119.92% | +2.90 |
| HP/CRIT, 5.8 to under 6.2 | 132.65% | 126.71% | +5.94 |

The higher matched ATK band met the three-point target, including the four held-out characters per game. HP missed it. HP had only three qualifying characters per game, and the lower ATK band moved in the other direction. No Genshin character had three trials in the 6.2 to under 6.6 band. A global correction would therefore be poorly supported.

As a secondary check, among ATK/CRIT scores from 135% to 145% the median targeted investment was **5.87** maximum-roll equivalents per artifact versus **5.94** per relic. This uses the same three-observation rule, with ten Genshin and nine Star Rail characters. Selecting by score can bias the result. This check does not establish equivalent rarity.

### Missing grades and energy checks

Aventurine has no DPS preset here, so none of his 64 layouts received a DPS grade. In four Genshin presets the mixed layouts lacked sufficient ER. All 64 cases per preset were excluded. Wanderer and Tartaglia were added after those exclusions to expand the held-out group. Those additions make this an exploratory validation.

For the [energy check](docs/energy-check.jsonl), we replayed the first 16 layouts per affected preset with one filler line per eligible artifact changed to ER, preserving roll tiers and targeted roll counts. The resulting grades passed the checks in 16/16 cases each for Neuvillette, Xiao and Diluc and 15/16 for Itto. These additional trials do not replace the exclusions. Fixing the main-stat-only reference never grants the player extra ER.

### Off-piece flexibility

With 5,000 synthetic inventories, allowing one off-set artifact raised the mean piece score from 49.92 to 53.61. Each slot had ten on-set and ten off-set candidates with matching mains and the same ATK/CRIT weights. The model uses the project's existing drop assumptions. It illustrates a gear-selection advantage without claiming real drop probabilities. The simulator counts the set bonuses actually active. We apply no global penalty to a legal off-piece.

### Limits

These synthetic cases deliberately target strong substats. They are neither a player sample nor a model of resin or stamina costs. Team choice, character mechanics, speed thresholds, preselected sets and substat mix affect the result. A rotation can lose its grade when energy waits exceed 5%, even for a high-CRIT build. EM and Break have different mechanics and no direct counterpart in this sample. Genshin DEF builds have no matched native HSR DPS group here. A simulation interval measures Monte Carlo uncertainty within the chosen setup. It cannot quantify the error of the reference search.

## Reproduce

Run the snapshot checks without installing game engines.

```sh
python3 verify_parity.py
node audit_offpiece.js
```

To regenerate the mixed trials after installing both engines, run the following from the repository root. The full audit is CPU-intensive. Keep the original controlled grid for the historical comparison.

```sh
python3 audit_mixed.py hsr > /tmp/hsr.jsonl
python3 audit_mixed.py gi > /tmp/gi.jsonl
cat /tmp/hsr.jsonl /tmp/gi.jsonl | python3 verify_parity.py --record
python3 audit_mixed.py recharge neuvillette xiao aratakiitto diluc > docs/energy-check.jsonl
```

Each [snapshot](docs/mixed-gear.json) trial stores the targeted maximum-roll equivalents per slot and either a score or an exclusion reason. Genshin also records the preset, main stats, weights, anchors and the narrower search's ceiling on the same mains. The energy sensitivity run is separate from the primary comparison. None of these files are read by production scoring.
