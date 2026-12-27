// Small helpers shared by the hub and the battle screen.
export const $ = id => document.getElementById(id);
export const el = (tag, cls, ...kids) => { const e = document.createElement(tag); if (cls) e.className = cls; for (const k of kids) if (k != null) e.append(k); return e; };
export const btn = (cls, label, fn) => { const b = el("button", cls, label); b.type = "button"; if (fn) b.addEventListener("click", fn); return b; };
export const img = (src, cls = "") => { const i = el("img", cls); i.src = src; i.alt = ""; i.loading = "lazy"; i.decoding = "async"; i.draggable = false; return i; };
export const roman = n => ["", "I", "II", "III"][n] || String(n);
export const num = n => n.toLocaleString("en-US");
export const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const coin = (kind, n) => el("span", "cash " + kind, el("i"), el("b", "", num(n)), el("span", "sr", kind === "ryo" ? " ryo" : " tokens"));
export const price = t => (t.tokens ? coin("tokens", t.tokens) : coin("ryo", t.price));

// In the PC app, online play goes through /online on this computer; S.server is the address friends can open.
let base = ""; export const goOnline = () => { base = "/online"; };
export async function api(method, path, body, more) {
  if (path.startsWith("/api/")) path = base + path;
  const opts = { method, credentials: "same-origin", headers: {}, ...more };
  if (method !== "GET") { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body ?? {}); }
  let res;
  try { res = await fetch(path, opts); } catch (e) { if (e.name === "AbortError") throw e; throw new Error("Can't reach the server. Check your connection and try again."); }
  const data = await res.json().catch(() => ({}));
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
export const tech = id => (S.me && S.me.allTechniques[id]) || { id, name: id, cost: 0, gain: 0, element: "steel", effects: [] };
export const cond = id => (S.me && S.me.conditions[id]) || { name: id, good: false, text: "" };
// Reactions: a technique of one kind on a target in one condition. more: how much stronger it gets
export const COMBOS = [["Shatter", "freeze", ["steel", "earth"], 1.5], ["Conduct", "wet", ["storm"], 1.25], ["Blast", "poison", ["fire"], 1], ["Wildfire", "burn", ["wind"], 1.1], ["Steam", "burn", ["water"], 1]];
export const comboFor = (t, status) => (t.hits && status && (COMBOS.find(([, on, by]) => status[on] > 0 && by.includes(t.element)) || [])[0]) || "";
export const costOf = (f, t) => (f?.status?.wither > 0 ? Math.floor((t.cost * 3 + 1) / 2) : t.cost);
export const petOf = id => (S.me && S.me.pets[id]) || { name: "The pet", text: "", move: "", big: { move: "", text: "" } };
// What an attack would do right now, before dodges, critical hits and training against it
export function forecast(a, d, t, rank = 1) {
  if (!t.lo || !a || !d) return null; const A = a.status || {}, D = d.status || {}, P = a.paths || {}, e = edge(t.element, d.stance), c = COMBOS.find(k => k[0] === comboFor(t, D));
  let k = (a.power || 1) * (1 + .12 * (rank - 1)) * (A.fury ? 1.25 : 1) * (A.weak ? .75 : 1) * (A.kindled ? 1.3 : 1) * (1 + .006 * (P.fire || 0)) * (1 + .01 * (P[t.element] || 0)) * (D.expose ? 1.25 : 1) * (D.sleep ? 1.3 : 1) * (e > 0 ? 1.2 : e < 0 ? .85 : 1) * (c ? c[3] : 1) * (D.warlord ? .7 : 1);
  if (D.guard && !t.shatter && t.pierce !== "full") k *= t.pierce === "half" ? .6 : .3; const n = t.hits || 1; return [Math.round(t.lo * n * k), Math.round(t.hi * n * k)];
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
  const k = 1 + .12 * (rank - 1), n = x => Math.round(x * k), out = [];
  if (t.lo) out.push(["dmg", t.hits > 1 ? `${t.hits} × ${n(t.lo)}–${n(t.hi)} damage` : `${n(t.lo)}–${n(t.hi)} damage`]);
  if (t.heal) out.push(["good", `Heals ${n(t.heal)}`]);
  for (const e of t.effects || []) { const c = cond(e.id); out.push([e.self ? "good" : "bad", `${c.name}${e.turns > 1 ? ` ${e.turns} turns` : ""}${e.chance ? `, ${Math.round(e.chance * 100)}%` : ""}`, c.text]); }
  if (t.leech) out.push(["good", `Heals you for ${Math.round(t.leech * 100)}% of the damage`]);
  if (t.disperse) out.push(["", "Tears everything good off the target first"]); if (t.rewind) out.push(["good", `Your other techniques are ready ${plural(t.rewind, "turn")} sooner`]); if (t.drain) out.push(["", `Drains ${t.drain} energy`]); if (t.cleanse) out.push(["good", "Clears conditions"]);
  if (t.area === "enemies") out.push(["", "Hits every opponent"]); if (t.area === "team") out.push(["", "Reaches your whole team"]);
  if (t.shatter) out.push(["", "Breaks a guard"]); if (t.pierce === "full") out.push(["", "Ignores guard"]); if (t.pierce === "half") out.push(["", "Slips past most of a guard"]);
  if (t.sure) out.push(["", "Can't be dodged"]); if (t.interrupt) out.push(["", "Breaks a gathering storm"]); if (t.blood) out.push(["self bad", `Costs ${t.blood} of your health`]);
  if (t.id === "strike" && S.me) { const w = S.me.wardrobe.find(i => i.kind === "weapon" && i.part === S.me.player.look.weapon); if (w) out.push(["", w.text.replace(/^Strike /, "With your weapon it ")]); }
  return out;
}
export const energyText = t => (t.cost ? `${t.cost} energy` : t.gain ? `+${t.gain} energy` : "Free");
export const waitText = t => (t.cooldown ? `Rests ${plural(t.cooldown, "turn")}` : "");
