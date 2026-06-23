# GI.ai
Full HVAC Insulation Estimation System producing Formal Quote proposals from Mechanical Drawing/Spec PDFs. 

---

## Backend — `estimate-api`

FastAPI service deployed to Cloud Run, fronted by Cloudflare, per the
Deployment & Productization Addendum (June 17, 2026). The LLM reads specs and
emits a structured takeoff; a deterministic `PricingEngine` prices it in pure
Python against a per-tenant pricebook the model never sees.

**The one rule:** engine ≠ pricebook. Everything in `app/engine/` is
publishable. GI's real numbers live only in a gitignored `*.pricebook.json`
(dev) or Secret Manager (prod). The repo ships only the schema and a synthetic
example. CI (`.github/workflows/leak-check.yml`) fails the build if a real
pricebook or any known GI pricing constant is ever committed.

**Bring-your-own pricebook:** a tenant can `PUT /pricebook` their own book
(validated against `pricebook.schema.json` before storage); it then drives their
estimates, overriding GI's default. Uploaded books are stored privately
(gitignored dev dir / private GCS in prod) and never committed. `GET /pricebook`
returns a summary (version + counts), never the rates.

**Quotes:** `POST /quotes` prices a takeoff (with optional per-quote
`adjustments` — unit-price overrides, travel cost, OH&P/contingency rates) and
renders two artifacts to the private quotes bucket, returning signed links: a
**customer PDF proposal** (lump-sum: scope + total + exclusions, no breakdown)
and an **internal XLSX takeoff** (full breakdown for the estimator).

### Quickstart
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
pytest -q
uvicorn app.main:app --reload
```

### Auth gate (config switch, not a rewrite)
`AUTH_MODE` in `.env`: `cloudflare` for the gated launch (Access allow-list),
`firebase` for multi-tenant custom claims later, `dev` for local only.

### Cloud resources
Review `scripts/provision_gcp.sh`, then run it yourself — it creates billable
resources and expects GI's real pricebook in Secret Manager, never in git.
