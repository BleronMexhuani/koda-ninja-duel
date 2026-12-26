// Nature training: one point a level, moved freely between five natures.
import { $, el, btn, api, fail, S, GLYPH, NATURES, plural } from "./ui.js";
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
export function trainTab(render) {
  const P = S.me.paths, split = P.split ||= {}, used = NATURES.reduce((n, id) => n + (split[id] || 0), 0), left = P.points - used, top = Math.max(P.mastery, ...NATURES.map(id => split[id] || 0));
  const set = change => { Engine.sfx("click"); Object.assign(split, change); store(); render(); };
  const rows = P.list.map(p => {
    const n = split[p.id] || 0, row = el("article", "path" + (n ? "" : " none")), less = btn("step", "−", () => set({ [p.id]: n - 1 })), more = btn("step", "+", () => set({ [p.id]: n + 1 })), bar = el("span", "points"), i = el("i"), got = n >= P.mastery;
    less.disabled = !n; more.disabled = left < 1; less.setAttribute("aria-label", `Take a point from ${p.name}`); more.setAttribute("aria-label", `Give a point to ${p.name}`); i.style.transform = `scaleX(${n / top})`; bar.append(i); if (top > P.mastery) { const m = el("u"); m.style.left = P.mastery / top * 100 + "%"; bar.append(m); } row.dataset.e = p.id;
    row.append(el("span", "glyph", GLYPH[p.id]), el("h3", "", p.name), el("div", "stepper", less, el("b", "", String(n)), more), bar, el("p", "dim", p.per.map(t => (n ? total(t, n) : t)).join(". ") + (n ? "." : ", for each point.")), el("p", "mastery" + (got ? " got" : ""), el("b", "", p.mastery), el("span", "", got ? p.text : `${p.text} Needs ${P.mastery} points.`))); return row;
  });
  const even = btn("soft", "Spread evenly", () => { const s = {}; NATURES.forEach((id, i) => { s[id] = Math.floor(P.points / 5) + (i < P.points % 5 ? 1 : 0); }); set(s); }), back = btn("soft", "Take all back", () => set(Object.fromEntries(NATURES.map(id => [id, 0])))); back.disabled = !used;
  return [el("div", "stick", el("div", "row", el("h2", "grow", "Training"), el("b", "left" + (left ? " some" : ""), left ? `${plural(left, "point")} to give` : "All points given"))),
    el("p", "dim", "Every level gives you one point. Move them as often as you like, it costs nothing."), el("div", "circlebox", circle(split, top), el("div", "row", even, back)), el("div", "list", ...rows),
    el("p", "dim", `In duels everybody fights with ${P.duel} points, split the way you split yours. Your level doesn't make you stronger there.`)];
}
