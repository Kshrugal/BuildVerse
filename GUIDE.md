# BuildVerse

Open **Start BuildVerse.command** on this Mac and visit [the local showcase](http://127.0.0.1:8765/). Select a game and import a public UID. Choose a character and team, then select **+ Compare**. Repeat for friends. **Simulation details** shows exactly what the app evaluated. The comparison image omits UIDs but includes nicknames.

## Roster and team editing

UID lookup is limited to publicly showcased characters. Changing a showcase and refreshing keeps previously seen characters as dated snapshots. **Import file** merges equipped character builds from a Fribbels optimizer save or Genshin GOOD export under the UID in the form. Matching IDs are replaced. Unequipped inventory, unsupported characters and unrecognized items are excluded. Files without a full stat sheet show the available gear and simulation output. The local profile cache is stored under `.cache` and selection and team settings in browser storage. **Remove** clears that profile and its saved teams on this Mac.

**Edit team & gear** lists known items first. **Use account builds** loads matching teammates and leaves unavailable ones at their preset settings. Star Rail follows Fribbels' max-level, trace, teammate and relic assumptions, including its fixed attack sequence. Genshin uses account artifacts and talents for loaded teammates. A replacement teammate without an imported build uses a sample gear setup from the rotation library. The character and weapon selectors are limited to catalog entries and matching paths or weapon classes. Use **Restore preset** to undo simulation changes. No edits are sent to a game account.

Changing the Genshin lineup switches to a 90-second custom script. Review the proposed actions before simulating. Slots 1–4 follow the editor order. Separate actions with commas and turns with semicolons. For example, `2 skill, burst; 3 skill; 4 skill, burst; 1 skill, attack:4, burst`. A preset can contain more sophisticated game-specific conditions. Inspect the actual gcsim input and warnings under **Simulation details**.

## Measuring teammate impact

- In Genshin, edit a teammate on a preset and open **Simulation details**. BuildVerse reruns the original teammates on that rotation with the same lead, equipment and random seeds. The percentages measure changes in personal and whole-party DPS. A different action script changes timing too, so the app skips that comparison. The editor offers a matching preset when all four characters and their constellations qualify. A constellation below a preset requirement leaves the edited team unranked.
- The party table compares equipped artifacts with the 100% personal damage reference. It shows total DPS, healing per second and time-averaged normalized shield HP where available. These [gcsim party measurements](https://github.com/genshinsim/gcsim/blob/f5fcd806d62a716db6ea22f5fe4c5b8bdfa7e451/pkg/agg/overview/overview.go) include teammates. Small differences can be sampling noise. This does not grade Genshin healer or shielder quality.
- In Star Rail, edited teams and alternate presets are compared with Fribbels’ default teammates using the same lead, eidolons and light cone. **Simulation details** shows how much the combo and the 100% reference each changed. Buff, healing and shield buttons appear for roles defined by the installed Fribbels engine. Each uses its own default teammates or your explicit party edits. These scores stay outside the DPS board.
- Compare assigns places separately within each game. Scores remain sorted by the displayed benchmark for convenience. The [calibration guide](CALIBRATION.md) explains the separate measures of farming and player rarity.

## Why scores change with teams

[Fribbels measures a build relative to a team and rotation](https://github.com/fribbels/hsr-optimizer/blob/main/docs/guides/en/benchmarks.md). Genshin presets can change reaction ownership, buff uptime, energy needs, field time and the reference artifact set. Even with identical equipped artifacts, both personal damage and the damage of the three reference builds can move.

- **Build benchmark** runs the Genshin lead with its default team and rotation. Compare, PNG export and automatic stat weights use this result. The lead’s constellation, weapon level and refinement are honored. If the default cannot be scored, it stays unranked.
- **Selected team** runs a separate simulation when you switch presets or edit teammates. It evaluates the equipped build and all three references under the selected conditions. Click the team score for its rotation details, or the build benchmark for default details. Custom action scripts remain previews.
- **Use default team** preserves lead edits. **Restore preset** in the editor clears the edits. Rarity always uses the imported build. Star Rail still uses the Fribbels score for its active team.

## Understanding a low score

Open **Simulation details**. Compare personal DPS with the character’s reference, then check field time, skill and burst counts, and delays. The [gcsim warning collector](https://github.com/genshinsim/gcsim/blob/f5fcd806d62a716db6ea22f5fe4c5b8bdfa7e451/pkg/agg/warnings/warnings.go) flags a delay category when team waits average at least one second per run. The table also shows shorter character waits.

The leveling preview adds the remaining main-stat values from gcsim's artifact tables. It holds artifact rarity and existing substats fixed and reuses the equipped run's seeds. The stat-gain chart separately compares three extra maximum rolls of each stat on the equipped build. These hypothetical gains are not additive. They do not guarantee a legal upgrade on any particular piece.

## Reading the results

The benchmark measures progress between three damage values for one character. For example, with a 10,000 DPS baseline and a 20,000 DPS reference, 15,000 DPS earns 50 benchmark points and deals 75% of reference damage. A low personal DPS can score highly in a rotation that gives that character little field time.

The board withholds grades outside the reference range. Custom Genshin scripts, incomplete artifact sets, insufficient constellations, non-cooldown simulation warnings and sampling margins above 10 points also prevent ranking. The margin cutoff is a display rule. Cooldown warnings are flagged separately. Cooldown flags remain visible on eligible default scores. Unranked builds cannot contribute to the score pool.

**Auto** uses the pinned Fribbels stat weights for Star Rail. Genshin probes the reference build with six maximum rolls of each percentage stat or Elemental Mastery. Positive personal DPS gains are divided by the largest gain and rounded to quarters. This estimates offensive value for the selected rotation and can miss energy breakpoints, healing, shields or team utility. Manual choices stay active until you select Auto. Substat weights only affect gear scores.


Both games use the [Fribbels grade table](https://github.com/fribbels/hsr-optimizer/blob/56c2d970d4a260047a5aa11bc257174734efb879/src/lib/scoring/dpsScore.ts) and piecewise linear interpolation. The baseline, benchmark and upper reference correspond to 0%, 100% and 200%. Below 40% the upstream table has no letter. The comparison sorts by this score. Substat mode is separate.

- Star Rail runs the [Fribbels engine](https://github.com/fribbels/hsr-optimizer/tree/56c2d970d4a260047a5aa11bc257174734efb879). All accounts start with the engine default team.
- Genshin runs [gcsim](https://github.com/genshinsim/gcsim/tree/f5fcd806d62a716db6ea22f5fe4c5b8bdfa7e451) on your equipment and three reference builds. Selected level, talents, constellation, weapon, teammates and rotation are held constant. The reference set comes from the selected test rotation. Main stats are inferred from its artifact stats and alternative mains are sampled. Custom rotations without a preset use the equipped set as a starting point. The baseline has no substats. The middle reference follows the [KQM five-star artifact distribution](https://compendium.keqingmains.com/) with 40 average rolls. Each stat gets two fixed rolls. Twenty extra rolls are allocated with at most twice the number of eligible slots per stat. The search samples 16 legal starting layouts per allocation strategy and refines sands, goblet and circlet choices. These are five-star reference budgets even for lower-rarity imports. Mixed-rarity reference sets and non-artifact assumptions can differ from KQM. This is a BuildVerse estimate. The upper estimate uses 45 maximum rolls with five upgrades per piece. Both enforce four distinct starting stats and exclude the main stat on every artifact.
- The search probes all ten roll types and compares candidates at 96 iterations. For each roll budget it tests moving one upgrade between existing substats on one piece. It retests up to three finalists plus the original winner on a separate 256-seed batch before final evaluation. Final runs use 1,000 trials each with separate reproducible seed sequences. The approximate 95% sampling range uses four Bonferroni-adjusted normal intervals (mean ± 2.498 standard errors). We evaluate the endpoints through both segments of the score formula. Overlapping anchor intervals prevent ranking. The range excludes search and model uncertainty. Indistinguishable or reversed anchors and results materially exceeding the estimated ceiling are unranked. Warnings about energy and action availability can indicate a poor rotation. Genshin estimates are a BuildVerse adaptation. Search is not exhaustive and grade parity does not establish equal farming difficulty or population percentiles.
- Artwork is from official game assets distributed via Fribbels, StarRailRes and Enka. No AI-generated game art is used. BuildVerse is an unofficial fan tool.

## Maintenance

Python 3 and curl are required. The server listens on loopback only. UID imports go to Mihomo or Enka. Imported profiles stay local. Use **Refresh** to pick up changes after provider caching. Results are computed locally and cached in memory.

The installed runtime is inside the ignored engines directory. For a new checkout on Apple Silicon, run `bash setup-engines.sh` with git and internet access. The script fetches the pinned repositories, checks the Node and gcsim release hashes, installs locked dependencies and builds the TypeScript adapter. To rebuild just the adapter, use `sh build-engine.sh`. Rebuild the gcsim adapter with `bash build-seeded.sh`. Run `python3 -m unittest test_rank test_combat` and `engines/bin/node test.js` for the offline checks. Public example character fixtures contain no account identifiers.

The upstream Fribbels MIT license is in engines/fribbels/LICENSE.md. The local Go adapter in seeded.go uses the upstream gcsim library under its [AGPL license](https://github.com/genshinsim/gcsim/blob/f5fcd806d62a716db6ea22f5fe4c5b8bdfa7e451/LICENSE). The installed engine source trees and dependencies are local and are not bundled for redistribution.

See [Farming and player rarity](CALIBRATION.md) for data sources, score sharing, duplicate handling and limitations.
