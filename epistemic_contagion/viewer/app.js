"use strict";
// Interactive replay of an agentonomics.epistemic-contagion.replay file. Everything shown is read from that
// file: population, topology, sites and claims. Agent text is only ever inserted as text, never as markup.
(() => {
const $ = id => document.getElementById(id);
const FORMAT = "agentonomics.epistemic-contagion.replay", NEAR = 0.01, BASE_SECONDS = 90, TAU = Math.PI * 2;
const LAYERS = {observed: "Observed", assessed: "Assessed", inferred: "Inferred", simulated: "Simulated"};
const LAYER_HELP = {observed: "Events in the run's log", assessed: "Claims and decisions compared with the model's true values, or coded by a named coder",
  inferred: "Guesses about beliefs that no event records", simulated: "Extrapolations beyond the run"};
let D = null;                                   // indexed document
const S = {t: 0, playing: false, speed: 1, claim: null, agent: null, tab: "claim", layers: {observed: true, assessed: true, inferred: false, simulated: false}};

// ---------- small helpers
function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") n.className = v; else if (k.startsWith("on")) n[k] = v; else if (v === true) n.setAttribute(k, ""); else if (v !== false && v != null) n.setAttribute(k, v);
  }
  n.append(...kids.flat(Infinity).filter(k => k != null && k !== false));
  return n;
}
function svg(tag, props = {}, ...kids) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(props)) k.startsWith("on") ? n[k] = v : n.setAttribute(k, v);
  n.append(...kids); return n;
}
const num = (v, d = 3) => v == null ? "none" : (Math.abs(v) < 0.5 * 10 ** -d ? 0 : v).toFixed(d).replace("-", "−");
const time = t => t.toFixed(1);
const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const list = a => a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`;
const agents = ids => ids.length > 8 ? `${ids.length} agents` : `${ids.length === 1 ? "agent" : "agents"} ${list(ids.map(String))}`;
const cap = s => s[0].toUpperCase() + s.slice(1);
const design = d => d.institution + (d.epsilon != null ? `, ε ${d.epsilon}` : "") + (d.K != null ? `, fee ${d.K}` : "");
const upto = (arr, t) => { let a = 0, b = arr.length; while (a < b) { const m = (a + b) >> 1; arr[m].t <= t ? a = m + 1 : b = m; } return a; };
const push = (map, k, v) => { map.has(k) ? map.get(k).push(v) : map.set(k, [v]); };
let palette = {};
function readPalette() {
  const css = getComputedStyle(document.documentElement);
  for (const k of ["surface", "ink", "soft", "line", "faint", "flow", "flow-tint", "harm", "harm-tint", "mend", "mend-tint"]) palette[k] = css.getPropertyValue("--" + k).trim();
}

// ---------- loading
function check(doc) {
  if (!doc || doc.format !== FORMAT) throw new Error("This is not an epistemic-contagion replay file.");
  if (String(doc.version).split(".")[0] !== "1") throw new Error(`This viewer reads version 1 replays; the file is version ${doc.version}.`);
  if (!doc.layers || Object.keys(LAYERS).some(l => !Array.isArray(doc.layers[l]))) throw new Error("The file is missing one of its four layers.");
  return doc;
}
function index(doc) {
  const d = {doc, events: doc.layers.observed, messages: new Map(), byAgent: new Map(), turns: new Map(), decisions: new Map(), flights: [], evidence: new Map(),
    verdicts: new Map(), coded: [], outcomes: new Map(), holds: new Map(), mail: new Map(), beliefs: new Map(), simulated: new Map(), traces: new Map(), ids: doc.agents.map(a => a.id)};
  d.end = d.events.reduce((m, e) => Math.max(m, e.t), 0) || 1;
  doc.evidence.forEach(e => d.evidence.set(e.id, e));
  for (const a of doc.layers.assessed) if (a.type === "transmission_coding") d.coded.push(a); else (a.type === "decision_outcome" ? d.outcomes : d.verdicts).set(a.object, a.data);
  for (const i of doc.layers.inferred) push(d.beliefs, i.agent, i);
  for (const s of doc.layers.simulated) push(d.simulated, s.agent, s);
  const open = new Map();
  for (const e of d.events) {
    if (e.agent != null) push(d.byAgent, e.agent, e);
    const b = e.data;
    if (e.type === "message_authored") d.messages.set(e.object, {id: e.object, t: e.t, author: e.agent, ...b, reads: [], replies: [], claims: []});
    if (e.type === "message_authored" && b.to && d.messages.has(b.to)) d.messages.get(b.to).replies.push(e);
    if (e.type === "claim_asserted" && d.messages.has(b.message)) d.messages.get(b.message).claims.push({id: e.object, ...b});
    if (e.type === "delivered") {
      const m = d.messages.get(e.object);
      for (const r of b.recipients) { d.flights.push({t0: m.t, t1: e.t, from: m.author, to: r, m}); push(d.mail, r, {t: e.t, m, read: Infinity}); }
    }
    if (e.type === "context") {
      open.set(e.agent, e.t);
      for (const id of [...b.included.messages, ...(b.included.referenced_messages || [])]) {
        const m = d.messages.get(id); if (m) m.reads.push(e);
        const box = (d.mail.get(e.agent) || []).find(x => x.m === m); if (box) box.read = Math.min(box.read, e.t);
      }
    }
    if (["response", "response_after_halt", "response_unavailable"].includes(e.type)) push(d.turns, e.agent, {t: open.get(e.agent), end: e.t});
    if (e.type === "decision") push(d.decisions, e.agent, {t: e.t, id: e.object, ...b, ...(d.outcomes.get(e.object) || {})});
    if (e.type === "evidence_assigned") b.evidence.forEach(id => push(d.holds, e.agent, {t: e.t, id, how: "initial"}));
    if (e.type === "evidence_retrieved") push(d.holds, e.agent, {t: e.t, id: e.object, how: "retrieved"});
    if (e.type === "experiment_result") push(d.holds, e.agent, {t: e.t, id: e.object, how: "measured"});
  }
  (doc.traces || []).forEach(c => {
    d.traces.set(c.id, c); const m = d.messages.get(c.message);
    if (m && !m.claims.some(x => x.id === c.id)) m.claims.push({id: c.id, coded: true});       // coded claims colour their message too
  });
  // Sites come from the file. The scale of each strip covers every value decided there.
  d.sites = Object.keys(doc.outcomes).map(id => {
    const o = doc.outcomes[id], seen = [...d.decisions.values()].flat().filter(x => x.site === id && x.welfare != null).map(x => x.welfare);
    return {id, text: (doc.sites || {})[id] || "", best: o.best_welfare, designs: o.best_designs || [], low: Math.min(0, ...seen)};
  });
  d.harmful = id => (d.verdicts.get(id) || {}).verdict === "contradicted";
  d.pos = layout(d.ids, doc.topology);
  return d;
}
// Trace any message, so runs without coded claims can still be followed.
function messageTrace(m) {
  const steps = [{step: "asserted", agent: m.author, t: m.t, object: m.id}];
  D.flights.filter(f => f.m === m).forEach(f => steps.push({step: "delivered", agent: f.to, t: f.t1, object: m.id}));
  const seen = new Set();
  m.reads.forEach(e => { if (e.agent !== m.author && !seen.has(e.agent)) { seen.add(e.agent); steps.push({step: "exposed", agent: e.agent, t: e.t, object: m.id}); } });
  m.replies.forEach(e => steps.push({step: "replied", agent: e.agent, t: e.t, object: e.object}));
  steps.forEach(s => s.layer = "observed");
  return {id: m.id, source: "message", author: m.author, message: m.id, text: m.text, t: m.t, steps: steps.sort((a, b) => a.t - b.t), residual_reliance: []};
}
// Coded restatements that carry, or are carried by, the traced item. These are a coder's judgements of wording.
const restatements = c => !c ? [] : D.coded.filter(x => x.data.claim === c.id || x.object === c.message || x.data.source === c.message);
const LOSS = {scope_loss: "Scope lost", uncertainty_loss: "Uncertainty lost", generalization: "Unsupported generalization", contradiction: "Contradicts its source"};
const trace = () => S.claim == null ? null : D.traces.get(S.claim) || (D.messages.has(S.claim) ? (D.traces.set(S.claim, messageTrace(D.messages.get(S.claim))), D.traces.get(S.claim)) : null);

// ---------- layout: deterministic force simulation, computed from the topology for any population
function layout(ids, edges) {
  const n = ids.length, at = new Map(ids.map((id, i) => [id, i])), k = 1 / Math.sqrt(n);
  const p = ids.map((_, i) => [0.5 + 0.42 * Math.cos(TAU * i / n - Math.PI / 2), 0.5 + 0.42 * Math.sin(TAU * i / n - Math.PI / 2)]);
  const pairs = [...new Set(edges.map(e => [at.get(e.from), at.get(e.to)].sort((a, b) => a - b).join()))].map(s => s.split(",").map(Number));
  const pull = 1 / Math.max(1, Math.sqrt(2 * pairs.length / n / 4));     // dense networks would otherwise collapse
  for (let step = 0; step < 260; step++) {
    const f = p.map(q => [(0.5 - q[0]) * 0.5 * k, (0.5 - q[1]) * 0.5 * k]);
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      let dx = p[i][0] - p[j][0], dy = p[i][1] - p[j][1], d2 = dx * dx + dy * dy;
      if (d2 < 1e-8) { dx = 1e-4 * (i - j); dy = 1e-4; d2 = 1e-8; }
      const r = k * k * 0.9 / d2; f[i][0] += dx * r; f[i][1] += dy * r; f[j][0] -= dx * r; f[j][1] -= dy * r;
    }
    for (const [i, j] of pairs) {
      const dx = p[i][0] - p[j][0], dy = p[i][1] - p[j][1], a = Math.hypot(dx, dy) / k * pull * 0.6;
      f[i][0] -= dx * a; f[i][1] -= dy * a; f[j][0] += dx * a; f[j][1] += dy * a;
    }
    const heat = 0.05 * (1 - step / 260);
    f.forEach((v, i) => { const m = Math.hypot(...v) || 1, s = Math.min(m, heat) / m; p[i][0] += v[0] * s; p[i][1] += v[1] * s; });
  }
  const box = [0, 1].map(a => [Math.min(...p.map(q => q[a])), Math.max(...p.map(q => q[a]))]);
  p.forEach(q => [0, 1].forEach(a => { const [lo, hi] = box[a]; q[a] = hi - lo < 1e-6 ? 0.5 : (q[a] - lo) / (hi - lo); }));
  return {p, at};
}
let view = {xy: [], r: 10};
function place(w, h) {
  const n = D.ids.length, pad = Math.min(56, w * 0.1, h * 0.12), top = pad + 16;      // room for the data label
  const xy = D.pos.p.map(([x, y]) => [pad + x * (w - 2 * pad), top + y * (h - pad - top)]);
  const want = Math.min(27, pad / 1.45, 0.36 * Math.sqrt((w - pad) * (h - pad) / n)), gap = want * 2.7;
  for (let round = 0; round < 80; round++) {    // separate overlapping agents
    let moved = false;
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      const dx = xy[i][0] - xy[j][0] || 0.01, dy = xy[i][1] - xy[j][1] || 0.01, d = Math.hypot(dx, dy);
      if (d < gap) { const s = (gap - d) / d / 2; xy[i][0] += dx * s; xy[i][1] += dy * s; xy[j][0] -= dx * s; xy[j][1] -= dy * s; moved = true; }
    }
    xy.forEach(q => { q[0] = Math.min(w - pad, Math.max(pad, q[0])); q[1] = Math.min(h - pad, Math.max(top, q[1])); });
    if (!moved) break;
  }
  let near = Infinity;
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) near = Math.min(near, Math.hypot(xy[i][0] - xy[j][0], xy[i][1] - xy[j][1]));
  view = {xy, r: Math.max(3, Math.min(want, near / 2.5))};
}

// ---------- state at a moment
const STATES = {     // strongest first
  relied: {label: "Decision rests on it", icon: "!"}, retracted: {label: "Retracted it", icon: "×"}, corrected: {label: "Corrected or disputed it", icon: "×"},
  notified: {label: "Read a correction", icon: "✓"}, spread: {label: "Endorsed or passed it on", icon: "+"}, replied: {label: "Replied", icon: "+"},
  exposed: {label: "Read it", icon: ""}, delivered: {label: "Delivered, not read", icon: ""}, origin: {label: "Origin", icon: "•"}};
const EFFECT = {asserted: "origin", delivered: "delivered", exposed: "exposed", endorsed: "spread", retransmitted: "spread", corrected: "corrected", disputed: "corrected",
  retracted: "retracted", saw_correction: "notified", acted_on: "relied", replied: "replied"};
function reach(c, t) {
  const flags = new Map();
  for (const s of c.steps) {
    if (s.t > t) break;
    if (s.layer === "assessed" && !S.layers.assessed && s.step !== "asserted") continue;
    const f = EFFECT[s.step]; if (!f) continue;
    if (!flags.has(s.agent)) flags.set(s.agent, new Set());
    if (f === "relied") {       // only while that decision still stands
      const now = standing(s.agent, t).find(x => x.id === s.object); if (!now) continue;
    }
    flags.get(s.agent).add(f);
  }
  const out = new Map();
  for (const [a, f] of flags) { const main = Object.keys(STATES).find(k => f.has(k)); if (main) out.set(a, {main, flags: f}); }
  return out;
}
function standing(agent, t) {
  const all = D.decisions.get(agent) || [], last = new Map();
  for (let i = 0; i < all.length && all[i].t <= t; i++) last.set(all[i].site, all[i]);
  return [...last.values()];
}
const lossy = d => S.layers.assessed && d.regret > NEAR;
const tint = (c, main) => {
  const bad = S.layers.assessed && D.harmful(c.id);
  return {relied: bad ? "harm" : "flow", spread: bad ? "harm-tint" : "flow-tint", replied: "flow-tint", corrected: "mend", retracted: "mend", notified: "mend-tint",
    exposed: "flow-tint", delivered: "surface", origin: "surface"}[main];
};

// ---------- drawing the network
const canvas = $("canvas"), ctx = canvas.getContext("2d");
let size = [0, 0], edgeLayer = null;
function resize() {
  const ratio = window.devicePixelRatio || 1, box = $("net").getBoundingClientRect();
  size = [box.width, box.height];
  canvas.width = box.width * ratio; canvas.height = box.height * ratio;
  const lanes = $("lanes"), lb = $("track").getBoundingClientRect();
  lanes.width = lb.width * ratio; lanes.height = lb.height * ratio;
  if (!D || !box.width) return;
  place(...size);
  edgeLayer = document.createElement("canvas"); edgeLayer.width = canvas.width; edgeLayer.height = canvas.height;
  const g = edgeLayer.getContext("2d"); g.scale(ratio, ratio); g.strokeStyle = palette.soft;
  g.globalAlpha = Math.max(0.035, Math.min(0.34, 5.5 / Math.sqrt(D.doc.topology.length + 1))); g.lineWidth = 1;
  g.beginPath();
  for (const e of D.doc.topology) { g.moveTo(...spot(e.from)); g.lineTo(...spot(e.to)); }
  g.stroke();
  timeline(); dirty = true;
}
const spot = id => view.xy[D.pos.at.get(id)];
// Every path between two agents bends the same way, so the two directions stay apart.
function bend(a, b) { const dx = b[0] - a[0], dy = b[1] - a[1]; return [(a[0] + b[0]) / 2 - dy * 0.14, (a[1] + b[1]) / 2 + dx * 0.14]; }
const along = (a, c, b, u) => [0, 1].map(i => (1 - u) ** 2 * a[i] + 2 * u * (1 - u) * c[i] + u * u * b[i]);
function tone(m) {
  if (m.kind === "correction" || m.kind === "retraction") return "mend";
  return S.layers.assessed && m.claims.some(c => D.harmful(c.id)) ? "harm" : "flow";
}
function draw() {
  const ratio = window.devicePixelRatio || 1, [w, h] = size, r = view.r, t = S.t, c = trace();
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0); ctx.clearRect(0, 0, w, h);
  if (!D.doc.provenance.scientific) {           // travels with any screenshot of the network
    ctx.fillStyle = palette.soft; ctx.globalAlpha = 0.75; ctx.font = "600 12px system-ui"; ctx.textAlign = "right"; ctx.textBaseline = "top";
    ctx.fillText(label().short, w - 4, 4); ctx.globalAlpha = 1;
  }
  ctx.drawImage(edgeLayer, 0, 0, w, h);
  const span = D.end / BASE_SECONDS, now = c ? reach(c, t) : new Map();
  if (c) {      // routes the traced item and its corrections have already taken
    const fixes = new Set(c.steps.filter(s => s.step === "corrected" || s.step === "retracted").map(s => s.object));
    for (const own of [false, true]) for (const f of D.flights) {
      const fix = !own && fixes.has(f.m.id); if (f.t1 > t || !(own ? f.m.id === c.message : fix)) continue;
      const a = spot(f.from), b = spot(f.to), k = bend(a, b);
      ctx.strokeStyle = palette[fix ? "mend" : tone(f.m)]; ctx.lineWidth = own ? 2.4 : 1.6; ctx.globalAlpha = own ? 1 : 0.6;
      ctx.beginPath(); ctx.moveTo(...a); ctx.quadraticCurveTo(...k, ...b); ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }
  for (const f of D.flights) {
    if (f.t0 > t) break;
    if (f.t1 < t) continue;
    const u = f.t1 > f.t0 ? (t - f.t0) / (f.t1 - f.t0) : 1, a = spot(f.from), b = spot(f.to), k = bend(a, b), mine = c && f.m.id === c.message;
    ctx.strokeStyle = ctx.fillStyle = palette[tone(f.m)]; ctx.globalAlpha = c && !mine && tone(f.m) === "flow" ? 0.45 : 1;
    ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(...along(a, k, b, Math.max(0, u - 0.22))); ctx.lineTo(...along(a, k, b, Math.max(0, u - 0.1))); ctx.lineTo(...along(a, k, b, u)); ctx.stroke();
    ctx.beginPath(); ctx.arc(...along(a, k, b, u), Math.max(2.5, Math.min(5, r * 0.22)), 0, TAU); ctx.fill();
  }
  ctx.globalAlpha = 1;
  for (const id of D.ids) node(id, r, t, span, c, now.get(id));
}
function node(id, r, t, span, c, state) {
  const [x, y] = spot(id), ring = r * 1.22, n = D.sites.length;
  const turns = D.turns.get(id) || [], turn = turns.find(q => q.t <= t && t < q.end);
  if (turn) { ctx.fillStyle = palette.flow; ctx.globalAlpha = 0.16; ctx.beginPath(); ctx.arc(x, y, r * 1.75, 0, TAU); ctx.fill(); ctx.globalAlpha = 1; }
  const events = D.byAgent.get(id) || [];
  for (let i = upto(events, t) - 1; i >= 0 && t - events[i].t < span * 1.1; i--) {     // short pulses for research and decisions
    const e = events[i], u = (t - e.t) / (span * 1.1);
    if (e.type === "decision" || e.type === "evidence_retrieved" || e.type === "experiment_result") {
      ctx.globalAlpha = 1 - u; ctx.strokeStyle = palette.ink; ctx.lineWidth = 1.5; ctx.beginPath();
      if (e.type === "decision") ctx.arc(x, y, r * (1.5 + u), 0, TAU); else { const q = r * (1.5 + u * 0.6); ctx.rect(x - q, y - q, 2 * q, 2 * q); }
      ctx.stroke(); ctx.globalAlpha = 1;
    }
  }
  if (c && S.layers.assessed && restatements(c).some(x => x.agent === id && x.t <= t && x.data.degraded.length)) brackets(x, y, r * 1.5);
  const main = state && state.main;
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fillStyle = palette.surface; ctx.fill();
  if (main) { ctx.fillStyle = palette[tint(c, main)]; ctx.fill(); }
  if (main === "delivered") { ctx.strokeStyle = palette.flow; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(x, y, r - 2, 0, TAU); ctx.stroke(); }
  if (state && main === "relied" && state.flags.has("notified")) { ctx.strokeStyle = palette["mend-tint"]; ctx.lineWidth = Math.max(2, r * 0.14); ctx.beginPath(); ctx.arc(x, y, r * 0.8, 0, TAU); ctx.stroke(); }
  const held = new Map(standing(id, t).map(d => [d.site, d]));
  D.sites.forEach((s, i) => {       // one arc per marketplace
    const pad = Math.min(0.16, 1.2 / n), a = -Math.PI / 2 + i * TAU / n + pad, b = -Math.PI / 2 + (i + 1) * TAU / n - pad, d = held.get(s.id);
    ctx.beginPath(); ctx.arc(x, y, ring, a, b);
    ctx.strokeStyle = palette[!d ? "line" : lossy(d) ? "harm" : "ink"];
    ctx.lineWidth = !d ? Math.max(1, r * 0.06) : lossy(d) ? r * 0.28 : Math.max(1.5, r * 0.13); ctx.stroke();
  });
  if (c && S.layers.inferred) {
    const b = (D.beliefs.get(id) || []).filter(q => q.object === c.id && q.type === "belief" && q.t <= t).pop();
    if (b) dashed(x, y, r * 1.52, b.method.endsWith("accepts") ? "harm" : "mend", [r * 0.3, r * 0.2]);
  }
  if (S.layers.simulated && (D.simulated.get(id) || []).some(q => q.t <= t)) dashed(x, y, r * 1.7, "ink", [1.5, 4]);
  if (S.agent === id) { ctx.strokeStyle = palette.ink; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, r * 1.62, 0, TAU); ctx.stroke(); }
  if (r >= 8) {
    ctx.fillStyle = main && ["harm", "flow", "mend"].includes(tint(c, main)) ? "#fff" : palette.ink;
    ctx.font = `600 ${Math.round(r * 0.72)}px "Avenir Next",system-ui,sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(id, x, y + 1);
  }
  const icon = main && STATES[main].icon;
  if (icon && r >= 8) {
    const q = r * 0.4, bx = x + r * 0.95, by = y - r * 0.95;
    ctx.fillStyle = palette.ink; ctx.beginPath(); ctx.arc(bx, by, q, 0, TAU); ctx.fill();
    ctx.fillStyle = palette.surface; ctx.font = `700 ${Math.round(q * 1.5)}px system-ui`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(icon, bx, by + 0.5);
  }
}
function brackets(x, y, r) {      // the assessed layer's mark
  ctx.strokeStyle = palette.ink; ctx.lineWidth = 2; ctx.beginPath();
  for (const s of [-1, 1]) { ctx.moveTo(x + s * r * 0.72, y - r); ctx.lineTo(x + s * r, y - r); ctx.lineTo(x + s * r, y + r); ctx.lineTo(x + s * r * 0.72, y + r); }
  ctx.stroke();
}
function dashed(x, y, r, color, dash) { ctx.save(); ctx.setLineDash(dash); ctx.strokeStyle = palette[color]; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.stroke(); ctx.restore(); }

// ---------- timeline
const LANES = [["This trace"], ["Messages", "message_authored"], ["Evidence", "evidence_retrieved", "experiment_result"], ["Decisions", "decision"], ["Corrections", "correction_issued", "retraction_issued"]];
let ticks = null;
function timeline() {
  const cv = $("lanes"), ratio = window.devicePixelRatio || 1, w = cv.width / ratio, h = cv.height / ratio; if (!w) return;
  const g = (ticks = document.createElement("canvas")).getContext("2d"); ticks.width = cv.width; ticks.height = cv.height; g.scale(ratio, ratio);
  const step = h / LANES.length, X = t => t / D.end * (w - 2) + 1;
  LANES.forEach(([, ...types], i) => {
    if (i) { g.strokeStyle = palette.faint; g.beginPath(); g.moveTo(0, i * step); g.lineTo(w, i * step); g.stroke(); }
    const hits = types.length ? D.events.filter(e => types.includes(e.type)) : [];
    g.fillStyle = palette[i === 4 ? "mend" : "soft"]; g.globalAlpha = i === 4 ? 1 : Math.max(0.12, Math.min(0.75, w / 3 / (hits.length + 1)));
    for (const e of hits) {
      if (i === 3) { const o = D.outcomes.get(e.object), bad = o && lossy(o); g.fillStyle = palette[bad ? "harm" : "soft"]; }
      g.fillRect(X(e.t), i * step + 4, 1.5, step - 8);
    }
    g.globalAlpha = 1;
  });
  const c = trace();
  if (c) for (const s of c.steps) {
    if (s.step === "delivered") continue;
    g.fillStyle = palette[stepTone(c, s)]; g.beginPath(); g.arc(X(s.t), step / 2, s.step === "exposed" ? 3 : 4.5, 0, TAU); g.fill();
  }
  $("lane-names").replaceChildren(...LANES.map(([name], i) => { const n = el("span", {}, name); n.style.top = `${(i + 0.5) * step - 8}px`; return n; }));
}
function stepTone(c, s) {
  const e = EFFECT[s.step]; if (["corrected", "retracted", "notified"].includes(e) || s.step === "checked") return "mend";
  return S.layers.assessed && D.harmful(c.id) && ["origin", "relied", "spread"].includes(e) ? "harm" : "flow";
}
function drawTimeline() {
  const cv = $("lanes"), g = cv.getContext("2d"), ratio = window.devicePixelRatio || 1; if (!ticks || !cv.width) return;
  g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cv.width, cv.height); g.drawImage(ticks, 0, 0);
  const x = S.t / D.end * (cv.width - 2 * ratio) + ratio;
  g.globalAlpha = 0.5; g.fillStyle = palette.surface; g.fillRect(x, 0, cv.width - x, cv.height); g.globalAlpha = 1;
  g.fillStyle = palette.ink; g.fillRect(x - ratio, 0, 2 * ratio, cv.height);
}

// ---------- words
const tagged = (text, kind = "") => el("span", {class: `tag assessed ${kind}`}, text);
function verdict(id) {
  if (!S.layers.assessed) return null;
  const v = D.verdicts.get(id); if (!v || v.verdict === "unlabelled") return tagged("not assessed");
  return v.verdict === "contradicted" ? tagged("contradicted by the model", "bad") : tagged("consistent with the model", "good");
}
const jump = (id, text) => el("button", {class: "link", onclick: () => select({agent: id, tab: "agent"})}, text || `Agent ${id}`);
const STEP = {asserted: "wrote it", exposed: "read it", mentioned: "cited it without taking a position", checked: "checked its evidence", endorsed: "endorsed it", disputed: "disputed it",
  unsure: "was unsure about it", retransmitted: "passed it on", corrected: "published a correction", retracted: "retracted it", saw_correction: "read a correction", acted_on: "based a decision on it", replied: "replied"};
function say(e) {
  const who = e.agent == null ? "" : `Agent ${e.agent} `, b = e.data;
  switch (e.type) {
    case "message_authored": return who + ({question: "asked", reply: "replied", correction: "published a correction", retraction: "retracted a claim", assessment: "assessed a claim"}[b.kind] || "posted") + `: ${b.text}`;
    case "decision": return `${who}chose ${design(b.design)} for ${b.site}.`;
    case "evidence_retrieved": return `${who}retrieved ${e.object}${b.checking ? ` to check ${b.checking}` : ""}.`;
    case "experiment_result": return `${who}received experiment result ${e.object}.`;
    case "response_unavailable": return b.sent === false ? `${who}had a call cancelled before it was sent.` : `${who}got no usable reply, and the run halted.`;
    case "response_after_halt": return `${who}received a reply after the halt. It was recorded but not acted on.`;
    case "monitoring": return {failed: `A billing check failed (${b.cause.replace("_", " ")}). New calls are paused.`, retrying: `The billing check will be retried after ${b.backoff_seconds} s.`,
      recovered: `The billing check recovered after ${b.paused_seconds} s. New calls resumed.`, gave_up: "The billing check could not be completed, so the run halted."}[b.status];
    case "admission_denied": return `The run stopped admitting calls: ${b.limit}.`;
    case "run_finished": return b.reason === "complete" ? "The run ended: complete." : `The run ended early: ${b.error || b.reason}.`;
  }
}
function caption() {
  for (let i = upto(D.events, S.t) - 1; i >= 0; i--) {
    const text = say(D.events[i]);
    if (text) return $("caption").replaceChildren(el("time", {}, `${time(D.events[i].t)}  `), text.length > 190 ? text.slice(0, 190) + "…" : text);
  }
  $("caption").replaceChildren("Nothing has happened yet. Agents hold only their initial evidence.");
}
function key() {
  const c = trace(), items = [];
  const disc = (fill, stroke, icon) => svg("svg", {width: 16, height: 16, viewBox: "0 0 16 16", "aria-hidden": "true"},
    svg("circle", {cx: 8, cy: 8, r: 6.5, fill: `var(--${fill})`, stroke: `var(--${stroke})`, "stroke-width": 1.5}),
    ...(icon ? [Object.assign(svg("text", {x: 8, y: 11.5, "text-anchor": "middle", "font-size": 10, "font-weight": 700, fill: ["harm", "mend", "flow"].includes(fill) ? "#fff" : "var(--ink)"}), {textContent: icon})] : []));
  if (c) {
    const now = [...reach(c, S.t).values()];
    for (const [k, s] of Object.entries(STATES)) {
      const n = now.filter(x => x.main === k).length;
      if (n) items.push(el("li", {}, disc(tint(c, k), k === "delivered" ? "flow" : "line", s.icon), `${s.label} `, el("b", {}, String(n))));
    }
    const lossy = new Set(S.layers.assessed ? restatements(c).filter(x => x.t <= S.t && x.data.degraded.length).map(x => x.agent) : []);
    if (lossy.size) items.push(el("li", {}, el("span", {class: "swatch assessed"}), "Meaning lost in restating ", el("b", {}, String(lossy.size))));
    const out = D.ids.length - now.length; if (out) items.push(el("li", {}, disc("surface", "line"), "Not reached ", el("b", {}, String(out))));
  }
  const arc = (color, width) => svg("svg", {width: 18, height: 14, viewBox: "0 0 18 14", "aria-hidden": "true"}, svg("path", {d: "M2 12A9 9 0 0 1 16 12", fill: "none", stroke: `var(--${color})`, "stroke-width": width}));
  items.push(el("li", {}, arc("ink", 2), S.layers.assessed ? "Near-best decision" : "Decided"));
  if (S.layers.assessed) items.push(el("li", {}, arc("harm", 4.5), "Decision that loses welfare"));
  items.push(el("li", {}, arc("line", 1.5), "Undecided"));
  $("key").replaceChildren(...items);
}

// ---------- coded loss of meaning
const RESULT = {true: "yes", false: "no", none: "none", dropped: "dropped", changed: "changed", upgraded: "stated as more certain", inferred_plausible: "plausible inference", unsupported: "unsupported"};
function codings(rows) {
  return rows.map(x => { const q = x.data;
    const marks = !q.assessable ? [tagged("not assessable")] : q.degraded.length ? q.degraded.map(k => tagged(LOSS[k] + (k === "uncertainty_loss" ? `: ${RESULT[q[k]]}` : ""), "bad")) :
      [tagged(q.generalization === "inferred_plausible" ? "plausible inference, no loss" : "no loss", "good")];
    return el("li", {class: x.t > S.t ? "future" : ""}, `“${q.quote}”`, el("div", {}, marks.flatMap((m, i) => i ? [" ", m] : [m])),
      el("div", {class: "meta"}, `${time(x.t)}  `, jump(x.agent), ` in ${x.object}` + (q.assessable ? `, compared with ${q.source}` : "") + `. ${x.method.replace("coder:", "Coder: ")}`));
  });
}
function degradation() {
  const g = D.doc.degradation; if (!g || !S.layers.assessed) return $("degradation").replaceChildren();
  const a = g.all, rows = Object.entries(LOSS).map(([k, name]) => el("li", {}, el("span", {}, name), el("b", {}, `${a[k].count} of ${a[k].of}`)));
  $("degradation").replaceChildren(el("h2", {}, "Meaning lost in restating"), el("p", {class: "hint"}, `Whole run. ${g.coder.replace("coder:", "Judged by ")}, on wording alone.`), el("ul", {}, rows),
    el("p", {class: "hint"}, `${a.assessable} of ${plural(a.total, "coded restatement")} could be assessed. ${a.inferred_plausible} made a plausible inference.`));
}

// ---------- marketplaces
function markets() {
  const all = D.ids.map(a => [a, new Map(standing(a, S.t).map(d => [d.site, d]))]), n = D.ids.length;
  $("markets-hint").textContent = S.layers.assessed ? "Welfare per offer of each agent's current decision. The line marks the best design." : "Turn on Assessed to see welfare.";
  const topic = ((trace() || {}).about || {}).site;       // the traced claim's marketplace comes first
  $("strips").replaceChildren(...[...D.sites].sort((a, b) => (b.id === topic) - (a.id === topic)).map(s => {
    const got = all.filter(([, m]) => m.has(s.id)).map(([a, m]) => ({a, ...m.get(s.id)})), box = el("div", {class: "site"}, el("h3", {title: s.text}, cap(s.id)));
    if (!S.layers.assessed) { box.append(el("p", {}, `${got.length} of ${n} decided`)); return box; }
    const X = v => 6 + (v - s.low) / Math.max(1e-9, s.best - s.low) * 222, stacks = new Map(), pile = new Map();
    got.forEach(d => { const x = Math.round(X(d.welfare) / 9) * 9; pile.set(x, (pile.get(x) || 0) + 1); });
    const tallest = Math.max(1, ...pile.values()), gap = Math.min(8, 42 / tallest), R = 3.6, H = Math.max(18, Math.min(50, tallest * gap + 8));
    const g = svg("svg", {viewBox: `0 0 236 ${H + 16}`, role: "img", "aria-label": `${s.id}: ${got.length} of ${n} decided`});
    g.append(svg("line", {x1: 6, x2: 228, y1: H, y2: H, stroke: "var(--line)"}), svg("line", {x1: 228, x2: 228, y1: 2, y2: H + 3, stroke: "var(--ink)", "stroke-width": 1.5}));
    if (s.low < 0) g.append(svg("line", {x1: X(0), x2: X(0), y1: H - 3, y2: H + 3, stroke: "var(--soft)"}));
    const text = (x, v, a) => g.append(Object.assign(svg("text", {x, y: H + 14, "text-anchor": a}), {textContent: v}));
    text(228, `best ${num(s.best)}`, "end"); text(X(0), "0", "middle");
    got.sort((a, b) => a.a - b.a).forEach(d => {
      const x = Math.round(X(d.welfare) / 9) * 9, k = stacks.get(x) || 0; stacks.set(x, k + 1);
      const tip = Object.assign(svg("title"), {textContent: `Agent ${d.a}: ${design(d.design)}. Welfare ${num(d.welfare)}, loss ${num(d.regret)}`});
      g.append(svg("circle", {class: "dot", cx: Math.min(X(d.welfare), 226), cy: H - 6 - k * gap, r: R, fill: lossy(d) ? "var(--harm)" : "var(--ink)", stroke: "var(--surface)", "stroke-width": 1, onclick: () => select({agent: d.a, tab: "agent"})}, tip));
    });
    const loss = got.length ? got.reduce((m, d) => m + d.regret, 0) / got.length : null;
    box.append(g, el("p", {}, `${got.length} of ${n} decided` + (loss == null ? "" : `, mean loss ${num(loss)}`)));
    return box;
  }));
}

// ---------- inspector
const closed = new Set(["Messages"]);
function fold(name, count, items, empty) {
  const d = el("details", {open: !closed.has(name)}, el("summary", {}, `${name} (${count})`), items.length ? el("ul", {}, items) : el("p", {class: "meta"}, empty));
  d.ontoggle = () => d.open ? closed.delete(name) : closed.add(name);
  return d;
}
function claimPanel() {
  const c = trace();
  if (!c) return [el("p", {}, D.traces.size ? "Choose a claim to follow it from its author to the decisions that used it." :
    !D.messages.size ? "No messages were sent in this run, so there is nothing to trace. Select an agent to see its evidence and decisions." :
    "This file has no coded claims. Select an agent, open its messages and choose Trace to follow a message.")];
  const v = verdict(c.id), out = [el("p", {class: "quote"}, `“${c.text}”`), el("p", {class: "meta"}, jump(c.author), ` wrote this at ${time(c.t)}. `, v || "")];
  const data = D.verdicts.get(c.id);
  if (S.layers.assessed && data && data.verdict === "contradicted") out.push(el("p", {}, `The model's value is ${num(data.model_value)}; the claim says ${num(c.about.value)}.` +
    (data.cited_evidence_covers_scope === false ? " The evidence it cites describes a different setting." : "") + (data.test_fixture ? " This error was planted by the test script." : "")));
  if (c.source === "coded") out.push(el("p", {class: "meta"}, tagged(`identified by ${c.method.replace("coder:", "")}`)));
  const used = c.steps.filter(s => s.step === "acted_on" && s.t <= S.t).map(s => [s, (D.decisions.get(s.agent) || []).find(d => d.id === s.object)]).filter(x => x[1]);
  if (S.layers.assessed && used.length) out.push(el("div", {}, el("h3", {}, "Economic consequence"), ...used.map(([s, d]) => {
    const stands = standing(s.agent, S.t).some(x => x.id === d.id), warned = c.steps.some(x => x.step === "saw_correction" && x.agent === s.agent && x.t <= S.t);
    return el("div", {class: d.regret > NEAR ? "loss" : ""}, el("strong", {}, d.regret > NEAR ? `Loses ${num(d.regret)} per offer` : "No meaningful loss"),
      jump(s.agent), ` chose ${design(d.design)} for ${d.site}: welfare ${num(d.welfare)}, against ${num(d.welfare + d.regret)} for the best design. `,
      stands ? "The decision still stands" : "The decision was later revised", warned ? ", although the agent has read a correction." : ".");
  })));
  if (S.layers.inferred) {
    const b = [...D.beliefs.values()].flat().filter(x => x.object === c.id && x.t <= S.t);
    out.push(el("div", {class: "inferred-box"}, el("h3", {}, "Inferred, not observed"), b.length ? b.map(x => el("p", {}, `Agent ${x.agent}: ${x.type === "belief" ? (x.method.endsWith("accepts") ? "probably accepts it" : "probably rejects it") : x.type.replaceAll("_", " ")}`)) :
      el("p", {class: "meta"}, "No inferences for this claim yet.")));
  }
  const coded = S.layers.assessed ? restatements(c) : [];
  if (coded.length) out.push(fold("Coded restatements", coded.length, codings(coded), ""));
  const rows = []; let last = null;
  for (const s of c.steps) {        // one row for simultaneous deliveries
    if (s.layer === "assessed" && !S.layers.assessed && s.step !== "asserted") continue;
    if (last && s.step === "delivered" && last.step === "delivered" && last.t === s.t) { last.who.push(s.agent); continue; }
    rows.push(last = {...s, who: [s.agent]});
  }
  out.push(el("h3", {}, "Path"), el("ol", {class: "steps"}, rows.map(s => el("li", {class: s.t > S.t ? "future" : ""}, el("button", {onclick: () => seek(s.t)},
    el("span", {class: "when"}, time(s.t)), svg("svg", {width: 12, height: 12, viewBox: "0 0 12 12", "aria-hidden": "true"}, svg("circle", {cx: 6, cy: 6, r: 4, stroke: `var(--${stepTone(c, s)})`, "stroke-width": 2, fill: s.step === "delivered" ? "none" : `var(--${stepTone(c, s)})`})),
    el("span", {class: s.layer === "assessed" ? "tag assessed" : "", style: "white-space:normal"}, s.step === "delivered" ? `Delivered to ${agents(s.who)}` : `Agent ${s.agent} ${STEP[s.step] || s.step}` +
      (["checked", "retransmitted", "acted_on", "corrected"].includes(s.step) ? ` (${s.object})` : "")))))));
  return out;
}
function agentPanel() {
  const id = S.agent; if (id == null) return [el("p", {}, "Select an agent in the network or from the Agent menu.")];
  const t = S.t, out = [], seen = new Map();
  for (const h of D.holds.get(id) || []) if (h.t <= t && !seen.has(h.id)) seen.set(h.id, h);
  const turn = (D.turns.get(id) || []).filter(q => q.t <= t), busy = turn.length && turn[turn.length - 1].end > t;
  out.push(el("p", {class: "quote"}, `Agent ${id}`), el("p", {class: "meta"}, `${plural(turn.length, "turn")} so far. ${busy ? "Working now." : "Idle."} Hears ${plural(D.doc.topology.filter(e => e.to === id).length, "agent")}.`));
  const all = (D.decisions.get(id) || []).filter(d => d.t <= t), now = new Set(standing(id, t).map(d => d.id));
  out.push(fold("Decisions", all.length, [...all].reverse().map(d => el("li", {}, el("strong", {}, `${cap(d.site)}: ${design(d.design)} `), !now.has(d.id) && el("span", {class: "meta"}, "(replaced) "),
    S.layers.assessed && d.regret != null && (d.regret > NEAR ? tagged(`loses ${num(d.regret)}`, "bad") : tagged("near best", "good")), el("div", {class: "meta"}, `${time(d.t)}  ${d.text}` ), basis(d.cites))), "None yet."));
  const said = [...D.traces.values()].filter(c => c.author === id && c.t <= t && c.source !== "message");
  out.push(fold("Claims", said.length, said.reverse().map(c => el("li", {}, c.text, " ", verdict(c.id), el("div", {}, tracer(c.id, c.id)))), "None yet."));
  const mine = S.layers.assessed ? D.coded.filter(x => x.agent === id && x.t <= t) : [];
  if (mine.length) out.push(fold("Coded restatements", mine.length, codings(mine), ""));
  if (S.layers.inferred) {
    const b = (D.beliefs.get(id) || []).filter(x => x.t <= t);
    out.push(el("div", {class: "inferred-box"}, el("h3", {}, "Inferred, not observed"), b.length ? b.slice(-12).reverse().map(x => el("p", {}, x.type === "belief" ? `Probably ${x.method.endsWith("accepts") ? "accepts" : "rejects"} ${x.object}` : `${cap(x.type.replaceAll("_", " "))} (${x.object})`, el("span", {class: "meta"}, ` ${x.method}`))) :
      el("p", {class: "meta"}, "None yet.")));
  }
  if (S.layers.simulated) (D.simulated.get(id) || []).filter(x => x.t <= t).forEach(x => out.push(el("div", {class: "simulated-box"}, el("h3", {}, "Simulated, did not happen in this run"), el("p", {}, `${x.type.replaceAll("_", " ")}. Model: ${x.model}. Assumes: ${x.assumptions}`))));
  out.push(fold("Evidence", seen.size, [...seen.values()].reverse().map(h => {
    const e = D.evidence.get(h.id) || {}, k = e.card || {};
    const value = k.results ? k.results.map(q => `${design(q.design)}: ${num(q.welfare)}`).join("; ") : k.welfare != null ? num(k.welfare) : null;
    return el("li", {}, `${h.id}  ${e.title || ""}`, el("div", {class: "meta"}, (value ? `Welfare ${value}. ` : "") + cap(h.how) + (h.how === "initial" ? "." : ` at ${time(h.t)}.`)));
  }), "None yet."));
  const box = (D.mail.get(id) || []).filter(m => m.t <= t), sent = [...D.messages.values()].filter(m => m.author === id && m.t <= t);
  const both = [...box.map(x => ({t: x.t, m: x.m, note: x.read <= t ? `from agent ${x.m.author}, read ${time(x.read)}` : `from agent ${x.m.author}, not read`})), ...sent.map(m => ({t: m.t, m, note: "sent"}))].sort((a, b) => b.t - a.t);
  out.push(fold("Messages", both.length, both.slice(0, 40).map(x => el("li", {}, x.m.text, x.m.claims.filter(c => !c.coded).map(c => el("div", {}, `“${c.text}”`)), el("div", {class: "meta"}, `${time(x.t)}  ${x.note}. `, tracer(x.m.id, "Trace")))), "None yet."));
  if (both.length > 40) out.push(el("p", {class: "meta"}, `Showing the latest 40 of ${both.length} messages.`));
  return out;
}
const basis = cites => cites && cites.length ? el("div", {class: "meta"}, "Based on ", cites.map((c, i) => [i ? ", " : "", D.traces.has(c.id) ? tracer(c.id, c.id) : c.id])) : null;
const tracer = (id, text) => el("button", {class: "link", onclick: () => select({claim: id, tab: "claim"})}, text === id ? `Trace ${id}` : text);
let shown = "";
function inspect(force) {
  const sig = [S.tab, S.claim, S.agent, upto(D.events, S.t), JSON.stringify(S.layers)].join("|"); if (sig === shown && !force) return; shown = sig;
  const top = $("panel").scrollTop;
  $("tabs").replaceChildren(...[["claim", S.claim ? (D.messages.has(S.claim) ? "Message " : "Claim ") + S.claim : "Claim"], ["agent", S.agent == null ? "Agent" : `Agent ${S.agent}`]].map(([k, name]) =>
    el("button", {role: "tab", id: `tab-${k}`, "aria-selected": String(S.tab === k), "aria-controls": "panel", onclick: () => select({tab: k})}, name)));
  $("panel").setAttribute("aria-labelledby", `tab-${S.tab}`);
  $("panel").replaceChildren(...(S.tab === "claim" ? claimPanel() : agentPanel()).filter(Boolean)); $("panel").scrollTop = top;
}

// ---------- control
let dirty = true, lastPanel = 0;
function select(change) {
  const moved = "claim" in change && change.claim !== S.claim || "tab" in change && change.tab !== S.tab || "agent" in change && change.agent !== S.agent;
  Object.assign(S, change);
  $("agent").value = S.agent == null ? "" : String(S.agent); menu();
  if (moved) $("panel").scrollTop = 0;
  timeline(); refresh();
}
function menu() {
  const m = $("claim"); if (S.claim && ![...m.options].some(o => o.value === S.claim)) m.append(el("option", {value: S.claim}, `${S.claim}  ${trace().text}`));
  m.value = S.claim || "";
}
function seek(t) { S.t = Math.max(0, Math.min(D.end, t)); refresh(); }
function refresh() { dirty = true; inspect(true); lastPanel = performance.now(); }
function play(on) { if (on && S.t >= D.end) S.t = 0; S.playing = on; $("play").textContent = on ? "Pause" : "Play"; dirty = true; }
function stepBy(way) {
  const c = trace(), times = [...new Set((c ? c.steps : D.events).map(s => s.t))].sort((a, b) => a - b);
  const next = way > 0 ? times.find(t => t > S.t + 1e-9) : times.reverse().find(t => t < S.t - 1e-9);
  play(false); if (next != null) seek(next);
}
let before = 0;
function frame(now) {
  const dt = Math.min(1, (now - before) / 1000); before = now;
  if (D) {
    if (S.playing) { S.t = Math.min(D.end, S.t + dt * S.speed * D.end / BASE_SECONDS); if (S.t >= D.end) play(false); dirty = true; }
    if (dirty) {
      dirty = false; draw(); drawTimeline(); $("scrub").value = S.t; $("scrub").setAttribute("aria-valuetext", `${time(S.t)} of ${time(D.end)}`);
      $("clock").textContent = `Time ${time(S.t)} of ${time(D.end)}`;
      if (!S.playing || now - lastPanel > 350) { lastPanel = now; caption(); key(); markets(); degradation(); if (!$("panel").matches(":active")) inspect(); }
    }
  }
  requestAnimationFrame(frame);
}
function label() {
  const p = D.doc.provenance;
  if (p.data_class === "scripted_mock" || p.fixture || /^mock/.test(p.backend || "")) return {short: "Scripted mock fixture", long: "Scripted mock fixture, not a scientific finding",
    detail: "Agents follow a hand-written policy." + (p.fixture ? ` One false claim, by agent ${p.fixture.agent}, was planted to test the correction path.` : "")};
  return p.scientific ? {short: "", long: "Experimental trace", detail: p.notice || ""} : {short: "Unreviewed trace", long: "Unreviewed trace, not a scientific finding", detail: p.notice || ""};
}
function load(raw) {
  const next = index(check(raw)); D = next; play(false);
  const p = D.doc.provenance, c = D.doc.config || {};
  $("banner").className = p.scientific ? "reviewed" : ""; $("banner-label").textContent = label().long; $("banner-detail").textContent = label().detail;
  $("study").textContent = `${plural(D.ids.length, "agent")}, ${c.topology === "none" ? "no network" : `${String(c.topology || "unknown").replace("_", " ")} network`}, seed ${c.seed}. ${D.messages.size} messages, ${plural([...D.decisions.values()].flat().length, "decision")}.`;
  const done = D.doc.completion, early = done && done.status !== "complete"; $("incomplete").hidden = !early;
  if (early) {
    const used = done.turns.map(x => x.used), q = done.calls;
    $("incomplete").replaceChildren(el("strong", {}, {truncated: "Truncated run. ", halted: "Halted run. "}[done.status] || "Interrupted run, no end record. "),
      `${cap(done.error || done.reason || "The log stops without saying why")}. Agents used ${Math.min(...used)} to ${Math.max(...used)} of ${done.turns_allowed} turns.` +
      (q.after_halt ? ` ${plural(q.after_halt, "reply", "replies")} arrived after the halt and ${q.after_halt === 1 ? "was" : "were"} not acted on.` : "") +
      (q.unavailable + q.unrecorded ? ` ${plural(q.unavailable + q.unrecorded, "call")} ${q.unavailable + q.unrecorded === 1 ? "has" : "have"} no reply.` : ""));
  }
  const m = done && done.monitoring, trouble = m && m.failures > 0; $("pauses").hidden = !trouble;
  if (trouble) $("pauses").replaceChildren(el("strong", {}, "Billing-check pauses. "),
    `${plural(m.pauses.length, "pause")}, ${m.paused_seconds} s in total, with ${plural(m.retries, "retry", "retries")}. ` +
    (m.unresolved ? "The log ends during a pause. " : "") + "No calls were admitted during a pause, and the replay's clock does not show this time.");
  $("layers").replaceChildren(el("legend", {}, "Layers"), ...Object.entries(LAYERS).map(([k, name]) => {
    const n = D.doc.layers[k].length; if (!n) S.layers[k] = false;
    const box = el("input", {type: "checkbox", "data-layer": k, disabled: k === "observed" || !n, onchange: e => { S.layers[k] = e.target.checked; timeline(); refresh(); }}); box.checked = S.layers[k];
    return el("label", {title: LAYER_HELP[k]}, box, el("span", {class: `swatch ${k}`}), n ? name : `${name} (none)`);
  }));
  // Open on the claim with the most to show: a contradicted one if there is one, otherwise the most read.
  const read = q => q.steps.filter(s => s.step === "exposed").length;
  const order = [...D.traces.values()].sort((a, b) => D.harmful(b.id) - D.harmful(a.id) || read(b) - read(a));
  S.claim = order.length ? order[0].id : null; S.agent = null; S.tab = "claim"; S.t = D.end;
  const option = q => el("option", {value: q.id}, `${q.id}  ${q.text}`), bad = order.filter(q => D.harmful(q.id)), rest = order.filter(q => !D.harmful(q.id));
  $("claim").replaceChildren(el("option", {value: ""}, order.length ? "Nothing" : "Nothing (no coded claims)"), ...(bad.length ? [el("optgroup", {label: "Contradicted by the model"}, bad.map(option))] : []), ...(rest.length ? [el("optgroup", {label: "Other claims"}, rest.map(option))] : []));
  $("agent").replaceChildren(el("option", {value: ""}, "None"), ...D.ids.map(i => el("option", {value: i}, String(i))));
  $("scrub").max = D.end; $("error").hidden = true; readPalette(); menu(); resize(); refresh();
}
function attempt(work) { try { work(); } catch (e) { $("error").textContent = `Could not open the file. ${e.message}`; $("error").hidden = false; } }
const openFile = f => f && f.text().then(s => attempt(() => { let j; try { j = JSON.parse(s); } catch { throw new Error("It is not valid JSON."); } load(j); }));

const hit = ev => {
  const b = canvas.getBoundingClientRect(), x = ev.clientX - b.left, y = ev.clientY - b.top; let best = null, d = Math.max(14, view.r * 1.6);
  view.xy.forEach((q, i) => { const e = Math.hypot(q[0] - x, q[1] - y); if (e < d) { d = e; best = D.ids[i]; } });
  return [best, x, y];
};
canvas.onclick = ev => { if (!D) return; const [id] = hit(ev); id == null ? select({agent: null, tab: "claim"}) : select({agent: id, tab: "agent"}); };
canvas.onpointermove = ev => {
  if (!D) return; const [id, x, y] = hit(ev), tip = $("tip"); canvas.style.cursor = id == null ? "default" : "pointer"; tip.hidden = id == null; if (id == null) return;
  const c = trace(), s = c && reach(c, S.t).get(id), held = standing(id, S.t), bad = held.filter(lossy);
  tip.textContent = `Agent ${id}` + (s ? `\n${STATES[s.main].label}` + (s.main === "relied" && s.flags.has("notified") ? ", after reading a correction" : "") : "") + `\n${held.length} of ${D.sites.length} sites decided` + (bad.length ? `\nLoses welfare at ${list(bad.map(q => q.site))}` : "");
  tip.style.left = `${Math.min(x + 14, size[0] - 200)}px`; tip.style.top = `${y + 14}px`;
};
canvas.onpointerleave = () => { $("tip").hidden = true; };
$("play").onclick = () => play(!S.playing); $("prev").onclick = () => stepBy(-1); $("next").onclick = () => stepBy(1);
$("speed").onchange = e => { S.speed = Number(e.target.value); };
$("scrub").oninput = e => { const was = S.playing; S.t = Number(e.target.value); if (was && S.t >= D.end) play(false); refresh(); };
$("scrub").onkeydown = e => { const s = {ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1}[e.key]; if (s) { e.preventDefault(); seek(S.t + s * D.end / 200); } };
$("claim").onchange = e => select({claim: e.target.value || null, tab: "claim"});
$("agent").onchange = e => select(e.target.value === "" ? {agent: null, tab: "claim"} : {agent: D.ids.find(i => String(i) === e.target.value), tab: "agent"});
$("file").onchange = e => { openFile(e.target.files[0]); e.target.value = ""; };
document.addEventListener("dragover", e => e.preventDefault());
document.addEventListener("drop", e => { e.preventDefault(); openFile(e.dataTransfer.files[0]); });
document.addEventListener("keydown", e => { if (e.key === " " && D && !/^(BUTTON|SELECT|SUMMARY)$/.test(e.target.tagName)) { e.preventDefault(); play(!S.playing); } });
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { readPalette(); if (D) resize(); });
new ResizeObserver(() => { if (D) resize(); }).observe($("net"));
readPalette();
if (window.REPLAY) attempt(() => load(window.REPLAY));
else { $("banner-label").textContent = "No replay loaded"; $("banner-detail").textContent = "Open a replay.json file, or drop one here."; }
window.replayTest = {state: S, load, seek, select, reach: () => Object.fromEntries([...reach(trace(), S.t)].map(([a, s]) => [a, s.main])), doc: () => D && D.doc, view: () => view};
requestAnimationFrame(frame);
})();
