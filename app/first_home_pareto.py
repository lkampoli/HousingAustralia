#!/usr/bin/env python3
"""First-home purchase model, v4: command-line version.

    python3 app/first_home_pareto.py                      all outputs, using defaults.js
    python3 app/first_home_pareto.py --set living=3000 varRate=6.6
    python3 app/first_home_pareto.py --home kingston      figures for one home

Reads the same inputs as the planner page (defaults.js) and applies the same rules as engine.js,
written separately so that test_model.py can check one against the other. Writes CSV files,
figures and a short summary to app/outputs/.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"


def load_defaults() -> dict:
    text = (HERE / "defaults.js").read_text(encoding="utf-8")
    return json.loads(re.search(r"const DEFAULTS =\s*(\{.*\});\s*if \(typeof", text, re.S).group(1))


def param_values(defaults: dict) -> dict:
    return {k: q["value"] for k, q in defaults["params"].items()}


# ------------------------------------------------------------------ government and bank rules
def general_duty(value: float) -> float:
    """QRO transfer duty, charged per $100 or part of $100."""
    v = math.ceil(value / 100 - 1e-9) * 100
    if v <= 5_000:
        return 0.0
    if v <= 75_000:
        return (v - 5_000) * 0.015
    if v <= 540_000:
        return 1_050 + (v - 75_000) * 0.035
    if v <= 1_000_000:
        return 17_325 + (v - 540_000) * 0.045
    return 38_025 + (v - 1_000_000) * 0.0575


def home_duty(value: float) -> float:
    """Home concession: 1% on the first $350,000, then the general rates."""
    v = math.ceil(value / 100 - 1e-9) * 100
    return v * 0.01 if v <= 350_000 else general_duty(value) - 7_175


# Deduction by dutiable value, contracts from 9 June 2024. Each row applies from its own start.
FIRST_HOME = [(790_000, 1_735), (780_000, 3_470), (770_000, 5_205), (760_000, 6_940), (750_000, 8_675),
              (740_000, 10_410), (730_000, 12_145), (720_000, 13_880), (710_000, 15_615), (0, 17_350)]


def first_home_duty(value: float, is_new: bool) -> float:
    if is_new:
        return 0.0
    if value >= 800_000:
        return home_duty(value)
    return max(0.0, home_duty(value) - next(d for start, d in FIRST_HOME if value >= start))


def registration(value: float) -> float:
    return 2 * 248.04 + 46.56 * math.ceil(max(0, value - 180_000) / 10_000 - 1e-9)


def grant_for(price: float, is_new: bool) -> float:
    return 30_000.0 if is_new and price < 750_000 else 0.0


LMI_ROWS = [(0.81, (.568, .904, .904, .913)), (0.85, (.969, 1.165, 1.333, 1.407)), (0.88, (1.305, 1.463, 1.631, 1.752)),
            (0.90, (1.873, 2.180, 2.367, 2.516)), (0.92, (2.674, 3.569, 3.867, 3.932)), (0.95, (3.345, 3.998, 4.613, 4.603))]


def lmi_premium(lvr: float, loan: float) -> float:
    if lvr <= 0.8 + 1e-9:
        return 0.0
    row = next((r for top, r in LMI_ROWS if lvr <= top + 1e-9), LMI_ROWS[-1][1])
    col = 0 if loan <= 500_000 else 1 if loan <= 600_000 else 2 if loan <= 750_000 else 3
    return row[col] / 100 * 1.09 * loan


def income_tax(y: float) -> float:
    """Resident rates 2026-27."""
    if y > 190_000:
        return 51_370 + (y - 190_000) * 0.45
    if y > 135_000:
        return 31_020 + (y - 135_000) * 0.37
    if y > 45_000:
        return 4_020 + (y - 45_000) * 0.30
    return max(0.0, y - 18_200) * 0.15


def marginal(y: float) -> float:
    return next((r for top, r in ((190_000, .45), (135_000, .37), (45_000, .30), (18_200, .15)) if y > top), 0.0)


def household(p: dict) -> tuple[float, float, float]:
    """(gross a year, take-home a month, savings rate after tax)"""
    gross = p["salary1"] + p["salary2"]
    surcharge = 0.0 if p["cover"] else .015 if gross > 328_000 else .0125 if gross > 246_000 else .01 if gross > 210_000 else 0.0
    levy = 0.02 + surcharge
    net = sum(y * (1 - levy) - income_tax(y) for y in (p["salary1"], p["salary2"])) / 12
    rate = p["savRate"] / 100 * (1 - (marginal(p["salary1"]) + marginal(p["salary2"])) / 2 - levy)
    return gross, net, rate


def repayment(balance: float, months: int, rate: float) -> float:
    if balance <= 0 or months <= 0:
        return 0.0
    i = rate / 12
    return balance / months if i <= 0 else balance * i / (1 - (1 + i) ** -months)


def rate_load(p: dict, lvr: float) -> float:
    if lvr <= 0.7 + 1e-9:
        return -p["load70"]
    if lvr <= 0.8 + 1e-9:
        return 0.0
    return p["load90"] if lvr <= 0.9 + 1e-9 else p["load95"]


# ------------------------------------------------------------------ month-by-month model
@dataclass(frozen=True)
class Plan:
    route: str = "own"      # own, fhbg (5% Deposit Scheme) or btb (Boost to Buy)
    dep: float = 0.20
    gov: float = 0.0        # government share under Boost to Buy
    loan: str = "var"       # var, split or fix

    def label(self) -> str:
        funding = {"own": "", "fhbg": ", 5% Deposit Scheme", "btb": f", Boost to Buy {self.gov:.0%}"}[self.route]
        return f"{self.dep:.0%} deposit{funding}, {dict(var='variable with offset', split='split loan', fix='fixed loan')[self.loan]}"


@dataclass
class Result:
    price: float; loan: float; lmi: float; duty: float; upfront: float; opening: float; cash: float
    payment: float; own_month: float; interest: float; T: int | None; T_own: int | None; min_cash: float
    wealth: float; adv: float; assess_pay: float; room: float; stress_margin: float
    path: dict = field(default_factory=dict)
    shock_min: float = 0.0; runway: float = 0.0; checks: dict = field(default_factory=dict); score: float | None = None
    home: dict = field(default_factory=dict); plan: Plan = Plan()

    @property
    def ok(self) -> bool:
        return all(self.checks[k] for k in ("scheme", "cash", "bank", "shock", "rate"))


def simulate(p: dict, home: dict, plan: Plan, shock: bool = False, stop: int | None = None, record: bool = False) -> Result:
    gross, net_pay, sav_rate = household(p)
    price = home["price"] * (1 + p["offerAdj"] / 100)
    build = home.get("buildMonths", 0)
    land = home["landShare"] if build else 1.0
    deposit, gov_money = plan.dep * price, plan.gov * price
    base = price - deposit - gov_money
    lvr = base / price
    lmi = lmi_premium(lvr, base) if plan.route == "own" else 0.0
    loan = base + lmi
    duty = first_home_duty(price, home["isNew"])
    upfront = deposit + duty + registration(price * land) + p["legal"] + p["inspect"] + p["moving"]
    load = rate_load(p, lvr)
    own_year = (home["rates"] + home["bodyCorp"] + home["insurance"] + home["maint"]) * p["ownAdj"] / 100
    growth = 1 + (p["growth"] + home.get("growthAdj", 0)) / 100
    invest = (1 + p["investReturn"] / 100) ** (1 / 12) - 1
    rent0 = p["rentWk"] * 52 / 12

    def at(month: int, yearly: float) -> float:
        return (1 + yearly / 100) ** (month / 12)

    cash = p["savings"] + (p["fhssBenefit"] if p["fhss"] else 0)
    for t in range(1, int(p["wait"]) + 1):
        cash = cash * (1 + sav_rate / 12) + net_pay * at(t, p["incomeGrowth"]) - p["living"] * at(t, p["cpi"]) - rent0 * at(t, p["rentGrowth"])
    opening = cash - upfront

    def drawn(k: int) -> float:                      # share of the loan drawn while the home is being built
        if not build:
            return loan
        due = land * price + (1 - land) * price * k / build - deposit - gov_money
        return loan * min(1.0, max(0.0, due / base))

    fixed_share = {"var": 0.0, "split": p["splitShare"] / 100, "fix": 1.0}[plan.loan]
    fixed_months, term = round(p["fixYears"] * 12), int(p["term"] * 12)
    fixed_rate = (p["fixRate"] + load) / 100
    horizon = stop or math.floor(p["horizon"] * 12 + 0.5)
    last = stop or max(horizon, term + build)

    variable, fixed, offset, savings, shares, renter, gov = drawn(0), 0.0, opening, 0.0, 0.0, cash, plan.gov
    interest, months_free, months_own, min_cash = 0.0, None, None, opening
    pay_var = pay_fix = 0.0
    prev_rate, first_payment, end = None, 0.0, (0.0, 0.0)
    path = dict(debt=[variable], cash=[opening], buy=[], rent=[cash], value=[price])

    def wealth(k: int) -> float:
        return price * growth ** (k / 12) * (1 - p["sellCost"] / 100 - gov) - variable - fixed + offset + savings + shares

    path["buy"].append(wealth(0))
    for k in range(1, last + 1):
        t = int(p["wait"]) + k
        building = k <= build
        if k == build + 1 and fixed_share:
            fixed = fixed_share * variable
            variable -= fixed
            pay_fix, prev_rate = repayment(fixed, term, fixed_rate), None
        if fixed > 0 and k == build + 1 + fixed_months:
            variable, fixed, prev_rate = variable + fixed, 0.0, None
        rate = max(0.0, (p["varRate"] + load + p["rateMove"] * min(t / 24, 1)) / 100)
        int_var, int_fix = rate / 12 * max(variable - offset, 0.0), fixed_rate / 12 * fixed
        if building:
            pay_var = int_var
        elif prev_rate is None or abs(rate - prev_rate) > 1e-12:
            pay_var, prev_rate = repayment(variable, term - (k - build - 1), rate), rate
        paid_var, paid_fix = min(pay_var, variable + int_var), min(pay_fix, fixed + int_fix)
        if k == build + 1:
            first_payment = paid_var + paid_fix
        variable += int_var - paid_var
        fixed += int_fix - paid_fix
        fixed = 0.0 if fixed < 1e-6 else fixed
        interest += int_var + int_fix
        savings *= 1 + sav_rate / 12
        shares *= 1 + invest
        renter *= 1 + invest

        pay = net_pay * at(t, p["incomeGrowth"])
        if shock and build < k <= build + p["shockMonths"]:
            pay *= 1 - p["shockLoss"] / 100
        living, rent = p["living"] * at(t, p["cpi"]), rent0 * at(t, p["rentGrowth"])
        housing = rent if building else own_year / 12 * at(t, p["cpi"])
        spare = pay - living - housing - paid_var - paid_fix
        treats = max(spare, 0.0) * (1 - p["sweep"] / 100)
        keep = spare - treats + (grant_for(price, home["isNew"]) if k == 1 else 0.0)
        to_shares = max(keep, 0.0) * p["investShare"] / 100
        shares += to_shares
        offset += keep - to_shares
        if building:
            variable += drawn(k) - drawn(k - 1)
        renter += pay - living - rent - treats

        if fixed > 0 and savings > 0:                 # fixed loans cap extra repayments at $10,000 a year
            extra = min(savings, 10_000 / 12, fixed)
            savings, fixed = savings - extra, fixed - extra
        if offset < 0:
            use = min(savings, -offset)
            savings, offset = savings - use, offset + use
            use = max(0.0, min(shares, -offset))
            shares, offset = shares - use, offset + use
        if offset > variable:                         # cash beyond the loan earns more elsewhere
            extra, offset = offset - variable, variable
            if building or fixed > 0 or gov > 0:
                savings += extra
            else:
                shares += extra
        elif savings > 0 and offset < variable:
            if savings >= variable - offset:
                savings, offset = savings - (variable - offset), variable
            else:
                savings, offset = 0.0, offset + savings

        if not building and months_free is None and variable + fixed - offset - savings <= 1e-6:
            months_free = k
        if gov > 0 and months_free is not None and k >= build + 24:
            due = gov * price * growth ** (k / 12) + 1_500
            if savings >= due:
                shares, savings, gov, months_own = shares + savings - due, 0.0, 0.0, k
        if not building and gov == 0 and fixed == 0 and savings > 0 and offset >= variable:
            shares, savings = shares + savings, 0.0
        min_cash = min(min_cash, offset + savings + shares)
        if record:
            for key, v in dict(debt=variable + fixed - offset - savings, cash=offset + savings + shares, buy=wealth(k), rent=renter, value=price * growth ** (k / 12)).items():
                path[key].append(v)
        if k == horizon:
            end = (wealth(k), renter)
        if k >= horizon and months_free is not None and fixed <= 0 and gov == 0:
            break

    if plan.gov == 0:
        months_own = months_free
    wait = int(p["wait"])
    assess = (p["varRate"] + load + p["buffer"]) / 100
    return Result(
        price=price, loan=loan, lmi=lmi, duty=duty, upfront=upfront, opening=opening, cash=cash, payment=first_payment,
        own_month=own_year / 12, interest=interest, T=None if months_free is None else wait + months_free,
        T_own=None if months_own is None else wait + months_own, min_cash=min_cash, wealth=end[0], adv=end[0] - end[1],
        assess_pay=repayment(loan, term, assess), room=net_pay - max(p["hem"], p["living"]),
        stress_margin=net_pay - p["living"] - own_year / 12 - repayment(loan, term, (p["varRate"] + load + p["stressRate"]) / 100),
        path=path, home=home, plan=plan)


def scheme_ok(p: dict, home: dict, plan: Plan) -> bool:
    price, e = home["price"] * (1 + p["offerAdj"] / 100), 1e-9
    if plan.route == "own":
        return plan.dep >= .05 - e
    if plan.route == "fhbg":
        return price <= 1e6 and .05 - e <= plan.dep < .2 - e
    return price <= 1e6 and p["taxable"] <= 232_000 and not home.get("buildMonths") and plan.dep >= .02 - e and plan.gov <= (.30 if home["isNew"] else .25) + e


def evaluate(p: dict, home: dict, plan: Plan, record: bool = False) -> Result:
    r = simulate(p, home, plan, record=record)
    r.shock_min = simulate(p, home, plan, shock=True, stop=home.get("buildMonths", 0) + max(48, int(p["shockMonths"]) + 12)).min_cash
    r.runway = max(0.0, r.shock_min) / (p["living"] + r.own_month + r.payment)
    r.checks = dict(scheme=scheme_ok(p, home, plan), cash=r.opening >= p["reserve"], bank=r.assess_pay <= r.room, shock=r.shock_min >= 0,
                    rate=r.stress_margin >= 0, goal=r.T is not None and r.T <= p["targetYears"] * 12)
    return r


def plans_for(home: dict, options: dict) -> list[Plan]:
    loans, out = [x for x in ("var", "split", "fix") if options[x]], []
    for d in range(max(5, options["depMin"]), options["depMax"] + 1, 5):
        out += [Plan("own", d / 100, 0.0, x) for x in loans if options["own"]]
        out += [Plan("fhbg", d / 100, 0.0, x) for x in loans if options["fhbg"] and d < 20]
    if options["btb"] and not home.get("buildMonths"):
        out += [Plan("btb", d / 100, g / 100, x) for g in (10, 20, 30 if home["isNew"] else 25) for d in (2, 5, 10, 20) for x in loans]
    return out


def rank(results: list[Result], w: dict) -> list[Result]:
    ok = [r for r in results if r.ok]
    if not ok:
        return []

    def unit(f):
        v = [f(r) for r in ok]
        lo, hi = min(v), max(v)
        return lambda r: 1.0 if hi - lo < 1e-9 else (f(r) - lo) / (hi - lo)

    speed = unit(lambda r: -(600 if r.T is None else r.T) - r.interest / 1e6)
    wealth, safety, spare = unit(lambda r: r.wealth), unit(lambda r: min(12, r.runway)), unit(lambda r: r.opening)
    total = w["speed"] + w["wealth"] + w["safety"] + w["love"] or 1
    for r in ok:
        r.score = (100 * (w["speed"] * speed(r) + w["wealth"] * wealth(r) + w["safety"] * safety(r) + w["love"] * (r.home["love"] - 1) / 4) / total
                   + spare(r) - (.5 if r.plan.loan != "var" else 0) - (.5 if r.plan.route != "own" else 0))
    return sorted(ok, key=lambda r: -r.score)


# ------------------------------------------------------------------ outputs
BLUE, ORANGE, AQUA, GREY, INK, INK2, LINE = "#257de0", "#f47230", "#00b894", "#bdb9c4", "#191919", "#666666", "#e7e7e7"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def when(as_of: str, m: int | None) -> str:
    if m is None:
        return "not in term"
    y, mo = map(int, as_of.split("-"))
    return f"{MONTHS[(mo - 1 + m) % 12]} {y + (mo - 1 + m) // 12}"


def short(v: float) -> str:
    sign, a = ("\N{MINUS SIGN}" if v < 0 else ""), abs(v)
    return f"{sign}${a / 1e6:.2f}m" if a >= 999_500 else f"{sign}${a / 1000:.0f}k"


def one(v: float) -> str:
    return f"{math.floor(v * 10 + .5) / 10:.1f}"      # round halves up, as the page does


def nick(home: dict) -> str:
    return home["name"].split(",")[0].replace("What if: ", "What if:\n")


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def as_row(r: Result) -> dict:
    return dict(home=r.home["name"], price=round(r.price), plan=r.plan.label(), deposit_pct=round(r.plan.dep * 100), funding=r.plan.route, loan_type=r.plan.loan,
                passes=r.ok, fails="; ".join(k for k, v in r.checks.items() if not v and k != "goal"), score="" if r.score is None else round(r.score, 1),
                months_to_mortgage_free=r.T, total_interest=round(r.interest), loan=round(r.loan), duty=round(r.duty), lmi=round(r.lmi), upfront_cash=round(r.upfront),
                left_after_settlement=round(r.opening), loan_payment_month=round(r.payment), home_costs_month=round(r.own_month), lowest_cash_in_pay_cut=round(r.shock_min),
                runway_months=round(r.runway, 1), wealth_at_end=round(r.wealth), vs_renting=round(r.adv))


def figures(d: dict, p: dict, results: list[Result], best: dict[str, Result], pick: Result) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    plt.rcParams.update({"figure.dpi": 160, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c2c2c2", "axes.grid": True,
                         "grid.color": LINE, "grid.linewidth": .8, "axes.axisbelow": True, "xtick.color": INK2, "ytick.color": INK2, "axes.labelcolor": INK2,
                         "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False, "lines.linewidth": 2})
    dollars = FuncFormatter(lambda v, _: short(v) if v else "$0")
    home, plan, params = pick.home, pick.plan, d["params"]

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(OUT / name)
        plt.close(fig)

    def mark(ax, x, text):
        ax.axvline(x, color=INK2, lw=1.3, ls=(0, (5, 3)))
        ax.annotate(text, (x, 1), xycoords=("data", "axes fraction"), xytext=(5, -10), textcoords="offset points", fontsize=9, fontweight="bold")

    # 1. Homes side by side
    rows = [r for r in best.values() if r.ok]
    fig, axes = plt.subplots(1, 4, figsize=(14, .62 * len(rows) + 1.8), sharey=True)
    for ax, (title, get, fmt) in zip(axes, [("Years to mortgage-free", lambda r: r.T / 12, one), ("Total interest", lambda r: r.interest, short),
                                           ("Left after settlement", lambda r: r.opening, short), (f"vs renting, {p['horizon']} years", lambda r: r.adv, short)]):
        v = [get(r) for r in rows]
        ax.barh([nick(r.home) for r in rows], v, height=.5, color=[BLUE if x >= 0 else ORANGE for x in v])
        span = max(max(v), 0) - min(min(v), 0)
        for i, x in enumerate(v):
            ax.text(x + (.02 if x >= 0 else -.02) * span, i, fmt(x), va="center", ha="left" if x >= 0 else "right", fontsize=9)
        ax.set_xlim(min(min(v), 0) - (.3 * span if min(v) < 0 else 0), max(max(v), 0) + .25 * span)
        ax.set_title(title, fontsize=11); ax.set_xticks([]); ax.grid(False); ax.spines["bottom"].set_visible(False)
    axes[0].invert_yaxis()
    save(fig, "1_homes_compared.png")

    # 2. Every passing plan
    ok = [r for r in results if r.ok and r.T is not None]
    fig, ax = plt.subplots(figsize=(10, 5.6))
    for mine, colour in ((False, GREY), (True, BLUE)):
        pts = [r for r in ok if (r.home["id"] == home["id"]) == mine]
        ax.scatter([r.T / 12 for r in pts], [r.adv for r in pts], s=34, color=colour, edgecolor="white", lw=.8, label=nick(home) if mine else "Other homes", zorder=3 if mine else 2)
    front, top = [], -math.inf
    for r in sorted(ok, key=lambda r: (r.T, -r.adv)):
        if r.adv > top + 1e-6:
            top = r.adv
            front.append(r)
    if len(front) > 1:
        ax.plot([r.T / 12 for r in front], [r.adv for r in front], color=INK2, lw=1.3, zorder=1, label="Nothing beats these on both")
    ax.scatter([pick.T / 12], [pick.adv], s=130, color=BLUE, edgecolor=INK, lw=1.8, zorder=5)
    ax.margins(x=.1, y=.1)
    fig.canvas.draw()
    scale, spots = fig.dpi / 72, ax.transData.transform([(r.T / 12, r.adv) for r in ok])
    for i, r in enumerate(sorted((r for r in best.values() if r.ok and r.T), key=lambda r: r.T)):
        text, up = nick(r.home).replace("\n", " "), 11 + 13 * (i % 2)
        x, y = ax.transData.transform((r.T / 12, r.adv))
        hits = any(x - 2 < a < x + 6.5 * len(text) * scale and y + (up - 5) * scale < b < y + (up + 13) * scale for a, b in spots)
        ax.annotate(text, (r.T / 12, r.adv), xytext=(-6, -24) if hits else (0, up), ha="right" if hits else "left", textcoords="offset points", fontsize=9, fontweight="bold")
    ax.axhline(0, color="#c2c2c2", lw=1)
    ax.yaxis.set_major_formatter(dollars); ax.legend(loc="lower left")
    ax.set(xlabel="Years to mortgage-free, from today", ylabel=f"Better or worse off than renting, {p['horizon']} years", title=f"{len(ok)} plans pass every check")
    save(fig, "2_all_plans.png")

    # 3. What price does
    prices = sorted([*range(450_000, 1_200_001, 10_000), *range(709_999, 800_000, 10_000)])   # both sides of each duty step
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 4.8))
    q = {**p, "offerAdj": 0}
    for is_new, colour, name in ((False, BLUE, "Established"), (True, AQUA, "New")):
        runs = [simulate(q, {**home, "isNew": is_new, "buildMonths": 0, "price": v}, plan) for v in prices]
        a.plot(prices, [r.T / 12 if r.T else math.nan for r in runs], color=colour, label=name)
        b.plot(prices, [first_home_duty(v, is_new) - grant_for(v, is_new) for v in prices], color=colour, label=name)
    a.set(title="Years to mortgage-free by price", xlabel="Price", ylim=(0, None)); b.set(title="Transfer duty minus the new-home grant", xlabel="Price"); b.yaxis.set_major_formatter(dollars)
    for ax in (a, b):
        ax.xaxis.set_major_formatter(dollars); ax.legend(); mark(ax, pick.price, nick(home))
    save(fig, "3_price.png")

    # 4. Path of the loan
    fig, ax = plt.subplots(figsize=(10, 4.8))
    rm, n = params["rateMove"], (pick.T or 360) - int(p["wait"]) + 13
    runs = {m: simulate({**p, "rateMove": m, "horizon": max(p["horizon"], n / 12)}, home, plan, record=True) for m in (rm["lo"], p["rateMove"], rm["hi"])}
    debt = {m: [max(0, v) for v in r.path["debt"][1:n]] for m, r in runs.items()}
    x = [i / 12 for i in range(1, n)]
    x = x[:min(map(len, debt.values()))]
    ax.fill_between(x, debt[rm["lo"]][:len(x)], debt[rm["hi"]][:len(x)], color=BLUE, alpha=.15, label=f"Rates {rm['lo']:+} to {rm['hi']:+} points")
    ax.plot(x, debt[p["rateMove"]][:len(x)], color=BLUE, label="Your forecast")
    if pick.T:
        mark(ax, (pick.T - p["wait"]) / 12, when(d["asOf"], pick.T))
    ax.yaxis.set_major_formatter(dollars); ax.legend(loc="lower left")
    ax.set(title=f"What you still owe after counting your cash: {nick(home)}", xlabel="Years after settlement", ylim=(0, None))
    save(fig, "4_loan_path.png")

    # 5. Deposit size and loan type
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 4.8))
    deps = list(range(5, 51, 5))
    for route, colour, name, ds in (("own", BLUE, "Own deposit", deps), ("fhbg", AQUA, "5% Deposit Scheme", [5, 10, 15])):
        runs = [simulate(p, home, Plan(route, x / 100, 0, plan.loan)) for x in ds]
        a.plot(ds, [r.interest + r.lmi for r in runs], color=colour, marker="o", ms=5, label=name)
    a.yaxis.set_major_formatter(dollars); a.legend(); a.set(title="Interest plus mortgage insurance, by deposit", xlabel="Deposit, % of price", ylim=(0, None))
    moves = [m / 2 for m in range(-6, 9)]
    ref = [simulate({**p, "rateMove": m}, home, Plan(plan.route, plan.dep, plan.gov, "var")).wealth for m in moves]
    for loan, colour, name in (("fix", ORANGE, "Fully fixed"), ("split", AQUA, f"Split, {p['splitShare']}% fixed")):
        b.plot(moves, [simulate({**p, "rateMove": m}, home, Plan(plan.route, plan.dep, plan.gov, loan)).wealth - v for m, v in zip(moves, ref)], color=colour, label=name)
    b.axhline(0, color="#c2c2c2", lw=1); b.yaxis.set_major_formatter(dollars); b.legend()
    b.set(title="Better or worse off than a variable loan", xlabel="Change in variable rates over 2 years, points")
    save(fig, "5_deposit_and_loan.png")

    # 6. Buying against renting
    fig, ax = plt.subplots(figsize=(10, 4.8))
    g, years = params["growth"], max(15, int(p["horizon"]))
    for val, colour in ((g["lo"], AQUA), (p["growth"], BLUE), (g["hi"], ORANGE)):
        path = simulate({**p, "growth": val, "horizon": years}, home, plan, record=True).path
        ax.plot(range(years + 1), [path["buy"][y * 12] - path["rent"][y * 12] for y in range(years + 1)], color=colour, label=f"Prices {val:+}% a year")
    ax.axhline(0, color="#c2c2c2", lw=1); mark(ax, p["horizon"], "your stay"); ax.yaxis.set_major_formatter(dollars); ax.legend()
    ax.set(title=f"How far ahead buying {nick(home)} is, if sold that year", xlabel="Years after settlement")
    save(fig, "6_buy_or_rent.png")

    # 7. Which assumptions matter, for every ranged input
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    ranged = [k for k, v in params.items() if "lo" in v]
    for ax, (title, get, up, fmt) in zip(axes, [("Years to mortgage-free", lambda r: (r.T or 360) / 12, False, one), (f"Wealth compared with renting, {p['horizon']} years", lambda r: r.adv, True, short)]):
        mid = get(pick)
        bars = sorted(((params[k]["label"], *(get(simulate({**p, k: params[k][e]}, home, plan)) for e in ("lo", "hi")), params[k]) for k in ranged), key=lambda b: abs(b[1] - b[2]))
        bars = [b for b in bars if abs(b[1] - b[2]) > max(1e-6, .01 * abs(bars[-1][1] - bars[-1][2]))]
        for i, (_, lo, hi, meta) in enumerate(bars):
            for v, end in ((lo, meta["lo"]), (hi, meta["hi"])):
                if abs(v - mid) > 1e-9:
                    ax.barh(i, v - mid, left=mid, height=.55, color=BLUE if (v > mid) == up else ORANGE)
                    ax.annotate(f"{end:,}", (v, i), xytext=(4 if v > mid else -4, 0), textcoords="offset points", va="center", ha="left" if v > mid else "right", fontsize=8, color=INK2)
        ax.set_yticks(range(len(bars)), [b[0] for b in bars]); ax.margins(x=.14); ax.axvline(mid, color=INK2, lw=1); ax.grid(axis="y", visible=False)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _, f=fmt: f(v))); ax.set_title(title)
    fig.text(.01, .005, "Blue helps you, orange hurts you. Each bar moves one assumption to the ends of its range.", fontsize=9, color=INK2)
    fig.tight_layout(rect=(0, .03, 1, 1)); fig.savefig(OUT / "7_what_matters.png"); plt.close(fig)

    # 8. Bad luck
    fig, ax = plt.subplots(figsize=(10, 4.8))
    stop = home.get("buildMonths", 0) + 48
    for name, over, hit, colour in (("As planned", {}, False, BLUE), ("Pay cut", {}, True, AQUA), ("Pay cut and rate rise", {"rateMove": p["stressRate"]}, True, ORANGE)):
        ax.plot(simulate({**p, **over}, home, plan, shock=hit, stop=stop, record=True).path["cash"], color=colour, label=name)
    ax.axhline(p["reserve"], color=INK2, lw=1.3, ls=(0, (5, 3))); ax.annotate(f"cash you always keep, {short(p['reserve'])}", (stop, p["reserve"]), xytext=(0, 5), textcoords="offset points", ha="right", fontsize=9, color=INK2)
    ax.yaxis.set_major_formatter(dollars); ax.legend(); ax.set_ylim(min(0, ax.get_ylim()[0]), None)
    ax.set(title=f"Your cash if pay drops {p['shockLoss']}% for {p['shockMonths']} months and rates rise {p['stressRate']} points", xlabel="Months after settlement")
    save(fig, "8_bad_luck.png")


def main() -> None:
    ap = argparse.ArgumentParser(description="First-home model: CSV files and figures from the inputs in defaults.js")
    ap.add_argument("--home", help="home id to use for the figures (default: best fit)")
    ap.add_argument("--set", nargs="*", default=[], metavar="NAME=VALUE", help="override inputs, for example living=3000")
    args = ap.parse_args()
    d = load_defaults()
    p = param_values(d)
    for item in args.set:
        key, _, value = item.partition("=")
        if key not in p:
            ap.error(f"unknown input {key!r}; choose from {', '.join(p)}")
        p[key] = value.lower() in ("true", "1", "yes") if isinstance(p[key], bool) else float(value) if "." in value else int(value)
    ids = [h["id"] for h in d["homes"]]
    if args.home and args.home not in ids:
        ap.error(f"unknown home {args.home!r}; choose from {', '.join(ids)}")

    OUT.mkdir(exist_ok=True)
    results = [evaluate(p, h, s) for h in d["homes"] if h["on"] for s in plans_for(h, d["options"])]
    ranked = rank(results, d["weights"])
    best: dict[str, Result] = {}
    for r in ranked:
        best.setdefault(r.home["id"], r)
    for h in d["homes"]:
        best.setdefault(h["id"], evaluate(p, h, Plan()))
    pick = best[args.home] if args.home else ranked[0] if ranked else next(iter(best.values()))

    write_csv(OUT / "all_plans.csv", [as_row(r) for r in ranked + [r for r in results if not r.ok]])
    write_csv(OUT / "homes.csv", [as_row(best[i]) for i in ids])
    figures(d, p, results, best, pick)

    print(f"{len(ranked)} of {len(results)} plans pass every check. Best fit: {pick.home['name']}, {pick.plan.label()}\n")
    print(f"{'Home':<36}{'Price':>11}{'Mortgage-free':>15}{'Interest':>12}{'Left over':>11}{'vs renting':>12}  Result")
    for i in ids:
        r = best[i]
        fails = ", ".join(k for k, v in r.checks.items() if not v and k != "goal")
        print(f"{r.home['name'][:35]:<36}{r.price:>11,.0f}{when(d['asOf'], r.T):>15}{r.interest:>12,.0f}{r.opening:>11,.0f}{r.adv:>12,.0f}  {'passes' if r.ok else 'fails: ' + fails}")
    print(f"\nFiles written to {OUT}")


if __name__ == "__main__":
    main()
