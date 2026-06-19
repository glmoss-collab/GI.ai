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
