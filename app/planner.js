// Interface for the planner. All money maths lives in engine.js; starting numbers live in defaults.js.
{
"use strict";
const E = Engine, D = DEFAULTS, $ = id => document.getElementById(id);
const clone = o => JSON.parse(JSON.stringify(o));
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const KEY = "first-home-planner-v4";

// ---------- State ----------
const fresh = () => ({ params: clone(D.params), homes: clone(D.homes), options: clone(D.options), weights: clone(D.weights), pick: { home: null, plan: null }, tab: "plan", mapY: "adv", torn: "T", saved: {} });
let state = fresh();
try {
  const old = JSON.parse(localStorage.getItem(KEY));
  if (old) { adopt(old); state.saved = old.saved || {}; state.tab = old.tab || "plan"; }
  if (document.getElementById("t-" + location.hash.slice(1))) state.tab = location.hash.slice(1);        // planner.html#risk opens that tab
} catch (e) { /* start fresh */ }
function adopt(src) {                                   // keep labels and help from defaults.js, take only the numbers
  for (const k in state.params) if (src.params && src.params[k]) for (const f of ["value", "lo", "hi"]) if (f in state.params[k] && src.params[k][f] !== undefined) state.params[k][f] = src.params[k][f];
  for (const f of ["homes", "options", "weights", "pick"]) if (src[f]) state[f] = clone(src[f]);
}
function persist() { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* private window */ } }
let P, X, cur, base = null;

// ---------- Formatting ----------
const money = v => (v < 0 ? "\u2212$" : "$") + Math.abs(Math.round(v)).toLocaleString("en-AU");
const short = v => { const a = Math.abs(v), s = v < 0 ? "\u2212$" : "$"; return a >= 999500 ? s + (a / 1e6).toFixed(2).replace(/0$/, "") + "m" : a >= 1000 ? s + Math.round(a / 1000) + "k" : s + Math.round(a); };
const yrs = m => m === null ? "never" : (m / 12).toFixed(1) + " years";
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const [Y0, M0] = D.asOf.split("-").map(Number);
const when = m => m === null ? "Not in the loan term" : MON[(M0 - 1 + Math.round(m)) % 12] + " " + (Y0 + Math.floor((M0 - 1 + Math.round(m)) / 12));
const pct = v => +(v * 100).toFixed(1) + "%";
const LOAN = { var: "variable loan with offset", split: "split loan", fix: "fixed loan" };
const routeName = s => s.route === "own" ? "own deposit" : s.route === "fhbg" ? "5% Deposit Scheme" : "Boost to Buy " + pct(s.gov);
const planName = s => `${pct(s.dep)} deposit, ${s.route === "own" ? "" : routeName(s) + ", "}${LOAN[s.loan]}`;
const shortHome = h => h.name.split(",")[0];
const own = h => h.rates + h.bodyCorp + h.insurance + h.maint;

// ---------- Sidebar ----------
const GOALS = { "Balanced": [4, 2, 2, 2], "Mortgage-free soonest": [8, 0, 1, 1], "Most wealth": [0, 8, 1, 1], "Safest": [1, 1, 8, 0], "The home I love": [1, 1, 1, 7] };
const WK = ["speed", "wealth", "safety", "love"], WL = ["Clear the mortgage fast", "End up wealthier", "Stay safe if pay stops", "Love the home"];
function unitTag(u) { return { $: "$", "%": "%", yr: "years", mo: "months", pp: "points" }[u] || ""; }
function buildSide() {
  const open = new Set([...document.querySelectorAll(".side details[open]")].map(d => d.dataset.g));
  if (!open.size) ["goal", "money", "future"].forEach(g => open.add(g));
  let h = `<details data-g="goal"><summary>What matters to you</summary><div class="in"><div class="chips" id="goals">${Object.keys(GOALS).map(g => `<button data-goal="${g}">${g}</button>`).join("")}</div>
    ${WK.map((k, i) => `<div class="prow"><label for="w-${k}">${WL[i]}</label><span class="num" id="wv-${k}"></span><input type="range" id="w-${k}" min="0" max="10" step="1"></div>`).join("")}
    <p class="note">Rate how much you like each home under Compare homes.</p></div></details>`;
  h += `<details data-g="opts"><summary>Options to explore</summary><div class="in">
    <div>${[["own", "Own deposit (insurance applies under 20%)"], ["fhbg", "5% Deposit Scheme, no insurance"], ["btb", "Boost to Buy, government owns a share"]].map(o => opt(...o)).join("")}
    <p class="note">Boost to Buy is off: the South East Queensland places in round 2 were all allocated by September 2026. Turn it on to see what a new round would mean.</p></div>
    <div>${[["var", "Variable with offset"], ["split", "Split, part fixed"], ["fix", "Fully fixed"]].map(o => opt(...o)).join("")}</div>
    <div class="rng">Deposits from <input id="o-depMin" type="number" min="5" max="60" step="5" aria-label="Smallest deposit percent">to <input id="o-depMax" type="number" min="5" max="60" step="5" aria-label="Largest deposit percent">%</div></div></details>`;
  for (const [g, title] of D.groups) {
    h += `<details data-g="${g}"><summary>${title}</summary><div class="in">`;
    for (const k in state.params) {
      const q = state.params[k]; if (q.group !== g) continue;
      if (q.unit === "bool") { h += `<label class="check"><input type="checkbox" id="p-${k}" data-p="${k}"><span>${q.label}<br><span class="note">${q.help}</span></span></label>`; continue; }
      h += `<div class="prow" data-row="${k}"><label for="p-${k}">${q.label}${q.help ? ` <button class="q" data-help="${k}" aria-expanded="false" aria-label="About ${q.label}">why?</button>` : ""}</label>
        <span class="num">${q.unit === "$" ? "$" : ""}<input type="number" id="n-${k}" data-n="${k}" step="any" aria-label="${q.label}">${q.unit === "$" ? "" : unitTag(q.unit)}</span>
        <input type="range" id="p-${k}" data-p="${k}" min="${q.min}" max="${q.max}" step="${q.step}">
        ${"lo" in q ? `<div class="rng">Could be <input type="number" step="any" id="lo-${k}" data-lo="${k}" aria-label="${q.label}, lowest">to <input type="number" step="any" id="hi-${k}" data-hi="${k}" aria-label="${q.label}, highest"></div>` : ""}
        <p class="help" id="h-${k}" hidden>${q.help}</p></div>`;
    }
    h += "</div></details>";
  }
  $("side").innerHTML = h;
  document.querySelectorAll(".side details").forEach(d => d.open = open.has(d.dataset.g));
  syncSide();
}
const opt = (k, label) => `<label class="check"><input type="checkbox" id="o-${k}" data-o="${k}"><span>${label}</span></label>`;
function syncSide() {
  const set = (el, v) => { if (el && el !== document.activeElement) el.value = v; };
  for (const k in state.params) {
    const q = state.params[k], s = $("p-" + k);
    if (q.unit === "bool") { s.checked = q.value; continue; }
    s.min = Math.min(q.min, q.value); s.max = Math.max(q.max, q.value);      // typing a bigger number stretches the slider
    s.value = q.value; set($("n-" + k), q.value);
    if ("lo" in q) {
      set($("lo-" + k), q.lo); set($("hi-" + k), q.hi);
      const f = v => Math.max(0, Math.min(100, (v - s.min) / (s.max - s.min) * 100)) + "%";
      s.style.setProperty("--a", f(q.lo)); s.style.setProperty("--b", f(q.hi));
    }
    document.querySelector(`[data-row="${k}"]`).classList.toggle("changed", q.value !== D.params[k].value);
  }
  for (const k of ["own", "fhbg", "btb", "var", "split", "fix"]) $("o-" + k).checked = state.options[k];
  set($("o-depMin"), state.options.depMin); set($("o-depMax"), state.options.depMax);
  WK.forEach(k => { $("w-" + k).value = state.weights[k]; $("wv-" + k).textContent = state.weights[k] + " of 10"; });
  document.querySelectorAll("#goals button").forEach(b => b.setAttribute("aria-pressed", GOALS[b.dataset.goal].every((v, i) => v === state.weights[WK[i]])));
}

// ---------- Charts ----------
const tip = $("tip");
function showTip(ev, head, rows) {
  tip.textContent = "";
  const b = document.createElement("b"); b.textContent = head; tip.append(b);
  for (const [name, val, color] of rows) {
    const d = document.createElement("div"), i = document.createElement("i"), v = document.createElement("b"), n = document.createElement("span");
    if (color) { i.style.background = color; d.append(i); }
    v.textContent = val; n.textContent = name; d.append(v, n); tip.append(d);
  }
  tip.style.display = "block";
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.max(6, Math.min(innerWidth - w - 6, ev.clientX + 14)) + "px";
  tip.style.top = Math.max(6, ev.clientY - h - 14) + "px";
}
const hideTip = () => { tip.style.display = "none"; };
function ticks(lo, hi, n) {
  const raw = (hi - lo) / n || 1, m = Math.pow(10, Math.floor(Math.log10(raw))), s = [1, 2, 2.5, 5, 10].find(x => x * m >= raw) * m, out = [];
  for (let v = Math.ceil(lo / s - 1e-9) * s; v <= hi + s * 1e-9; v += s) out.push(Math.abs(v) < s * 1e-9 ? 0 : v);
  return out;
}
const openTables = new Set();
function fig(id, title, note, legend, table) {            // title states the finding, table is the no-hover twin
  const f = $(id);
  if (!f.firstChild) {
    f.innerHTML = `<figcaption><h3></h3><p></p></figcaption><div class="plot"></div>${table ? `<details class="tbl"><summary>Show the numbers</summary><div class="scroll"></div></details>` : ""}`;
    if (table) f.querySelector("details").addEventListener("toggle", e => { e.target.open ? openTables.add(id) : openTables.delete(id); schedule(); });
  }
  f.querySelector("h3").textContent = title; f.querySelector("figcaption p").textContent = note || "";
  if (table && openTables.has(id)) f.querySelector(".scroll").innerHTML = tableHTML(...table());
  const plot = f.querySelector(".plot");
  plot.innerHTML = legend && legend.length > 1 ? `<div class="legend">${legend.map(([n, c, dot]) => `<span><i class="${dot ? "dot" : ""}" style="background:${c}"></i>${esc(n)}</span>`).join("")}</div>` : "";
  return plot;
}
const tableHTML = (head, rows) => `<table><thead><tr>${head.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;

// Put labels above their points, lifting each one until it covers neither a point nor another label
function placeLabels(points, right) {
  const boxes = points.map(q => [q.px - 6, q.py - 6, q.px + 6, q.py + 6]);
  return points.filter(q => q.label).map(q => {
    const w = q.label.length * 7 + 4, end = q.px + w > right, x = end ? q.px + 5 : q.px - 5, x0 = end ? x - w : x; let y = q.py - 11;
    while (boxes.some(b => x0 < b[2] && x0 + w > b[0] && y - 11 < b[3] && y + 3 > b[1]) && y > 12) y -= 4;
    boxes.push([x0, y - 11, x0 + w, y + 3]);
    return (q.py - y > 16 ? `<line x1="${q.px}" x2="${q.px}" y1="${q.py - 6}" y2="${y + 4}" stroke="var(--axis)"/>` : "") + `<text class="k" x="${x}" y="${y}" text-anchor="${end ? "end" : "start"}">${esc(q.label)}</text>`;
  }).join("");
}
function lineChart(id, c) {
  const xs = c.series[0].pts.map(q => q[0]);
  const plot = fig(id, c.title, c.note, c.series.map(s => [s.name, s.color]), () => {
    const step = Math.max(1, Math.ceil(xs.length / 25));
    return [[c.xName, ...c.series.map(s => s.name)], xs.filter((_, i) => i % step === 0 || i === xs.length - 1).map(x => { const i = xs.indexOf(x); return [c.xTip ? c.xTip(x) : c.xFmt(x), ...c.series.map(s => s.pts[i] && s.pts[i][1] !== null ? c.yTip(s.pts[i][1]) : "\u2013")]; })];
  });
  const W = Math.max(260, plot.clientWidth), H = c.h || 270, m = { l: 58, r: 14, t: 18, b: 42 };
  const x0 = xs[0], x1 = xs[xs.length - 1], all = c.series.flatMap(s => s.pts.map(q => q[1]).filter(v => v !== null)).concat((c.hlines || []).map(h => h.y), (c.dots || []).map(d => d.y), c.zero === false ? [] : [0]);
  let lo = Math.min(...all), hi = Math.max(...all); if (hi - lo < 1e-9) hi = lo + 1;
  const yt = ticks(lo, hi, 5); if (lo < 0) lo -= (hi - lo) * .04; hi += (hi - lo) * .06;
  const X_ = v => m.l + (v - x0) / (x1 - x0 || 1) * (W - m.l - m.r), Y = v => H - m.b - (v - lo) / (hi - lo) * (H - m.t - m.b);
  let s = "";
  for (const v of yt) s += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="${v === 0 ? "var(--axis)" : "var(--line)"}"/><text x="${m.l - 8}" y="${Y(v) + 4}" text-anchor="end">${c.yFmt(v)}</text>`;
  const xt = (c.xTicks || ticks(x0, x1, W < 480 ? 4 : 7));
  for (const v of xt) s += `<text x="${X_(v)}" y="${H - m.b + 18}" text-anchor="middle">${c.xFmt(v)}</text>`;
  s += `<text x="${(m.l + W - m.r) / 2}" y="${H - 4}" text-anchor="middle">${esc(c.xName)}</text>`;
  if (c.band) s += `<path d="M${c.band.map(q => `${X_(q[0])},${Y(q[1])}`).join("L")}L${[...c.band].reverse().map(q => `${X_(q[0])},${Y(q[2])}`).join("L")}Z" fill="${c.series[0].color}" opacity=".13"/>`;
  for (const h of c.hlines || []) s += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(h.y)}" y2="${Y(h.y)}" stroke="var(--ink2)" stroke-width="1.5" stroke-dasharray="6 4"/><text x="${W - m.r}" y="${Y(h.y) - 6}" text-anchor="end">${esc(h.label)}</text>`;
  for (const l of c.series) {
    let d = "", pen = false;
    for (const [x, y] of l.pts) { if (y === null) { pen = false; continue; } d += (pen ? "L" : "M") + X_(x).toFixed(1) + "," + Y(y).toFixed(1); pen = true; }
    s += `<path d="${d}" fill="none" stroke="${l.color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
  }
  for (const v of c.vlines || []) if (v.x >= x0 && v.x <= x1) { const right = X_(v.x) > W * .62; s += `<line x1="${X_(v.x)}" x2="${X_(v.x)}" y1="${m.t}" y2="${H - m.b}" stroke="var(--ink2)" stroke-width="1.5" stroke-dasharray="6 4"/><text class="k" x="${X_(v.x) + (right ? -6 : 6)}" y="${m.t + 4 + 15 * (v.row || 0)}" text-anchor="${right ? "end" : "start"}">${esc(v.label)}</text>`; }
  const dots = (c.dots || []).filter(q => q.x >= x0 && q.x <= x1).map(q => ({ ...q, px: X_(q.x), py: Y(q.y) }));
  s += placeLabels(dots, W) + dots.map(q => `<circle cx="${q.px}" cy="${q.py}" r="5" fill="var(--ink)" stroke="var(--bg)" stroke-width="2"/>`).join("");
  s += `<line class="ch" y1="${m.t}" y2="${H - m.b}" stroke="var(--axis)" visibility="hidden"/>`;
  plot.insertAdjacentHTML("beforeend", `<svg viewBox="0 0 ${W} ${H}" height="${H}" tabindex="0" role="img" aria-label="${esc(c.title)}">${s}<rect x="${m.l}" y="0" width="${W - m.l - m.r}" height="${H - m.b}" fill="transparent"/></svg>`);
  const svg = plot.querySelector("svg"), ch = svg.querySelector(".ch"); let at = 0;
  const show = (i, ev) => { at = i; const px = X_(xs[i]); ch.setAttribute("x1", px); ch.setAttribute("x2", px); ch.setAttribute("visibility", "visible"); showTip(ev, c.xTip ? c.xTip(xs[i]) : c.xFmt(xs[i]), c.series.filter(l => l.pts[i] && l.pts[i][1] !== null).map(l => [l.name, c.yTip(l.pts[i][1]), l.color])); };
  svg.addEventListener("pointermove", ev => { const r = svg.getBoundingClientRect(), v = x0 + ((ev.clientX - r.left) * W / r.width - m.l) / (W - m.l - m.r) * (x1 - x0); let b = 0; xs.forEach((x, i) => { if (Math.abs(x - v) < Math.abs(xs[b] - v)) b = i; }); show(b, ev); });
  const off = () => { hideTip(); ch.setAttribute("visibility", "hidden"); };
  svg.addEventListener("pointerleave", off); svg.addEventListener("blur", off);
  svg.addEventListener("keydown", ev => { if (ev.key !== "ArrowRight" && ev.key !== "ArrowLeft") return; ev.preventDefault(); const r = svg.getBoundingClientRect(), i = Math.max(0, Math.min(xs.length - 1, at + (ev.key === "ArrowRight" ? 1 : -1))); show(i, { clientX: r.left + X_(xs[i]) * r.width / W, clientY: r.top + 60 }); });
}

function barList(id, c) {                                   // horizontal bars from zero, one optional dashed reference
  const plot = fig(id, c.title, c.note, null, () => [[c.name || "", c.valueName], c.rows.map(r => [r.name, c.fmt(r.v)])]);
  const max = Math.max(...c.rows.map(r => r.v), c.ref ? c.ref.v : 0) || 1, W = v => Math.max(0, v / max * 66);
  plot.insertAdjacentHTML("beforeend", `<div class="hb">${c.rows.map(r => `<div>${esc(r.name)}</div><div class="tr"><i style="width:${W(r.v)}%;${r.color ? `background:${r.color}` : ""}"></i>${c.ref ? `<u style="left:${W(c.ref.v)}%"></u>` : ""}<span style="left:${W(r.v)}%">${c.fmt(r.v)}</span></div>`).join("")}</div>${c.ref ? `<p class="note" style="margin-top:10px">Dashed line: ${esc(c.ref.label)}, ${c.fmt(c.ref.v)}</p>` : ""}`);
}

function scatter(id, c) {
  const plot = fig(id, c.title, c.note, c.legend, () => [["Home", "Plan", c.xName, c.yName], c.front.map(q => [shortHome(q.r.home), planName(q.r.s), c.xFmt(q.x), c.yFmt(q.y)])]);
  const W = Math.max(260, plot.clientWidth), H = 390, m = { l: 62, r: 16, t: 34, b: 42 };
  if (!c.pts.length) { plot.insertAdjacentHTML("beforeend", `<p class="warn">No plan passes the checks with these assumptions.</p>`); return; }
  const span = v => { let a = Math.min(...v), b = Math.max(...v); const d = (b - a || 1) * .07; return [a - d, b + d]; };
  const [x0, x1] = span(c.pts.map(q => q.x)), [y0, y1] = span(c.pts.map(q => q.y));
  const X_ = v => m.l + (v - x0) / (x1 - x0) * (W - m.l - m.r), Y = v => H - m.b - (v - y0) / (y1 - y0) * (H - m.t - m.b);
  let s = "";
  for (const v of ticks(y0, y1, 5)) s += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="${v === 0 ? "var(--axis)" : "var(--line)"}"/><text x="${m.l - 8}" y="${Y(v) + 4}" text-anchor="end">${c.yFmt(v)}</text>`;
  for (const v of ticks(x0, x1, 6)) s += `<text x="${X_(v)}" y="${H - m.b + 18}" text-anchor="middle">${+v.toFixed(2)}</text>`;
  s += `<text x="${(m.l + W - m.r) / 2}" y="${H - 4}" text-anchor="middle">${esc(c.xName)}</text>`;
  if (c.front.length > 1) s += `<path d="M${c.front.map(q => `${X_(q.x)},${Y(q.y)}`).join("L")}" fill="none" stroke="var(--ink2)" stroke-width="1.5"/>`;
  const layer = f => c.pts.filter(f).forEach(q => { s += `<circle cx="${X_(q.x)}" cy="${Y(q.y)}" r="${q.now ? 8 : 5}" fill="${q.color}" stroke="${q.now ? "var(--ink)" : "var(--bg)"}" stroke-width="${q.now ? 2.5 : 1.5}"/>`; });
  layer(q => !q.mine); layer(q => q.mine && !q.now); layer(q => q.now);
  s += placeLabels([...c.labels, ...c.pts].map(q => ({ label: q.label, px: X_(q.x), py: Y(q.y) })), W);
  plot.insertAdjacentHTML("beforeend", `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="${esc(c.title)}" style="cursor:pointer">${s}</svg>`);
  const svg = plot.querySelector("svg");
  const near = ev => { const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) * W / r.width, py = (ev.clientY - r.top) * H / r.height; let b = null, bd = 900; for (const q of c.pts) { const d = (X_(q.x) - px) ** 2 + (Y(q.y) - py) ** 2; if (d < bd) { bd = d; b = q; } } return b; };
  svg.addEventListener("pointermove", ev => { const q = near(ev); q ? showTip(ev, shortHome(q.r.home), [["", planName(q.r.s)], ["to mortgage-free", yrs(q.r.T)], ["interest", money(q.r.interest)], ["left after settlement", money(q.r.opening)], [`vs renting after ${P.horizon} years`, money(q.r.adv)]]) : hideTip(); });
  svg.addEventListener("pointerleave", hideTip);
  svg.addEventListener("click", ev => { const q = near(ev); if (q) { state.pick = { home: q.r.home.id, plan: q.r.s }; hideTip(); render(); } });
}

function tornado(id, c) {
  const plot = fig(id, c.title, c.note, [["If it goes against the plan", "var(--s2)"], ["If it goes your way", "var(--s1)"]], () => [["Assumption", "Low", "Result", "High", "Result"], c.rows.map(r => [r.name, r.loTxt, c.fmt(r.a), r.hiTxt, c.fmt(r.b)])]);
  const W = Math.max(260, plot.clientWidth), rowH = 30, L = W < 520 ? 0 : 210, top = 22, H = top + c.rows.length * (rowH + (L ? 0 : 14)) + 30, m = 58;
  const v = c.rows.flatMap(r => [r.a, r.b]).concat(c.mid), lo = Math.min(...v), hi = Math.max(...v), sp = hi - lo || 1, X_ = q => L + m + (q - lo) / sp * (W - L - 2 * m);
  let s = `<line x1="${X_(c.mid)}" x2="${X_(c.mid)}" y1="${top - 6}" y2="${H - 24}" stroke="var(--axis)"/><text class="k" x="${X_(c.mid)}" y="${H - 8}" text-anchor="middle">Your plan: ${c.fmt(c.mid)}</text>`;
  c.rows.forEach((r, i) => {
    const y = top + i * (rowH + (L ? 0 : 14)) + (L ? 0 : 14);
    s += L ? `<text class="k" x="0" y="${y + 13}">${esc(r.name)}</text>` : `<text class="k" x="0" y="${y - 3}">${esc(r.name)}</text>`;
    for (const [val, txt] of [[r.a, r.loTxt], [r.b, r.hiTxt]]) {
      const good = c.up ? val > c.mid : val < c.mid, a = X_(Math.min(val, c.mid)), b = X_(Math.max(val, c.mid)); if (b - a < .5) continue;
      const left = val < c.mid;
      s += `<rect x="${a + (left ? 0 : 1)}" y="${y}" width="${Math.max(1, b - a - 1)}" height="18" rx="3" fill="${good ? "var(--s1)" : "var(--s2)"}"/>`;
      const clash = Math.sign(r.a - c.mid) === Math.sign(r.b - c.mid) && Math.abs(val - c.mid) < Math.max(Math.abs(r.a - c.mid), Math.abs(r.b - c.mid)) - 1e-9;
      if (!clash) s += `<text x="${left ? a - 5 : b + 5}" y="${y + 13}" text-anchor="${left ? "end" : "start"}">${esc(txt)}</text>`;
    }
  });
  plot.insertAdjacentHTML("beforeend", `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="${esc(c.title)}">${s}${c.rows.map((r, i) => `<rect data-i="${i}" x="0" y="${top + i * (rowH + (L ? 0 : 14)) - 4}" width="${W}" height="${rowH + (L ? 0 : 14)}" fill="transparent"/>`).join("")}</svg>`);
  const svg = plot.querySelector("svg");
  svg.addEventListener("pointermove", ev => { const r = c.rows[ev.target.dataset.i]; r ? showTip(ev, r.name, [["at " + r.loTxt, c.fmt(r.a)], ["at " + r.hiTxt, c.fmt(r.b)]]) : hideTip(); });
  svg.addEventListener("pointerleave", hideTip);
}

function hist(id, c) {
  let n = 22, lo = Math.min(...c.v), hi = Math.max(...c.v), w = (hi - lo) / n || 1;
  if (c.unit) { w = Math.max(1, Math.ceil((hi - lo) / c.unit / 24)) * c.unit; lo -= c.unit / 2; n = Math.max(1, Math.ceil((hi - lo + 1e-9) / w)); hi = lo + n * w; }   // whole months only, so no false gaps
  const bins = Array(n).fill(0);
  c.v.forEach(v => bins[Math.min(n - 1, Math.floor((v - lo) / w))]++);
  const plot = fig(id, c.title, c.note, c.legend, () => [[c.xName, "Futures"], bins.map((b, i) => [c.fmt(lo + i * w) + " to " + c.fmt(lo + (i + 1) * w), b])]);
  const W = Math.max(260, plot.clientWidth), H = 220, m = { l: 8, r: 8, t: 14, b: 42 }, top = Math.max(...bins), X_ = v => m.l + (v - lo) / (hi - lo || 1) * (W - m.l - m.r), bw = (W - m.l - m.r) / n;
  let s = `<line x1="${m.l}" x2="${W - m.r}" y1="${H - m.b}" y2="${H - m.b}" stroke="var(--axis)"/>`;
  bins.forEach((b, i) => { const h = b / top * (H - m.t - m.b), mid = lo + (i + .5) * w; if (b) s += `<rect data-i="${i}" x="${m.l + i * bw + 1}" y="${H - m.b - h}" width="${bw - 2}" height="${h}" rx="2" fill="${c.good(mid) ? "var(--s1)" : "var(--s2)"}"/>`; });
  for (const v of ticks(lo, hi, W < 480 ? 3 : 5)) s += `<text x="${Math.max(20, Math.min(W - 24, X_(v)))}" y="${H - m.b + 18}" text-anchor="middle">${c.fmt(v)}</text>`;
  s += `<text x="${W / 2}" y="${H - 4}" text-anchor="middle">${esc(c.xName)}</text>`;
  plot.insertAdjacentHTML("beforeend", `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="${esc(c.title)}">${s}</svg>`);
  const svg = plot.querySelector("svg");
  svg.addEventListener("pointermove", ev => { const i = ev.target.dataset.i; i !== undefined ? showTip(ev, c.fmt(lo + i * w) + " to " + c.fmt(lo + (+i + 1) * w), [["of " + c.v.length + " futures", String(bins[i])]]) : hideTip(); });
  svg.addEventListener("pointerleave", hideTip);
}

const RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"];
function heat(id, c) {
  const plot = fig(id, c.title, c.note);
  const v = c.cells.flat().filter(q => q.v !== null).map(q => q.v), lo = Math.min(...v), hi = Math.max(...v);
  const idx = q => Math.min(6, Math.floor((q - lo) / (hi - lo + 1e-9) * 7));
  plot.insertAdjacentHTML("beforeend", `<div class="scroll"><table style="border-spacing:2px;border-collapse:separate;table-layout:fixed;min-width:620px"><thead><tr><th style="width:62px;border:0">Rate</th>${c.xs.map(x => `<th style="border:0;text-align:center;padding:4px 2px">${short(x)}</th>`).join("")}</tr></thead><tbody>${c.cells.map((row, i) => `<tr><th style="border:0">${c.ys[i].toFixed(2)}%</th>${row.map(q => q.v === null ? `<td style="border:0;text-align:center;padding:7px 2px;background:var(--side);color:var(--ink2);border-radius:4px" title="${esc(q.why)}">no</td>` : `<td style="border:0;text-align:center;padding:7px 2px;border-radius:4px;background:${RAMP[idx(q.v)]};color:${idx(q.v) > 2 ? "#fff" : "#0b0b0b"}">${q.v.toFixed(1)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
}

// ---------- Compute ----------
const PLAIN = { route: "own", dep: .2, gov: 0, loan: "var" };
const run = (over, h, s, o) => E.simulate(Object.assign({}, P, over), h || cur.home, s || cur.s, o);
function compute() {
  P = E.values(state.params);
  X = E.explore(P, state.homes, state.options, state.weights);
  const home = state.homes.find(h => h.id === state.pick.home) || (X.ranked[0] || {}).home || state.homes[0];
  cur = E.evaluate(P, home, state.pick.plan || (X.best[home.id] || {}).s || PLAIN, { record: true });
  if (!base) base = snap();
}
const snap = () => ({ T: cur.T, interest: cur.interest, upfront: cur.upfront, month: cur.payment + cur.ownMonth, adv: cur.adv, runway: cur.runway });
const FAIL = { scheme: "scheme rules", cash: "cash at settlement", bank: "bank lending test", shock: "pay cut", rate: "rate rise" };
const fails = r => Object.keys(FAIL).filter(k => !r.checks[k]).map(k => FAIL[k]);

// ---------- Result band ----------
function renderBand() {
  const s = cur.s, auto = !state.pick.home && !state.pick.plan;
  const deps = [2, 5, 10, 15, 20, 25, 30, 35, 40, 50].filter(d => d > 2 || s.route === "btb"), dNow = Math.round(s.dep * 100);
  const g = cur.home.isNew ? 30 : 25, routes = [["own0", "Own deposit"], ["fhbg0", "5% Deposit Scheme"], ["btb10", "Boost to Buy 10%"], ["btb20", "Boost to Buy 20%"], ["btb" + g, `Boost to Buy ${g}%`]];
  const sel = (id, label, items, now) => `<select id="${id}" aria-label="${label}">${items.map(([v, t]) => `<option value="${esc(v)}"${String(v) === String(now) ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
  if (!$("choice").contains(document.activeElement) || document.activeElement.tagName !== "SELECT" || true) $("choice").innerHTML =
    `<span>${auto ? "Best fit for your priorities" : "Your choice"}</span>` + sel("c-home", "Home", state.homes.map(h => [h.id, `${h.name} (${short(h.price)})`]), cur.home.id)
    + sel("c-dep", "Deposit", deps.map(d => [d, d + "% deposit"]), dNow) + sel("c-route", "Funding", routes, s.route + Math.round(s.gov * 100)) + sel("c-loan", "Loan", [["var", "Variable with offset"], ["split", "Split loan"], ["fix", "Fixed loan"]], s.loan)
    + (auto ? "" : `<button id="c-auto">Use best fit</button>`);
  const n = Object.keys(FAIL).length, bad = fails(cur), month = cur.payment + cur.ownMonth;
  const d = (now, was, fmt, tol) => was === null || now === null || Math.abs(now - was) < tol ? "" : `<em>${now > was ? "+" : "\u2212"}${fmt(Math.abs(now - was))}</em>`;
  const cell = (big, small, delta) => `<div class="kpi"><b>${big}</b><span>${small}</span>${delta}</div>`;
  $("kpis").innerHTML =
    cell(when(cur.T), cur.T === null ? "not mortgage-free" : `mortgage-free, in ${yrs(cur.T)}`, d(cur.T, base.T, v => v + (v === 1 ? " month" : " months"), .5))
    + cell(short(cur.interest), "interest in total", d(cur.interest, base.interest, short, 500))
    + cell(money(cur.opening), `left after paying ${short(cur.upfront)}`, d(cur.upfront, base.upfront, v => short(v) + " upfront", 500))
    + cell(money(month), `a month, loan and home costs`, d(month, base.month, money, 5))
    + cell(short(Math.abs(cur.adv)), `${cur.adv >= 0 ? "better" : "worse"} off than renting after ${P.horizon} years`, d(cur.adv, base.adv, short, 500))
    + cell(bad.length ? `${n - bad.length} of ${n}` : "All pass", bad.length ? "fails: " + bad.join(", ") : `safety checks, ${Math.floor(cur.runway)} months of runway`, "");
}

// ---------- Tabs ----------
const TABS = [["plan", "Your plan"], ["homes", "Compare homes"], ["loan", "Loan and deposit"], ["time", "When to buy, or rent"], ["risk", "What could go wrong"], ["method", "How it works"]];
const F = id => `<figure id="${id}"></figure>`;
const shell = {
  plan: `<div class="lead"><h2 id="planH"></h2><p id="planP"></p></div><div id="planWarn"></div><div class="two"><ol class="steps" id="steps"></ol><div style="display:grid;gap:34px">${F("fLimit")}<div><h3>Safety checks</h3><div class="checks" id="checks" style="margin-top:8px"></div></div></div></div>
    ${F("fPath")}<div><h3 id="segH"></h3><div id="seg" style="margin-top:10px"></div></div><div id="savedBox"></div>`,
  homes: `<div class="lead"><h2 id="homesH"></h2><p>Each home is shown with the deposit and loan that suit it best. Change a price or a rating and everything updates. Click a name to make it your plan.</p></div>
    <div><div class="scroll"><table class="homes" id="homesT"></table></div><p style="margin-top:12px"><button class="btn" id="addHome">Add a home</button></p></div>
    <div><p class="ctl" style="margin-bottom:10px"><label for="mapY">Compare mortgage-free time with</label><select id="mapY"><option value="adv">wealth compared with renting</option><option value="interest">total interest</option><option value="opening">cash left after settlement</option></select></p>${F("fMap")}</div><div class="two">${F("fPrice")}${F("fDuty")}</div>`,
  loan: `<div class="lead"><h2 id="loanH"></h2><p id="loanP"></p></div>${F("fBal")}<div class="two">${F("fDepI")}${F("fDepC")}${F("fFix")}${F("fLive")}</div>`,
  time: `<div class="lead"><h2 id="timeH"></h2><p id="timeP"></p></div>${F("fWait")}<div class="two">${F("fRent")}${F("fEven")}</div>`,
  risk: `<div class="lead"><h2 id="riskH"></h2><p>Every test below uses the low and high ends you set under "Could be" in the assumptions.</p></div><div class="stat" id="odds"></div><div class="two">${F("fHistT")}${F("fHistW")}</div>${F("fStress")}
    <div><p class="ctl" style="margin-bottom:10px"><label for="torn">Show the effect on</label><select id="torn"><option value="T">years to mortgage-free</option><option value="adv">wealth compared with renting</option><option value="interest">total interest</option></select></p>${F("fTorn")}</div>${F("fHeat")}`,
  method: `<div class="lead"><h2>How it works, and what changed from version 3</h2></div><div class="prose" id="prose"></div><div id="allBox"><h3>Best 40 plans that pass</h3><div class="scroll"><table id="allT" style="margin-top:8px"></table></div></div>`
};
const chartYears = r => Math.max(3, Math.min(30, Math.ceil(((r.T || 360) - P.wait) / 12) + 1));
const LBL = { cash: "Cash you will have", bank: "What a bank will lend", shock: "Surviving a pay cut", rate: "Surviving a rate rise", goal: "Your mortgage-free goal" };

const tabs = {
  plan() {
    const h = cur.home, s = cur.s, lims = [s, { ...s, route: "own", dep: .2, gov: 0 }].map(q => ({ q, l: E.priceLimits(P, h, q) })).sort((a, b) => b.l.withGoal - a.l.withGoal);
    const lim = lims[0].l, top = lim.withGoal, spare = cur.room >= 0 ? cur.capacity : 0;
    const bind = ["cash", "bank", "shock", "rate", "goal"].reduce((a, k) => lim[k] < lim[a] ? k : a, "goal");
    $("planH").textContent = `${shortHome(h)}, ${planName(s)}`;
    $("planP").textContent = cur.ok ? `Settle in ${when(P.wait)}, put your spare cash in the ${s.loan === "fix" ? "loan and savings" : "offset"}, and you are mortgage-free ${cur.T === null ? "only at the end of the loan" : "by " + when(cur.T)}.${!state.pick.home && new Set(state.homes.filter(z => z.on).map(z => z.love)).size === 1 ? " You have rated every home the same, so the cheapest one wins. Rate them under Compare homes." : ""}` : "This plan does not pass every check. See below what stops it.";
    $("planWarn").innerHTML = cur.ok ? "" : `<p class="warn"><b>Do not go ahead as is.</b> It fails: ${esc(fails(cur).join(", "))}${cur.why ? " (" + esc(cur.why) + ")" : ""}. ${X.ranked.length ? "Press \u201cUse best fit\u201d to see a plan that works." : "No home and loan combination passes. Try a lower price, more savings or a smaller reserve."}</p>`;
    const line = cur.price >= 710000 && cur.price < 800000 && !h.isNew ? Math.floor(cur.price / 10000) * 10000 - 1 : cur.price >= 800000 && cur.price < 850000 && !h.isNew ? 799999 : h.isNew && cur.price >= 750000 && cur.price < 800000 ? 749999 : null;
    const save = line ? cur.duty - E.firstHomeDuty(line, h.isNew) + E.grantFor(line, h.isNew) - cur.grant : 0;
    const monthly = E.household(P).net - P.living - cur.ownMonth - cur.payment;
    const steps = [
      ["Get loan approval in writing", money(cur.loan), `The bank tests you at ${(P.varRate + cur.load + P.buffer).toFixed(2)}%. On these numbers it would lend up to about ${short(spare)}.${cur.dti >= 6 ? " Your debt is over 6 times income, which many banks now ration." : ""}`],
      ["Know your walk-away price", top ? money(top) : "none", `With a ${pct(lims[0].q.dep)} deposit, the limit is ${LBL[bind].toLowerCase()}. This is what you can afford, not what this home is worth: compare recent sales nearby before you offer.${line ? ` Offering ${money(line)} instead of ${money(cur.price)} also ${h.isNew ? "keeps the grant, worth" : "cuts duty by"} ${money(save)}.` : ""}`],
      ["Have the cash ready", money(cur.upfront), `You are on track to hold ${money(cur.cash)} by ${when(P.wait)}. After the deposit, duty and fees, ${money(cur.opening)} is left.`],
      [s.loan === "var" ? "Take a variable loan with a full offset" : s.loan === "split" ? `Split the loan, ${P.splitShare}% fixed for ${P.fixYears} years` : `Fix for ${P.fixYears} years`, money(cur.payment) + "/mo", `Ask for ${(s.loan === "fix" ? P.fixRate + cur.load : P.varRate + cur.load).toFixed(2)}% or better over ${P.term} years.${cur.lmi ? ` Includes ${money(cur.lmi)} of lenders mortgage insurance added to the loan.` : ""}${s.loan !== "var" ? " Fixed loans usually have no offset and limit extra repayments to about $10,000 a year." : ""}`],
      [s.loan === "fix" ? "Save what is left over" : "Move everything left over into the offset", money(monthly * P.sweep / 100 * (1 - P.investShare / 100)) + "/mo", `Start with the ${money(Math.max(0, cur.opening))} left after settlement. It stays available, and it includes the ${money(P.reserve)} you never touch.`],
      [`Before you sign for ${shortHome(h)}`, "", h.note || "Get a building and pest inspection, a flood search and a real insurance quote."]
    ];
    $("steps").innerHTML = steps.map(([t, v, p]) => `<li><b>${esc(t)}</b><span class="v">${esc(v)}</span><p>${esc(p)}</p></li>`).join("");
    barList("fLimit", { title: top ? `Your ceiling is ${money(top)}, set by ${LBL[bind].toLowerCase()}` : "No price passes every test", note: `Highest price for a home like this that passes each test, with ${planName(lims[0].q)}.`, name: "Test", valueName: "Highest price", fmt: short, rows: Object.keys(LBL).map(k => ({ name: LBL[k], v: lim[k], color: k === bind ? "var(--s2)" : "var(--s1)" })), ref: { v: cur.price, label: "this home" } });
    const c = cur.checks, row = (ok, t, x) => `<div><span class="${ok ? "pass" : "fail"}">${ok ? "\u2713 Pass" : "\u2717 Fail"}</span><span>${t}</span><span class="x">${x}</span></div>`;
    $("checks").innerHTML = row(c.cash, `Keep ${short(P.reserve)} after settlement`, money(cur.opening) + " left") + row(c.bank, "Bank lending test", `${money(cur.assessPay)} of ${money(Math.max(0, cur.room))} a month`)
      + row(c.shock, `${P.shockLoss}% pay cut for ${P.shockMonths} months`, `lowest cash ${money(cur.shockMin)}`) + row(c.rate, `Rates up ${P.stressRate} points`, `${money(cur.stressMargin)} a month spare`)
      + row(c.scheme, "Scheme rules", cur.why || routeName(s)) + `<div><span class="${c.goal ? "pass" : "fail"}">${c.goal ? "\u2713 Met" : "\u2717 Missed"}</span><span>Your goal: mortgage-free in ${P.targetYears} years</span><span class="x">${yrs(cur.T)}</span></div>`;
    path("fPath");
    $("segH").textContent = `Where your ${money(cur.cash)} goes at settlement`;
    const parts = [["Deposit", cur.deposit, "var(--s1)"], ["Transfer duty", cur.duty, "var(--s2)"], ["Registration and fees", cur.reg + cur.fees, "var(--mute)"], ["Left for you", Math.max(0, cur.opening), "var(--s3)"]].filter(q => q[1] > 0), sum = parts.reduce((a, q) => a + q[1], 0), W = $("seg").clientWidth;
    $("seg").innerHTML = `<div class="seg" role="img" aria-label="${parts.map(q => q[0] + " " + money(q[1])).join(", ")}">${parts.map(q => `<i style="flex:${q[1]};background:${q[2]}" title="${q[0]}: ${money(q[1])}">${q[1] / sum * W > 62 ? short(q[1]) : ""}</i>`).join("")}</div><div class="legend" style="margin-top:8px">${parts.map(q => `<span><i class="dot" style="background:${q[2]}"></i>${q[0]}: ${money(q[1])}</span>`).join("")}</div>`;
    const names = Object.keys(state.saved);
    $("savedBox").innerHTML = names.length ? `<h3>Your saved scenarios</h3><div class="scroll"><table style="margin-top:8px"><thead><tr><th>Scenario</th><th>Home</th><th>Mortgage-free</th><th>Interest</th><th>Left after settlement</th><th>vs renting</th><th></th></tr></thead><tbody>${names.map(n => { const r = evalSaved(state.saved[n]); return `<tr><td>${esc(n)}</td><td>${esc(shortHome(r.home))}</td><td>${when(r.T)}</td><td>${money(r.interest)}</td><td>${money(r.opening)}</td><td>${money(r.adv)}</td><td><button class="btn" data-del="${esc(n)}">Delete</button></td></tr>`; }).join("")}</tbody></table></div>` : "";
  },
  homes() {
    const rows = state.homes.map(h => ({ h, r: h.id === cur.home.id ? cur : X.best[h.id] || E.evaluate(P, h, PLAIN) })), ok = rows.filter(q => q.h.on && q.r.ok);
    const quick = ok.reduce((a, q) => !a || q.r.T < a.r.T ? q : a, null);
    $("homesH").textContent = ok.length ? `${ok.length} of ${state.homes.filter(h => h.on).length} homes pass; ${shortHome(quick.h)} clears fastest, in ${yrs(quick.r.T)}` : "No home passes with these assumptions";
    if (!$("homesT").contains(document.activeElement) || document.activeElement.type !== "number") {
      const head = ["Home", "Price", "You like it", "Best plan", "Mortgage-free", "Interest", "Left after settlement", "Cost a month", `vs renting, ${P.horizon} years`, "Result"];
      $("homesT").innerHTML = `<thead><tr>${head.map(t => `<th>${t}</th>`).join("")}</tr></thead><tbody>${rows.map(({ h, r }) => { const c = [
        `<label class="check"><input type="checkbox" data-on="${esc(h.id)}" ${h.on ? "checked" : ""} aria-label="Include ${esc(h.name)}"><span><button class="q" style="font-size:14px;padding:0;text-align:left;font-weight:650" data-home="${esc(h.id)}">${esc(h.name)}</button><small>${esc(h.kind || "")}${/^https:\/\//.test(h.url) ? ` \u00b7 <a href="${esc(h.url)}" target="_blank" rel="noopener">listing</a>` : ""} \u00b7 <button class="q" style="padding:0" data-edit="${esc(h.id)}">edit</button></small></span></label>`,
        `<input type="number" step="1000" value="${h.price}" data-price="${esc(h.id)}" aria-label="Price of ${esc(h.name)}">`,
        `<select data-love="${esc(h.id)}" aria-label="How much you like ${esc(h.name)}">${[1, 2, 3, 4, 5].map(n => `<option ${n === h.love ? "selected" : ""}>${n}</option>`).join("")}</select>`,
        `${pct(r.s.dep)} down<small>${r.s.route === "own" ? "" : routeName(r.s) + ", "}${r.s.loan === "var" ? "variable" : r.s.loan === "fix" ? "fixed" : "split"}</small>`,
        `<b>${when(r.T)}</b><small>${yrs(r.T)}</small>`, money(r.interest), money(r.opening), money(r.payment + r.ownMonth), money(r.adv),
        r.ok ? `<span class="pass">\u2713 Passes</span>` : `<span class="fail">\u2717 Fails</span><small>${esc(fails(r).join(", "))}</small>`];
        return `<tr class="${h.id === cur.home.id ? "sel" : ""}" style="${h.on ? "" : "opacity:.55"}">${c.map((t, i) => `<td data-l="${head[i]}">${t}</td>`).join("")}</tr>`; }).join("")}</tbody>`;
    }
    const y = state.mapY, meta = { adv: ["Wealth compared with renting", 1], interest: ["Total interest", -1], opening: ["Cash left after settlement", 1] }[y]; $("mapY").value = y;
    const pt = r => ({ r, x: r.T / 12, y: r[y] }), good = X.ranked.filter(r => r.T !== null), same = (a, b) => a.home.id === b.home.id && JSON.stringify(a.s) === JSON.stringify(b.s);
    const pts = good.map(r => ({ ...pt(r), mine: r.home.id === cur.home.id, now: same(r, cur), color: r.home.id === cur.home.id ? "var(--s1)" : "var(--mute)" }));
    if (cur.ok && cur.T !== null && !pts.some(q => q.now)) pts.push({ ...pt(cur), mine: true, now: true, color: "var(--s1)" });
    const front = E.pareto(good, r => r.T, -1, r => r[y], meta[1]).map(pt);
    scatter("fMap", { title: front.length ? `${good.length} plans pass, ${front.length === 1 ? "and one beats all the others on both measures" : front.length + " are worth choosing between"}` : "No plan passes", note: `Each dot is one home, deposit and loan. Left is sooner; ${meta[1] > 0 ? "higher" : "lower"} is better. The grey line joins plans nothing else beats on both. Click a dot to choose it.`, xName: "Years to mortgage-free", yName: meta[0], xFmt: v => v.toFixed(1), yFmt: short, pts, front, legend: [[shortHome(cur.home), "var(--s1)", 1], ["Other homes", "var(--mute)", 1]], labels: Object.values(X.best).filter(r => r.T !== null).map(r => ({ ...pt(r), label: shortHome(r.home) })) });
    const prices = []; for (let v = 450000; v <= 1200000; v += 10000) prices.push(...(v > 700000 && v <= 800000 ? [v - 1, v] : [v]));   // both sides of each duty step
    const tpl = isNew => ({ ...cur.home, isNew, buildMonths: 0 }), at = (price, isNew) => { const r = E.simulate({ ...P, offerAdj: 0 }, { ...tpl(isNew), price }, cur.s); return r.T === null ? null : r.T / 12; };
    const est = prices.map(v => [v, at(v, false)]), nw = prices.map(v => [v, at(v, true)]), slope = (at(900000, false) - at(600000, false)) / 3;
    const kLabel = short;
    lineChart("fPrice", { title: `Each extra $100,000 adds about ${slope.toFixed(1)} years`, note: `Same plan and running costs as ${shortHome(cur.home)}, at different prices. Dots are your homes with their own costs.`, xName: "Price", xFmt: kLabel, xTip: money, yFmt: v => +v.toFixed(1), yTip: v => v.toFixed(1) + " years", h: 300, series: [{ name: "Established", color: "var(--s1)", pts: est }, { name: "New", color: "var(--s3)", pts: nw }], dots: rows.filter(q => q.h.on && q.r.T !== null && q.h.price <= 1200000).map(q => ({ x: q.r.price, y: q.r.T / 12, label: shortHome(q.h).replace(/^What if: /, "") })) });
    const tax = isNew => prices.map(v => [v, E.firstHomeDuty(v, isNew) - E.grantFor(v, isNew)]);
    lineChart("fDuty", { title: "Duty starts above $700,000, and the new-home grant stops at $750,000", note: "Transfer duty minus the $30,000 grant. Below zero, the government is paying you.", xName: "Price", xFmt: kLabel, xTip: money, yFmt: short, yTip: money, h: 300, series: [{ name: "Established", color: "var(--s1)", pts: tax(false) }, { name: "New", color: "var(--s3)", pts: tax(true) }], vlines: [{ x: cur.price, label: "this home" }] });
  },
  loan() {
    const h = cur.home, s = cur.s, r = cur.rec, n = chartYears(cur) * 12, xs = [...Array(Math.min(n, r.V.length - 1) + 1).keys()];
    lineChart("fBal", { title: cur.T === null ? "Your cash does not catch up with the loan" : `Your cash catches up with the loan in ${when(cur.T)}`, note: "From that month you could pay the loan off in full. Until then, interest is charged only on the gap between the two lines.", xName: "Years after settlement", xFmt: v => +(v / 12).toFixed(1), xTicks: xs.filter(v => v % (n > 180 ? 60 : n > 84 ? 24 : 12) === 0), xTip: v => when(P.wait + v), yFmt: short, yTip: money, h: 320,
      series: [{ name: "Loan balance", color: "var(--s1)", pts: xs.map(k => [k, r.V[k] + r.F[k]]) }, { name: s.loan === "fix" ? "Your savings" : "Cash in offset and savings", color: "var(--s2)", pts: xs.map(k => [k, r.O[k]]) }], vlines: cur.Tset ? [{ x: cur.Tset, label: "mortgage-free" }] : [] });
    const deps = []; for (let d = 5; d <= 50; d += 5) deps.push(d);
    const own_ = deps.map(d => E.evaluate(P, h, { route: "own", dep: d / 100, gov: 0, loan: s.loan })), sch = deps.map(d => d < 20 && cur.price <= 1e6 ? E.evaluate(P, h, { route: "fhbg", dep: d / 100, gov: 0, loan: s.loan }) : null);
    const cost = q => q.interest + q.lmi, bestD = own_.concat(sch.filter(Boolean)).filter(q => q.ok).reduce((a, q) => !a || cost(q) < cost(a) ? q : a, null);
    const dc = { xName: "Deposit, % of price", xFmt: v => v + "%", xTicks: deps, yFmt: short, yTip: money };
    lineChart("fDepI", { ...dc, title: bestD ? `Interest and insurance are lowest at ${pct(bestD.s.dep)} down: ${short(cost(bestD))}` : "No deposit size passes every check", note: "With an offset, deposit size matters little above 20%. Below 20%, insurance and a dearer rate add up unless you use the scheme.", series: [{ name: "Own deposit", color: "var(--s1)", pts: deps.map((d, i) => [d, cost(own_[i])]) }, { name: "5% Deposit Scheme", color: "var(--s3)", pts: deps.map((d, i) => [d, sch[i] ? cost(sch[i]) : null]) }], vlines: [{ x: s.dep * 100, label: "your plan" }] });
    const maxD = deps.filter((d, i) => own_[i].opening >= P.reserve).pop();
    lineChart("fDepC", { ...dc, title: maxD ? `You can put down up to ${maxD}% and still keep ${short(P.reserve)}` : `No deposit leaves you ${short(P.reserve)}`, note: "Cash still in your hands the day after settlement.", series: [{ name: "Left after settlement", color: "var(--s1)", pts: deps.map((d, i) => [d, own_[i].opening]) }], hlines: [{ y: P.reserve, label: "cash you always keep, " + short(P.reserve) }], vlines: [{ x: s.dep * 100, label: "your plan" }] });
    const mv = []; for (let v = -3; v <= 4.001; v += .5) mv.push(v);
    const rel = loan => mv.map(v => [v, run({ rateMove: v }, h, { ...s, loan }).wealth - run({ rateMove: v }, h, { ...s, loan: "var" }).wealth]), fx = rel("fix"), sp = rel("split");
    const cross = l => { for (let i = 1; i < l.length; i++) if (l[i - 1][1] < 0 && l[i][1] >= 0) return l[i - 1][0] + .5 * -l[i - 1][1] / (l[i][1] - l[i - 1][1]); return null; }, cx = cross(fx);
    lineChart("fFix", { title: fx.every(q => q[1] < 0) ? "Fixing loses at every rate change tested" : cx === null ? "Fixing wins at every rate change tested" : `Fixing only pays off if rates rise by more than ${cx.toFixed(1)} points`, note: `Your wealth after ${P.horizon} years compared with the variable loan. Below zero, fixing leaves you worse off, because spare cash sits in a taxed savings account instead of the offset.`, xName: "Change in variable rates over 2 years, points", xFmt: v => (v > 0 ? "+" : "") + +v.toFixed(1), yFmt: short, yTip: money, series: [{ name: "Fully fixed", color: "var(--s2)", pts: fx }, { name: `Split, ${P.splitShare}% fixed`, color: "var(--s3)", pts: sp }], vlines: [{ x: P.rateMove, label: "your forecast" }] });
    const lv = []; const top = Math.max(6000, P.living + 1000); for (let v = 1000; v <= top; v += 250) lv.push(v);
    const lt = lv.map(v => { const q = run({ living: v }); return [v, q.T === null ? null : q.T / 12]; }), more = run({ living: P.living + 500 });
    lineChart("fLive", { title: cur.T !== null && more.T !== null ? `Spending $500 more a month costs ${more.T - cur.T} ${more.T - cur.T === 1 ? "month" : "months"}` : "Living costs decide whether the loan clears", note: "Household spending without loan or home costs. This is the lever most in your control.", xName: "Living costs a month", xFmt: short, xTip: money, yFmt: v => +v.toFixed(1), yTip: v => v.toFixed(1) + " years", series: [{ name: "Years to mortgage-free", color: "var(--s1)", pts: lt }], vlines: [{ x: P.living, label: "you now" }] });
    const v0 = run({}, h, { ...s, loan: "var" }), f0 = run({}, h, { ...s, loan: "fix" });
    $("loanH").textContent = f0.wealth < v0.wealth ? `A variable loan with an offset beats fixing by ${short(v0.wealth - f0.wealth)}` : `Fixing beats a variable loan by ${short(f0.wealth - v0.wealth)}`;
    $("loanP").textContent = `Wealth after ${P.horizon} years for ${shortHome(h)} on your current forecast. The offset works because each dollar in it saves ${(P.varRate + cur.load).toFixed(2)}%, while a savings account earns ${(E.household(P).savNet * 100).toFixed(2)}% after tax.`;
  },
  time() {
    const h = cur.home, H = P.horizon, g = state.params.growth, end = P.wait + H * 12, ws = []; for (let w = 0; w <= 18; w++) ws.push(w);
    const waitAt = (w, gr) => { const q = { ...P, wait: w, horizon: (end - w) / 12 }, price = cur.price * Math.pow(1 + gr / 100, (w - P.wait) / 12); return E.simulate({ ...q, offerAdj: 0 }, { ...h, price }, cur.s).wealth; };
    const zero = cur.wealth, ser = gr => ws.map(w => [w, waitAt(w, gr) - zero]), mid = ser(g.value), best = mid.reduce((a, q) => q[1] > a[1] ? q : a);
    let flat = null; for (let gr = -10; gr <= 25; gr += .25) if (waitAt(P.wait + 6, gr) < zero) { flat = gr; break; }
    lineChart("fWait", { title: flat === null ? "Waiting six more months pays at any growth tested" : `Waiting six more months only pays if prices ${flat < 0 ? "fall by more than" : "grow less than"} about ${Math.abs(flat).toFixed(1)}% a year`, note: `Wealth in ${when(end)} compared with settling in ${when(P.wait)}. Waiting means more rent, but less mortgage interest at the start and a different price.`, xName: "Settlement month", xFmt: when, xTicks: ws.filter(w => w % (innerWidth < 600 ? 6 : 3) === 0), yFmt: short, yTip: money, h: 300, series: [{ name: `Prices ${g.lo}% a year`, color: "var(--s3)", pts: ser(g.lo) }, { name: `Prices ${g.value}%`, color: "var(--s1)", pts: mid }, { name: `Prices ${g.hi}%`, color: "var(--s2)", pts: ser(g.hi) }], vlines: [{ x: P.wait, label: "your plan" }] });
    const long = Math.max(15, H), r = E.simulate({ ...P, horizon: long }, h, cur.s, { record: true }), ys = [...Array(long + 1).keys()].filter(y => r.rec.buy[y * 12] !== undefined);
    const gap = gr => { const z = E.simulate({ ...P, growth: gr, horizon: long }, h, cur.s, { record: true }).rec; return ys.map(y => [y, z.buy[y * 12] - z.rent[y * 12]]); };
    const mg = gap(g.value), cross = ys.find(y => y > 0 && mg[y][1] >= 0);
    lineChart("fRent", { title: cross ? `Buying pulls ahead of renting after ${cross} ${cross === 1 ? "year" : "years"}` : `Renting and investing stays ahead for all ${long} years`, note: `How far ahead buying is if you sold that year. The renter keeps paying ${money(P.rentWk)} a week, spends the same as you, and invests the rest at ${P.investReturn}%.`, xName: "Years after settlement", xFmt: v => v, xTicks: ys.filter(y => y % (long > 20 ? 5 : 3) === 0), yFmt: short, yTip: money, h: 300, series: [{ name: `Prices ${g.lo}% a year`, color: "var(--s3)", pts: gap(g.lo) }, { name: `Prices ${g.value}%`, color: "var(--s1)", pts: mg }, { name: `Prices ${g.hi}%`, color: "var(--s2)", pts: gap(g.hi) }], vlines: [{ x: H, label: "your stay" }] });
    const ev = ys.filter(y => y > 0).map(y => [y, E.breakEven({ ...P }, r, cur.s, y * 12)]), need = (ev.find(q => q[0] === H) || [])[1];
    lineChart("fEven", { title: need === undefined || need === null ? "Growth needed to match renting" : `To match renting over ${H} years, the home must grow ${need.toFixed(1)}% a year`, note: "Short stays need far more growth, because duty and selling costs are spread over fewer years.", xName: "Years you stay", xFmt: v => v, yFmt: v => +v.toFixed(1) + "%", yTip: v => v.toFixed(1) + "% a year", h: 300, series: [{ name: "Growth needed", color: "var(--s1)", pts: ev }], hlines: [{ y: P.growth, label: `your forecast, ${P.growth}%` }] });
    $("timeH").textContent = cur.adv >= 0 ? `Buying leaves you ${short(cur.adv)} better off than renting after ${H} years` : `Renting would leave you ${short(-cur.adv)} better off after ${H} years`;
    $("timeP").textContent = cur.adv >= 0 ? "That is money only. Owning also gives you security and freedom to change the place." : `That gap, about ${money(-cur.adv / H / 12)} a month, is the price of owning this home: security, space and freedom to change it. ${P.rentWk < 620 ? `Your rent of ${money(P.rentWk)} a week, against a Logan median near $620, is what makes renting hard to beat. Try a dearer rent if you might have to move.` : ""}`;
  },
  risk() {
    const rg = {}; for (const k in state.params) if ("lo" in state.params[k]) rg[k] = [state.params[k].lo, state.params[k].hi];
    const fut = E.futures(P, cur.home, cur.s, rg, 400), share = f => Math.round(fut.filter(f).length / 4), Ts = fut.map(f => (f.T === null ? 360 : f.T) / 12).sort((a, b) => a - b), q = (a, z) => a[Math.floor(z * (a.length - 1))];
    const pg = share(f => f.T !== null && f.T <= P.targetYears * 12), pb = share(f => f.adv > 0), pc = share(f => f.minCash < 0);
    $("riskH").textContent = cur.ok ? `The plan holds: ${pc === 0 ? "cash never runs out" : "cash runs out in " + pc + "%"} in 400 possible futures` : "This plan already fails a check before anything goes wrong";
    $("odds").innerHTML = [[pg + "%", `mortgage-free within your ${P.targetYears}-year goal`], [`${q(Ts, .1).toFixed(1)} to ${q(Ts, .9).toFixed(1)} years`, "likely range to mortgage-free (8 in 10 futures)"], [pb + "%", "better off than renting"]].map(([a, b]) => `<div><b>${a}</b><span>${b}</span></div>`).join("");
    const lg = (a, b) => [[a, "var(--s1)", 1], [b, "var(--s2)", 1]];
    hist("fHistT", { title: "Years to mortgage-free", note: "400 simulated futures, drawn at random from your ranges. Values near your own estimate are more likely.", v: Ts, fmt: v => +v.toFixed(1) + "", xName: "Years from today", unit: 1 / 12, good: v => v <= P.targetYears, legend: lg("Meets your goal", "Misses it") });
    hist("fHistW", { title: `Wealth compared with renting after ${P.horizon} years`, note: "Same 400 futures, measured if you sold at the end of your stay.", v: fut.map(f => f.adv), fmt: short, xName: "Better or worse off than renting", good: v => v >= 0, legend: lg("Buying ahead", "Renting ahead") });
    const b = cur.home.buildMonths || 0, N = b + 48, S = (o, shock) => E.simulate({ ...P, ...o }, cur.home, cur.s, { record: true, shock, stop: N }).rec.cash.map((v, k) => [k, v]);
    const both = S({ rateMove: P.stressRate }, true), low = both.reduce((a, z) => z[1] < a[1] ? z : a);
    lineChart("fStress", { title: low[1] < 0 ? `A pay cut and rate rise together would drain your cash by month ${both.find(z => z[1] < 0)[0]}` : `Even with a pay cut and a rate rise together, you never drop below ${money(low[1])}`, note: `Pay down ${P.shockLoss}% for ${P.shockMonths} months from move-in, and rates up ${P.stressRate} points over two years. Your cash includes the offset.`, xName: "Months after settlement", xFmt: v => v, yFmt: short, yTip: money, h: 290, series: [{ name: "As planned", color: "var(--s1)", pts: S({}, false) }, { name: "Pay cut", color: "var(--s3)", pts: S({}, true) }, { name: "Pay cut and rate rise", color: "var(--s2)", pts: both }], hlines: [{ y: P.reserve, label: "cash you always keep" }] });
    const met = state.torn, get = z => met === "T" ? (z.T === null ? 360 : z.T) / 12 : z[met]; $("torn").value = met;
    const fmtP = (k, v) => { const u = state.params[k].unit; return u === "$" ? money(v) : u === "%" ? v + "%" : u === "pp" ? (v > 0 ? "+" : "") + v + " pts" : v + ""; };
    const rows = Object.keys(rg).map(k => ({ name: state.params[k].label, a: get(run({ [k]: rg[k][0] })), b: get(run({ [k]: rg[k][1] })), loTxt: fmtP(k, rg[k][0]), hiTxt: fmtP(k, rg[k][1]) })).sort((a, z) => Math.abs(z.a - z.b) - Math.abs(a.a - a.b)).filter((z, i, l) => Math.abs(z.a - z.b) > Math.max(1e-6, .01 * Math.abs(l[0].a - l[0].b)));
    tornado("fTorn", { title: rows.length ? `${rows[0].name} matters most` : "None of your ranges change this", note: "Each bar moves one assumption to the ends of its range and leaves the rest alone.", rows, mid: get(cur), up: met === "adv", fmt: met === "T" ? v => v.toFixed(1) + " years" : short });
    const px = []; for (let v = 500000; v <= 1000000; v += 50000) px.push(v); const ry = [5, 5.5, 6, 6.5, 7, 7.5, 8, 9];
    heat("fHeat", { title: "Years to mortgage-free, by price and rate", note: `For a home like ${shortHome(cur.home)} with ${planName(cur.s)}. \u201cno\u201d means it fails a safety check.`, xs: px, ys: ry, cells: ry.map(v => px.map(price => { const z = E.evaluate({ ...P, varRate: v, offerAdj: 0 }, { ...cur.home, price }, cur.s); return { v: z.ok && z.T !== null ? z.T / 12 : null, why: "Fails: " + fails(z).join(", ") }; })) });
  },
  method() {
    if (!$("prose").firstChild) $("prose").innerHTML = METHOD;
    $("allT").innerHTML = `<thead><tr>${["Home", "Plan", "Score", "Mortgage-free", "Interest", "Upfront", "Left", "Runway", "vs renting"].map(t => `<th>${t}</th>`).join("")}</tr></thead><tbody>${X.ranked.slice(0, 40).map(r => `<tr><td>${esc(shortHome(r.home))}</td><td>${esc(planName(r.s))}</td><td>${r.score.toFixed(0)}</td><td>${when(r.T)}</td><td>${money(r.interest)}</td><td>${money(r.upfront)}</td><td>${money(r.opening)}</td><td>${Math.floor(r.runway)} months</td><td>${money(r.adv)}</td></tr>`).join("")}</tbody>`;
  }
};
function path(id) {
  const q = state.params.rateMove, n = chartYears(cur) * 12, N = Math.min(360, n + 24), get = o => E.simulate({ ...P, ...o, horizon: Math.max(P.horizon, N / 12) }, cur.home, cur.s, { record: true });
  const a = get({ rateMove: q.lo }), b = get({}), c = get({ rateMove: q.hi }), debt = (r, k) => r.rec.V[k] === undefined ? 0 : Math.max(0, r.rec.V[k] + r.rec.F[k] - r.rec.O[k]);
  const xs = [...Array(n + 1).keys()];
  lineChart(id, { title: cur.T === null ? "What you still owe, after counting your cash" : `What you still owe reaches zero in ${when(cur.T)}`, note: `Loan minus the cash you hold against it. The shaded band runs from rates ${q.lo > 0 ? "+" : ""}${q.lo} to ${q.hi > 0 ? "+" : ""}${q.hi} points: mortgage-free ${a.T === c.T ? "in " + when(a.T) + " either way" : "between " + when(a.T) + " and " + when(c.T)}.`, xName: "Years after settlement", xFmt: v => +(v / 12).toFixed(1), xTicks: xs.filter(v => v % (n > 180 ? 60 : n > 84 ? 24 : 12) === 0), xTip: v => when(P.wait + v), yFmt: short, yTip: money, h: 280, series: [{ name: "Still owed", color: "var(--s1)", pts: xs.map(k => [k, debt(b, k)]) }], band: xs.map(k => [k, debt(a, k), debt(c, k)]), vlines: cur.Tset ? [{ x: cur.Tset, label: when(cur.T) }] : [] });
}
function evalSaved(sv) {
  const p = {}; for (const k in D.params) p[k] = sv.params[k] ? sv.params[k].value : D.params[k].value;
  const x = E.explore(p, sv.homes, sv.options, sv.weights), h = sv.homes.find(z => z.id === sv.pick.home) || (x.ranked[0] || {}).home || sv.homes[0];
  return E.evaluate(p, h, sv.pick.plan || (x.best[h.id] || {}).s || PLAIN);
}

const METHOD = `
<p>The planner follows your household month by month: pay, tax, living costs, running costs, loan payments and the offset. It does that for every home, deposit size, funding route and loan type you allow, throws out plans that fail a safety check, and ranks the rest by what you said matters. Near-ties go to the simpler plan that leaves more cash in your hands.</p>
<h3>Errors fixed from version 3</h3>
<ul>
<li><b>30/18 Magellan Rd does not look new.</b> A property history site shows it sold in 2006, and another unit there is listed as built in 1990. Version 3 tested it both ways, but its top picks assumed new, with a $30,000 grant. Confirm with the agent.</li>
<li><b>The offset was spent twice</b> for Boost to Buy: once to clear the loan, then again to buy out the government. For Kingston, full ownership showed in month 31 instead of about month 50.</li>
<li><b>Transfer duty was $1,735 too high</b> for most prices between $700,000 and $800,000, because the bands were rounded the wrong way.</li>
<li><b>Fixed loans were tested unfairly.</b> Up to $190,000 of your cash earned nothing for three years, and the rate-rise test started three years late.</li>
<li><b>The variable rate of 6.0% was too low.</b> Offset loans in December 2026 sit around 6.4 to 6.6%.</li>
<li><b>Mortgage insurance was a third to a half too low</b>, and registration fees were about $2,000 short.</li>
<li><b>Plans you could not fund still got a result</b>, because negative cash was silently set to zero.</li>
<li><b>The goals always picked the cheapest home.</b> Fastest payoff and least interest say nothing about what you own at the end, so wealth, safety and how much you like the home now count too.</li>
</ul>
<h3>Rules it uses</h3>
<ul>
<li>Duty and new-home concession: <a href="https://qro.qld.gov.au/duties/transfer-duty/calculate/concession-rates/" target="_blank" rel="noopener">Queensland Revenue Office</a>. Grant: <a href="https://qro.qld.gov.au/property-concessions-grants/first-home-grant/eligibility/" target="_blank" rel="noopener">$30,000 for new homes under $750,000</a>.</li>
<li>Bank test: your rate plus 3 points, <a href="https://www.apra.gov.au/news-and-publications/update-apras-macroprudential-settings-november-2026" target="_blank" rel="noopener">kept by APRA in November 2026</a>. The cash rate was <a href="https://www.rba.gov.au/media-releases/2026/mr-26-33.html" target="_blank" rel="noopener">4.85% in December 2026</a>.</li>
<li><a href="https://www.treasury.qld.gov.au/files/boost-to-buy-information-statement.pdf" target="_blank" rel="noopener">Boost to Buy</a>: the government share is bought back at market value, not fully before two years.</li>
<li>Mortgage insurance: <a href="https://www.homeloanexperts.com.au/lenders-mortgage-insurance/lmi-premium-rates/" target="_blank" rel="noopener">one lender's example card</a> plus 9% duty. Get your own quote.</li>
</ul>
<h3>What it does not know</h3>
<ul>
<li>Running costs, rate differences by deposit size, and future growth are estimates. Replace them as you get quotes.</li>
<li>Every home grows at the same rate unless you change it under Edit. Land usually grows faster than townhouses.</li>
<li>Amounts are in future dollars, not adjusted for inflation. A lender's own assessment will differ.</li>
<li>This is a calculator, not financial advice. Check the plan with a broker and a conveyancer before you sign.</li>
</ul>`;

// ---------- Render loop ----------
let queued = false;
function schedule() { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; render(); }); } }
function render() {
  hideTip(); compute(); syncSide(); renderBand();
  const names = document.body.classList.contains("all") ? TABS.map(t => t[0]) : [state.tab];
  for (const [t] of TABS) $("t-" + t).classList.toggle("on", t === state.tab);
  for (const t of names) { const p = $("t-" + t); if (!p.firstChild) p.innerHTML = shell[t]; tabs[t](); }
  document.querySelectorAll("#tabs button").forEach(b => b.setAttribute("aria-selected", b.dataset.t === state.tab));
  $("scen").innerHTML = `<option value="">Load scenario</option>` + Object.keys(state.saved).map(n => `<option>${esc(n)}</option>`).join("");
  persist();
}

// ---------- Events ----------
$("tabs").innerHTML = TABS.map(([k, t]) => `<button role="tab" data-t="${k}">${t}</button>`).join("");
$("tabs").addEventListener("click", e => { if (e.target.dataset.t) { state.tab = e.target.dataset.t; $("main").scrollTop = 0; render(); } });
$("side").addEventListener("input", e => {
  const t = e.target, d = t.dataset, num = parseFloat(t.value);
  if (d.p) state.params[d.p].value = t.type === "checkbox" ? t.checked : num;
  else if (d.n && isFinite(num)) state.params[d.n].value = Math.max(D.params[d.n].min < 0 ? -1e9 : 0, num);
  else if (d.lo && isFinite(num)) state.params[d.lo].lo = Math.min(num, state.params[d.lo].hi);
  else if (d.hi && isFinite(num)) state.params[d.hi].hi = Math.max(num, state.params[d.hi].lo);
  else if (d.o) state.options[d.o] = t.checked;
  else if (t.id === "o-depMin" && isFinite(num)) state.options.depMin = Math.max(5, Math.min(60, Math.round(num / 5) * 5));
  else if (t.id === "o-depMax" && isFinite(num)) state.options.depMax = Math.max(5, Math.min(60, Math.round(num / 5) * 5));
  else if (t.id.startsWith("w-")) state.weights[t.id.slice(2)] = num;
  if (d.p && "lo" in state.params[d.p]) stretch(d.p); if (d.n && isFinite(num) && "lo" in state.params[d.n]) stretch(d.n);
  schedule();
});
function stretch(k) { const q = state.params[k]; q.lo = Math.min(q.lo, q.value); q.hi = Math.max(q.hi, q.value); }    // a range always contains the value
$("side").addEventListener("focusout", schedule);
$("side").addEventListener("click", e => {
  const g = e.target.dataset.goal, h = e.target.dataset.help;
  if (g) { WK.forEach((k, i) => state.weights[k] = GOALS[g][i]); render(); }
  if (h) { e.preventDefault(); const p = $("h-" + h); p.hidden = !p.hidden; e.target.setAttribute("aria-expanded", !p.hidden); }
});
$("choice").addEventListener("change", e => {
  const s = { ...cur.s }, v = e.target.value, id = e.target.id;
  if (id === "c-home") state.pick = { home: v, plan: null };
  else {
    if (id === "c-dep") { s.dep = v / 100; if (s.route === "fhbg" && s.dep >= .2) s.route = "own"; }
    if (id === "c-loan") s.loan = v;
    if (id === "c-route") { s.route = v.replace(/\d+/, ""); s.gov = +v.replace(/\D/g, "") / 100; if (s.route === "fhbg" && s.dep >= .2) s.dep = .15; if (s.route !== "btb" && s.dep < .05) s.dep = .05; }
    state.pick = { home: cur.home.id, plan: s };
  }
  render(); if ($(id)) $(id).focus();
});
$("choice").addEventListener("click", e => { if (e.target.id === "c-auto") { state.pick = { home: null, plan: null }; render(); } });
$("main").addEventListener("change", e => {
  const d = e.target.dataset, find = id => state.homes.find(h => h.id === id);
  if (e.target.id === "mapY") state.mapY = e.target.value; else if (e.target.id === "torn") state.torn = e.target.value;
  else if (d.love) find(d.love).love = +e.target.value; else if (d.on) find(d.on).on = e.target.checked;
  else if (d.price && +e.target.value > 0) find(d.price).price = +e.target.value; else return;
  schedule();
});
$("main").addEventListener("input", e => { const id = e.target.dataset.price; if (id && +e.target.value > 50000) { state.homes.find(h => h.id === id).price = +e.target.value; schedule(); } });
$("main").addEventListener("focusout", e => { if (e.target.dataset.price) schedule(); });
$("main").addEventListener("click", e => {
  const d = e.target.dataset;
  if (d.home) { state.pick = { home: d.home, plan: null }; render(); }
  if (d.edit) homeDialog(state.homes.find(h => h.id === d.edit));
  if (e.target.id === "addHome") homeDialog(null);
  if (d.del) { delete state.saved[d.del]; render(); }
});
function homeDialog(h) {
  const n = h || { name: "", kind: "", url: "", price: 700000, rates: 5000, bodyCorp: 0, insurance: 2500, maint: 4500, growthAdj: 0, buildMonths: 0, isNew: false, note: "", love: 3, on: true, landShare: 1 }, f = (k, l, t, w) => `<label class="${w ? "w" : ""}">${l}<input name="${k}" type="${t || "number"}" step="any" value="${esc(n[k])}"></label>`;
  $("dlg").innerHTML = `<form method="dialog"><h3>${h ? "Edit home" : "Add a home"}</h3><div class="form">${f("name", "Address or name", "text", 1)}${f("url", "Link to the listing", "text", 1)}${f("price", "Price, $")}${f("rates", "Council rates and water, $ a year")}${f("bodyCorp", "Body corporate, $ a year")}${f("insurance", "Insurance, $ a year")}${f("maint", "Maintenance, $ a year")}${f("growthAdj", "Growth vs other homes, points a year")}${f("buildMonths", "Months to build, 0 if finished")}<label class="check"><input type="checkbox" name="isNew" ${n.isNew ? "checked" : ""}>New, never lived in</label>${f("note", "Notes", "text", 1)}</div><div class="tools"><button class="btn" value="ok">Save</button><button class="btn" value="no">Cancel</button>${h ? `<button class="btn" value="del">Remove home</button>` : ""}</div></form>`;
  $("dlg").showModal();
  $("dlg").onclose = () => {
    const act = $("dlg").returnValue, q = $("dlg").querySelector("form").elements; $("dlg").returnValue = "";
    if (act === "del" && state.homes.length > 1) { state.homes = state.homes.filter(z => z !== h); if (state.pick.home === h.id) state.pick = { home: null, plan: null }; }
    if (act === "ok" && q.name.value.trim() && +q.price.value > 0) {
      const t = h || { ...n, id: "h" + Date.now() };
      for (const k of ["name", "url", "note"]) t[k] = q[k].value.trim();
      for (const k of ["price", "rates", "bodyCorp", "insurance", "maint", "growthAdj", "buildMonths"]) t[k] = +q[k].value || 0;
      t.isNew = q.isNew.checked; t.buildMonths = Math.max(0, Math.round(t.buildMonths)); if (t.buildMonths && t.landShare === 1) t.landShare = .45;
      if (!h) state.homes.push(t);
    }
    render();
  };
}
$("pin").onclick = () => { base = snap(); render(); };
$("save").onclick = () => {
  $("dlg").innerHTML = `<form method="dialog"><h3>Save this scenario</h3><div class="form"><label class="w">Name<input name="n" value="Scenario ${Object.keys(state.saved).length + 1}"></label></div><div class="tools"><button class="btn" value="ok">Save</button><button class="btn" value="no">Cancel</button></div></form>`;
  $("dlg").showModal();
  $("dlg").onclose = () => { const n = $("dlg").querySelector("input").value.trim(); if ($("dlg").returnValue === "ok" && n) { const { params, homes, options, weights, pick } = state; state.saved[n] = clone({ params, homes, options, weights, pick }); } $("dlg").returnValue = ""; render(); };
};
$("scen").onchange = e => { const s = state.saved[e.target.value]; if (s) { adopt(s); base = null; buildSide(); render(); } };
$("reset").onclick = () => { const { saved, tab } = state; state = fresh(); state.saved = saved; state.tab = tab; base = null; buildSide(); render(); };
$("csv").onclick = () => {
  const cols = { home: r => r.home.name, price: r => r.price, deposit_pct: r => r.s.dep * 100, funding: r => routeName(r.s), loan_type: r => r.s.loan, passes: r => r.ok, fails: r => fails(r).join("; "), score: r => r.score === undefined ? "" : r.score.toFixed(1), months_to_mortgage_free: r => r.T, total_interest: r => Math.round(r.interest), loan: r => Math.round(r.loan), duty: r => r.duty, lmi: r => Math.round(r.lmi), upfront_cash: r => Math.round(r.upfront), left_after_settlement: r => Math.round(r.opening), loan_payment_month: r => Math.round(r.payment), home_costs_month: r => Math.round(r.ownMonth), lowest_cash_in_pay_cut: r => Math.round(r.shockMin), runway_months: r => r.runway.toFixed(1), wealth_at_end: r => Math.round(r.wealth), vs_renting: r => Math.round(r.adv) };
  const q = v => `"${String(v === null ? "" : v).replace(/"/g, '""').replace(/^([=+@])/, "'$1")}"`, rows = [...X.ranked, ...X.all.filter(r => !r.ok)];
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([[Object.keys(cols).join(","), ...rows.map(r => Object.values(cols).map(f => q(f(r))).join(","))].join("\n")], { type: "text/csv" })); a.download = "home-strategies.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
$("print").onclick = () => { document.body.classList.add("all"); render(); print(); };
addEventListener("afterprint", () => { document.body.classList.remove("all"); render(); });
$("moreBtn").onclick = () => { const o = $("side").classList.toggle("open"); $("moreBtn").setAttribute("aria-expanded", o); $("moreBtn").textContent = o ? "Hide assumptions" : "Change assumptions"; if (o) scrollTo(0, 0); };
let lastW = 0; new ResizeObserver(() => { const w = $("main").clientWidth; if (Math.abs(w - lastW) > 4) { lastW = w; schedule(); } }).observe($("main"));

buildSide(); render();
}
