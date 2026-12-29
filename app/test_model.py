"""Checks for the first-home model. Run: python3 app/test_model.py   (needs Node for the cross-check)

1. Official worked examples (duty, tax) and the v2 workbook's published results.
2. Properties that must hold whatever the inputs.
3. engine.js (planner page) and first_home_pareto.py must agree on random households, homes and plans.
"""
import json
import random
import shutil
import subprocess
import unittest
from pathlib import Path

import first_home_pareto as m

D = m.load_defaults()
P = m.param_values(D)
HOMES = {h["id"]: h for h in D["homes"]}
TWENTY = m.Plan("own", 0.20, 0.0, "var")


class Rules(unittest.TestCase):
    def test_first_home_duty_matches_qro(self):
        # QRO worked examples for $730,000, $795,000 and $850,000, plus both sides of a band edge
        for price, duty in [(700_000, 0), (730_000, 6_555), (735_000, 6_780), (749_999, 9_190), (750_000, 10_925), (775_000, 15_520), (795_000, 19_890), (850_000, 24_100)]:
            self.assertAlmostEqual(m.first_home_duty(price, False), duty, places=2, msg=price)

    def test_new_home_has_no_duty_at_any_price(self):
        self.assertEqual(m.first_home_duty(1_230_000, True), 0)

    def test_general_duty(self):
        self.assertAlmostEqual(m.general_duty(850_000), 31_275)
        self.assertAlmostEqual(m.general_duty(1_750_000), 81_150)

    def test_grant_stops_at_750k(self):
        self.assertEqual([m.grant_for(749_999, True), m.grant_for(750_000, True), m.grant_for(600_000, False)], [30_000, 0, 0])

    def test_take_home_matches_v2(self):
        self.assertAlmostEqual(m.household({**P, "cover": False})[1], 14_073.75, places=2)
        self.assertAlmostEqual(m.household({**P, "cover": True})[1], 14_260.83, places=2)


class Workbook(unittest.TestCase):
    """The v2 workbook was built separately. Given its inputs, v4 must land on its published figures."""
    home = dict(id="v2", price=750_000, isNew=False, buildMonths=0, landShare=1, rates=6_000, bodyCorp=0, insurance=0, maint=0, love=3)
    p = {**P, "cover": False, "savings": 369_733.75, "wait": 0, "living": 500, "rentWk": 500 * 12 / 52, "cpi": 0, "incomeGrowth": 0, "rentGrowth": 0, "horizon": 30}

    def test_payoff(self):
        r = m.simulate(self.p, self.home, TWENTY)
        self.assertEqual((round(r.upfront), round(r.opening), round(r.payment, 2), r.T, round(r.interest)), (170_775, 198_959, 3_772.70, 34, 38_399))

    def test_break_even_growth(self):
        q = {**self.p, "cpi": 3, "incomeGrowth": 3, "rentGrowth": 3}
        for years, growth in [(1, 11.72), (5, 6.78), (10, 6.14), (30, 5.71)]:
            gap = [m.simulate({**q, "growth": growth + e, "horizon": years}, self.home, TWENTY).adv for e in (-.01, .01)]
            self.assertTrue(gap[0] < 0 < gap[1], (years, gap))


class Behaviour(unittest.TestCase):
    def test_deposit_size_is_neutral_with_an_offset(self):
        flat = {**P, "load70": 0, "load90": 0, "load95": 0}
        a, b = (m.simulate(flat, HOMES["kingston"], s) for s in (TWENTY, m.Plan("fhbg", 0.05)))
        self.assertEqual(a.T, b.T)
        self.assertAlmostEqual(a.interest, b.interest, places=2)

    def test_buyback_needs_its_own_cash(self):
        r = m.simulate(P, HOMES["kingston"], m.Plan("btb", 0.02, 0.25))
        self.assertGreater(r.T_own - r.T, 12)          # v3 said one month, by spending the offset twice

    def test_worse_luck_never_helps(self):
        for h in HOMES.values():
            base = m.simulate(P, h, TWENTY)
            for change in ({"living": 4_000}, {"rateMove": 2}, {"ownAdj": 160}, {"sweep": 60}):
                self.assertGreaterEqual(m.simulate({**P, **change}, h, TWENTY).interest, base.interest - 1e-6, (h["id"], change))

    def test_unaffordable_home_shows_the_shortfall(self):
        r = m.evaluate(P, HOMES["cornwall"], TWENTY)
        self.assertLess(r.opening, 0)
        self.assertFalse(r.ok)


@unittest.skipUnless(shutil.which("node"), "Node not installed")
class CrossCheck(unittest.TestCase):
    def test_python_and_page_agree(self):
        rnd, cases = random.Random(4), []
        for _ in range(400):
            p = dict(P)
            for k, q in D["params"].items():
                if q["unit"] == "bool":
                    p[k] = rnd.random() < .5
                else:
                    steps = round((q["max"] - q["min"]) / q["step"])
                    p[k] = round(q["min"] + q["step"] * rnd.randint(0, steps), 6) if rnd.random() < .6 else q["value"]
            h = {**rnd.choice(D["homes"]), "price": rnd.randrange(400_000, 1_100_000, 2_500), "growthAdj": rnd.choice([0, -1, 1.5])}
            route = rnd.choice(["own", "own", "fhbg", "btb"])
            gov = rnd.choice([.1, .2, .25]) if route == "btb" and not h["buildMonths"] else 0
            cases.append(dict(p=p, h=h, s=dict(route=route if gov or route != "btb" else "own", dep=rnd.choice([.05, .1, .15, .2, .3, .4]), gov=gov, loan=rnd.choice(["var", "split", "fix"]))))
        script = """const E=require('./engine.js');let s='';process.stdin.on('data',d=>s+=d).on('end',()=>console.log(JSON.stringify(JSON.parse(s).map(c=>{
          const r=E.evaluate(c.p,c.h,c.s);return {T:r.T,T_own:r.Town,interest:r.interest,opening:r.opening,upfront:r.upfront,payment:r.payment,wealth:r.wealth,adv:r.adv,min_cash:r.minCash,shock_min:r.shockMin,runway:r.runway,assess_pay:r.assessPay,stress_margin:r.stressMargin,ok:r.ok}}))))"""
        out = json.loads(subprocess.run(["node", "-e", script], input=json.dumps(cases), capture_output=True, text=True, check=True, cwd=Path(m.HERE)).stdout)
        for c, js in zip(cases, out):
            r = m.evaluate(c["p"], c["h"], m.Plan(**c["s"]))
            for key, value in js.items():
                mine = getattr(r, key)
                if isinstance(value, float) or isinstance(mine, float):
                    self.assertLess(abs(mine - value), 0.01 + abs(value) * 1e-9, (key, mine, value, c))
                else:
                    self.assertEqual(mine, value, (key, c))

    def test_same_ranking_as_the_page(self):
        js = subprocess.run(["node", "-e", "const E=require('./engine.js'),D=require('./defaults.js');console.log(JSON.stringify(E.explore(E.values(D.params),D.homes,D.options,D.weights).ranked.map(r=>[r.home.id,r.s.route,r.s.dep,r.s.loan,+r.score.toFixed(6)])))"], capture_output=True, text=True, check=True, cwd=Path(m.HERE)).stdout
        mine = m.rank([m.evaluate(P, h, s) for h in D["homes"] if h["on"] for s in m.plans_for(h, D["options"])], D["weights"])
        key = lambda x: (-x[4], *map(str, x[:4]))
        self.assertEqual(sorted(json.loads(js), key=key), sorted(([r.home["id"], r.plan.route, r.plan.dep, r.plan.loan, round(r.score, 6)] for r in mine), key=key))


if __name__ == "__main__":
    unittest.main(verbosity=1)
