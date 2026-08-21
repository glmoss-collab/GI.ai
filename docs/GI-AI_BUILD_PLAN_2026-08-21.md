# GI.ai — Build Plan: Native Takeoff + Bid Dashboard

*Written 2026-08-21. Supersedes the takeoff portions of `GIai_Estimation_Core_and_Migration_Plan.md` (Jun 17) and `Action-Plans/GI-AI_ACTION_PLAN.md` (Jul 9). Those remain correct about the engine and the rules; this one adds the thing neither of them had — a takeoff surface — and cuts the SaaS machinery.*

---

## 0. Read this first

Your own `00_WORKFLOW_AUDIT.md`, Finding 4: **"Plans outrun execution."** Five action plans exist in `Dev/Action-Plans/`. The `_REORG_PLAN` was never run. The GCP first deploy is still ❌. FLNSMDFR is blocked on a two-line fix.

M0 geometry + pricing, M1 takeoff aggregation, M2 canvas, and M3 local API are in this repo. Tests in `tests/test_geometry.py`, `test_legacy_workbook.py`, `test_takeoff.py`, and `test_takeoff_api.py` lock the CALC1 math. **M0–M3 land in this repo:** geometry, takeoff aggregation, native canvas, local SQLite API.

The rule for every milestone below: it is not finished until it is committed and pushed. Not "working on my machine."

---

## 1. Decisions locked (2026-08-21)

| Decision | Choice | Consequence |
|---|---|---|
| Where tracing happens | **Native canvas inside GI.ai** | No Bluebeam, no $440/yr, no CSV round-trip. ~3 weeks of real work. |
| Tenancy | **Single-tenant, local-first** | Delete tenancy code. Kills audit bugs #1, #5, #6, #7 outright. SQLite + local files. Add tenancy back only if GI.ai is ever sold to another sub. |
| Dashboard scope | **All four**: pipeline + due dates, win/loss + lead source, quote history + versioning, material ordering | Bid board replaces PlanHub's; lead-source attribution answers the $1,999 question next August. |
| Cloud | **None in the estimating loop** | Cloud Run stays only as a future backup target. Nothing in the daily path needs the network. |

---

## 2. The insight this whole plan rests on

`_EST82026.xlsx` has 27 hand-typed SQFT/LF values in CALC1 row 1, 27 more in calc2 row 1, and 7 round-duct values in AF1:AL1. **All 61 are one function of two variables.**

```
rectangular:  sqft_per_lf = (2 × (W + H) + allowance) / 12
round:        sqft_per_lf = (π × D + allowance) / 12
```

Fitting your tables: the first differences are exactly ⅓ per 2" of size — confirming the linear form. The implied `allowance` is where it gets interesting:

- The **CALC1 / calc2 tables** imply an allowance drifting between **10.08" and 10.40"** across the row. Hand-typed and hand-rounded over time.
- The **XL Duct Calc** (`CALC1!AD20:AD23`) states **11.0"** explicitly as a formula: `=SUM(size×2, 11) × (1/12)`.
- **CALC1 and calc2 disagree with each other** on the very first bucket: size 20 is `4.20` on one sheet and `4.18` on the other.
- Round duct is rounded to the nearest **half foot**, which under-measures 22" round by **2.7%**.

This is the same failure your audit already flagged in a different costume: *"three pricebooks that disagree on the same SKU ($2.52 / $4.10 / $4.50)."* Same disease, different file.

**Quantified impact** on a representative 1,750 LF mixed commercial takeoff:

| | Total SQFT | Rolls | Blanket | Board @ $17/SF |
|---|---|---|---|---|
| Legacy tables (~10.2") | 9,693.6 | 33 | $18,975 | $164,792 |
| Engine default (11.0") | 9,810.3 | 33 | $18,975 | $166,775 |
| **Delta** | **+116.7 (+1.20%)** | **0** | **$0** | **+$1,983** |

Roll rounding absorbs the difference on blanket. On board it is real money — about **$2,000 per $165K of exposed work**, in your favour, every job, currently being left on the table.

`packages/core/giai_core/geometry.py` ships `DEFAULT_ALLOWANCE_IN = 11.0` and `LEGACY_ALLOWANCE_IN = 10.2`, with `tests/test_legacy_workbook.py` asserting the engine's departure from every legacy cell stays inside a reviewed tolerance. Change the constant and the tests tell you exactly what moved.

> **Needs your call before M3 ships:** is the true allowance 11", or is it thickness-dependent (1½" wrap vs 2" wrap vs board)? Right now it is one constant for everything. If it varies by material, `sqft_per_lf()` takes a thickness argument and the tests get a second axis.

---

## 3. The two pricing paths, named correctly

The workbook never labels these. The program must.

| | **BLANKET** (legacy CALC1) | **BOARD** (legacy calc2) |
|---|---|---|
| Scope | Concealed duct wrap | Exterior / exposed |
| Unit | Rolls @ 300 SQFT | Square feet |
| Price | Roll price by adhesive + $100/roll/hr travel from Athens | Flat $/SQFT (currently $17) |
| Base rates | FSK FSK_TAPE base · Wire banding WIRE_BANDING base · Mastic MASTIC base | $17.00 |

Both consume the *same* SQFT/LF geometry. Only the money differs. That is why `geometry.py` and `pricing.py` are separate modules and always will be.

**Accessories carried over, with honesty about what is unverified:**

| Item | Rate | Unit | Status |
|---|---|---|---|
| Diffusers | $65 | each | Confirmed (CALC1 AO1) |
| Outdoor unit AJAC | $500 | each | Confirmed (calc2 AN1); matches the skill's `outdoor_unit_ajac` rule |
| Grease duct wrap (3M) | $17 | per SQFT | Confirmed (CALC1 AP1, calc2 AO1) |
| Condensate drain | $8 | per LF, 30 LF/unit | calc2 AM — units plausible, unverified |
| "Drains" | $6 | ? | **CALC1 AN1 multiplies a bare count by 6 with no unit label. Resolve before trusting.** |
| "Cassettes" | $5 | ? | **CALC1 AQ1, same problem. $5/each is implausibly low.** |

---

## 4. Architecture

Local-first. Nothing in the daily estimating loop touches the network.

```
giai/
├── packages/core/giai_core/     # framework-free Python. The brain.
│   ├── geometry.py              # ✅ DONE — sqft_per_lf, DuctSize, tag parsing
│   ├── pricing.py               # ✅ DONE — price_blanket, price_board, rates
│   ├── takeoff.py               # M1 — TakeoffItem, bucket aggregation
│   ├── rules.py                 # M4 — port from hvac-insulation-estimator SKILL.md
│   ├── quote.py                 # M4 — line items, deducts, contingency, OH&P
│   └── config/                  # rates as JSON, versioned, never hardcoded
├── apps/api/                    # FastAPI on 127.0.0.1. No auth, no CORS, no tenancy.
│   └── db.py                    # SQLite. One file. Backed up to GCS nightly, later.
├── apps/web/                    # React 19 + Vite + TS
│   ├── canvas/                  # M2 — the takeoff surface
│   └── dashboard/               # M5 — bid board
└── tests/                       # ✅ 88 passing
```

**Stack rationale, briefly:** the core stays Python because your rules, pricebook, and extraction already are. FastAPI on localhost because it gives typed endpoints with zero deployment. SQLite because a single-user estimating tool with a few thousand rows does not need Postgres, and a single file is trivially backed up. Vite dev-proxies `/api` so CORS never enters the picture.

**Delete on sight** (these are audit bugs that only exist because of tenancy): `load_pricebook(tenant=…)`, the hardcoded `tenant="gi"` in `deps.py`, `AUTH_MODE`, the Secret Manager client, the signed-URL upload dance. Local files need none of it.

---

## 5. Data model

```python
Project        id, name, gc, engineer, address, bid_due_at, status,
               lead_source, contract_value, won_at, lost_at, lost_to, notes
PlanSet        id, project_id, filename, sha256, page_count, stored_path
PageScale      id, plan_set_id, page_no, feet_per_px, calibration_points, calibrated_at
TakeoffItem    id, project_id, page_no, shape, width_in, height_in, diameter_in,
               system_type, location, material_path,   # 'blanket' | 'board'
               linear_feet, sqft, points_json, created_at
Quote          id, project_id, version, method, subtotal, contingency_pct,
               ohp_pct, total, deducts_json, snapshot_json, created_at
```

Two invariants that must be enforced in code, not convention:

1. **`sqft` is always derived, never stored as input.** It is recomputed from `points_json` + `PageScale` + the allowance constant on every read. Otherwise changing the allowance silently orphans historical quotes.
2. **`Quote.snapshot_json` is immutable and complete** — every rate, every constant, the allowance, the full item list. A quote from March must reprice identically in December even after the pricebook moves. This is what makes win/loss analysis trustworthy.

---

## 6. Milestones

### M0 — Geometry + pricing core ✅ DONE
Shipped in this commit. `geometry.py`, `pricing.py`, 88 tests including a full legacy-workbook regression fixture and the three Job_Config worked examples (Athens/FSK FSK_TAPE base, Atlanta/wire MASTIC base, Savannah/mastic (base + travel)).

### M1 — Takeoff aggregation (½ day)
`packages/core/giai_core/takeoff.py`. A `TakeoffItem` and a `Takeoff` collection that buckets by size + system + material path and totals SQFT per bucket. This is CALC1 rows 13–14 as code.

**Acceptance:** feed the collection a list of items, get back the exact table CALC1 produces, plus a `to_dict()` that the API can serve. Round-trip test: items → buckets → totals → `price_blanket` → matches a hand-computed job.

### M2 — The takeoff canvas (~2 weeks — the real work)
`apps/web/canvas/`. This is the milestone that kills the copy/paste bottleneck.

**Render:** `pdfjs-dist` renders each page to a `<canvas>`. An `<svg>` overlay sits on top at the same transform and owns every markup — SVG because hit-testing, hover, and editing a placed line are free, where canvas would mean writing them.

**Coordinates:** store markup points in **PDF user space**, not screen pixels. Transform through the page viewport at render time. Zoom, pan, and window resize then cost nothing and never corrupt stored geometry.

**Calibrate:** click two points on a known dimension, type the real distance, store `feet_per_px` on `PageScale`. Verify against the graphic scale bar and warn on >2% disagreement — a mis-calibrated page is the single most expensive error this tool can make, and it is silent.

**Trace:** pick an active size from a palette (`10x10 supply`, `24x12 return`, `14" RD OA`…), click a polyline, double-click or Escape to close. The moment the run closes: `LF × sqft_per_lf(size) → SQFT`, and the number lands in that bucket in the side panel. No copy. No paste. No spreadsheet.

**Speed features, because this is used for hours at a stretch:**
- Number keys `1`–`9` swap the active size. An estimator should never reach for the mouse to change duct size.
- The palette is per-project and remembers order of use.
- `Cmd+Z` / `Cmd+Shift+Z` undo/redo across placement, deletion, and re-tagging.
- Click a placed run to edit its length numerically — sometimes you know it is 40 feet and tracing is slower than typing.
- Running SQFT and roll count update live in the side panel. You see the job's price move as you trace it.

**Acceptance:** take one real plan set you have already bid. Trace it. The total must land within 3% of what you actually installed, and the whole thing must take less time than the PlanHub → copy/paste → spreadsheet loop it replaces. If it does not, the canvas is not done.

### M3 — Local API + persistence (2–3 days)
FastAPI on `127.0.0.1:8787`, SQLite. Endpoints for projects, plan-set upload (a local file copy, not a signed URL), page scale, takeoff items, quotes. Vite proxies `/api`.

**Acceptance:** close the browser, reopen it, and a half-finished takeoff is exactly where you left it — including scale calibration.

### M4 — Quote generation (~1 week)
Port the rules from `hvac-insulation-estimator/SKILL.md` into `rules.py`: scope filter, QUICK/DETAILED mode selection with counter-signals, 10% contingency, 19.4% OH&P, the embedded-labor invariant, the `outdoor_unit_ajac` auto-add, standard deducts.

**This unblocks the #1 item from your July audit.** Build the two regression fixtures *before* the engine code:
- **Rhodes J424** must reproduce **$163,741**.
- **KSU Place** must reproduce the scope boundary and the §3.02.H PVC jacket catch.

Those fixtures also settle audit bug #2 — whether contingency and OH&P compound or apply in parallel. Right now `RULES.md:157-164` says the ordering is unconfirmed, which means every detailed bid carries an unquantified error. The fixtures answer it definitively.

**Acceptance:** `pytest tests/fixtures/` green, Rhodes to the dollar.

### M5 — Bid dashboard (~1 week)
`apps/web/dashboard/`. All four:

1. **Pipeline + due dates** — every job by status (invited → estimating → submitted → won → lost), sorted by bid date, overdue in red. This is the PlanHub bid board, except it is yours and it has your quotes attached.
2. **Win/loss + lead source** — every bid tagged with where it came from (PlanHub search / PlanHub invite / GC direct / referral / other), won or lost, and the spread when known. **Backfill 12 months of history into this in M5, not later** — it is what decides the $1,999 renewal on 1 Aug 2027, and reconstructing it in July from memory will not work.
3. **Quote history + versioning** — every version of every quote, with its immutable snapshot. Reopen a job from six months ago and see exactly what you priced and why.
4. **Material ordering output** — roll counts, board SQFT, and accessory counts consolidated into a Distribution International order sheet per job.

### M6 — PDF pre-parser (~1 week, optional but high leverage)
The vector extraction from last week's review: sheet index from M-0.1, scale detection cross-checked against the graphic scale bar, size tags with coordinates, schedules as tables. Feeds the canvas — pre-populates the size palette from the tags actually on the sheet, and pre-fills the scale so calibration becomes confirmation rather than measurement.

---

## 7. Guardrails (from your own audit — still unfixed)

- **Move the repo out of iCloud.** `~/Developer/giai`, not `~/Library/Mobile Documents/…`. iCloud syncs `.git/` internals and has already been identified as a corruption risk. This is Finding 3 and it is a ten-minute fix.
- **Push at the end of every session.** The canonical estimation monorepo had no git remote at all as of 9 July.
- **Rotate the Anthropic key** that was sitting in a plaintext `.env` in iCloud, if that has not already been done.
- **One repo.** As each of the five legacy forks has its logic landed in `packages/core/`, delete it. Not archive — delete. Archiving is how you got five forks.
- **No pricing constant in code.** Rates live in `config/*.json`. `geometry.py` and `pricing.py` take them as arguments. Keep the leak-check CI that greps for GI pricing constants — that discipline is genuinely good and rare.

---

## 8. Open questions blocking specific milestones

| # | Question | Blocks |
|---|---|---|
| 1 | Is the wrap allowance one constant (11") or does it vary by insulation thickness — 1½" wrap vs 2" wrap vs board? | M3 |
| 2 | CALC1 "Drains" @ $6 and "Cassettes" @ $5 — per each, or per LF? $5/each for a cassette is implausible. | M1 |
| 3 | Is the board rate still $17/SQFT for 2026, and is it flat or size-dependent? | M4 |
| 4 | Round duct: adopt the true π formula, or keep the legacy half-foot rounding for continuity with past bids? The formula is right; the question is whether you want past and future bids comparable. | M3 |
| 5 | Do the Rhodes J424 and KSU Place source documents still exist locally, and where? The fixtures cannot be built without them. | M4 |

---

## 9. Sequence and honest estimate

```
M0  ✅ done
M1  ½ day      takeoff aggregation
M2  ~2 weeks   THE CANVAS  ← the thing you actually asked for
M3  2–3 days   local API + SQLite
M4  ~1 week    quote generation + Rhodes/KSU fixtures
M5  ~1 week    bid dashboard + 12-month history backfill
M6  ~1 week    PDF pre-parser (optional)
```

**Roughly five focused weeks to a system that replaces the spreadsheet, the PlanHub takeoff tool, and the bid board.** M2 alone — three weeks in — ends the copy/paste bottleneck.

Do not start M4 or M5 before M2 works on a real plan set. The canvas is the load-bearing wall; everything else is finish work on top of it.

---

*Working code for M0 is at `packages/core/giai_core/` with tests in `tests/`. Run `python -m pytest tests/ -q` — 88 passing.*
