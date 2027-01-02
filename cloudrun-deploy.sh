#!/bin/bash
# Build the image with Cloud Build and roll it out to Cloud Run with the hosted limits.
# Usage: PROJECT=buildverse-kuzv74 ./cloudrun-deploy.sh [tag]
set -euo pipefail
cd "$(dirname "$0")"
PROJECT=${PROJECT:?Set PROJECT to the Google Cloud project id}
REGION=${REGION:-us-central1}
TAG=${1:-$(git rev-parse --short=12 HEAD)}
IMAGE="$REGION-docker.pkg.dev/$PROJECT/buildverse/buildverse:$TAG"
gcloud builds submit --project="$PROJECT" --region="$REGION" --config=cloudbuild.yaml \
  --substitutions=_TAG="$TAG" \
  --service-account="projects/$PROJECT/serviceAccounts/buildverse-build@$PROJECT.iam.gserviceaccount.com" \
  --gcs-source-staging-dir="gs://${PROJECT}_cloudbuild/source"
# One instance at most, scale to zero, CPU only while serving. Concurrency 20 covers
# page and image requests. Cloud Run stops routing to an instance whose CPU is pegged, so
# the server runs one sim per game, and a Genshin sim runs 3 single-threaded gcsim
# processes at a time (GOMAXPROCS=1), leaving headroom on the 4 vCPUs.
gcloud run deploy buildverse --project="$PROJECT" --region="$REGION" --image="$IMAGE" \
  --service-account="buildverse-run@$PROJECT.iam.gserviceaccount.com" \
  --max-instances=1 --min-instances=0 --cpu=4 --memory=2Gi --timeout=300 --concurrency=20 \
  --cpu-throttling --execution-environment=gen2 --set-env-vars=BUILDVERSE_HOSTED=1,BUILDVERSE_SIM_SLOTS=1,BUILDVERSE_GC_PARALLEL=3,GOMAXPROCS=1,GOGC=250,BUILDVERSE_SIM_CACHE_BUCKET=$PROJECT-simcache
