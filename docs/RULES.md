# GI.ai — Canonical Estimation Rules

*The "brain." How Guaranteed Insulation actually bids. Ported from the
`hvac-insulation-estimator` skill (May 2026) and the Estimation Core & Migration
Plan (June 17, 2026). This is the source of truth the engine and tests validate
against.*

> **Leak rule:** This file ships in the public repo. It describes the *structure*
> of GI's pricing, never the numbers. Real rates — the OH&P percentage, roll
> tiers, all-in unit prices — live only in a gitignored `*.pricebook.json` (dev)
> or Secret Manager (prod). If you ever need to write a real constant to explain
> a rule, write the *name* of the rule instead. CI (`leak-check.yml`) fails the
> build if a known GI pricing constant appears in any tracked file.

---

## 1. Scope filter — runs before pricing (non-negotiable)

GI bids **external mechanical insulation only**. The following are **always out
of scope** and must be surfaced in an Exclusions section, never priced:

- Duct **liner** (internal acoustic/thermal lining)
- Plumbing insulation (Division 22)
- Fire sprinkler piping
- Underground piping

Getting this wrong is how you bid work GI doesn't do. The filter runs *before*
pricing — out-of-scope items are separated from the takeoff and reported as
recommended exclusions. **Never silently drop an item**; an excluded item is
reported, not deleted.

> **Open conflict to adjudicate:** the May-2026 skill includes a priced "Duct
> Liner (SF)" section, while the June-2026 plan lists duct liner as always
> out-of-scope. The engine follows the **plan** (excluded). If GI does in fact
> bid external duct liner as wrap, reclassify it under a duct-wrap category so it
> isn't caught by the internal-liner exclusion.

Engine implementation: `app/engine/rules.py:apply_scope_filter`.

---

## 2. Two estimation modes

| | QUICK (default, ~95%) | DETAILED (~5%) |
|---|---|---|
| Origin | Ellysse's training-guide workflow | Jim's 40-yr institutional method |
| Pricing | All-in per-unit rates, flat adders, OH&P markup | Perimeter-indexed duct, size-nested piping w/ per-EA fittings, bid-history all-in rates |
| Use for | Daily commercial **and ALL residential/multifamily renovation** (apartments, dorms, student housing) regardless of size | Institutional new construction only (labs, hospitals, UGA-style) |
| Engineer profiles | Not applied (flat pricing) | Applied before pricing |

**Critical rule:** multifamily/residential renovation is *always* QUICK even when
size or owner would suggest DETAILED — DETAILED-mode SF pricing under-scopes
per-unit repetitive ductwork by ~50%.

### 2.1 Mode-selection signals

Switch to **DETAILED** if **any** of:
- Engineer profile match (e.g. Newcomb & Boyd on UGA)
- Building type = lab / research / medical-research
- Estimated size over the large-project threshold
- Dual-section spec split (§3.12 mech room + §3.13.A exterior)
- Multi-system piping (CHW / HW / cooling tower / glycol / refrigerant > 2")
- Institutional / government owner
- Explicit user request

**Counter-signals force QUICK regardless of the above:**
- Building type in {apartment, dorm, multifamily, student_housing, *_renovation}
- Per-unit DX/split with no central plant
- Condensate-drain-only pipe schedule with a large dwelling-unit count

Engine implementation: `app/engine/rules.py:select_mode`.

---

## 3. Bid-scope confirmation (do this first, before reading specs)

Spec books show the *full* project; only the customer knows GI's *bid boundary*.
Confirm up front:
- **Who is the customer** — GC-direct vs HVAC sub
- **Which buildings/units** are in this bid
- **Any phasing splits**

Project total ≠ bid scope.

> **Lesson (KSU Place, May 2026):** an estimate bid all 138 units when GI's actual
> scope was one sub's 96-unit portion. Wrong scope made the whole estimate
> meaningless. Use as a QUICK-mode scope-confirmation fixture.

---

## 4. Spec reading rule

Read **BOTH** §3.02 (Execution/Installation) **AND** §3.03 (Schedule) of every
pipe and duct insulation spec. The schedule gives material/thickness; the
execution clause adds scope (e.g. PVC jacket requirements). Prefer **spec over
drawing note over default**, and record any conflict as an ambiguity.

> **Lesson (KSU Place):** missing the PVC jacket called out in §3.02.H =
> **$42,200 underbid on a $189,600 quote.**

---

## 5. Engineer profiles (DETAILED only)

A detected engineer/client maps to override rules (`engineer_profiles.json`).
Profiles override generic defaults *before* pricing. QUICK mode ignores profiles.

Example — **Newcomb & Boyd / UGA**: drawing general notes govern duct thickness
(drawing wins over spec on conflict); PVC-all-pipe; VentureClad exterior-only;
mech-room board spec; cellular glass vs phenolic preferences.

---

## 6. Pricing & quote rules

- **Labor is embedded in all-in unit prices, never a separate bid line.** Adding a
  computed labor line double-counts. Labor *hours* may be *derived* from the
  takeoff for crew scheduling (internal only) — the engine returns derived hours
  but never adds their cost to the bid.
- **Contingency** is added to the materials+labor subtotal. Rate is a pricebook
  config value (`contingency_rate`); GI's standard is the value carried in the
  real pricebook.
- **OH&P** markup applies in QUICK mode at the rate carried in the pricebook
  (`ohp_rate`). DETAILED mode uses bid-history all-in rates with profiles applied.
- **Always add `outdoor_unit_adder`** to any project with outdoor condensing units
  (ACCU / RTU / condenser), even when the spec is silent. Per-unit amount comes
  from the pricebook.
- **Standard deduct options** on every detailed bid (selling tools to hit a
  budget): e.g. "exclude PVC jacket in concealed above-ceiling areas," "standard
  white PVC in lieu of custom color." Deducts reduce base + contingency
  proportionally. *(Generation not yet implemented — see Open Items.)*
- **Waste is in the unit price, not the quantity.** Unit prices already include
  GI's standard waste allowance. Do not inflate raw LF/SF by a waste factor.
- **Project/building size is NOT a pricing input.** GI bids in phases, so a major
  commercial warehouse PH1 can land at the same number as a full dentist-office
  reno. Size only ever influences *mode selection* (§2.1), never a price factor.
  What must stay unambiguous is **material & quantity per bid scope** — see the
  `material_summary` rollup in §7. *(Decided with Garrett, June 2026.)*
- **Unit consistency is enforced.** Every takeoff line's unit must match the unit
  its pricebook entry prices in; a mismatch (e.g. `lf` priced as `sqft`) fails
  loud rather than silently underbidding.
- **Per-quote adjustments (the estimator's "sliders").** An optional `Adjustments`
  may override, for one quote only: per-spec all-in unit prices, the OH&P+profit
  rate, the contingency rate, and a flat travel/mobilization cost. Absent fields
  fall back to the pricebook. Because labor is embedded in the all-in unit price,
  the *labor lever is the unit-price override* — there is no separate labor line to
  scale. Adjustments never touch the stored pricebook; they apply at price time.

> **Validation anchor (UGA Rhodes Bldg 1503 / J424):** the skill produced
> **$163,741** vs Jim's hand estimate **$163,760** — 0.01% match. Use this project
> as the DETAILED-mode regression fixture once the real pricebook is loaded.

---

## 7. Bid math implemented by the engine (QUICK mode)

Sequence in `app/engine/pricing_engine.py`. All rates are read from the
pricebook; none are hardcoded.

```
1. scope filter        → keep in-scope items; report excluded items
2. material_subtotal   = Σ (unit_price × quantity)        # unit_price may be Adjustments-overridden
3. outdoor_unit_total  = outdoor_units × outdoor_unit_adder
4. subtotal            = material_subtotal + outdoor_unit_total + travel_cost   # travel from Adjustments
5. contingency         = subtotal × contingency_rate     # rate may be Adjustments-overridden
6. ohp                 = subtotal × ohp_rate              # QUICK markup; rate may be overridden
7. total               = subtotal + contingency + ohp
   derived_labor_hours = Σ (labor_hours_per_unit × quantity)   # internal only
```

The engine also emits a **`material_summary`**: every priced line collapsed into one
row per `(category, spec_key, unit)`, with quantity and extension summed. This is
the per-project material & quantity view an estimator verifies against the actual
bid scope; `Σ material_summary.extension == material_subtotal` by construction.

**Documented modeling choice:** contingency and OH&P are applied as **parallel
adders on the subtotal** (neither compounds on the other). The source plan lists
them as two separate adders without specifying compounding; this reading is the
simplest and is the one the tests lock in. **Revisit and confirm against the
Rhodes ($163,741) and KSU Place fixtures with the real pricebook before
production** — if those fixtures only reconcile with a compounding order
(`ohp = (subtotal + contingency) × ohp_rate`), change step 6 accordingly and
update the rule here.

DETAILED mode (perimeter-indexed duct, size-nested piping, engineer profiles) is
**not yet implemented** — it routes through the same QUICK math today and is
flagged. It needs the real pricebook and the Rhodes fixture to build correctly.

---

## 8. Determinism & injection immunity

The engine takes a structured takeoff + a pricebook and nothing else — no text
input, no model call. The same takeoff and pricebook yield a byte-identical
estimate every time, which is exactly why adversarial instructions buried in a
spec PDF cannot move a number. Spec/drawing reading happens upstream (the LLM
extractor); pricing is pure Python. See `tests/test_injection_immunity.py`.

---

## 9. Open items (not yet encoded)

- [ ] DETAILED-mode pricing (perimeter-indexed, size-nested, engineer profiles)
- [ ] Engineer-profile override data (`engineer_profiles.json`), starting with
      N&B/UGA + multifamily_renovation
- [ ] Deduct-option generation
- [ ] Rhodes J424 ($163,741) + KSU Place regression fixtures (require real pricebook)
- [ ] Confirm contingency/OH&P ordering against those fixtures
- [ ] Resolve the duct-liner scope conflict (§1) with Garrett
