#!/usr/bin/env bash
# Review every line, then run. Idempotent: safe to re-run.
# Reads PROJECT_ID/REGION from env, falling back to your gcloud config.
set -euo pipefail

PROJECT_ID="${GCP_PROJECT:-$(gcloud config get-value project)}"
REGION="${GCP_REGION:-us-east1}"
UPLOADS_BUCKET="${UPLOADS_BUCKET:-${PROJECT_ID}-uploads}"
QUOTES_BUCKET="${QUOTES_BUCKET:-${PROJECT_ID}-quotes}"
BQ_DATASET="${BQ_DATASET:-estimating}"
SA_NAME="estimate-api"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

echo "Project: ${PROJECT_ID}  Region: ${REGION}"

echo "== Enabling APIs =="
gcloud services enable \
  run.googleapis.com firestore.googleapis.com storage.googleapis.com \
  bigquery.googleapis.com secretmanager.googleapis.com \
  --project "${PROJECT_ID}"

echo "== Firestore (Native) =="
gcloud firestore databases create --location="${REGION}" --project "${PROJECT_ID}" \
  || echo "Firestore already exists, skipping."

echo "== GCS buckets (private, uniform access) =="
for B in "${UPLOADS_BUCKET}" "${QUOTES_BUCKET}"; do
  gcloud storage buckets create "gs://${B}" \
    --location="${REGION}" --uniform-bucket-level-access --project "${PROJECT_ID}" \
    || echo "Bucket ${B} exists, skipping."
done

echo "== BigQuery dataset + estimates table =="
bq --location="${REGION}" mk --dataset "${PROJECT_ID}:${BQ_DATASET}" \
  || echo "Dataset exists, skipping."
bq mk --table "${PROJECT_ID}:${BQ_DATASET}.estimates" \
  tenant:STRING,project_id:STRING,mode:STRING,pricebook_version:STRING,line_count:INTEGER,total:FLOAT \
  || echo "Table exists, skipping."

echo "== Service account + roles =="
gcloud iam service-accounts create "${SA_NAME}" --project "${PROJECT_ID}" \
  || echo "Service account exists, skipping."
for ROLE in roles/datastore.user roles/storage.objectAdmin \
            roles/bigquery.dataEditor roles/secretmanager.secretAccessor; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_EMAIL}" --role="${ROLE}" --quiet
done

echo "== Pricebook secret (paste GI's real numbers here, NOT into git) =="
gcloud secrets create gi-pricebook --replication-policy=automatic --project "${PROJECT_ID}" \
  || echo "Secret exists, skipping."
echo "   To set a version:  gcloud secrets versions add gi-pricebook --data-file=pricebooks/gi.pricebook.json"

echo "Done. Deploy with: gcloud run deploy estimate-api --source . --region ${REGION} --service-account ${SA_EMAIL} --no-allow-unauthenticated"
