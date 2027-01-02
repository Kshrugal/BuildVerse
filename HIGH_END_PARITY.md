# Initial controlled grid · v0.11

This historical snapshot uses the original ceiling search. See [the expanded audit](MIXED_GEAR.md) for updated results.

BuildVerse measures the fraction of the damage gap closed between a reference build and an estimated ceiling. A score of 140% closes 40% of that gap. This experiment asks how many strong substat rolls it takes to get there, independently of player rankings.

**The median curves reached 140% at about 6.37 useful rolls per artifact and 6.53 per relic.** Genshin ran about four score points higher at both six and seven rolls. Differences between characters were larger. Removing one character at a time and recomputing the median curve gave crossings of 6.33–6.42 in Genshin and 6.46–6.66 in Star Rail. These ranges describe sensitivity to the lineup, not statistical confidence.

## Controlled test

Each artifact or relic starts with four substats and gets five upgrades. We count CRIT Rate, CRIT DMG and ATK% as useful for this test. Every roll uses 90% of its maximum value. Each piece gets one ATK% roll where legal, with the remaining useful rolls going to CRIT. HP% and DEF% fill unused slots. Matching rolls **per piece** accounts for five artifacts versus six relics.

For each budget the table shows the best score among five requested CRIT Rate shares of CRIT rolls (25%, 37.5%, 50%, 62.5%, 75%). Main stats and four-line requirements can make some splits coincide. The first pass used the first three shares. We added the last two for both games after seeing some Star Rail builds peak at the edge of the initial range. This is an exploratory check, not an independent validation sample.

Genshin uses six fixed C0 gcsim presets with their own weapons, sets, teammates and rotations. The app's reference search chooses mains. Each final damage estimate uses 1,000 iterations. Star Rail uses Fribbels default teams, S1 cones, CRIT DMG bodies, elemental orbs, ATK% ropes and SPD boots when the character's SPD weight is positive, otherwise ATK%. Gear IDs and preset keys are in the script. Saber E6 is a separate sensitivity check and excluded from the E0 medians.

## Results

The last column linearly interpolates between adjacent measured scores. The group rows interpolate the median score at each budget. Fractional crossings are estimates. We never extrapolate beyond the tested range.

| Setup | 4 rolls | 5 rolls | 6 rolls | 7 rolls | Estimated rolls at 140% |
|---|---:|---:|---:|---:|---:|
| Raiden Shogun C0 | 72.9% | 98.2% | 129.0% | 158.0% | 6.38 |
| Yoimiya C0 | 81.0% | 107.8% | 131.9% | 158.7% | 6.30 |
| Arlecchino C0 | 78.1% | 104.4% | 129.9% | 154.0% | 6.42 |
| Yae Miko C0 | 82.3% | 109.3% | 136.0% | 158.4% | 6.18 |
| Ganyu C0 | 78.9% | 105.8% | 129.0% | 151.2% | 6.50 |
| Kamisato Ayaka C0 | 83.9% | 105.9% | 131.0% | 150.6% | 6.46 |
| Saber E0 | 83.4% | 114.0% | 136.2% | 152.0% | 6.24 |
| Seele (enhanced) E0 | 79.5% | 106.9% | 133.6% | 160.1% | 6.24 |
| Archer E0 | 69.2% | 99.3% | 126.5% | 151.9% | 6.53 |
| Acheron E0 | 67.8% | 93.6% | 121.6% | 144.6% | 6.80 |
| Dr. Ratio E0 | 67.0% | 92.9% | 111.0% | 131.5% | Outside range |
| Saber E6 | 83.4% | 114.0% | 136.2% | 152.0% | 6.24 |
| GI median | 79.9% | 105.8% | 130.4% | 156.0% | 6.37 |
| HSR median | 69.2% | 99.3% | 126.5% | 151.9% | 6.53 |

## Interpretation

- Saber E0 and E6 scored the same to one decimal at every tested budget even though the damage anchors changed. These are synthetic builds, independent of any saved account.
- CRIT balance matters. Archer at seven useful rolls scored 139.4% at a requested 50% CRIT Rate share and 151.9% at 62.5%. Dr. Ratio stayed below 140% in this grid. The test does not establish his maximum.
- These results apply to the tested ATK/CRIT setups. They do not measure farming time, drop probabilities, off-piece flexibility, speed breakpoints, HP/DEF scaling, break or reaction specialists. A 90% roll need not be equally common in each game. Simulation bounds in the data do not cover these differences.
- Keep the scoring formula unchanged. Before tuning, repeat on unseen characters with mixed roll budgets around 6–7, varying roll quality and alternate viable teams. Check for a consistent difference across these cases before adjusting either reference search.

## Reproduce

Use BuildVerse engine revision `db5e8e7` with both local engines installed. The [recorded trials](docs/high-end-parity.jsonl) contain synthetic gear totals, references, scores and Genshin score intervals. There are no player IDs. The summary checks grid completeness, roll counts, reference consistency, score validity and monotonic best scores.

```sh
python3 audit_high_end.py --summary < docs/high-end-parity.jsonl
python3 audit_high_end.py > /tmp/buildverse-trials.jsonl
python3 audit_high_end.py --summary < /tmp/buildverse-trials.jsonl
```
