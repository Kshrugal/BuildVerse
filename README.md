# BuildVerse

Grade **Honkai: Star Rail** and **Genshin Impact** builds the way the [Fribbels HSR Optimizer](https://github.com/fribbels/hsr-optimizer) does, and compare them across both games. Import public UIDs, check each piece's grade and the build's DPS benchmark, try other teams, and share a comparison image with friends.

**[Open BuildVerse online](https://buildverse-333919591481.us-central1.run.app)** · **[Download for Apple Silicon Mac](https://github.com/Kshrugal/BuildVerse/releases/latest/download/BuildVerse-Mac.zip)** · [Guide](GUIDE.md) · [How scores are calibrated](CALIBRATION.md)

![Star Rail showcase with relic grades and the DPS benchmark](docs/showcase.png)

## Get started

1. Unzip the download. You need Python 3, Git and an internet connection.
2. Open **Start BuildVerse.command**. The first launch downloads and builds the simulation engines, which takes several minutes and a few GB of disk space.
3. Pick a game, enter a UID and click **Import**. Click **+ Compare** on any character you want to line up with a friend's, then open **Compare**.

Keep Terminal open while you use the app. Press Control+C there to stop the server.

You can also open a profile straight from a link, for example `http://127.0.0.1:8765/?game=gi&uid=627445388&char=Raiden%20Shogun`.

## Web version

The same app runs on Google Cloud Run at **https://buildverse-333919591481.us-central1.run.app**. The [Dockerfile](Dockerfile) compiles the Linux engines, and [cloudbuild.yaml](cloudbuild.yaml) builds the image with Cloud Build, so no local Docker is needed.

The service runs with `BUILDVERSE_HOSTED=1` on one instance at most (4 vCPU, 2 GiB, CPU only while serving requests, 300 s timeout), and scales to zero when nobody is using it. The first visit after a quiet spell starts a fresh instance.

In hosted mode:

- Profiles, pinned comparisons and edits stay in your browser. Nothing a visitor sends is written to disk, and `/saved` and `/forget` do nothing.
- Imported GOOD or Fribbels files (up to 16 MB) are read in memory. The roster is kept for 12 hours under a random per-browser session key, so friends importing the same UID never see or overwrite each other.
- Each gcsim run gets its own temporary folder, and caches are keyed by the full request and hand out copies.
- Per-IP rate limits, one engine run per game at a time on Cloud Run (a few more may wait), short-lived caches for Enka, Mihomo and sim results, gzip, security headers and generic error messages.

Finished sim results are also kept in the Cloud Storage bucket `buildverse-kuzv74-simcache`, so a build someone already scored loads instantly, even after a cold start or a redeploy. Each object is named by a SHA-256 of the complete sim input (gear, weapon, talents, constellation, team, rotation, preset, role) plus a version salt made of `SCORING_VERSION`, the engine pins and hashes of the engines and scoring code. An object holds only the result, with no UID, name or session. Objects are deleted after 30 days, and any storage error just runs the sim. The cache is on only when `BUILDVERSE_SIM_CACHE_BUCKET` is set in hosted mode.

To deploy by hand: `PROJECT=buildverse-kuzv74 ./cloudrun-deploy.sh` builds the image with Cloud Build and rolls it out with the limits above.

To try hosted mode locally after `setup-engines.sh`: `BUILDVERSE_HOSTED=1 BUILDVERSE_ORIGINS=http://127.0.0.1:7860 python3 server.py`.

## What the scores mean

**DPS benchmark.** Your damage is placed between three builds of the same character with the same team, rotation, weapon and constellations or eidolons. Only the gear changes.

| Score | Reference build |
|---|---|
| 0% | Main stats only |
| 100% | 8 rolls per piece at 80% roll quality, 2 in every substat |
| 200% | Every roll perfect |

Star Rail runs Fribbels' own benchmark code, so your scores match Fribbels. Genshin runs [gcsim](https://github.com/genshinsim/gcsim) with the same roll budget mapped to five artifacts, so 140% means the same level of investment in both games. Picking another team or rotation changes your damage, not what the percentage measures.

**Piece grades.** Each artifact or relic is graded with the Fribbels relic scorer: substats in maximum rolls, times the character's stat weights, against an ideal piece for that slot. Every 5% is one grade. Star Rail uses Fribbels' weights and gives the same grades as Fribbels. Genshin weights are measured on the 100% reference build.

**Same grade, same meaning.** A parity audit on random drops and on real public builds from both games checks that an S or a WTF is about equally rare in each, and that builds with the same pieces get the same benchmark. See [CALIBRATION.md](CALIBRATION.md) for the details and the checks behind them.

![Comparing Star Rail and Genshin builds](docs/comparison.png)

## Data

UID lookups use public showcases through [Enka.Network](https://enka.network/) (Genshin) and [Mihomo](https://mihomo.me/) (Star Rail). For characters that aren't in your showcase, import a GOOD or Fribbels export with **File**. Everything runs locally. BuildVerse doesn't upload your gear.

Unofficial fan project. Character art is the official splash art from the game files, served by Enka.Network and StarRailRes. Game art and trademarks belong to HoYoverse.
