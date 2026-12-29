// First-home model v4. Runs in the browser and in Node.
// first_home_pareto.py is an independent Python version of the same rules; test_model.py checks they agree.
// Money is in nominal dollars. Month 0 is today, k counts months from settlement.
(function (root) {
  "use strict";

  // ---------- Government and bank rules ----------
  const up100 = v => Math.ceil(v / 100 - 1e-9) * 100;           // duty is charged per $100 "or part of $100"
  function bands(v, table) {                                     // table rows: [from, base, rate]
    v = up100(v);
    let r = table[0];
    for (const row of table) if (v > row[0]) r = row;
    return r[1] + (v - r[0]) * r[2];
  }
  const GENERAL = [[0, 0, 0], [5000, 0, .015], [75000, 1050, .035], [540000, 17325, .045], [1e6, 38025, .0575]];
  const HOME = [[0, 0, .01], [350000, 3500, .035], [540000, 10150, .045], [1e6, 30850, .0575]];
  const generalDuty = v => bands(v, GENERAL);
  const homeDuty = v => bands(v, HOME);
  function firstHomeDuty(v, isNew) {
    if (isNew) return 0;                                         // full concession, no price cap, since 1 May 2025
    if (v >= 800000) return homeDuty(v);
    const step = v < 710000 ? 0 : Math.floor((v - 700000) / 10000);
    return Math.max(0, homeDuty(v) - (17350 - 1735 * step));     // QRO table: $1,735 less at each $10,000 line
  }
  const registration = v => 2 * 248.04 + 46.56 * Math.ceil(Math.max(0, v - 180000) / 10000 - 1e-9);
  const grantFor = (price, isNew) => isNew && price < 750000 ? 30000 : 0;

  // Lenders mortgage insurance, % of loan. Example card from one lender; 9% Queensland duty is added.
  const LMI_LVR = [.81, .85, .88, .90, .92, .95];
  const LMI_LOAN = [500000, 600000, 750000, Infinity];
  const LMI = [[.568, .904, .904, .913], [.969, 1.165, 1.333, 1.407], [1.305, 1.463, 1.631, 1.752],
               [1.873, 2.180, 2.367, 2.516], [2.674, 3.569, 3.867, 3.932], [3.345, 3.998, 4.613, 4.603]];
  function lmiPremium(lvr, loan) {
    if (lvr <= .8 + 1e-9) return 0;
    let i = LMI_LVR.findIndex(x => lvr <= x + 1e-9);
    if (i < 0) i = LMI_LVR.length - 1;
    return LMI[i][LMI_LOAN.findIndex(x => loan <= x)] / 100 * 1.09 * loan;
  }

  // Resident tax 2026-27
  function incomeTax(y) {
    const b = [[0, 0], [18200, .15], [45000, .30], [135000, .37], [190000, .45]];
    let t = 0;
    for (let i = 0; i < b.length; i++) {
      const hi = i + 1 < b.length ? b[i + 1][0] : Infinity;
      if (y > b[i][0]) t += (Math.min(y, hi) - b[i][0]) * b[i][1];
    }
    return t;
  }
  const marginal = y => y > 190000 ? .45 : y > 135000 ? .37 : y > 45000 ? .30 : y > 18200 ? .15 : 0;
  function household(p) {
    const gross = p.salary1 + p.salary2;
    const mls = p.cover ? 0 : gross > 328000 ? .015 : gross > 246000 ? .0125 : gross > 210000 ? .01 : 0;
    const levy = .02 + mls;
    const net = [p.salary1, p.salary2].reduce((s, y) => s + y - incomeTax(y) - levy * y, 0) / 12;
    const mtr = (marginal(p.salary1) + marginal(p.salary2)) / 2 + levy;
    return { gross, net, savNet: p.savRate / 100 * (1 - mtr) };
  }

  const amort = (bal, n, r) => bal <= 0 || n <= 0 ? 0 : r <= 0 ? bal / n : bal * (r / 12) / (1 - Math.pow(1 + r / 12, -n));
  const principal = (pay, n, r) => r <= 0 ? pay * n : pay * (1 - Math.pow(1 + r / 12, -n)) / (r / 12);
  const lvrLoad = (p, lvr) => lvr <= .7 + 1e-9 ? -p.load70 : lvr <= .8 + 1e-9 ? 0 : lvr <= .9 + 1e-9 ? p.load90 : p.load95;

  // ---------- One strategy, month by month ----------
  // s = {route: own|fhbg|btb, dep: 0-1, gov: 0-1, loan: var|split|fix}
  function simulate(p, h, s, opt) {
    opt = opt || {};
    const hh = household(p);
    const price = h.price * (1 + p.offerAdj / 100);
    const b = h.buildMonths || 0, land = b ? h.landShare : 1;
    const deposit = s.dep * price, govMoney = s.gov * price;
    const base = price - deposit - govMoney, lvr = base / price;
    const lmi = s.route === "own" ? lmiPremium(lvr, base) : 0;
    const L = base + lmi;
    const duty = firstHomeDuty(price, h.isNew), reg = registration(price * land);
    const fees = p.legal + p.inspect + p.moving;
    const upfront = deposit + duty + reg + fees;
    const grant = grantFor(price, h.isNew);
    const load = lvrLoad(p, lvr);
    const rs = hh.savNet / 12, ri = Math.pow(1 + p.investReturn / 100, 1 / 12) - 1;
    // Monthly growth factors, compounded as the months pass
    const mInc = Math.pow(1 + p.incomeGrowth / 100, 1 / 12), mCpi = Math.pow(1 + p.cpi / 100, 1 / 12), mRent = Math.pow(1 + p.rentGrowth / 100, 1 / 12);
    let fInc = 1, fCpi = 1, fRent = 1;
    const tick = () => { fInc *= mInc; fCpi *= mCpi; fRent *= mRent; };
    const rent0 = p.rentWk * 52 / 12;
    const ownYear = (h.rates + h.bodyCorp + h.insurance + h.maint) * p.ownAdj / 100;
    const g = (p.growth + (h.growthAdj || 0)) / 100;

    // Save until settlement
    let cash = p.savings + (p.fhss ? p.fhssBenefit : 0);
    for (let t = 1; t <= p.wait; t++) { tick(); cash = cash * (1 + rs) + hh.net * fInc - p.living * fCpi - rent0 * fRent; }
    const opening = cash - upfront;                              // can be negative: that means "cannot fund it"

    const drawn = k => !b ? L : L * Math.min(1, Math.max(0, (land * price + (1 - land) * price * k / b - deposit - govMoney) / base));
    const phi = s.loan === "fix" ? 1 : s.loan === "split" ? p.splitShare / 100 : 0;
    const fixM = Math.round(p.fixYears * 12), rf = p.fixRate / 100 + load / 100, N = p.term * 12;
    const H = opt.stop || Math.round(p.horizon * 12), Kmax = opt.stop || Math.max(H, N + b);

    let V = drawn(0), F = 0, O = opening, S = 0, X = 0, RX = cash, gov = s.gov;
    let interest = 0, own = 0, rentPaid = 0, buyback = 0, T = null, Tclose = null, Town = null, minCash = opening, minCashK = 0;
    let pV = 0, pF = 0, lastRate = -1, firstPay = null, at = null;
    const rec = opt.record ? { V: [V], F: [0], O: [O], cash: [O], value: [price], buy: [], rent: [RX], int: [0] } : null;
    const mG = Math.pow(1 + g, 1 / 12); let home = price;           // market value of the home
    const wealth = () => home * (1 - p.sellCost / 100 - gov) - V - F + O + S + X;
    if (rec) rec.buy.push(wealth());

    for (let k = 1; k <= Kmax; k++) {
      const t = p.wait + k, building = k <= b;
      tick(); home *= mG;
      if (k === b + 1 && phi > 0) { F = phi * V; V -= F; pF = amort(F, N, rf); lastRate = -1; }
      if (F > 0 && k === b + 1 + fixM) { V += F; F = 0; lastRate = -1; }
      const rv = Math.max(0, (p.varRate + load + p.rateMove * Math.min(t / 24, 1)) / 100);
      const intV = rv / 12 * Math.max(V - O, 0), intF = rf / 12 * F;
      if (building) pV = intV;
      else if (Math.abs(rv - lastRate) > 1e-12) { pV = amort(V, N - (k - b - 1), rv); lastRate = rv; }
      const payV = Math.min(pV, V + intV), payF = Math.min(pF, F + intF);
      if (k === b + 1) firstPay = payV + payF;
      V += intV - payV; F += intF - payF; if (F < 1e-6) F = 0; interest += intV + intF;
      S *= 1 + rs; X *= 1 + ri; RX *= 1 + ri;

      const shocked = opt.shock && k > b && k <= b + p.shockMonths;
      const inc = hh.net * fInc * (shocked ? 1 - p.shockLoss / 100 : 1), liv = p.living * fCpi, rent = rent0 * fRent;
      const ownM = building ? 0 : ownYear / 12 * fCpi;
      own += ownM; if (building) rentPaid += rent;
      const surplus = inc - liv - ownM - (building ? rent : 0) - payV - payF;
      const treat = surplus > 0 ? surplus * (1 - p.sweep / 100) : 0;   // spent, not saved
      const keep = surplus - treat + (k === 1 ? grant : 0);
      const inv = keep > 0 ? keep * p.investShare / 100 : 0;
      X += inv; O += keep - inv;
      if (building) V += drawn(k) - drawn(k - 1);
      RX += inc - liv - rent - treat;                              // the renter earns and enjoys exactly the same

      if (F > 0 && S > 0) { const x = Math.min(S, 10000 / 12, F); S -= x; F -= x; }   // fixed loans cap extra repayments
      if (O < 0) { let m = Math.min(S, -O); S -= m; O += m; m = Math.min(X, -O); if (m > 0) { X -= m; O += m; } }
      if (O > V) { const e = O - V; O = V; if (building || F > 0 || gov > 0) S += e; else X += e; }   // spare cash beyond the loan: savings if still needed, else invested
      else if (S > 0 && O < V) { if (S >= V - O) { S -= V - O; O = V; } else { O += S; S = 0; } }

      const net = V + F - O - S;
      if (!building && T === null && net <= 1e-6) T = k;
      if (gov > 0 && T !== null && k >= b + 24) {                   // Boost to Buy: full buyback only after 2 years, at market value
        const due = gov * home + 1500;
        if (S >= due) { S -= due; buyback = due; gov = 0; Town = k; X += S; S = 0; }
      }
      if (!building && gov === 0 && F === 0 && S > 0 && O >= V) { X += S; S = 0; }
      if (!building && Tclose === null && gov === 0 && O + S + X - V - F >= p.reserve) Tclose = k;
      const liquid = O + S + X;
      if (liquid < minCash) { minCash = liquid; minCashK = k; }
      if (rec) { rec.V.push(V); rec.F.push(F); rec.O.push(O + S); rec.cash.push(liquid); rec.value.push(home); rec.buy.push(wealth()); rec.rent.push(RX); rec.int.push(interest); }
      if (k === H) at = { wealth: wealth(), rent: RX, interest, own };
      if (k >= H && T !== null && F <= 0 && gov === 0) break;
    }
    if (T !== null && Town === null && s.gov === 0) Town = T;

    // Would a bank and your own budget cope?
    const assess = (p.varRate + load + p.buffer) / 100;
    const room = hh.net - Math.max(p.hem, p.living);
    const assessPay = amort(L, N, assess);
    const stressMargin = hh.net - p.living - ownYear / 12 - amort(L, N, (p.varRate + load + p.stressRate) / 100);
    const out = {
      price, deposit, lvr, lmi, loan: L, duty, reg, fees, upfront, grant, cash, opening, load,
      payment: firstPay, ownMonth: ownYear / 12, assessPay, room, capacity: principal(Math.max(0, room), N, assess),
      dti: L / hh.gross, stressMargin, minCash, minCashK, interest, buyback,
      T: T === null ? null : p.wait + T, Tset: T, Tclose: Tclose === null ? null : p.wait + Tclose, Town: Town === null ? null : p.wait + Town,
      wealth: at.wealth, rentWealth: at.rent, adv: at.wealth - at.rent, interestH: at.interest, ownH: at.own, rentPaid,
      cOwn: price + lmi + duty + reg + fees + interest + rentPaid + (buyback ? buyback - govMoney : 0) - grant, rec
    };
    return out;
  }

  // ---------- Pass or fail ----------
  function eligible(p, h, s) {
    const price = h.price * (1 + p.offerAdj / 100);
    if (s.route === "own" && s.dep < .05 - 1e-9) return "needs at least 5% deposit";
    if (s.route === "fhbg") {
      if (price > 1e6) return "5% Deposit Scheme stops at $1,000,000";
      if (s.dep < .05 - 1e-9 || s.dep >= .2 - 1e-9) return "5% Deposit Scheme is for deposits of 5% to under 20%";
    }
    if (s.route === "btb") {
      if (price > 1e6) return "Boost to Buy stops at $1,000,000";
      if (p.taxable > 232000) return "income is above the $232,000 Boost to Buy cap";
      if (h.buildMonths) return "Boost to Buy needs a finished home";
      if (s.dep < .02 - 1e-9) return "needs at least 2% deposit";
      if (s.gov > (h.isNew ? .30 : .25) + 1e-9) return "government share is too large";
    }
    return "";
  }
  function evaluate(p, h, s, opt) {
    const r = simulate(p, h, s, opt), sh = simulate(p, h, s, { shock: true, stop: (h.buildMonths || 0) + Math.max(48, p.shockMonths + 12) });
    r.shockMin = sh.minCash; r.shockMinK = sh.minCashK;
    // Months you could go with no pay at all, starting from that low point
    r.runway = Math.max(0, r.shockMin) / (p.living + r.ownMonth + r.payment);
    r.why = eligible(p, h, s);
    r.checks = {
      scheme: r.why === "", cash: r.opening >= p.reserve, bank: r.assessPay <= r.room,
      shock: r.shockMin >= 0, rate: r.stressMargin >= 0, goal: r.T !== null && r.T <= p.targetYears * 12
    };
    const c = r.checks;
    r.ok = c.scheme && c.cash && c.bank && c.shock && c.rate;     // the goal is a wish, not a barrier
    r.home = h; r.s = s;
    return r;
  }

  // ---------- Every combination, ranked ----------
  function strategies(h, o) {
    const out = [], loans = ["var", "split", "fix"].filter(l => o[l]);
    const add = (route, dep, gov) => loans.forEach(loan => out.push({ route, dep: dep / 100, gov: gov / 100, loan }));
    for (let d = Math.max(5, o.depMin); d <= o.depMax; d += 5) {
      if (o.own) add("own", d, 0);
      if (o.fhbg && d < 20) add("fhbg", d, 0);
    }
    if (o.btb && !h.buildMonths) for (const gov of [10, 20, h.isNew ? 30 : 25]) for (const d of [2, 5, 10, 20]) if (d >= Math.min(2, o.depMin)) add("btb", d, gov);
    return out;
  }
  function rank(list, w) {
    const ok = list.filter(r => r.ok);
    const span = f => { const v = ok.map(f); return [Math.min(...v), Math.max(...v)]; };
    const unit = (v, [lo, hi]) => hi - lo < 1e-9 ? 1 : (v - lo) / (hi - lo);
    if (ok.length) {
      const f = { speed: r => -(r.T === null ? 600 : r.T) - r.interest / 1e6, wealth: r => r.wealth, safety: r => Math.min(12, r.runway) };
      const sp = { speed: span(f.speed), wealth: span(f.wealth), safety: span(f.safety) }, sc = span(r => r.opening);
      const sum = w.speed + w.wealth + w.safety + w.love || 1;
      for (const r of ok) r.score = 100 * (w.speed * unit(f.speed(r), sp.speed) + w.wealth * unit(f.wealth(r), sp.wealth)
        + w.safety * unit(f.safety(r), sp.safety) + w.love * (r.home.love - 1) / 4) / sum
        + unit(r.opening, sc) - (r.s.loan !== "var" ? .5 : 0) - (r.s.route !== "own" ? .5 : 0);   // near-ties go to the simpler plan with more cash in hand
    }
    return ok.sort((a, b) => b.score - a.score);
  }
  function explore(p, homes, o, w) {
    const all = [];
    for (const h of homes) if (h.on) for (const s of strategies(h, o)) all.push(evaluate(p, h, s));
    const ranked = rank(all, w), best = {};
    for (const r of ranked) if (!best[r.home.id]) best[r.home.id] = r;
    return { all, ranked, best };
  }
  // Keep only plans that nothing else beats on both axes. better: +1 more is better, -1 less is better.
  function pareto(list, fx, bx, fy, by) {
    const pts = [...list].sort((a, b) => bx * (fx(b) - fx(a)) || by * (fy(b) - fy(a)));
    const out = []; let bestY = -Infinity;
    for (const r of pts) if (by * fy(r) > bestY + 1e-6) { bestY = by * fy(r); out.push(r); }
    return out;
  }

  // ---------- Derived answers ----------
  // Highest price passing each test, everything else unchanged
  function priceLimits(p, h, s) {
    const q = Object.assign({}, p, { offerAdj: 0 }), lim = { cash: 0, bank: 0, shock: 0, rate: 0, goal: 0, scheme: 0 };
    const alive = { cash: 1, bank: 1, shock: 1, rate: 1, goal: 1, scheme: 1 };
    const test = price => evaluate(q, Object.assign({}, h, { price }), s).checks;
    for (let price = 200000; price <= 2500000; price += 50000) {
      const c = test(price); let any = false;
      for (const k in lim) if (alive[k]) { if (c[k]) { lim[k] = price; any = true; } else alive[k] = 0; }
      if (!any) break;
    }
    const seen = {};                                             // then refine each limit to the nearest $5,000
    for (const k in lim) if (lim[k] && lim[k] < 2500000) for (let price = lim[k] + 5000, end = lim[k] + 50000; price < end; price += 5000) {
      if (!(seen[price] || (seen[price] = test(price)))[k]) break;
      lim[k] = price;
    }
    lim.all = Math.min(lim.cash, lim.bank, lim.shock, lim.rate, lim.scheme);
    lim.withGoal = Math.min(lim.all, lim.goal);
    return lim;
  }
  // Price growth a year that makes buying equal renting after k months. r must have rec.
  function breakEven(p, r, s, k) {
    const c = r.rec, share = 1 - p.sellCost / 100 - (r.buyback && k >= r.Town - p.wait ? 0 : s.gov);
    const other = c.buy[k] - c.value[k] * share;
    const need = (c.rent[k] - other) / share;
    return need <= 0 ? null : (Math.pow(need / r.price, 12 / k) - 1) * 100;
  }
  function rng(seed) { return () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function triangular(u, lo, mode, hi) {
    if (hi - lo < 1e-12) return mode;
    mode = Math.min(hi, Math.max(lo, mode));
    const c = (mode - lo) / (hi - lo);
    return u < c ? lo + Math.sqrt(u * (hi - lo) * (mode - lo)) : hi - Math.sqrt((1 - u) * (hi - lo) * (hi - mode));
  }
  // Random futures drawn from each low-high range
  function futures(p, h, s, ranges, n) {
    const rand = rng(20261230), out = [];
    for (let i = 0; i < n; i++) {
      const q = Object.assign({}, p);
      for (const k in ranges) q[k] = triangular(rand(), ranges[k][0], p[k], ranges[k][1]);
      const r = simulate(q, h, s);
      out.push({ T: r.T, adv: r.adv, wealth: r.wealth, interest: r.interest, minCash: r.minCash });
    }
    return out;
  }
  function values(params) { const p = {}; for (const k in params) p[k] = params[k].value; return p; }

  const api = { generalDuty, homeDuty, firstHomeDuty, registration, grantFor, lmiPremium, incomeTax, household, amort, principal, simulate, eligible, evaluate, strategies, rank, explore, pareto, priceLimits, breakEven, futures, values };
  if (typeof module !== "undefined") module.exports = api; else root.Engine = api;
})(this);
