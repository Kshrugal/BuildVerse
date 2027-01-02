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

- Profiles, comparisons and edits are saved in your browser. The service keeps a temporary roster in memory.
- GOOD or Fribbels imports are limited to 16 MiB online and 32 MiB locally. Online imports use a random session key with a maximum lifetime of 12 hours. Cloud Run may discard an idle instance earlier. The open tab can restore a lost session by resending the import for up to 12 hours. After a reload you may need to select the file again.
- Each gcsim run gets its own temporary folder. Changing artifacts can reuse the same reference search when the lead, weapon, talents, constellation, preset, teammates and rotation are unchanged. Player damage and gear advice are recalculated. Search trials skip unused reports and keep the original seeds and trial counts.
- Per-IP rate limits, one engine run per game at a time on Cloud Run (a few more may wait), short-lived caches for Enka, Mihomo and sim results, gzip, security headers and generic error messages.

Successful simulations can be cached in Cloud Storage for reuse across instances. Objects contain simulation output, including equipment and action configurations, without a UID, player name or session key. Cache keys include the simulation inputs, engine binaries and scoring code. A failed write leaves the simulation available. The server completes writes during the request.

Pushes to main trigger Cloud Build. The image must pass the CPU simulation, browser logic and concurrency tests before deployment. For manual deployment use `PROJECT=buildverse-kuzv74 ./cloudrun-deploy.sh`.

To try hosted mode locally after `setup-engines.sh`: `BUILDVERSE_HOSTED=1 BUILDVERSE_ORIGINS=http://127.0.0.1:7860 python3 server.py`.

## What the scores mean

**DPS benchmark.** Your damage is placed between three builds of the same character with the same team, rotation, weapon and constellations or eidolons. Only the gear changes.

| Score | Reference build |
|---|---|
| 0% | Main stats only |
| 100% | 8 rolls per piece at 80% roll quality, 2 in every substat |
| 200% | Every roll perfect |

Star Rail runs the pinned Fribbels engine. Genshin runs [gcsim](https://github.com/genshinsim/gcsim) on a five-artifact budget. A score of 140% means the build covers 40% of the gap between the 100% reference and the estimated ceiling in its own rotation.

**Piece grades.** Each artifact or relic is graded with the Fribbels relic scorer: substats in maximum rolls, times the character's stat weights, against an ideal piece for that slot. Every 5% is one grade. Star Rail uses Fribbels' weights and gives the same grades as Fribbels. Genshin weights are measured on the 100% reference build.

**Inspect your grades.** Click a piece’s Score to see the roll and weight calculation. Relic SPD weight changes Star Rail piece grades independently from combat. See [Calibration](CALIBRATION.md) and the [high-end audit](MIXED_GEAR.md) and [HP follow-up](HP_CHECK.md) for limits on comparing games.

![Comparing Star Rail and Genshin builds](docs/comparison.png)

## Data

UID lookups use [Enka.Network](https://enka.network/) and [Mihomo](https://mihomo.me/). The Mac app processes imported files locally. The hosted site sends imports to the BuildVerse server to simulate them. Only import files you have permission to use.

Unofficial fan project. Character art is the official splash art from the game files, served by Enka.Network and StarRailRes. Game art and trademarks belong to HoYoverse.
