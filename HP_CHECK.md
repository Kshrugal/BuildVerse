# HP scaling and the 5.94-point gap

The original comparison mixed different CRIT distributions and different amounts of flat HP into the same investment band. It also exposed a real search problem. Several Genshin ceilings improved after moving more upgrades between HP%, CRIT and secondary stats than the original search allowed.

| Median Genshin score minus median Star Rail score | v0.12 | v0.13 |
|---|---:|---:|
| Original mixed builds, 5.8 to under 6.2 maximum rolls per slot | +5.94 | +4.84 |
| Matched HP and CRIT splits, exactly 6.0 per slot | +1.92 | +0.86 |

Each row compares versions on the **same inputs**. Changing the test alone reduced the measured gap before any scoring change. The matched result does not erase the remaining 4.84 points on the original sample. Neither test estimates farming time.

## What changed in scoring

For HP and CRIT builds, the search tries multiple upgrades in each direction while preserving all four starting lines per piece. A transfer can use another piece to route around an excluded main stat. The search can trade excess recharge and mastery into the HP/CRIT pool. Each challenger has to beat the prior ceiling on the same 1,000 draws and pass the rotation check. A higher ceiling reduces an above-reference score for the same player damage. There is no cross-game factor.

| Fixed rotation | Previous ceiling DPS | New ceiling DPS | Gain |
|---|---:|---:|---:|
| Yelan | 28,387 | 28,711 | 1.14% |
| Furina | 21,616 | 21,849 | 1.08% |
| Hu Tao | 36,147 | 37,373 | 3.39% |
| Neuvillette | 49,273 | 51,128 | 3.76% |

The 0% and 100% anchors were unchanged. Neuvillette was checked separately because his zero-recharge mixed builds failed the rotation gate. Star Rail still runs Fribbels directly.

## How the comparison works

The original group contains Yelan, Furina and Hu Tao against Blade, Castorice and Mydei. For the mixed comparison, we replayed the original rounded scores with the new ceiling, keeping the original characters and per-character medians. The original high-band median was based on just 8–17 qualifying builds per character. The three Star Rail character medians ranged from 110.48 to 133.93.

For the paired check we gave every character the same per-slot investment in HP%, CRIT Rate and CRIT DMG, respectively, in six scenarios. Each item has four distinct starting lines and five upgrades. DEF and DEF% fill the two non-target rolls. The following values are maximum-roll equivalents averaged across slots.

| HP% | CRIT Rate | CRIT DMG | Genshin median | HSR median |
|---:|---:|---:|---:|---:|
| 0.9 | 1.7 | 3.4 | 134.24 | 127.88 |
| 0.9 | 2.5 | 2.6 | 132.14 | 135.83 |
| 1.7 | 1.7 | 2.6 | 133.26 | 130.80 |
| 1.7 | 2.5 | 1.8 | 128.26 | 134.18 |
| 0.9 | 3.4 | 1.7 | 110.14 | 111.27 |
| 1.7 | 0.9 | 3.4 | 125.56 | 112.15 |

We took each game's median across characters for each split, then the median of those six medians. The difference changes sign by split. Even at fixed investment, a CRIT-heavy allocation can work well for one team and poorly for another. This small diagnostic sample does not support forcing every setup to a common score.

Run `python3 verify_parity.py` to check the [saved results](docs/hp-check.json) and historical inputs. With the engines installed, `python3 audit_hp.py` runs the paired scenarios again. The older mixed and energy snapshots are historical v0.12 data.
