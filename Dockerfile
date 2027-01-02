# BuildVerse web version (Cloud Run, or any host that sets PORT). The image builds the Linux engines
# itself: gcsim with seeded draws, Node and the Fribbels benchmark bundle.

FROM debian:trixie-slim AS engines
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git libatomic1 xz-utils \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /src
# Only the inputs of the engine build, so app edits reuse this layer.
COPY locks locks
COPY run.ts seeded.go ./
COPY docker/build-engines.sh docker/runtime-modules.js docker/
RUN SRC=/src WORK=/build OUT=/out bash docker/build-engines.sh && rm -rf /build /root/.npm /root/go /root/.cache

FROM python:3.13-slim-trixie
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl libatomic1 libstdc++6 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -m -u 1000 user
ENV BUILDVERSE_HOSTED=1 \
    PORT=7860 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY --from=engines /out/engines engines
COPY *.py *.json ./
COPY public public
USER user
EXPOSE 7860
CMD ["python3", "server.py"]
