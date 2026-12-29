# First-Home Purchase as a Multi-Objective Optimisation — Model v3.0

**Buyer:** couple, first home buyers (PPR), $227k gross household income, ~$300k liquid savings
**Market:** Logan City / Brisbane south (QLD), December 2026
**Status:** all regulatory parameters verified against official sources on 2026-12-30

---

## 1. Executive summary

Your v2.0 formalisation was structurally sound — the APRA buffer, HEM floor, LMI
capitalisation and FHOG-timing corrections were all right. Model v3.0 improves it in
four places that **change the answer**, not just the notation:

1. **Fact corrections (2026 reality):** FHBG income caps were *removed* (Oct 2025);
   Help to Buy is *inaccessible* to you ($165k joint cap vs your $227k); the APRA
   buffer is 3pp (not 1.5–3pp); new homes get a *no-value-cap* duty concession;
   Marsden's duty was overstated in v2.0 ($22.3k, not $30k+); Cornwall is not
   "dominated" — it is *infeasible* on funding and serviceability.
2. **Three structural theorems** that collapse the search space analytically
   (§4): the optimal repayment policy is the greedy offset sweep; the deposit
   fraction is (T, I)-irrelevant given an offset; and guarantee/shared-equity
   schemes cannot improve (T, I) beyond what your own cash achieves. What remains
   of the "optimisation" is a 2-dimensional human choice: **how much house, and
   how much lifestyle**.
3. **Objective repair for shared equity:** Boost to Buy *dominates the stated
   objectives* (T, I) while being nearly worthless in substance for a fast-repaying
   buyer — because the government share falls due **when the mortgage is repaid**,
   and full buyback is **blocked for the first 2 years**. v3.0 therefore reports a
   second front on *honest* objectives (T_own, C_own) that include the buyback.
4. **A validated implementation** (`first_home_pareto.py`): duty functions reproduce
   the QRO's own published examples to the cent; the amortisation, offset and
   equivalence claims are unit-tested; 80 enumerated strategies; rate/growth/
   income-shock scenario analysis.

**Headline results (base case: hold rates, 100% surplus sweep):**

| Strategy | T (mortgage-free) | I (interest) | T_own (own 100%) | C_own (cash to own) |
|---|---|---|---|---|
| Magellan (new) + BTB 30% + 2% deposit | **0.58 y** | **$1.7k** | 2.00 y | $567.3k |
| Magellan (new), no scheme, 20% deposit | 1.92 y | $14.9k | **1.92 y** | **$568.6k** |
| Magellan (established), no scheme | 2.17 y | $18.6k | 2.17 y | $602.9k |
| H&L package $700k (new) | 3.08 y* | $21.2k | 3.08 y | $738.0k |
| Kingston $775k | 4.17 y | $65.4k | 4.17 y | $867.0k |
| Chatswood $790k | 4.42 y | $71.7k | 4.42 y | $890.7k |
| Marsden $810k | 4.50 y | $77.1k | 4.50 y | $918.7k |

\* includes 11 months of construction. The property ladder costs **≈ +1.07 years and
+$140k per extra $100k of house** (local fit). Boost to Buy saves ≈ $1.3–2.0k over
two years in expectation — a rounding error against its constraints.

---

## 2. Problem statement (v3.0)

### 2.1 Sets and horizons
- Properties `j ∈ J`: the 5 listings (new/established variants split where relevant)
  + one house-and-land archetype. Time `t` in months from **decision date**
  (construction time included for H&L).
- Schemes `a ∈ A`: none · FHBG · Boost-to-Buy with government share
  γ ∈ {10%, 15%, 20%, 25% (established), 30% (new)}. Help to Buy: excluded
  (income cap $165k < $227k).
- Loan products `ℓ ∈ L`: variable + 100% offset · 3-year fixed (no offset,
  $10k/yr extra-repayment cap) then variable.
- Deposit fractions `d`: 20% (no LMI), 10% (LMI), 5% (FHBG), 2% (BTB).

### 2.2 State dynamics (month t)
```
B_t  = loan balance (gross)          o_t = offset balance
N_t = B_t − o_t                      (net debt — interest is charged on max(N_t, 0))
W_t = home value = P_j · (1+g_ω)^t   (scenario ω ∈ {0%, 3%, 6%} p.a.)
```
Variable-rate path `r_t(ω_R)`: hold 6.0% · ease (−75bp over 24m) · shock (+125bp
from month 12 over 24m). Fixed product: 6.29% for 36 months.

### 2.3 Objectives
- **Stated:** min T = inf{t : N_t ≤ 0}; min I = Σ interest charged.
- **Honest (shared-equity-aware):**
  min T_own = inf{t : N_t ≤ 0 **and** γ·W_t settled};
  min C_own = deposit + B_0 + purchase costs + I + (build rent/interest)
  + buyback(γ·W_{T_own}) + fees − grants.

### 2.4 Constraints
- **APRA serviceability:** amort(B_0, 360, r+3%) ≤ net income − max(HEM, living).
- **Funding feasibility:** savings ≥ deposit + costs (+ reserve ≥ 3 months
  of obligations).
- **Scheme rules (verified):** price caps ($1M FHBG/BTB), income caps
  ($232k BTB joint — you are $5k under), FHOG only for new < $750k,
  BTB: no auction/off-the-plan, buybacks in ≥5pp steps, blocked < 2 years.
- **Stress test (reported, not filtering):** 6-month 50% income shock at month 15.

---

## 3. Corrected facts (v2.0 → v3.0), with sources

| # | v2.0 assumption | Verified reality (Dec 2026) | Effect |
|---|---|---|---|
| 1 | APRA buffer r+3% | **Correct** — retained at 3pp in APRA's Nov 2026 macroprudential update | none |
| 2 | HEM ≈ $3.5–4k /mo | Reasonable; used as the *serviceability floor only* (actual living costs modelled separately at $2.5k, sensitivity $1–4k) | refinement |
| 3 | LMI capitalised into loan | Correct — standard practice | kept |
| 4 | FHOG paid 1–3 months post-settlement, can't fund deposit | Correct (QLD pays after you move in) | kept: inflow at t = 3 (+build) |
| 5 | — | **FHBG income caps removed 1 Oct 2025** (were $125k/$200k); ~$1M SEQ price cap | FHBG now universally available to you — but see Thm 2: it doesn't help (T, I) |
| 6 | Boost to Buy: buyback at market value | Correct, plus rules v2.0 missed: **share falls due when the mortgage is repaid**; full/below-5% buyback **blocked first 2 years**; ≥5pp increments; no auction/off-the-plan; ~2,000 places total | central to §4.3 |
| 7 | — | **Help to Buy income cap $103k/$165k** | you are ineligible — removed from A |
| 8 | Marsden > $800k → "full stamp duty ~$30k+" | **Wrong:** above $800k the *home* concession still applies — duty at $810k is **$22,300** | corrected |
| 9 | Cornwall "strictly dominated" | **Worse than dominated — infeasible:** needs ~$427k upfront (>$300k savings) and fails APRA serviceability | removed from fronts |
| 10 | Established duty: $0 ≤ $700k, partial to $800k | Correct; exact taper = **$1,735 per $10k band**; **new homes: no value cap**, duty = max(0, full − $38,025) (contracts ≥ 1 May 2025) | validated to the cent against QRO examples |
| 11 | FHOG $30k new homes | Correct, < $750k value cap; extended beyond 30 June 2026 (no end date announced) | kept |
| 12 | "ε-constraint over α ∈ [0,1] per T_max grid" | Unnecessary machinery — see Theorem 1: the greedy sweep dominates every policy on (T, I); α survives only as the **lifestyle knob** | algorithm simplified |
| 13 | Rates "5.89–6.19%" | **Cash rate rose to 4.85% (Nov 2026)**, held Dec 2026; best variable+offset ≈ **6.0%**, 3y fixed ≈ 6.29% (inverted) | parameters updated |
| 14 | Expected-value across growth scenarios | Kept, but reported as mean **with min/max** and the honest front computed per scenario | risk visible |

Sources: [QRO first home concession](https://qro.qld.gov.au/duties/transfer-duty/concessions/homes/first-home) ·
[QRO concession rates](https://qro.qld.gov.au/duties/transfer-duty/calculate/concession-rates) ·
[QRO first home (new home) concession](https://qro.qld.gov.au/duties/transfer-duty/concessions/homes/first-home-new-home) ·
[QLD FHOG](https://www.qld.gov.au/housing/buying-owning-home/home-buyers-financial-help/first-home-owner-grant) ·
[FHOG eligibility](https://qro.qld.gov.au/property-concessions-grants/first-home-grant/eligibility) ·
[FHOG extension](https://aplacetocallhome.initiatives.qld.gov.au/initiatives/extending-the-$30,000-first-home-owner-grant) ·
[Boost to Buy overview](https://www.treasury.qld.gov.au/policies-and-programs/home-ownership/boost-to-buy/overview) ·
[Boost to Buy rules & traps](https://www.huntergalloway.com.au/boost-to-buy-qld) ·
[Boost to Buy legal analysis](https://empirelegal.com.au/blog/boost-to-buy-qld) ·
[FHBG expansion Oct 2025](https://www.resolvefinance.com.au/2025/08/home-guarantee-scheme-extension-effective-1-october-2025) ·
[ABC on FHBG changes](https://www.abc.net.au/news/2025-09-10/first-home-buyers-options-increase-cotality-data/105753254) ·
[Help to Buy](https://firsthomebuyers.gov.au/australian-government-help-buy-scheme) ·
[APRA Nov 2026](https://www.apra.gov.au/news-and-publications/update-apras-macroprudential-settings-november-2026) ·
[RBA Dec 2026](https://www.rba.gov.au/media-releases/2026/mr-26-33.html) ·
[variable rates](https://www.money.com.au/home-loans/interest-rates/variable-rate) ·
[FHSS](https://firsthomebuyers.gov.au/first-home-super-saver-scheme) ·
[scheme comparison](https://lowdeposithomes.com.au/first-home-buyer-schemes-compared)

---

## 4. Structural theorems (the actual modelisation improvement)

### Theorem 1 — Policy collapse: the greedy offset sweep is optimal
*Claim.* With a variable-rate loan and a fee-free 100% offset account, the policy
that sweeps **all** surplus cash into the offset every month pathwise-dominates every
other feasible policy on **both** (T, I).

*Proof sketch.* Interest in month t is `r/12 · max(N_t, 0)`. N evolves as
`N_{t+1} = N_t(1+r/12) − C_t` where C_t is total cash applied. Since
`r/12 = ∂I/∂N_t > 0` and surplus has a guaranteed alternative return of only
~4.3% < r, every dollar not swept in month t leaves a strictly larger N_{t'} for
all t' > t, hence strictly more interest and a weakly later crossing of zero.
Paying in earlier is monotonically better (no arbitrage exists between offset
and repayments — they are the same account economically). ∎

*Consequence.* The 360-dimensional repayment policy e_t of v1.0 and the
α-vs-T_max ε-constraint machinery of v2.0 are unnecessary: for the stated
objectives there is nothing to optimise in the policy space. The single
remaining continuous choice is the **lifestyle parameter** α (share of surplus
swept vs consumed) — and *that* trade-off is the genuine Pareto curve worth
looking at (chart `alpha_curves.png`): for Magellan (new), sweeping 100% gives
T = 1.9y / I = $15k, while spending all surplus gives T ≈ 18y / I ≈ $150k.

### Theorem 2 — Deposit-offset equivalence (guarantee schemes don't improve T, I)
*Claim.* Given total cash X at settlement, every split between deposit and
offset yielding the same net debt N_0 = B_0 − o_0 achieves the same (T, I),
up to LMI and fees.

*Proof.* By Theorem 1's recursion, (T, I) depend on the path of N_t only.
A 5% deposit with FHBG (no LMI) and a 20% deposit with the same total cash
produce identical N_0. ∎

*Verified numerically:* FHBG @ 5% and no-scheme @ 20% for Magellan return
T = 1.9167y and I = $14,857.87 **identically** (unit-tested).

*Consequence.* **FHBG is a liquidity tool, not a (T, I) tool.** With $300k
savings you don't need it — except as a hedge (see §7.2: it removes LMI at 5%,
useful only if you'd otherwise be < 20%).

### Corollary — Product ranking
A fixed-rate loan without offset is dominated by variable+offset whenever the
fixed rate ≥ variable rate and surplus is large: for Magellan 20%, fixing for
3 years costs **$83.7k vs $14.9k interest** (5.6×) because ~$9k/mo of surplus
earns only 4.3% instead of offsetting 6%. Fixing is insurance against rate
shocks, priced at ≈ $69k here — the shock scenario only adds ~$9k to the
variable strategy. **Do not fix.**

### Theorem 3 — Shared-equity distortion (why the stated objectives mislead)
*Claim.* Boost to Buy strictly dominates the stated objectives (T, I) — smaller
N_0 — but its honest cost C_own differs from no-scheme only by
`γ·P·(E[(1+g)^T] − (1+r_eff)^T-ish) ≈ ±$2k`, while it **adds** constraints:
T_own ≥ 24 months (buyback block), growth exposure, income-cap risk, place
lottery, no-auction rule.

*Numerically (Magellan new, hold rates, g = 3%):*
BTB30: T = 0.58y, I = $1.7k, **T_own = 2.00y, C_own = $567.3k** (g=0: $556.8k;
g=6: $578.1k). No scheme: T = T_own = 1.92y, C_own = $568.6k (growth-invariant).
Expected saving ≈ **$1.3k**; the growth bet swings ±$11k.

*Consequence.* Any Pareto front reported **only** on (T, I) would crown
Boost-to-Buy "optimal" — a modelling artefact, not a financial fact. v3.0
therefore emits three fronts (§6).

---

## 5. Model, complete

**Decision vector** (all discrete after the theorems):
`(j, a∈A, ℓ, d)` — property, scheme bundle, product, deposit fraction.
**Policy:** α = surplus sweep fraction (the only continuous knob; the stated
objectives want α = 1).

**Funding at settlement:**
```
duty_j = 0                                (new home, any price — concession $38,025 ≥ full duty)
       | 0                                (established, P ≤ $700k)
       | home_duty(P) − 1,735·⌊(800k−P)/10k⌋   (established, 700k < P < 800k)
       | home_duty(P)                      (established, P ≥ 800k)
B_0 = P − d·P − γ·P + LMI(LVR)      LMI = 0 if LVR ≤ 80% or scheme exempts
costs = duty + conveyancing + fees + inspections + moving
o_0 = savings + FHSS benefit + pre-settlement saving − deposit − costs
     (− construction-period interest and rent for H&L)
```

**Monthly recursion:** interest on max(N, 0) at r_t; scheduled repayment
re-amortised on rate changes (kept ≥ 12-month horizon); surplus =
net income (growing 2%) − living − ownership costs (inflating 3%) − repayment;
swept α·surplus into offset; FHOG inflow at t = 3 (+build).

**Buyback phase (BTB):** after N_t = 0, surplus accumulates until it covers
γ·P·(1+g)^t + fees and t ≥ 24; T_own recorded then.

**Scenario lattice:** rates {ease, hold, shock} × growth {0, 3, 6%} ×
income shock (6 months at 50% from month 15) — reported as mean, min, max.

**Self-tests (all pass):** duty(650k)=$0, duty(730k)=$6,555, duty(850k)=$24,100,
full_duty(1.75M)=$81,150, new_duty(1.75M)=$43,125 (all QRO's own examples);
amort(460k, 360, 6%)=$2,756.6; closed-form T for constant payments; and
the deposit-offset equivalence of Theorem 2.

---

## 6. Results

### 6.1 The three Pareto fronts
1. **Stated objectives (T, I):** a single point — Magellan-new + BTB30 + 2%
   deposit (T = 0.58y, I = $1.7k). *This is the front your v2.0 would have
   output — and it is a mirage (Theorem 3).*
2. **Stated objectives, no shared equity (the practical front):** Magellan-new,
   no scheme, 20% deposit, variable+offset (T = 1.92y, I = $14.9k). All other
   properties/products/deposits are dominated.
3. **Honest objectives (T_own, C_own):** two points — the no-scheme Magellan
   (1.92y, $568.6k) and BTB20 (2.00y, $566.5k): BTB buys ~$2k of expected
   saving at the price of a 2-year block, a ±$11k growth bet, the $232k income
   cap ($5k of headroom — one promotion away from a compliance problem), and
   a place lottery.

### 6.2 Property ladder (no scheme, 20% deposit, variable, hold rates)

| Property | Price | Duty | Net debt N_0 | T | I | C_own | Feasible |
|---|---|---|---|---|---|---|---|
| Magellan (new) | $575k | $0 | $271k | **1.92 y** | **$15.0k** | **$568.6k** | ✓ |
| Magellan (est.) | $575k | $0 | $272k | 2.17 y | $18.6k | $602.9k | ✓ |
| H&L archetype | $700k | $0 | $305k | 3.08 y† | $21.2k | $738.0k | ✓ |
| Kingston | $775k | $17.3k | $489k | 4.17 y | $65.4k | $867.0k | ✓ |
| Chatswood | $790k | $19.7k | $507k | 4.42 y | $71.7k | $890.7k | ✓ |
| Marsden | $810k | $22.3k | $530k | 4.50 y | $77.1k | $918.7k | ✓ |
| Cornwall | $1.75M | $74.0k | — | — | — | — | **✗ funding** |

† includes 11 months construction. Marginal cost of house: **+1.07 years,
+$140k per +$100k price** (fit excluding Cornwall).
Chatswood is dominated by Kingston (duty +$2.4k, body corporate ~$2.9k/yr).
Magellan-new beats Magellan-established by **$34k** (FHOG $30k + lower
running costs) — *if and only if* it is genuinely "new" (never occupied):
**verify this with the agent first.**

### 6.3 Sensitivities (all pass stress tests)
- Rate paths (ease/hold/shock): I ranges $10k–$24k for Magellan-new;
  T ranges 1.7–2.2y. The variable strategy survives the +125bp shock.
- Income shock (6 months at 50%): liquidity stays ≥ 0; T slips ~0.3y.
- Growth bet (BTB30): C_own $556.8k / $567.3k / $578.1k at g = 0/3/6%
  vs no-scheme constant $568.6k.
- Living costs $1k/$2.5k/$4k per month: T = 1.5/1.9/2.4y for Magellan-new —
  the result is robust to lifestyle assumptions.

---

## 7. Strategy recommendations

### 7.1 If the objectives really are (T, I)
Buy the **cheapest structurally sound, genuinely new** dwelling you'd actually
live in — here: **Magellan Rd townhouse (if new)** — with **20% deposit,
variable + 100% offset, no scheme, sweep 100%** of surplus. You are
mortgage-free in **~1.9 years** paying **~$15k** total interest. Keep a 3-month
reserve. Do not fix. Do not use BTB (near-zero expected gain, real constraints).
FHBG is irrelevant at 20% deposit (Theorem 2).

### 7.2 If you want optionalities
- **FHBG @ 5% deposit** is the *option* to keep ~$86k liquid at zero (T, I)
  cost (Theorem 2) — useful if a renovation/kids/opportunity-fund matters more
  than the ledger, or if you'd rather not commit all savings.
- **BTB @ 20–30%** is the option to keep even more liquid, at the cost of the
  growth bet, the 2-year block and cap risk. Expected value ≈ +$1–2k. Only
  rational as *insurance against not being able to fund the purchase* — which
  your savings already cover.
- **FHSS**: $15k each this financial year (before 30 June) nets ~$4.5k
  tax benefit, usable at settlement — free money if you're 6+ months from
  buying; not worth distorting timing otherwise.

### 7.3 What actually moves the objectives
1. **Price of the house** (dominant: $140k + 1.07 years per $100k).
2. **Genuinely-new vs established** under $750k (FHOG + $0 duty ≈ $30–56k).
3. **Variable+offset and 100% sweep** (vs fixed: ~$69k; vs partial sweep:
   years).
4. Nothing else. Schemes, deposit size, term length: (T, I)-neutral given
   the offset (Theorems 1–2).

### 7.4 Due-diligence list (would change the numbers)
- Confirm Magellan's "new" status (FHOG + duty hinge on it) with the agent,
  in writing; the QRO eligibility tester is the authority for duty.
- Kingston and Marsden: flood searches + real insurance quotes ($2k–5k/yr
  swings ~$1–3k of I and the reserve test).
- Body corporate for Chatswood/Magellan (assumed $730/qtr, $2.5k/yr).
- Boost to Buy: duty treatment of the government's equity share, current
  Round-2 availability (500 places, first-come-first-served), and the SEQ
  allocation status — confirm with QRIDA (1800 623 946) before relying on it.
- Loan specifics: confirm the offset is fee-free 100%, redraw unlimited;
  get real LMI quotes if exploring < 20% without FHBG.
- Income cap horizon: you are $5k under the BTB joint cap — a single
  promotion breaks eligibility (there's a 25%-over-for-2-years review trigger).

### 7.5 Model limitations
- Ownership costs (rates, insurance, maintenance) are estimates per listing;
  they shift C_own by a few $k but not the front's shape.
- No rent-vs-buy counterfactual (you've decided to buy — outside scope).
- Nominal dollars (no discounting): with mortgage rate 6% > savings 4.3%,
  nominal I is the right minimand anyway (Thm 1).
- Price guides are from your earlier session (Domain blocks scraping);
  refresh before deciding — the ladder slope converts price changes directly.
- FHOG timing, BTB place availability and income-cap indexing are policy
  variables that can change; the model takes them as parameters.

---

## 8. Files

| File | Contents |
|---|---|
| `first_home_model_v3_spec.md` | this document |
| `first_home_pareto.py` | implementation (self-testing; rerun with `python3 scripts/first_home_pareto.py`) |
| `pareto_results.csv` | all 80 strategies × scenario metrics |
| `pareto_front.png` | stated-vs-honest fronts, dominated cloud, property ladder |
| `alpha_curves.png` | the lifestyle-vs-mortgage frontier (the real trade-off) |
| `scenario_sensitivity.png` | rate paths, growth bet, living costs |
| `cashflow_recommended.png` | recommended strategy: B_t, o_t, N_t, cumulative interest |

All parameters are constants at the top of the script — change any
assumption (price, income, rate, living costs, deposit, scheme set) and rerun;
self-tests will still gate the duty/amort maths.
