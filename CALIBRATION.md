# Farming and player rarity

**Rarity → Estimate farming** works with one game or both. It uses the original public builds and default teams. Local edits and manual weights are ignored.

A DPS benchmark measures damage against a reference. The farming model estimates the number of random five-star drops needed to collect pieces of similar quality. Player rarity compares default scores submitted by players. These are three separate measurements.

![Farming estimate using example profiles](docs/farming.png)

## Where the data comes from

- **Genshin.** Credit to [Acheron-X and the KQ Mains and Genshin Data Gathering volunteers](https://www.reddit.com/r/Genshin_Impact/comments/ks3lz8). The [published study](https://docs.google.com/spreadsheets/d/e/2PACX-1vQdCZN4lM23LNfSU36-zEKXC7sXBzeywSGhT1JW9SlqytYXHHFNVXos1yI0UPMqSyTU7KOe36mtjK9d/pubhtml) provided 1,747 valid five-star main stats. One row lacked substats. The remaining 1,373 three-line and 373 four-line drops contained 5,611 starting lines. Run `python3 audit_drops.py path/to/LiveData.csv` on the [CSV](https://docs.google.com/spreadsheets/d/e/2PACX-1vQdCZN4lM23LNfSU36-zEKXC7sXBzeywSGhT1JW9SlqytYXHHFNVXos1yI0UPMqSyTU7KOe36mtjK9d/pub?gid=967227277&single=true&output=csv) to reproduce the aggregates. The sheet can change.
- **Star Rail.** Credit to [MrPokke and the CN community](https://mrpokke.wordpress.com/2023/08/25/relic-probabilities/). The [main-stat table](https://mrpokke.wordpress.com/wp-content/uploads/2023/08/mainstat-probability.png?w=834) supplies the slot frequencies. The [substat table](https://mrpokke.wordpress.com/wp-content/uploads/2023/08/overall-subs.png?w=475) supplies 8,486 lines. These are counts of stats, not players. We assume [20% four-line starts](https://www.brandonfowler.me/relic-odds/assumptions/) for natural drops.
- The historical studies are convenience samples. They can include selection and recording bias. Full raw records are not bundled. No player data was downloaded by enumerating UIDs. [Enka discourages bulk collection](https://github.com/EnkaNetwork/API-docs/blob/master/api.md).

## How the estimate works

1. Condition on slot and use its observed main-stat frequency. Elemental goblet and sphere counts are pooled and divided equally among seven elements. This extrapolates the older Genshin sample to Dendro. Physical goblets are separate.
2. Estimate substat draw weights by successively adjusting them to reproduce observed marginal totals after main-stat exclusions and draws without replacement. The tests check this fit on the calibration data. It is not independent validation of rare tails.
3. Enumerate all eligible four-line combinations, then combine roll values and upgrades. Three-line starts get four upgrades after unlocking the fourth line. Four-line starts get five. Assume uniform upgrade targets and equally likely tiers, with tier values approximated on a discrete scale. The matching tolerance is 0.01 weighted maximum rolls to accommodate rounding.
4. A match requires the same main stat and at least the equipped weighted substat total at full leveling. The optional 95% scenario relaxes each substat threshold by 5%. A +0 piece sets a low target. Matching gear value cannot guarantee matching DPS, especially near speed and energy breakpoints.
5. Per-slot odds condition on having that slot. For the total, divide by the number of equally likely slots, then compute the expected draws to collect all slots by inclusion-exclusion. Sum cavern and planar pools separately. Any set counts. The estimate assumes independent draws and full leveling of every candidate. Partial builds and non-five-star pieces have no combined estimate.

**Interpretation.** This is a strict replacement exercise. It ignores set restrictions, offsetting improvements across slots, synthesis, targeted crafting, rerolls, double rewards, recycling, energy costs and upgrade materials. It cannot recover time actually spent. Rare combinations can be far outside the observed sample. Read the result as model sensitivity, never as a promise or official drop rate.

## Contribute a player score

1. Import your public UID and choose the character in **Rarity**. Run the estimate and select **Export this score**. Only export your own data or data shared with permission.
2. Send that JSON to the person building the comparison pool. They can select multiple files in **Player scores**. Each file contains one default benchmark score, game, matching build metadata, rotation, model version and a random reusable contributor ID. It excludes names, UIDs and individual gear. A distinctive build or reused ID can still be recognizable.
3. Rerun the comparison. Imported scores are local to the browser. **Clear imported scores** deletes that pool. Exported files remain wherever they were saved. No central service collects results.

Use one exporter per account. The newest imported file for a contributor and character replaces the earlier one. The same browser excludes its own contributor ID. Separate installations, browser resets and reimporting removed profiles can create different IDs. Files are self-reported and can be edited. Avoid counting a local UID and an externally submitted copy of the same player.

Only ranked default simulations with the same character form, levels, talents, weapon, refinement, unlocks and rotation qualify. Cooldown flags can remain. Percentiles use midranks, require 100 eligible peers with five strictly above and below, and show an approximate Wilson sampling interval. The other game's equivalent score uses linear interpolation between ordered scores at the same percentile. It is withheld in sparse tails or when either target lacks enough peers.

This estimates standing among eligible contributors. A volunteer sample excludes unranked builds and can overrepresent invested players. To study actual farming time, collect prospective logs of all drops, energy spent, rerolls and crafting over the same period from a defined player population. Showcase snapshots alone cannot answer that question.
