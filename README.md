# GI.ai

Single-tenant, local-first mechanical insulation estimating for Guaranteed Insulation.

**Status:** M0–M3 in tree — geometry + pricing core, takeoff aggregation, native PDF canvas, local SQLite API.
**Next:** M4 (quote generation + Rhodes/KSU fixtures), M5 (bid dashboard).

See `docs/GI-AI_BUILD_PLAN_2026-08-21.md`.

## Native takeoff (kills the CALC1 copy/paste loop)

Trace duct on the drawing. Every run carries size + LF. SQFT is derived from the same wrap-allowance formula the XL Duct Calc already stated (`(2*(W+H)+11)/12` rect, `(πD+11)/12` round). Export writes `Job_Config` / `CALC1` / `calc2`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest tests/ -q

# API on 127.0.0.1:8787 (SQLite under data/)
PYTHONPATH=packages/core:. uvicorn apps.api.main:app --host 127.0.0.1 --port 8787

# Canvas (Vite proxies /api)
cd apps/web && npm install && npm run dev
```

Open http://localhost:5173 — demo grid is pre-calibrated at 1 ft/square. Upload a PDF, click **Calibrate** on the graphic scale bar, then **Trace**. Keys `1`–`9` swap size. `⌘Z` undo. **Export Excel**.

```python
from giai_core.geometry import sqft
from giai_core.config import load_rates
from giai_core.pricing import price_blanket, Adhesive

sqft("10x10", 100)  # 425.0  — (2*(10+10)+11)/12 * 100

rates = load_rates()  # SYNTHETIC example; point GIAI_RATES_PATH at your book
price_blanket(9810, Adhesive.FSK_TAPE, travel_hours_from_athens=1, rates=rates)
```

Rates are arguments, never literals. CI (`.github/workflows/leak-check.yml`) fails the build if a known GI pricing constant is committed. Fill Job Config in the UI from your sheet.

## What M0 replaces

`_EST(8-20-26).xlsx` — 61 hand-typed SQFT/LF cells across CALC1 and calc2, plus the Job_Config roll pricing block. Geometry is `giai_core.geometry`. Money is `giai_core.pricing` plus a rates file.

Two material paths share SQFT and diverge on money:

| | Blanket (CALC1) | Board (calc2) |
|---|---|---|
| Scope | Concealed wrap | Exposed / exterior |
| Unit | Rolls (config `roll_sqft`) | Square feet |
| Price | Adhesive-tier roll + travel $/roll/hr | Flat $/SQFT |

## Estimate API (Cloud Run pipeline)

The original FastAPI service in `app/` still extracts specs via Claude and prices a structured takeoff against a per-tenant pricebook. It is **not** on the daily takeoff path. See the Deployment addendum for Cloud Run; local estimating uses the takeoff canvas above.

```bash
cp .env.example .env
uvicorn app.main:app --reload
```
