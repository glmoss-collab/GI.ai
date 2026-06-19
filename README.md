# GI.ai

Full HVAC Insulation Estimation System producing Formal Quote proposals from Mechanical Drawing/Spec PDFs.

---

# estimate-api

Backend for **guaranteedinsulation.ai** — FastAPI on Cloud Run, fronted by
Cloudflare. The LLM reads specs/drawings and produces a structured *takeoff*;
a deterministic `PricingEngine` turns that takeoff into a priced estimate in
pure Python.

## The one architecture rule

**Engine ≠ pricebook.** Everything in `app/engine/` is publishable. GI's actual
numbers live only in a `*.pricebook.json` that is gitignored (dev) or in Secret
Manager (prod). Pricing is computed in code and is never sent to or returned by
the model — which is also what makes it immune to prompt injection in the specs.

## Local run

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # fill in values
uvicorn app.main:app --reload
pytest -q
```

## Layout

```
app/
  main.py            FastAPI app + router wiring
  config.py          env-driven settings
  deps.py            auth gate (dev | cloudflare | firebase)
  routers/           health, projects (uploads), estimates
  engine/            PUBLISHABLE — models, pricing_engine, pricebook loader
  services/          gcs, firestore, bigquery, claude_extract (extraction only)
pricebooks/          schema + synthetic example (real books are gitignored)
tests/               pricing determinism + injection-immunity
scripts/provision_gcp.sh   review, then run, to create cloud resources
.github/workflows/leak-check.yml   blocks GI numbers from being committed
```

## Deploy

```bash
gcloud run deploy estimate-api --source . \
  --region "$GCP_REGION" --no-allow-unauthenticated
```

Then point Cloudflare at the Cloud Run URL and lock the origin so only
Cloudflare can reach it.
