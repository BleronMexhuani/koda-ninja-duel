// Nature training: one point a level, moved freely between five natures.
import { $, el, btn, img, api, fail, S, tech, facts, GLYPH, NATURES, plural } from "./ui.js";
const Engine = window.KodaEngine, NS = "http://www.w3.org/2000/svg";
const svg = (tag, at, ...kids) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); e.append(...kids); return e; };
const at = (i, r) => { const q = -Math.PI / 2 + i / 5 * Math.PI * 2; return [150 + Math.cos(q) * r, 140 + Math.sin(q) * r]; };
// What n points give: the first number of the sentence, multiplied
const total = (text, n) => { const five = text.match(/^\+1 (.*) for every 5 points$/); if (five) return `+${Math.floor(n / 5)} ${five[1]}`; return text.replace(/^\+([\d.]+)/, (_, x) => "+" + +(x * n).toFixed(1)); };
let saving = 0;
function store() { clearTimeout(saving); saving = setTimeout(async () => { try { await api("PUT", "/api/paths", { split: S.me.paths.split }); } catch (e) { fail(e); } }, 450); }

function circle(split, top) {
  const s = svg("svg", { viewBox: "0 0 300 290", class: "circle", role: "img", "aria-label": "Your training in the five natures" }), R = 96, ring = k => NATURES.map((_, i) => at(i, R * k).join()).join(" ");
  for (const k of [1 / 3, 2 / 3, 1]) s.append(svg("polygon", { points: ring(k), class: "web" }));
  NATURES.forEach((id, i) => { const [x, y] = at(i, R); s.append(svg("line", { x1: 150, y1: 140, x2: x, y2: y, class: "web" })); // the arrow to the nature it beats
    const a = -Math.PI / 2 + (i + .22) / 5 * Math.PI * 2, b = -Math.PI / 2 + (i + .78) / 5 * Math.PI * 2, r = 124, p = q => [150 + Math.cos(q) * r, 140 + Math.sin(q) * r]; s.append(svg("path", { d: `M${p(a)} A${r} ${r} 0 0 1 ${p(b)}`, class: "beats", "marker-end": "url(#tip-a)" })); });
  s.prepend(svg("defs", {}, svg("marker", { id: "tip-a", viewBox: "0 0 8 8", refX: 5, refY: 4, markerWidth: 7, markerHeight: 7, orient: "auto" }, svg("path", { d: "M1 1l5 3-5 3", class: "head" }))));
  s.append(svg("polygon", { points: NATURES.map((id, i) => at(i, 9 + (R - 9) * Math.min(1, (split[id] || 0) / top)).join()).join(" "), class: "mine" }));
  NATURES.forEach((id, i) => { const [x, y] = at(i, 118); s.append(svg("rect", { x: x - 16, y: y - 16, width: 32, height: 32, rx: 9, "data-e": id, class: "node" }), svg("text", { x, y: y + 6, class: "sign" }, GLYPH[id])); }); return s;
}
// The three pages: body, natures, pouch
let page = "body";
const pages = render => { const s = el("div", "seg"); s.setAttribute("role", "tablist"); for (const [id, name] of [["body", "Body"], ["natures", "Natures"], ["pouch", "Pouch"]]) { const b = btn("", name, () => { Engine.sfx("click"); page = id; render(); }); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", id === page); s.append(b); } return s; };
let saveBody = 0;
function bodyPage(render) {
  const B = S.me.body, split = B.split ||= {}, used = B.list.reduce((n, a) => n + (split[a.id] || 0), 0), left = B.points - used;
  const set = s => { Engine.sfx("click"); B.split = s; clearTimeout(saveBody); saveBody = setTimeout(async () => { try { await api("PUT", "/api/body", { split: s }); } catch (e) { fail(e); } }, 450); render(); };
  const share = p => { const out = {}, all = Object.values(p.split).reduce((a, b) => a + b, 0); let rest = B.points; const parts = Object.entries(p.split).map(([id, n]) => { const x = B.points * n / all, k = Math.min(B.most, Math.floor(x)); rest -= k; out[id] = k; return [id, x - k]; }).sort((a, b) => b[1] - a[1]); for (let i = 0; rest > 0 && i < 99; i++) { const id = parts[i % parts.length][0]; if (out[id] < B.most) { out[id]++; rest--; } } return Object.fromEntries(Object.entries(out).filter(([, n]) => n)); };
  const same = (a, b) => B.list.every(x => (a[x.id] || 0) === (b[x.id] || 0)), times = (t, n) => t.replace(/^([+−-]?)([\d.]+)/, (_, m, x) => m + +(x * n).toFixed(1));
  const ready = el("div", "preset", ...B.presets.map(p => { const to = share(p), b = btn("", null, () => set(to)); b.append(el("b", "", p.name), el("span", "", p.text)); b.setAttribute("aria-pressed", used > 0 && same(to, split)); return b; }));
  const rows = B.list.map(a => {
    const n = split[a.id] || 0, row = el("article", "path body" + (n ? "" : " none")), less = btn("step", "−", () => set({ ...split, [a.id]: n - 1 })), more = btn("step", "+", () => set({ ...split, [a.id]: n + 1 })), bar = el("span", "points"), i = el("i");
    less.disabled = !n; more.disabled = left < 1 || n >= B.most; less.setAttribute("aria-label", `Take a point from ${a.name}`); more.setAttribute("aria-label", `Give a point to ${a.name}`); i.style.transform = `scaleX(${n / B.most})`; bar.append(i); const say = l => l.map(t => (n ? times(t, n) : t)).join(". ") + (n ? "." : ", for each point.");
    row.append(el("span", "glyph", ATTR[a.id]), el("h3", "", a.name), el("div", "stepper", less, el("b", "", String(n)), more), bar, el("p", "dim", a.text), el("p", "", say(a.per)), a.cost ? el("p", "takes", say(a.cost)) : ""); return row;
  });
  const back = btn("soft", "Take all back", () => set({})); back.disabled = !used;
  return [el("div", "row", el("p", "dim grow", "Every level gives you one point for your body. Everything you gain costs a little elsewhere. Move them for free between fights. Points you have not given out are spread evenly for you."), el("b", "left" + (left ? " some" : ""), left ? `${plural(left, "point")} to give` : "All points given")), el("h3", "", "Ways to fight"), ready, el("div", "row", el("h3", "grow", "Your own split"), back), el("div", "list", ...rows), el("p", "dim", `In duels everybody fights with ${B.duel} points, split the way you split yours.`)];
}
const ATTR = { health: "命", chakra: "気", attack: "攻", defense: "守", agility: "速", critical: "急", mastery: "五" };
function pouchPage(render) {
  const P = S.me.pouch, on = id => P.packed.includes(id), list = P.list.map(id => { const t = tech(id), b = btn("", null, async () => { const was = P.packed, next = on(id) ? was.filter(x => x !== id) : [...was, id].slice(-P.size); Engine.sfx("click"); P.packed = next; render(); try { await api("PUT", "/api/pouch", { items: next }); } catch (e) { P.packed = was; render(); fail(e); } }); b.append(img(`img/t/${id}.webp`), el("b", "", t.name), el("span", "", facts(t).map(f => f[1]).join(", ") + (t.gain ? `${facts(t).length ? ", " : ""}+${t.gain} energy` : "")), el("span", "", t.desc)); b.setAttribute("aria-pressed", on(id)); return b; });
  return [el("p", "dim", `Pack ${P.size} things for your fights. Each can be used once a fight and takes your turn. The village fills your pouch up again for free, and everybody carries the same.`), el("div", "pack2", ...list)];
}
export function trainTab(render) {
  if (page !== "natures") return [el("div", "stick", el("h2", "", "Training"), pages(render)), ...(page === "body" ? bodyPage : pouchPage)(render)];
  const P = S.me.paths, split = P.split ||= {}, used = NATURES.reduce((n, id) => n + (split[id] || 0), 0), left = P.points - used, top = Math.max(P.mastery, ...NATURES.map(id => split[id] || 0));
  const set = change => { Engine.sfx("click"); Object.assign(split, change); store(); render(); };
  const rows = P.list.map(p => {
    const n = split[p.id] || 0, row = el("article", "path" + (n ? "" : " none")), less = btn("step", "−", () => set({ [p.id]: n - 1 })), more = btn("step", "+", () => set({ [p.id]: n + 1 })), bar = el("span", "points"), i = el("i"), got = n >= P.mastery;
    less.disabled = !n; more.disabled = left < 1; less.setAttribute("aria-label", `Take a point from ${p.name}`); more.setAttribute("aria-label", `Give a point to ${p.name}`); i.style.transform = `scaleX(${n / top})`; bar.append(i); if (top > P.mastery) { const m = el("u"); m.style.left = P.mastery / top * 100 + "%"; bar.append(m); } row.dataset.e = p.id;
    row.append(el("span", "glyph", GLYPH[p.id]), el("h3", "", p.name), el("div", "stepper", less, el("b", "", String(n)), more), bar, el("p", "dim", p.per.map(t => (n ? total(t, n) : t)).join(". ") + (n ? "." : ", for each point.")), el("p", "mastery" + (got ? " got" : ""), el("b", "", p.mastery), el("span", "", got ? p.text : `${p.text} Needs ${P.mastery} points.`))); return row;
  });
  const even = btn("soft", "Spread evenly", () => { const s = {}; NATURES.forEach((id, i) => { s[id] = Math.floor(P.points / 5) + (i < P.points % 5 ? 1 : 0); }); set(s); }), back = btn("soft", "Take all back", () => set(Object.fromEntries(NATURES.map(id => [id, 0])))); back.disabled = !used;
  return [el("div", "stick", el("div", "row", el("h2", "grow", "Training"), el("b", "left" + (left ? " some" : ""), left ? `${plural(left, "point")} to give` : "All points given")), pages(render)),
    el("p", "dim", "Every level gives you one point. Move them as often as you like, it costs nothing."), el("div", "circlebox", circle(split, top), el("div", "row", even, back)), el("div", "list", ...rows),
    el("p", "dim", `In duels everybody fights with ${P.duel} points, split the way you split yours. Your level doesn't make you stronger there.`)];
}
