# BuildVerse guide

## Showcase

Pick a profile on the left of the top bar and a character from the roster next to it. The showcase follows the Fribbels card layout and is tinted with a color taken from the portrait:

- **Portrait and weapon.** A tall portrait with the equipped weapon or light cone art below it. Art comes from the game files mirrored by Enka.Network (Genshin splash art) and StarRailRes (Star Rail portraits). Neither game ships animated versions of these, so the static art gets a gentle float and follows the pointer slightly. Reduced motion in system settings turns this off.
- **Fan art.** Hover the portrait and click **Art** to use fan art instead: paste a direct image link and the artist's name. The credit shows on the portrait and in saved images. Please don't use AI-generated art. **Use official art** switches back.
- **Stats and score.** Element, rarity, level and in-game stats, then the DPS benchmark with your damage, the 100% reference, the team and the rotation.
- **Pieces.** Each artifact or relic with its main stat, substats, roll count (the › marks) and its grade. Genshin also shows how many rolls went into each stat.

Under the card, the **DPS benchmark scale** shows where your build sits between 0% and 200%, with the grade thresholds Fribbels uses. **Save image** exports the card and scale as a PNG.

Click **Score** on any piece to inspect each substat’s points. **Relic SPD weight** is saved per Star Rail character and profile. Auto respects the active weights. 100% counts SPD at full value and 0% ignores SPD substats. Neither changes actual speed or the DPS benchmark. **Substat grades** offers presets and custom weights.

## Teams and rotations

The benchmark always uses the team in the card. Automatic Genshin selection checks up to five compatible candidates in the same role. It runs short resource checks with main stats alone and a balanced reference, taking the first rotation that passes. It never compares candidate grades. Choosing a preset explicitly skips this step.

- **Rotation** lists the Fribbels team presets (Star Rail) or gcsim rotations (Genshin) for the character. Picking one reruns the benchmark.
- **Edit team** changes teammates, their constellations or eidolons and their weapons, and the lead's weapon. **Use account builds** loads teammates from your imported roster.
- Genshin prioritizes presets that match all four characters and their constellations. Other teams use a 90-second preview with character-specific actions where available. Custom scripts and generated rotations use the equipped lead set for each reference. Imported teammates keep their gear and talents. Missing builds use samples chosen by constellation, role, teammate overlap and weapon.

The 0%, 100% and 200% references always run with your team, so a stronger team raises your damage and the references together. **Details** shows the teammate impact: how much your lead's damage changes with the preset's teammates.

If the Genshin baseline stalls without substats, the app can try Energy Recharge sands on the 0% build alone. The card tells you when this happens. Your actual gear, the 100% reference and the ceiling stay unchanged.

A preview can show an approximate percentage without a letter grade or comparison placement. A preset that assumes higher constellations, overlapping targets, or energy and stamina waits above 5% of any run also loses its grade. The 5% threshold is a BuildVerse safeguard. Choose **Details** to inspect the run or **Retry** after a temporary error.

## Details

**Details** opens the full calculation:

- The three reference damages and your own, with a 95% sampling range for Genshin.
- Team damage, field time, skill and burst counts per character.
- Which stats would add the most damage to your current gear.
- The reference main stats and roll allocations, and the exact gcsim configurations.
- For Star Rail, the Fribbels combo breakdown and any support-role benchmarks (buffs, healing, shields) Fribbels defines for the character.

Notes under the score point out unfinished artifacts, such as a circlet at +16.

## Compare

**Compare** shows every build you added, from either game, side by side. Switch to **Substat grades** to compare pieces instead. **Export PNG** saves an image to share.

## Troubleshooting

- **No characters.** Turn on the character showcase and show character details in game, then click **Refresh**. Enka and Mihomo can take a few minutes to update.
- **Character not supported.** gcsim has no preset for some Genshin characters. Use **Edit team** to pick teammates. A standard rotation is used, or write your own.
- **Slow first score.** Genshin searches the reference builds with gcsim, which takes about 10 to 20 seconds. Results are cached while the app runs.
