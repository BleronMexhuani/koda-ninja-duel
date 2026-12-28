// Small helpers shared by the hub and the battle screen.
import { fileAt } from "./at.js";
export const $ = id => document.getElementById(id);
export const el = (tag, cls, ...kids) => { const e = document.createElement(tag); if (cls) e.className = cls; for (const k of kids) if (k != null) e.append(k); return e; };
export const btn = (cls, label, fn) => { const b = el("button", cls, label); b.type = "button"; if (fn) b.addEventListener("click", fn); return b; };
export const img = (src, cls = "") => { const i = el("img", cls); i.src = fileAt(src); i.alt = ""; i.loading = "lazy"; i.decoding = "async"; i.draggable = false; return i; };
export const roman = n => ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"][n] || String(n);
export const num = n => n.toLocaleString("en-US");
export const brief = n => n < 1e5 || innerWidth >= 760 ? num(n) : n < 1e6 ? Math.floor(n / 1e3) + "k" : (Math.floor(n / 1e5) / 10) + "M"; // for the narrow bar on a phone
export const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const coin = (kind, n) => el("span", "cash " + kind, el("i"), el("b", "", num(n)), el("span", "sr", " " + kind));
// Everything a player can spend. A price names some of it: { ryo, tokens, gems }
export const MONEY = [["ryo", "ryo", "ryo"], ["tokens", "token", "tokens"], ["gems", "gem", "gems"]];
export const askOf = t => t.ask || { ryo: t.tokens ? 0 : t.price || 0, tokens: t.tokens || 0 };
export const purse = p => { const s = el("span", "pay"); for (const [k] of MONEY) if (p[k]) s.append(coin(k, p[k])); if (!s.childNodes.length) s.append(el("b", "own", "Free")); return s; };
export const price = t => purse(askOf(t));
export const inWords = p => MONEY.filter(([k]) => p[k]).map(([k, one, many]) => `${num(p[k])} ${p[k] === 1 ? one : many}`).join(" and ") || "nothing";
export const lacks = p => { const m = MONEY.find(([k]) => (p[k] || 0) > S.me.player[k]); if (!m) return ""; const n = p[m[0]] - S.me.player[m[0]]; return `You need ${num(n)} more ${n === 1 ? m[1] : m[2]}.`; };

// In the PC app, online play goes through /online on this computer; S.server is the address friends can open.
let base = ""; export const goOnline = () => { base = "/online"; };
export async function api(method, path, body, more) {
  if (path.startsWith("/api/")) path = base + path;
  const opts = { method, credentials: "same-origin", headers: {}, ...more };
  if (method !== "GET") { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body ?? {}); }
  let res, late = false; const stop = new AbortController(), wait = setTimeout(() => { late = true; stop.abort(); }, path.includes("/arena/news") ? 32000 : 20000); more?.signal?.addEventListener("abort", () => stop.abort()); opts.signal = stop.signal;
  try { res = await fetch(path, opts); } catch (e) { clearTimeout(wait); if (e.name === "AbortError" && !late) throw e; throw new Error("Can't reach the server. Check your connection and try again."); }
  const data = await res.json().catch(() => ({})); clearTimeout(wait);
  if (!res.ok) { const e = new Error(data.error || `Request failed (${res.status})`); e.status = res.status; throw e; }
  return data;
}

let toastT = 0;
export function toast(text, bad = false) { const t = $("toast"); t.textContent = text; t.className = "toast show" + (bad ? " bad" : ""); clearTimeout(toastT); toastT = setTimeout(() => { t.className = "toast"; }, bad ? 5200 : 3200); }
export const fail = e => toast(e.message, true);
export const show = view => { document.body.dataset.view = view; };
export const phone = () => innerWidth < 760 || innerHeight > innerWidth * 1.05;

/* ---------- what everything is called ---------- */
export const S = { me: null, fight: null, room: null, server: "", crowd: null };
export const NATURES = ["fire", "wind", "storm", "earth", "water"]; // each beats the next
export const ELEMENT = { fire: "Fire", wind: "Wind", storm: "Storm", earth: "Earth", water: "Water", steel: "Steel", spirit: "Spirit", void: "Void", illusion: "Illusion" };
export const GLYPH = { steel: "鋼", fire: "火", wind: "風", storm: "雷", water: "水", earth: "土", spirit: "心", void: "虚", illusion: "幻" };
export const edge = (attack, stance) => { const a = NATURES.indexOf(attack), d = NATURES.indexOf(stance); return a < 0 || d < 0 ? 0 : (a + 1) % 5 === d ? 1 : (d + 1) % 5 === a ? -1 : 0; };
export const GRADES = ["Genin", "Chunin", "Jonin"];
const NS = "http://www.w3.org/2000/svg", draw = (cls, title, box, ...paths) => { const s = document.createElementNS(NS, "svg"), t = document.createElementNS(NS, "title"); s.setAttribute("viewBox", box); s.setAttribute("class", cls); s.setAttribute("role", "img"); t.textContent = title; s.append(t); for (const d of paths) { const p = document.createElementNS(NS, "path"); p.setAttribute("d", d); s.append(p); } return s; };
// What stands beside a name: chevrons for the grade, a storm ring for members
export const gradeMark = g => (g > 0 ? draw("grade g" + g, GRADES[g], "0 0 20 20", ...(g > 1 ? ["M3 11l7-6 7 6", "M3 17l7-6 7 6"] : ["M3 14l7-6 7 6"])) : null);
export const crest = m => (m ? draw("crest", "Member of the Storm Circle", "0 0 20 20", "M16.6 6.2A7.6 7.6 0 1 0 17.6 10", "M11 4.4L7.2 10.6h5L9 16") : null);
export const named = (name, o = {}) => el("span", "named", el("span", "nn", name), gradeMark(o.grade), crest(o.member));
export const bondOf = t => (t.with ? S.me?.natures.bonds[NATURES.filter(n => n === t.element || n === t.with).join("+")] || S.me?.natures.bonds[[t.with, t.element].join("+")] || S.me?.natures.bonds[[t.element, t.with].join("+")] || "" : "");
export const glyphs = t => { const s = el("span", "gs"); for (const e of [t.element, t.with]) if (e) { const g = el("span", "glyph", GLYPH[e]); g.dataset.e = e; g.title = ELEMENT[e]; s.append(g); } return s; };
// The conditions a form can stretch: not those that hold somebody, nor those of a single moment
const SHORT = ["guard", "smoke", "veil", "mirror", "candle", "poised", "tag", "dream", "echo", "stun", "freeze", "sleep"];
// The same technique in one of its forms, worked out exactly as the server does it
export function shape(t, id) {
  const f = id && S.me?.forms.find(x => x.id === id); if (!f) return t; const n = { ...t, form: id, might: (t.might || 0) + (f.might || 0), cost: Math.round(t.cost * (1 + (f.cost || 0))), cooldown: (t.cooldown || 0) + (f.rest || 0), blood: (t.blood || 0) + (f.blood || 0), drain: (t.drain || 0) + (f.drain || 0), leech: (t.leech || 0) + (f.leech || 0), sure: t.sure || f.sure, cleanse: t.cleanse || f.cleanse };
  if (f.pierce) n.pierce = f.pierce; if (f.area) n.area = f.area === "one" ? "" : f.area; if (f.longer) n.effects = (t.effects || []).map(e => (e.turns >= 2 && !SHORT.includes(e.id) ? { ...e, turns: e.turns + f.longer } : e)); return n;
}
export const formName = (t, id) => { const f = id && S.me?.forms.find(x => x.id === id); return f ? `${f.name} ${t.name}` : t.name; };
export const grownOf = id => S.me?.awakenings?.find(a => a.of === id); // what a technique can grow into
export const tech = (id, form, awake) => shape((awake && grownOf(id)?.to) || plain(id), form);
const plain = id => (S.me && S.me.allTechniques[id]) || { id, name: id, cost: 0, gain: 0, element: "steel", effects: [] };
export const cond = id => (S.me && S.me.conditions[id]) || { name: id, good: false, text: "" };
// Reactions: a technique of one kind on a target in one condition. more: how much stronger it gets
export const COMBOS = [["Shatter", "freeze", ["steel", "earth"], 1.5], ["Conduct", "wet", ["storm"], 1.25], ["Blast", "poison", ["fire"], 1], ["Wildfire", "burn", ["wind"], 1.1], ["Steam", "burn", ["water"], 1]];
export const comboFor = (t, status) => (t.hits && status && (COMBOS.find(([, on, by]) => status[on] > 0 && by.includes(t.element)) || [])[0]) || "";
export const costOf = (f, t) => (f?.status?.wither > 0 ? Math.floor((t.cost * 3 + 1) / 2) : t.cost);
export const petOf = id => (S.me && S.me.pets[id]) || { name: "The pet", text: "", move: "", big: { move: "", text: "" } };
// What is left of an attack somebody uses again and again, and of healing
export const stale = (a, t) => (a.last !== t.id || !t.cost ? 1 : a.streak ? .66 : .82);
export const appetite = f => Math.max(.34, 1 - .22 * (f.healed || 0));
// What an attack would do right now, before dodges, critical hits and training against it
export function forecast(a, d, t, rank = 1) {
  if (!t.lo || !a || !d) return null; const A = a.status || {}, D = d.status || {}, P = a.paths || {}, e = t.adapt && NATURES.includes(d.stance) ? 1 : edge(t.element, d.stance), c = COMBOS.find(k => k[0] === comboFor(t, D));
  let k = (a.power || 1) * (1 + .12 * (rank - 1)) * (A.fury ? 1.25 : 1) * (A.weak ? .75 : 1) * (A.kindled ? 1.3 : 1) * (1 + .005 * (P.fire || 0)) * (1 + .01 * (P[t.element] || 0)) * (D.expose ? 1.25 : 1) * (D.sleep ? 1.3 : 1) * (e > 0 ? 1.2 : e < 0 ? .85 : 1) * (c ? c[3] : 1) * (D.warlord ? .7 : 1) * (1 + (t.might || 0)) * (1 + (t.finish || 0) * (1 - d.hp / (d.maxHp || d.hp || 1))) * (1 + (t.spite || 0) * (1 - a.hp / (a.maxHp || a.hp || 1))) * (t.prey && D[t.prey] ? 1.4 : 1);
  k *= (A.opening ? 1.25 : 1) * (D.bulwark ? .7 : 1) * stale(a, t);
  const B = a.boons || {}, W = d.boons || {}, own = NATURES.includes(t.element); k *= (1 + (B.might || 0)) * (1 - (W.tough || 0)) * (own ? (1 + (B[t.element] || 0)) * (1 - (W["no:" + t.element] || 0)) * (1 + (B.natures || 0)) * (D.warded ? .55 : 1) : t.element === "steel" ? 1 + (B.steel || 0) : 1) * (D.poised ? .5 : 1) * (A.echo ? 1.5 : 1);
  if (D.guard && !t.shatter && t.pierce !== "full") k *= t.pierce === "half" ? .6 : t.cost >= 60 || (d.last === "guard" && d.streak > 0) ? .5 : .3; const n = t.hits || 1; return [Math.round(t.lo * n * k), Math.round(t.hi * n * k)];
}
export const COMBO_TEXT = { Shatter: "Half as much damage again.", Conduct: "25% more damage, and it may stun.", Blast: "The poison explodes.", Wildfire: "10% more damage, and the fire spreads.", Steam: "Puts the fire out and blinds." };

export const STATE = { freeze: "frozen", wet: "soaked", poison: "poisoned", burn: "burning" };
// What a technique combines with, and which nature it is good or bad against
export function plays(t) {
  const out = [], low = id => STATE[id], i = NATURES.indexOf(t.element); if (!t.hits) return out;
  for (const [name, on, by] of COMBOS) { if (by.includes(t.element)) out.push([name, `Use it on a ${low(on)} target. ${COMBO_TEXT[name]}`]); if ((t.effects || []).some(e => e.id === on && !e.self)) out.push([name, `Leaves the target ${low(on)}. Follow with ${by.map(e => ELEMENT[e].toLowerCase()).join(" or ")}.`]); }
  if (i >= 0) out.push([ELEMENT[t.element], `Hits ${ELEMENT[NATURES[(i + 1) % 5]].toLowerCase()} harder. ${ELEMENT[NATURES[(i + 4) % 5]]} resists it.`]); return out;
}

// What a technique does, as short facts
export function facts(t, rank = 1) {
  const k = (1 + .12 * (rank - 1)) * (1 + (t.might || 0)), n = x => Math.round(x * k), out = [];
  if (t.lo) out.push(["dmg", t.hits > 1 ? `${t.hits} × ${n(t.lo)}–${n(t.hi)} damage` : `${n(t.lo)}–${n(t.hi)} damage`]);
  if (t.heal) out.push(["good", `Heals ${n(t.heal)}`]);
  for (const e of t.effects || []) { const c = cond(e.id); out.push([e.self ? "good" : "bad", `${c.name}${e.turns > 1 ? ` ${e.turns} turns` : ""}${e.chance ? `, ${Math.round(e.chance * 100)}%` : ""}`, c.text]); }
  if (t.leech) out.push(["good", `Heals you for ${Math.round(t.leech * 100)}% of the damage`]);
  if (t.prey) out.push(["", `Hits 40% harder if the target has ${cond(t.prey).name}`, cond(t.prey).text]); if (t.spite) out.push(["", `Up to ${Math.round(t.spite * 100)}% harder the less health you have`]); if (t.finish) out.push(["", `Up to ${Math.round(t.finish * 100)}% harder the less health the target has`]);
  if (t.adapt) out.push(["", "Takes on whatever nature beats the target's"]); if (t.pass) out.push(["", "Hands everything bad on you over to the target"]); if (t.steal) out.push(["good", "Steals everything good the target has"]);
  if (t.disperse) out.push(["", "Tears everything good off the target first"]); if (t.rewind) out.push(["good", `Your other techniques are ready ${plural(t.rewind, "turn")} sooner`]); if (t.drain) out.push(["", `Drains ${t.drain} energy`]); if (t.delay) out.push(["bad", "Steals time", `What rests waits ${plural(t.delay, "turn")} longer, and their dearest ready technique goes to rest.`]); if (t.cleanse) out.push(["good", "Clears conditions"]);
  if (t.area === "enemies") out.push(["", "Hits every opponent"]); if (t.area === "team") out.push(["", "Reaches your whole team"]);
  if (t.shatter) out.push(["", "Breaks a guard"]); if (t.pierce === "full") out.push(["", "Ignores guard"]); if (t.pierce === "half") out.push(["", "Slips past most of a guard"]);
  if (t.quick) out.push(["good", "Quick", "Your next turn comes sooner."]); if (t.sure) out.push(["", "Can't be dodged"]); if (t.interrupt) out.push(["", "Breaks a gathering storm"]); if (t.blood) out.push(["self bad", `Costs ${t.blood} of your health`]);
  if (t.id === "focus") out.push(["good", "Gathers energy for your bigger techniques. It takes your turn, so do it when no heavy blow is coming."]); if (t.id === "wait") out.push(["", "Does nothing, but your next turn comes sooner."]);
  if (t.id === "strike" && S.me) { const w = S.me.wardrobe.find(i => i.kind === "weapon" && i.part === S.me.player.look.weapon); if (w) out.push(["", w.text.replace(/^Strike /, "With your weapon it ")]); }
  return out;
}
export const energyText = t => (t.cost ? `${t.cost} energy` : t.gain ? `+${t.gain} energy` : "Free");
export const waitText = t => (t.cooldown ? `Rests ${plural(t.cooldown, "turn")}` : "");
