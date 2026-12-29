#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
First-home purchase as a multi-objective optimisation — Model v3.0
===================================================================
Implements the corrected formal model (see first_home_model_v3_spec.md).

Objectives (user-defined, "stated"):
    min T        : months to mortgage-free (net balance N_t = B_t - o_t <= 0)
    min I_total  : total interest paid on the mortgage (nominal AUD)
Honest auxiliary metrics (esp. for shared-equity schemes):
    T_own        : months to own 100% of the home (incl. forced government-share buyback)
    C_own        : total nominal cash committed to own it outright
                   = deposit + loan(B0, incl. LMI) + purchase costs + interest
                     + build/rent extras + buyback + fees - grants

Key structural results implemented (spec, Thm 1 & Cor. 1):
    * With a variable-rate loan + 100% offset, sweeping ALL surplus into the
      offset pathwise-dominates every other policy on (T, I) -> the policy
      space collapses to the greedy sweep; the problem is combinatorial.
    * Deposit-vs-offset equivalence: 5% deposit under FHBG == 20% deposit on
      (T, I) (same N_0) -> guarantee schemes are liquidity tools, not (T, I) tools.
    * Shared-equity distortion: Boost to Buy dominates the STATED objectives but
      its buyback (forced at mortgage repayment, blocked < 2 years, at market
      value) shows up only in T_own / C_own. Both fronts are reported.

Parameters verified 2026-12-30 (sources in spec):
    QLD duty: $0 <= $700k (established), $1,735-per-$10k taper to $800k; NEW homes
    concession with NO value cap (contracts >= 1 May 2025): duty = max(0, full - 38,025).
    QLD FHOG $30k (new homes < $750k). FHBG: income caps REMOVED 1 Oct 2025, ~$1M SEQ cap.
    Help to Buy: income caps $103k/$165k -> INELIGIBLE here ($227k household).
    Boost to Buy: 2% deposit; gov share <= 25% established / 30% new; <= $1M;
    income <= $155k/$232k; buyback >= 5pp (blocked < 2y); share falls due at mortgage
    repayment; no auction/off-the-plan. APRA buffer 3.0pp. Cash rate 4.85% (Dec 2026).

Run:  python3 scripts/first_home_pareto.py
Outputs (download/): pareto_results.csv, pareto_front.png, alpha_curves.png,
                    scenario_sensitivity.png, cashflow_recommended.png
"""

from __future__ import annotations
import math
import os
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "download"))
os.makedirs(OUT, exist_ok=True)

# ----------------------------------------------------------------------------
# 1. VERIFIED PARAMETERS (2026-12-30)
# ----------------------------------------------------------------------------
R_VAR = 0.060              # best-market variable P&I, 100% offset (range 5.7-6.4%)
R_FIX3 = 0.0629            # 3-year fixed
R_SAV = 0.043              # at-call savings (fixed-rate periods only)
APRA_BUFFER = 0.030        # APRA serviceability buffer (retained Nov 2026)
HEM = 3500                 # HEM floor for serviceability (couple, outer-Brisbane)
LIVING = 2500              # actual living costs p.m. excl. housing (sens. 1000-4000)
NET_INCOME_M0 = 14250      # net monthly income, couple $227k gross, 50/50 split
GROSS_INCOME = 227_000     # 2026 income-year taxable household income
INCOME_G = 0.02            # net income growth p.a.
COST_INFL = 0.03           # ownership-cost inflation p.a.
SAVINGS = 300_000          # liquid savings today
RESERVE_MONTHS = 3
RENT_NOW = 480 * 52 / 12   # current rent $480/wk — stops at settlement (existing)
FHOG = 30_000              # new homes < $750k only
FHOG_DELAY = 3             # months after settlement/completion
FHSS_NET_BENEFIT = 4_500   # 2 x $15k concessional contributions, 34.5% MTR
MAX_MONTHS = 480
CONVEYANCING, REG_FEES, MOVING = 2500, 1200, 2000
INSPECTIONS = {True: 400, False: 1200}   # by is_new
BTB_BUYBACK_FEE = 1500     # valuation + legal per buyback
DISCHARGE_FEE = 350
FIX_EXTRA_CAP_M = 10000 / 12

# ----------------------------------------------------------------------------
# 2. QLD TRANSFER DUTY (validated against QRO published examples)
# ----------------------------------------------------------------------------
BANDS = [(5_000, 0.0), (75_000, 0.015), (540_000, 0.035), (1_000_000, 0.045),
         (float("inf"), 0.0575)]
HOME_CONCESSION = 7_175       # PPR concession (1% on first $350k)
NEW_HOME_CONCESSION = 38_025  # first-home NEW-home concession, no value cap

def full_duty(V: float) -> float:
    duty, lo = 0.0, 0.0
    for hi, rate in BANDS:
        if V > lo:
            duty += (min(V, hi) - lo) * rate
            lo = hi
        else:
            break
    return duty

def home_duty(V: float) -> float:
    return max(0.0, full_duty(V) - HOME_CONCESSION)

def first_home_duty(V: float, is_new: bool) -> float:
    if is_new:                                    # >= 1 May 2025 contracts
        return max(0.0, full_duty(V) - NEW_HOME_CONCESSION)
    if V <= 700_000:
        return 0.0
    if V < 800_000:                               # $1,735 per $10k band taper
        amount = 1735 * math.floor((800_000 - V) / 10_000)
        return max(0.0, home_duty(V) - amount)
    return home_duty(V)

# ----------------------------------------------------------------------------
# 3. LMI (indicative all-in % of loan incl. taxes — get real quotes)
# ----------------------------------------------------------------------------
LMI_PTS = [(0.80, 0.000), (0.85, 0.007), (0.90, 0.013), (0.95, 0.029)]

def lmi_pct(lvr: float) -> float:
    if lvr <= 0.80:
        return 0.0
    for (lo, rlo), (hi, rhi) in zip(LMI_PTS, LMI_PTS[1:]):
        if lvr <= hi:
            f = (lvr - lo) / (hi - lo)
            return rlo + f * (rhi - rlo)
    return 0.029

# ----------------------------------------------------------------------------
# 4. PROPERTIES (price guides from user's prior session — VERIFY vs listings)
# ----------------------------------------------------------------------------
def P(name, pid, price, new=False, ptype="House", rates_water=5200, bodycorp=0,
      insurance=2600, maint=4900, note="", build_months=0, auction=False):
    return dict(name=name, id=pid, price=price, new=new, ptype=ptype,
                rates_water=rates_water, bodycorp=bodycorp, insurance=insurance,
                maint=maint, note=note, build_months=build_months, auction=auction)

PROPERTIES = [
    P("30/18 Magellan Rd, Springwood — townhouse (IF NEW: never occupied)", "magellan_new",
      575_000, new=True, ptype="Townhouse", rates_water=4000, bodycorp=2500,
      insurance=700, maint=300,
      note="VERIFY with agent: FHOG + $0 duty only if new/never-occupied. Guide $575k."),
    P("30/18 Magellan Rd, Springwood — townhouse (established)", "magellan_est",
      575_000, new=False, ptype="Townhouse", rates_water=4000, bodycorp=2500,
      insurance=700, maint=800, note="Assumes established. Guide $575k."),
    P("3 Brisbane St, Kingston — house", "kingston",
      775_000, rates_water=5200, insurance=3200, maint=4650,
      note="Mid-$700ks guide. Parts of Kingston flood-prone: insurance is an ESTIMATE "
           "($2k-5k); get real quote + flood search."),
    P("11/133 Chatswood Rd, Daisy Hill — house, gated estate", "chatswood",
      790_000, rates_water=5200, bodycorp=2920, insurance=2200, maint=4700,
      note="$790k NEG guide. Body corporate ~$730/qtr."),
    P("31 Brandon St, Marsden — house", "marsden",
      810_000, rates_water=5200, insurance=2600, maint=4900,
      note="Early-$800ks guide — outside first-home taper (home-concession duty only). "
           "Marsden has flood pockets — verify insurance."),
    P("1 Cornwall Cl, Springwood — large house", "cornwall",
      1_750_000, rates_water=6500, insurance=3500, maint=7000,
      note="$1.75M guide. Exceeds all scheme caps; likely fails serviceability."),
    P("New house-and-land package, Logan (ARCHETYPE, not a real listing)", "hl700",
      700_000, new=True, ptype="New H&L", rates_water=4200, insurance=2000, maint=500,
      build_months=11,
      note="Land ~$280k + build ~$420k, ~11 mo to completion; rent continues during "
           "build; duty $0 (new-home concession); FHOG $30k at completion."),
]
PROPERTIES_BY_ID = {p["id"]: p for p in PROPERTIES}

# ----------------------------------------------------------------------------
# 5. SCHEMES
# ----------------------------------------------------------------------------
SCHEMES = {
    "none":  dict(gov=0.00, min_dep=0.20, lmi_exempt=False, price_cap=None,
                  income_cap=None, deposits=[0.10, 0.20]),
    "FHBG":  dict(gov=0.00, min_dep=0.05, lmi_exempt=True, price_cap=1_000_000,
                  income_cap=None, deposits=[0.05],
                  note="5% deposit, no LMI; income caps removed 1 Oct 2025; ~$1M SEQ cap"),
    "BTB10": dict(gov=0.10, min_dep=0.02, lmi_exempt=True, price_cap=1_000_000,
                  income_cap=232_000, deposits=[0.02]),
    "BTB15": dict(gov=0.15, min_dep=0.02, lmi_exempt=True, price_cap=1_000_000,
                  income_cap=232_000, deposits=[0.02]),
    "BTB20": dict(gov=0.20, min_dep=0.02, lmi_exempt=True, price_cap=1_000_000,
                  income_cap=232_000, deposits=[0.02]),
    "BTB25": dict(gov=0.25, min_dep=0.02, lmi_exempt=True, price_cap=1_000_000,
                  income_cap=232_000, deposits=[0.02], note="Max gov share, established"),
    "BTB30": dict(gov=0.30, min_dep=0.02, lmi_exempt=True, price_cap=1_000_000,
                  income_cap=232_000, deposits=[0.02], note="Max gov share, new home"),
}
BTB_COMMON_NOTE = ("Boost to Buy: 2% deposit; buyback >=5pp, full/below-5% blocked <2y; "
                   "gov share falls due at mortgage repayment; no auction/off-the-plan; "
                   "place-limited (~2,000 total; SEQ round allocated mid-2026, Round 2 = "
                   "500 places); income cap $232k (you: $227k — tight); duty on gov share: "
                   "verify with QRIDA")

# ----------------------------------------------------------------------------
# 6. LOAN PRODUCTS
# ----------------------------------------------------------------------------
PRODUCTS = {
    "var":  dict(rate0=R_VAR, fixed_months=0, offset=True),
    "fix3": dict(rate0=R_FIX3, fixed_months=36, offset=False),
}

# ----------------------------------------------------------------------------
# 7. CORE MATH
# ----------------------------------------------------------------------------
def amort(balance, months_left, annual_rate):
    if months_left <= 0 or balance <= 0:
        return 0.0
    i = annual_rate / 12.0
    if i <= 0:
        return balance / months_left
    return balance * i / (1.0 - (1.0 + i) ** (-months_left))

def var_rate(t, scen):
    if scen == "hold":
        return R_VAR
    if scen == "ease":   # -75bp phased over 24 months
        return R_VAR - min(t, 24) / 24.0 * 0.0075
    if scen == "shock":  # +125bp phased from month 12 over 24 months
        return R_VAR + (0.0 if t < 12 else min(t - 12, 24) / 24.0 * 0.0125)
    raise ValueError(scen)

def ownership_monthly(prop, t):
    annual = prop["rates_water"] + prop["bodycorp"] + prop["insurance"] + prop["maint"]
    return max(annual, 2000) / 12.0 * (1.0 + COST_INFL) ** (t / 12.0)

def scheme_eligible(scheme_id, prop):
    s = SCHEMES[scheme_id]
    if scheme_id == "none":
        return True, ""
    if s["price_cap"] and prop["price"] > s["price_cap"]:
        return False, f"price ${prop['price']:,} > cap ${s['price_cap']:,}"
    if scheme_id.startswith("BTB"):
        if prop["auction"]:
            return False, "auction purchases not allowed under Boost to Buy"
        if prop.get("build_months", 0) > 0:
            return False, "construction/off-the-plan not allowed under Boost to Buy"
        if GROSS_INCOME > s["income_cap"]:
            return False, f"income ${GROSS_INCOME:,} > cap ${s['income_cap']:,}"
    return True, ""

# ----------------------------------------------------------------------------
# 8. SIMULATOR
# ----------------------------------------------------------------------------
def simulate(prop, scheme_id, product_id, dep_frac, scen="hold", growth=0.03,
             alpha=1.0, living=LIVING, fhss=False, shock=False):
    s = SCHEMES[scheme_id]
    pr = dict(PRODUCTS[product_id])
    price, is_new = prop["price"], prop["new"]
    build = prop.get("build_months", 0)

    # ---- settlement funding --------------------------------------------------
    duty = first_home_duty(price, is_new)
    deposit = dep_frac * price
    gov_money = s["gov"] * price
    loan_base = price - deposit - gov_money
    lvr = loan_base / price
    lmi = 0.0 if (s["lmi_exempt"] or lvr <= 0.80) else lmi_pct(lvr) * loan_base
    B0 = loan_base + lmi
    costs = duty + CONVEYANCING + REG_FEES + INSPECTIONS[is_new] + MOVING
    fhog = FHOG if (is_new and price < 750_000) else 0.0

    cash = SAVINGS + (FHSS_NET_BENEFIT if fhss else 0.0)
    cash += (NET_INCOME_M0 - living - RENT_NOW)            # 1 month to settlement
    build_interest = 0.0
    if build > 0:                                          # H&L: save while building
        cash += (NET_INCOME_M0 - living - RENT_NOW) * build
        build_interest = 0.06 * loan_base * 0.5 * (build / 12.0)
        cash -= build_interest
    o0 = cash - deposit - costs

    assess_pmt = amort(B0, 360, pr["rate0"] + APRA_BUFFER)
    serv_ok = assess_pmt <= NET_INCOME_M0 - max(HEM, living)
    reserve_ok = o0 >= RESERVE_MONTHS * (assess_pmt + living + 1500)

    # ---- monthly loop ----------------------------------------------------------
    B, o = B0, max(o0, 0.0)
    savings = 0.0
    N = B - o
    I_total = 0.0
    T = None
    T_own = None
    min_liquidity = o + savings
    R = amort(B0, 360, pr["rate0"])
    rate_prev, extra_year = None, 0.0

    def net_income_t(t):
        y = NET_INCOME_M0 * (1.0 + INCOME_G) ** (t / 12.0)
        if shock and 15 <= t < 21:
            y *= 0.5
        return y

    for t in range(1, MAX_MONTHS + 1):
        rate = (pr["rate0"] if t <= pr["fixed_months"]
                else var_rate(t - pr["fixed_months"], scen) if pr["fixed_months"]
                else var_rate(t, scen))
        if rate != rate_prev:
            rate_prev = rate
            if B > 0 and T is None:
                R = amort(B, max(361 - t, 12), rate)
        i_m = rate / 12.0
        offsetable = pr["offset"] and T is None
        interest = i_m * max(N if offsetable else B, 0.0)
        inflow = fhog if (fhog > 0 and T is None and t == FHOG_DELAY + build) else 0.0
        surplus = net_income_t(t) - living - ownership_monthly(prop, t) - (R if T is None else 0.0)
        swept = alpha * surplus if surplus > 0 else surplus

        if T is None:
            if offsetable:                                   # variable + offset
                o += swept + inflow
                B += interest - R
                N = B - o
                I_total += interest
                if N <= 0:
                    T = t
                    N = 0.0
                    R = 0.0
                    if s["gov"] == 0.0:
                        T_own = t
                        break
            else:                                           # fixed-rate product
                cap = FIX_EXTRA_CAP_M if t <= pr["fixed_months"] else float("inf")
                deficit = -min(swept, 0.0)
                draw = min(savings, deficit)
                savings -= draw
                extra = min(max(swept, 0.0), cap) - (deficit - draw)
                extra = max(extra, 0.0)
                savings += (max(swept, 0.0) - extra) * (1.0 + R_SAV / 12.0)
                B += interest - R - extra
                I_total += interest
                if t == pr["fixed_months"]:                  # fixed ends: merge to offset
                    o += savings
                    savings = 0.0
                    pr["offset"] = True
                if B - o <= 0 and t > PRODUCTS[product_id]["fixed_months"]:
                    T = t
                    if s["gov"] == 0.0:
                        T_own = t
                        break
        else:                                               # buyback phase (BTB)
            o += surplus + inflow
            liab = s["gov"] * price * (1.0 + growth) ** (t / 12.0)
            if t >= 24 and o >= liab + BTB_BUYBACK_FEE:       # blocked below 2 years
                T_own = t
                break
        min_liquidity = min(min_liquidity, o + savings)

    T = MAX_MONTHS if T is None else T
    T = T + build                                           # measured from decision date
    if T_own is None:
        T_own = T
    else:
        T_own += build
    liab_at_T = s["gov"] * price * (1.0 + growth) ** (T_own / 12.0)
    build_extra = build_interest + RENT_NOW * (build + 1)
    grants = fhog + (FHSS_NET_BENEFIT if fhss else 0.0)
    buyback = liab_at_T if s["gov"] > 0 else 0.0
    fees = (BTB_BUYBACK_FEE + DISCHARGE_FEE) if s["gov"] > 0 else DISCHARGE_FEE
    C_own = deposit + B0 + costs + I_total + build_extra + buyback + fees - grants

    return dict(
        property=prop["id"], prop_name=prop["name"], price=price, is_new=is_new,
        scheme=scheme_id, gov_share=s["gov"], product=product_id, dep_frac=dep_frac,
        duty=duty, lmi=lmi, loan=B0, deposit=deposit, costs=costs, offset_0=max(o0, 0.0),
        payment=amort(B0, 360, PRODUCTS[product_id]["rate0"]), assess_pmt=assess_pmt,
        T_years=T / 12.0, I_total=I_total, T_own_years=T_own / 12.0, C_own=C_own,
        liab_at_T=liab_at_T, min_liquidity=min_liquidity,
        serv_ok=serv_ok, reserve_ok=reserve_ok, scen=scen, growth=growth, alpha=alpha,
        note="; ".join(x for x in [s.get("note", ""), prop["note"],
                                   BTB_COMMON_NOTE if scheme_id.startswith("BTB") else ""]
                      if x),
    )

# ----------------------------------------------------------------------------
# 9. ENUMERATION + PARETO FILTERS
# ----------------------------------------------------------------------------
def enumerate_combos():
    combos = []
    for prop in PROPERTIES:
        for scheme_id, s in SCHEMES.items():
            if scheme_id == "BTB30" and not prop["new"]:
                continue
            if scheme_id == "BTB25" and prop["new"]:
                continue
            ok, _ = scheme_eligible(scheme_id, prop)
            if not ok:
                continue
            for dep in s["deposits"]:
                for product_id in PRODUCTS:
                    combos.append((prop, scheme_id, product_id, dep))
    return combos

def dominates(a, b, keys):
    """a dominates b on the 2-D objective pair `keys`."""
    k1, k2 = keys
    return ((a[k1] <= b[k1] and a[k2] <= b[k2]) and
            (a[k1] < b[k1] or a[k2] < b[k2]))

def front_filter(rows, keys=("T_years", "I_total")):
    feas = [r for r in rows if r["serv_ok"] and r["reserve_ok"] and r["T_years"] < 40]
    pref = {"none": 0, "FHBG": 1}
    best = {}
    for r in feas:                                           # dedupe identical points
        key = (round(r[keys[0]], 3), round(r[keys[1]], 0))
        cur = best.get(key)
        if cur is None or pref.get(r["scheme"], 2) < pref.get(cur["scheme"], 2):
            best[key] = r
    uniq = list(best.values())
    return sorted([r for r in uniq
                   if not any(dominates(o, r, keys) for o in uniq if o is not r)],
                  key=lambda r: r[keys[0]])

def self_test():
    assert abs(first_home_duty(650_000, False) - 0) < 1e-6
    assert abs(first_home_duty(730_000, False) - 6555) < 1e-6      # QRO example
    assert abs(first_home_duty(850_000, False) - 24_100) < 1e-6   # QRO example
    assert abs(full_duty(1_750_000) - 81_150) < 1e-6             # QRO example
    assert abs(first_home_duty(1_750_000, True) - 43_125) < 1e-6 # QRO new-home example
    assert abs(amort(460_000, 360, 0.06) - 2756.6) < 2.0
    # FHBG 5% deposit == none 20% deposit on (T, I)  [deposit-offset equivalence]
    a = simulate(PROPERTIES_BY_ID["magellan_new"], "none", "var", 0.20, scen="hold")
    b = simulate(PROPERTIES_BY_ID["magellan_new"], "FHBG", "var", 0.05, scen="hold")
    assert abs(a["T_years"] - b["T_years"]) < 0.01 and abs(a["I_total"] - b["I_total"]) < 5
    print("self-tests passed (incl. deposit-offset equivalence)")

# ----------------------------------------------------------------------------
# 10. MAIN
# ----------------------------------------------------------------------------
def main():
    self_test()
    combos = enumerate_combos()
    print(f"{len(combos)} feasible structural combos enumerated")

    print("\n=== ELIGIBILITY MATRIX (household income $227k, 2026 income year) ===")
    print(f"{'property':<15}{'price':>10}  " + " ".join(f"{k:>6}" for k in SCHEMES))
    for prop in PROPERTIES:
        cells = []
        for scheme_id in SCHEMES:
            if (scheme_id == "BTB30" and not prop["new"]) or \
               (scheme_id == "BTB25" and prop["new"]):
                cells.append(" n/a ")
            else:
                ok, _ = scheme_eligible(scheme_id, prop)
                cells.append("  Y  " if ok else "  -  ")
        print(f"{prop['id']:<15}{prop['price']:>10,}  " + " ".join(cells))
    print("Y = eligible. Help to Buy: INELIGIBLE (joint income $227k > $165k cap).")

    rows = []
    for prop, scheme_id, product_id, dep in combos:
        Ts, Is = [], []
        for scen in ["ease", "hold", "shock"]:
            r = simulate(prop, scheme_id, product_id, dep, scen=scen)
            Ts.append(r["T_years"]); Is.append(r["I_total"])
        ev = simulate(prop, scheme_id, product_id, dep, scen="hold")
        ev["T_years"], ev["I_total"] = float(np.mean(Ts)), float(np.mean(Is))
        ev["T_min"], ev["T_max"], ev["I_min"], ev["I_max"] = min(Ts), max(Ts), min(Is), max(Is)
        owns = [simulate(prop, scheme_id, product_id, dep, scen="hold", growth=g)
                for g in (0.0, 0.03, 0.06)]
        ev["T_own_years"], ev["C_own"], ev["liab_at_T"] = \
            owns[1]["T_own_years"], owns[1]["C_own"], owns[1]["liab_at_T"]
        ev["C_own_g0"], ev["C_own_g6"] = owns[0]["C_own"], owns[2]["C_own"]
        sh = simulate(prop, scheme_id, product_id, dep, scen="hold", shock=True)
        ev["shock_ok"] = sh["min_liquidity"] >= 0 and sh["T_years"] < 40
        rows.append(ev)

    df = pd.DataFrame(rows)

    front_stated = front_filter(rows, ("T_years", "I_total"))
    front_noshare = front_filter([r for r in rows if r["gov_share"] == 0], ("T_years", "I_total"))
    front_own = front_filter(rows, ("T_own_years", "C_own"))
    for name, fr in [("front_stated", front_stated), ("front_noshare", front_noshare),
                    ("front_own", front_own)]:
        ids = {(f["property"], f["scheme"], f["product"], round(f["dep_frac"], 3)) for f in fr}
        df[name] = [((r["property"], r["scheme"], r["product"], round(r["dep_frac"], 3)) in ids)
                    for _, r in df.iterrows()]

    def show(r):
        return (f"{r['property']:<14}{r['scheme']:<6}{r['product']:<5}"
                f"{int(r['dep_frac']*100):>3}% {r['T_years']:>6.2f}{r['I_total']:>10,.0f}"
                f"{r['T_own_years']:>7.2f}{r['C_own']:>10,.0f}")

    print("\n=== FRONT 1 — stated objectives (T, I): Boost-to-Buy distortion exposed ===")
    print(f"{'strategy':<34}{'T (y)':>6}{'I ($)':>10}{'T_own':>7}{'C_own':>10}")
    for f in front_stated:
        print(show(f))

    print("\n=== FRONT 2 — stated objectives, no shared equity (practical) ===")
    for f in front_noshare:
        print(show(f))

    print("\n=== FRONT 3 — honest objectives (T_own, C_own incl. buyback) ===")
    for f in front_own:
        print(show(f))

    # property ladder (menu): best no-scheme combo per property
    print("\n=== PROPERTY LADDER (no scheme, 20% deposit, variable+offset, hold rates) ===")
    print(f"{'property':<15}{'price':>10}{'duty':>9}{'N0':>10}{'T (y)':>7}"
          f"{'I ($)':>10}{'T_own':>7}{'C_own':>10}  funding")
    ladder = []
    for prop in PROPERTIES:
        r = simulate(prop, "none", "var", 0.20, scen="hold")
        N0 = r["loan"] - r["offset_0"]
        fund = "OK" if (SAVINGS - r["deposit"] - r["costs"]) >= 0 else \
            "INFEASIBLE (savings < deposit+costs)"
        ladder.append((prop["price"], r))
        print(f"{prop['id']:<15}{prop['price']:>10,}{r['duty']:>9,.0f}{N0:>10,.0f}"
              f"{r['T_years']:>7.2f}{r['I_total']:>10,.0f}{r['T_own_years']:>7.2f}"
              f"{r['C_own']:>10,.0f}  {fund}")
    Ps = np.array([x[0] for x in ladder], float)
    Ts_ = np.array([x[1]["T_years"] for x in ladder])
    Cs_ = np.array([x[1]["C_own"] for x in ladder])
    ok = (Cs_ < 900_000)                                    # exclude Cornwall outlier
    dT = np.polyfit(Ps[ok] / 1000, Ts_[ok], 1)[0]
    dC = np.polyfit(Ps[ok] / 1000, Cs_[ok] / 1000, 1)[0]
    print(f"\nLadder slope: +$100k of house => +{dT*100:.2f} years and "
          f"+${dC*100:.1f}k total cash to own (fit over non-outlier properties)")

    df = df.sort_values(["front_stated", "T_years"], ascending=[False, True])
    df.to_csv(os.path.join(OUT, "pareto_results.csv"), index=False)

    # ------------------------- charts -------------------------
    plt.rcParams.update({"figure.dpi": 150, "font.size": 9, "axes.grid": True,
                         "grid.alpha": 0.3})
    colors = {"magellan_new": "#1b7837", "magellan_est": "#a6d96a", "kingston": "#762a83",
              "chatswood": "#c51b7d", "marsden": "#e08214", "cornwall": "#878787",
              "hl700": "#2166ac"}

    # Chart 1: two panels — stated vs honest
    fig, (axA, axB) = plt.subplots(1, 2, figsize=(13.5, 6.3))
    for ax, xk, yk, xl, yl in [
            (axA, "T_years", "I_total", "T — years to mortgage-free (rate-scenario mean)",
             "I — total interest paid ($000)"),
            (axB, "T_own_years", "C_own", "T_own — years to own 100% (incl. buyback)",
             "C_own — total cash to own outright ($000)")]:
        for _, r in df.iterrows():
            ax.scatter(r[xk], r[yk] / 1000, s=14, color=colors.get(r["property"], "grey"),
                      alpha=0.25, edgecolor="none")
        for f in (front_stated if ax is axA else front_own):
            mk = "^" if f["scheme"] == "FHBG" else ("*" if f["scheme"].startswith("BTB") else "o")
            ax.scatter(f[xk], f[yk] / 1000, marker=mk, s=150,
                       color=colors.get(f["property"], "grey"), edgecolor="black", lw=1.2,
                       zorder=5)
    # annotate the practical ladder on both panels
    for ax, xk, yk in [(axA, "T_years", "I_total"), (axB, "T_own_years", "C_own")]:
        pts = [(r[xk], r[yk] / 1000, pid) for pid, r in
               ((p["id"], simulate(p, "none", "var", 0.20, scen="hold")) for p in PROPERTIES)]
        pts.sort()
        ax.plot([p[0] for p in pts if p[2] != "cornwall"],
                [p[1] for p in pts if p[2] != "cornwall"], "k-", lw=1.0, alpha=0.4, zorder=3)
        for x, y, pid in pts:
            if pid != "cornwall":
                ax.annotate(pid.replace("_", "\n"), (x, y), fontsize=7,
                            xytext=(6, 6), textcoords="offset points")
    btb_best = front_stated[0] if front_stated else None
    if btb_best:
        axA.annotate("Boost to Buy 'wins' the stated objectives (T,I)…\n"
                     "…but costs a forced buyback at market value — see right panel",
                     (btb_best["T_years"], btb_best["I_total"] / 1000), fontsize=8,
                     xytext=(-230, 40), textcoords="offset points",
                     arrowprops=dict(arrowstyle="->", color="black"))
    axA.set_title("A. Stated objectives (T, I) — shared-equity distortion", fontsize=10)
    axB.set_title("B. Honest objectives (T_own, C_own) — BTB ≈ neutralised", fontsize=10)
    axA.set_xlabel("T — years to mortgage-free (rate-scenario mean)")
    axA.set_ylabel("I — total interest ($000)")
    axB.set_xlabel(xl := "T_own — years to own 100% incl. buyback")
    axB.set_ylabel("C_own — total cash to own ($000)")
    for ax in (axA, axB):
        ax.set_xlim(0, 8); ax.set_ylim(bottom=0)
    fig.suptitle("First-home strategy space, Logan/Brisbane, Dec 2026 (Model v3.0) — "
                 "grey dots = all enumerated combos; line = no-scheme property ladder",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "pareto_front.png"))
    plt.close(fig)

    # Chart 2: within-property frontier (alpha sweep)
    fig, ax = plt.subplots(figsize=(9.5, 6))
    for pid in ["magellan_new", "kingston", "hl700"]:
        prop = PROPERTIES_BY_ID[pid]
        pts = [simulate(prop, "none", "var", 0.20, scen="hold", alpha=float(a))
               for a in np.linspace(0, 1, 11)]
        xs = [p["T_years"] for p in pts]; ys = [p["I_total"] / 1000 for p in pts]
        ax.plot(xs, ys, "-o", ms=4, color=colors[pid],
                label=prop["name"].split(" — ")[0] + f" (${prop['price']/1000:.0f}k)")
        ax.annotate(f"sweep 100%: T={xs[-1]:.1f}y, I=${ys[-1]:.0f}k", (xs[-1], ys[-1]),
                    fontsize=7.5, color=colors[pid], xytext=(8, 0), textcoords="offset points")
        ax.annotate(f"spend it all:\nT={xs[0]:.1f}y", (xs[0], ys[0]), fontsize=7.5,
                    color=colors[pid], xytext=(8, 4), textcoords="offset points")
    ax.set_xlabel("T — years to mortgage-free")
    ax.set_ylabel("I — total interest ($000)")
    ax.set_title("The genuine trade-off: lifestyle consumption vs mortgage (within-property Pareto "
                 "curves)\nsweep fraction = share of your ~$8.5-9.5k/mo surplus directed to the "
                 "offset vs spent")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "alpha_curves.png"))
    plt.close(fig)

    # Chart 3: sensitivities
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5))
    picks = [simulate(p, "none", "var", 0.20, scen="hold") for p in PROPERTIES
             if p["id"] != "cornwall"]
    for k, scen in enumerate(["ease", "hold", "shock"]):
        vals = [simulate(p, "none", "var", 0.20, scen=scen)["I_total"] / 1000
               for p in PROPERTIES if p["id"] != "cornwall"]
        ax1.bar(np.arange(len(vals)) + (k - 1) * 0.27, vals, 0.25, label=f"rates {scen}")
    labels = [p["id"].replace("_", "\n") for p in PROPERTIES if p["id"] != "cornwall"]
    ax1.set_xticks(np.arange(len(picks))); ax1.set_xticklabels(labels, fontsize=7)
    ax1.set_ylabel("I — total interest ($000)"); ax1.legend(fontsize=8)
    ax1.set_title("Rate-path sensitivity, per property (no scheme, 20% dep)", fontsize=9)
    for i, p in enumerate([p for p in PROPERTIES if p["id"] != "cornwall"]):
        ax1.annotate(f"T={picks[i]['T_years']:.1f}y", (i, max(picks[i]['I_total'] / 1000, 1)),
                     ha="center", fontsize=7)
    gsc = ["g=0%", "g=3%", "g=6%"]
    for j, (pid, scheme) in enumerate([("magellan_new", "none"), ("magellan_new", "BTB30")]):
        for k, g in enumerate([0.0, 0.03, 0.06]):
            r = simulate(PROPERTIES_BY_ID[pid], scheme, "var",
                         SCHEMES[scheme]["deposits"][0], scen="hold", growth=g)
            ax2.bar(j + (k - 1) * 0.27, r["C_own"] / 1000, 0.25,
                    color=plt.cm.viridis(0.2 + 0.3 * k))
            ax2.annotate(f"{r['T_own_years']:.1f}y", (j + (k - 1) * 0.27, r["C_own"] / 1000),
                          ha="center", va="bottom", fontsize=7)
    ax2.set_xticks([0, 1])
    ax2.set_xticklabels(["Magellan (new)\nno scheme", "Magellan (new)\nBoost to Buy 30%"],
                        fontsize=8)
    ax2.set_ylabel("C_own — total cash to own ($000)")
    ax2.set_title("Growth-rate sensitivity of the shared-equity bet\n"
                  "(bar labels: T_own years; bars: g = 0 / 3 / 6 %)", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "scenario_sensitivity.png"))
    plt.close(fig)

    # Chart 4: recommended trajectory
    prop = PROPERTIES_BY_ID["magellan_new"]
    out = simulate(prop, "none", "var", 0.20, scen="hold")
    tr = dict(B=[], o=[], N=[], cumI=[])
    duty = first_home_duty(575_000, True)
    B, o = 460_000.0, SAVINGS - 115_000 - (duty + CONVEYANCING + REG_FEES + 400 + MOVING) \
        + (NET_INCOME_M0 - LIVING - RENT_NOW)
    N, cumI = B - o, 0.0
    R, rate_prev = amort(B, 360, R_VAR), None
    for t in range(1, MAX_MONTHS + 1):
        rate = var_rate(t, "hold")
        if rate != rate_prev:
            rate_prev = rate
            R = amort(B, max(361 - t, 12), rate) if B > 0 else 0.0
        interest = rate / 12 * max(N, 0)
        surplus = NET_INCOME_M0 - LIVING - ownership_monthly(prop, t) - R
        o += surplus + (FHOG if t == FHOG_DELAY else 0)
        B += interest - R
        N = B - o
        cumI += interest
        tr["B"].append(B); tr["o"].append(max(o, 0)); tr["N"].append(N); tr["cumI"].append(cumI)
        if N <= 0:
            break
    fig, ax = plt.subplots(figsize=(10.5, 5.5))
    t = np.arange(1, len(tr["N"]) + 1) / 12.0
    ax.plot(t, np.array(tr["B"]) / 1000, color="#b2182b", label="Loan balance B_t")
    ax.plot(t, np.array(tr["o"]) / 1000, color="#2166ac", label="Offset balance o_t")
    ax.plot(t, np.array(tr["N"]) / 1000, color="black", lw=2, label="Net debt N_t = B_t − o_t")
    ax.fill_between(t, np.array(tr["cumI"]) / 1000, 0, alpha=0.15, color="grey")
    ax2 = ax.twinx()
    ax2.plot(t, np.array(tr["cumI"]) / 1000, "--", color="grey", label="Cumulative interest")
    ax2.set_ylabel("Cumulative interest ($000)")
    ax.axvline(out["T_years"], color="green", ls=":", lw=1.5)
    ax.annotate(f"mortgage-free\n{out['T_years']:.2f} years", (out["T_years"], 0),
                xytext=(out["T_years"] + 0.03, 300), fontsize=9, color="green")
    ax.annotate("FHOG +$30k\n(month 3)", (3 / 12, 340), fontsize=8)
    ax.set_xlabel("Years from settlement")
    ax.set_ylabel("Balance ($000)")
    ax.set_title("Recommended strategy — 30/18 Magellan Rd (if new), no scheme, 20% deposit, "
                 "variable+offset, 100% surplus sweep\n"
                 f"Mortgage-free in {out['T_years']:.2f} years, "
                 f"${out['I_total']:,.0f} total interest (hold-rate path)")
    ax.legend(loc="center right", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "cashflow_recommended.png"))
    plt.close(fig)

    print(f"\nOutputs written to {OUT}/")
    return df

if __name__ == "__main__":
    main()
