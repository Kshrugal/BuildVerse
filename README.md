# BuildVerse


Compare **Honkai: Star Rail** and **Genshin Impact** builds side by side. Import public UIDs, try different teams and weapons, then share a comparison card with friends.

**[Download for Apple Silicon Mac](https://github.com/Kshrugal/BuildVerse/releases/latest/download/BuildVerse-Mac.zip)** · [Detailed guide](GUIDE.md)

![Star Rail character showcase with relic scores and combat stats](docs/showcase.png)

## Get started

1. Unzip the download. You’ll need Python 3, Git and an internet connection.
2. Open **Start BuildVerse.command**. First launch downloads and builds the simulation engines. Allow several minutes and a few GB of disk space.
3. Choose a game, enter a UID and select **Import UID**. Pick a character and click **+ Compare**. Repeat for your friend, then open **Compare**.

Keep Terminal open while playing with builds. Press Control+C there to stop the server.

![Comparing Star Rail relics and Genshin artifacts](docs/comparison.png)

## Check published rankings

Choose **Rarity → Check leaderboards** for one or both games. No community score files are needed. For automatic checks, open **Fribbels ranks** or **Akasha ranks** on a character and enable **Auto-check this profile**.

Fribbels publishes a limited top list. Akasha may require browser verification. The [leaderboard guide](CALIBRATION.md#published-leaderboards) explains the limits and single-profile import.

## Compare farming difficulty

Open **Rarity** and choose one or two complete public builds. **Estimate farming** models the random drops needed to match each slot. Try the 95% comparison to see how much one exceptional piece affects the estimate.

For player comparisons, choose **Export this score** and share the JSON file with a friend. Load their file under **Player scores**, then rerun the estimate. The [calibration guide](CALIBRATION.md) explains which scores qualify and why the app waits for enough peers.

## Find your next upgrade

Open **Simulation details** on a Genshin build to check field time and energy delays, preview leveling unfinished artifacts and compare the estimated DPS gain from different stats. The [guide](GUIDE.md) explains the five-star reference and sampling ranges.

## What the scores mean

[Fribbels](https://github.com/fribbels/hsr-optimizer) powers Star Rail benchmarks. Genshin estimates use [gcsim](https://github.com/genshinsim/gcsim). Auto weights use Fribbels character data or simulated Genshin stat gains. Genshin uses the default team for the comparison grade. Changing teammates produces a separate team score in Showcase. Star Rail follows the selected Fribbels team. Custom Genshin scripts are unranked previews. Matching percentages don’t guarantee equal farming difficulty. **Rarity** estimates relative standing when enough comparable profiles are saved.

Open **Simulation details** to see how a teammate change affects damage with the same lead. Genshin shows individual DPS and party output. Star Rail offers separate support benchmarks where Fribbels supplies a preset. **Rarity → Estimate farming** compares expected five-star drops without changing anyone’s grade.

UID lookup uses public showcases through Enka and Mihomo. For more characters, import a GOOD or Fribbels export. Akasha lookups send the selected Genshin UID to Akasha. Fribbels matching runs locally. BuildVerse does not upload your gear.

Unofficial fan project. Game art and trademarks belong to their respective owners.
