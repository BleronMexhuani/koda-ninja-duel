// The season: ranks, the ladder of duels against real people, titles, and the ranking of everybody.
import { $, el, btn, img, api, fail, S, coin, purse, num, plural, named, inWords } from "./ui.js";
import { deal, render, select, segment, scene, stick, meter } from "./hub.js";
import { trialPage } from "./trial.js";
import { clanPage, clanFind } from "./clan.js";
const Engine = window.KodaEngine, D = { tab: "season", data: null, trial: null, clan: null, all: null, at: 0, off: 0, pick: -1 };

/* ---------- emblems ---------- */
const NS = "http://www.w3.org/2000/svg", TONE = [["#5d6673", "#aab4c0", "#e4eaf0"], ["#8a2f12", "#ff8a3c", "#ffd9a8"], ["#8a5a0c", "#f5bd45", "#fff0b8"], ["#14655c", "#5fd6c0", "#d8fff4"], ["#24418f", "#6f9dff", "#dfeaff"], ["#54309a", "#b088ff", "#f0e4ff"], ["#7d1022", "#ff5468", "#ffe0a0"]];
const SIGN = [ // drawn on a field of 64 by 64, inside a hexagon
  '<ellipse cx="32" cy="43" rx="13" ry="5.5"/><ellipse cx="31" cy="33" rx="9.5" ry="4.6"/><ellipse cx="33" cy="24.6" rx="6" ry="3.6"/>',
  '<path d="M33 14c1.5 7 10 10.5 10 20.5a11 11 0 0 1-22 0c0-5 3.5-7 4.5-12 2.5 1.700 3.5 3.5 4 6 3-3.5 4-8.5 3.5-14.5z"/><path class="cut" d="M32 45.5a5 5 0 0 1-5-5c0-3.5 3.5-4.5 4.5-8 3 2 5.5 4.5 5.5 8a5 5 0 0 1-5 5z"/>',
  '<path d="M26 16h12v3H26zM24 21h16c4.5 5.5 4.5 16.5 0 22H24c-4.5-5.5-4.5-16.5 0-22zM27 45h10v3H27zM31 48h2v5h-2z"/><path class="line" d="M28 22c-2.5 6-2.5 14 0 20M36 22c2.5 6 2.5 14 0 20"/>',
  '<path d="M32 49l-3.5-11C19 38 12 31 10 18c7 6 13 8 18 8.5l4-8.5 4 8.5c5-.5 11-2.5 18-8.5-2 13-9 20-18.5 20z"/><path class="line" d="M17 26c4 4 8 6 12 6.5M47 26c-4 4-8 6-12 6.5"/>',
  '<path d="M32 11l4 6v20h-8V17zM22 38h20v4H22zM30 43h4v7h-4zM28.5 50h7v3h-7zM21 17l-7 12h5l-4 9 10-13h-5zM43 17l7 12h-5l4 9-10-13h5z"/><path class="line" d="M32 17v18"/>',
  '<path d="M21 37a7.5 7.5 0 0 1 1-15 11 11 0 0 1 20.5-1A8.200 8.200 0 0 1 43 37h-6l3-6h-7l-5 6z"/><path d="M34 33h6l-4 7h5L29 53l3.5-9H27z"/>',
  '<path d="M10 33c7-11 14-14 22-14s15 3 22 14c-7 9-14 12-22 12s-15-3-22-12z"/><path class="cut" d="M32 21c5 7 5 15 0 22-5-7-5-15 0-22z"/><path d="M17 20c-3-3-4-6-3-10 3 4 6 6 10 7zM47 20c3-3 4-6 3-10-3 4-6 6-10 7z"/>'];
export function emblem(rank, cls = "") {
  const s = document.createElementNS(NS, "svg"), [a, b, c] = TONE[rank], g = `sz${rank}`; s.setAttribute("viewBox", "0 0 64 64"); s.setAttribute("class", `sz-emblem r${rank} ${cls}`); s.setAttribute("aria-hidden", "true");
  s.innerHTML = `<defs><linearGradient id="${g}a" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${c}"/><stop offset=".45" stop-color="${b}"/><stop offset="1" stop-color="${a}"/></linearGradient><radialGradient id="${g}b" cx=".5" cy=".32" r=".75"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="#140a0d"/></radialGradient></defs>`
    + (rank > 2 ? `<path fill="url(#${g}a)" d="M9 20L1 13l3 15-3 10 6 8zM55 20l8-7-3 15 3 10-6 8z"/>` : "") + (rank > 4 ? `<path fill="url(#${g}a)" d="M20 9l-4-8 10 4 6-5 6 5 10-4-4 8z"/>` : "")
    + `<path fill="url(#${g}a)" d="M32 2l26 15v30L32 62 6 47V17z"/><path fill="url(#${g}b)" d="M32 7l21.5 12.5v25L32 57 10.5 44.5v-25z"/><g fill="url(#${g}a)">${SIGN[rank]}</g>`;
  return s;
}

/* ---------- time ---------- */
export const until = end => { const m = Math.max(0, Math.ceil((new Date(end) - Date.now() + D.off) / 6e4)), h = Math.floor(m / 60), d = Math.floor(h / 24); return d > 1 ? `${plural(d, "day")}` + (h % 24 ? ` ${h % 24} h` : "") : h ? `${h} h ${m % 60} min` : `${m} min`; };

/* ---------- the page ---------- */
const PAGES = { season: ["Season", seasonPage], trial: ["Trial", () => trialPage(D.trial, render)], clan: ["Clan", () => clanPage(D.clan)], everyone: ["Everyone", everyone] };
export const openRanking = page => { D.tab = page; D.at = 0; select("ranking"); };
export function rankingTab() {
  if (performance.now() - D.at > 3000) load(); // what is on the screen stays there until the news has come
  return [stick(segment(Object.entries(PAGES).map(([id, p]) => [id, p[0]]), D.tab, id => { D.tab = id; $("panel").scrollTop = 0; load(); render(); })), ...PAGES[D.tab][1]()];
}
const shown = () => document.body.dataset.view === "hub" && document.body.dataset.tab === "ranking";
async function load() {
  D.at = performance.now(); const tab = D.tab;
  try { if (tab === "season") { const d = await api("GET", "/api/season"); D.off = Date.now() - new Date(d.now); D.data = d; } else if (tab === "trial") { const d = await api("GET", "/api/trial"); D.off = Date.now() - new Date(d.now); D.trial = d; } else if (tab === "clan") { const d = await api("GET", `/api/clan?find=${encodeURIComponent(clanFind())}`); D.off = Date.now() - new Date(d.now); D.clan = d; } else if (tab === "everyone") D.all = await api("GET", "/api/leaderboard"); D.at = performance.now(); if (shown() && tab === D.tab) render(); }
  catch (e) { if (shown()) fail(e); }
}
export const wait = () => el("div", "sz-wait", el("i"), el("i"), el("i"));
export const again = b => { D.at = 0; return b; }; // what is shown is out of date

function seasonPage() {
  const s = S.me.season, d = D.data, head = scene("img/vista-dusk-m.webp", s.name, `Season ${s.no}. Duels against real people decide it.`, el("p", "left", "Ends in ", el("b", "", until(s.end)))); head.classList.add("sz-scene"); if (!d) return [head, wait()];
  const L = d.ladder; return [head, ...L.past.map(past), mine(d), road(d), el("h3", "", "The ladder"), ...ladder(L), ...titles(L), rules(d)];
}
// The reward of a season that is over
function past(p) {
  const b = btn("gold big", "Collect", () => deal(b, () => again(api("POST", "/api/season/claim", { season: p.no })), r => `You received ${inWords(r)}` + (r.title ? `, and the title ${r.title}.` : ".")));
  return el("article", "sz-past", emblem(p.rank), el("div", "grow", el("span", "over", `Season ${p.no} is over`), el("h3", "", `You reached ${p.reward.name}`), el("p", "dim", (p.place ? `Place ${p.place} in the end. ` : "") + (p.reward.title ? `With it comes the title ${p.reward.name} of the ${p.name}.` : "")), purse(p.reward)), b);
}
function mine(d) {
  const L = d.ladder, R = d.ranks, at = R[d.rank], next = R[d.rank + 1], me = L.rows.find(r => r.you), left = Math.max(0, d.need - L.duels), best = L.duels ? R.findLastIndex(r => r.from <= L.peak) : d.rank;
  const c = el("article", "sz-mine"), say = next ? el("p", "dim", el("b", "", String(next.from - d.rating)), ` more to ${next.name}`) : el("p", "dim", "The highest rank there is."), bar = meter(next ? Math.max(.02, (d.rating - (at.from || 960)) / (next.from - (at.from || 960))) : 1); c.dataset.r = d.rank;
  c.append(emblem(d.rank, "big"), el("div", "grow", el("span", "over", S.me.player.title || "Your rank"), el("h3", "", at.name), el("div", "sz-rate", el("b", "", String(d.rating)), say), bar),
    el("div", "sz-facts", ...[["Place", me ? String(me.place) : "–"], [L.duels === 1 ? "Duel" : "Duels", L.duels], [L.wins === 1 ? "Win" : "Wins", L.wins], ["Best", L.duels ? R[best].name : "–"]].map(([k, v]) => el("div", "", el("b", "", String(v)), el("span", "dim", k)))));
  const go = btn("primary", "Find an opponent", () => select("fight")); c.append(el("div", "row sz-go", el("p", "grow", d.guest ? "Save your fighter to appear on the ladder." : left ? `${plural(left, "more ranked duel", "more ranked duels")} and you earn a reward when the season ends.` : `Your reward so far: ${inWords(R[best])}` + (R[best].title ? " and a title." : ".")), d.guest ? btn("primary", "Save", () => $("saveMe").click()) : go)); return c;
}
// All ranks in a row; a tap says what one of them brings
function road(d) {
  const R = d.ranks, at = D.pick < 0 ? Math.min(d.rank + 1, R.length - 1) : D.pick, row = el("div", "sz-road"); row.setAttribute("role", "tablist"); row.setAttribute("aria-label", "Ranks");
  R.forEach((r, i) => { const b = btn((i <= d.rank ? "had" : "") + (i === d.rank ? " now" : ""), null, () => { D.pick = i; Engine.sfx("click"); render(); }); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", i === at); b.setAttribute("aria-label", `${r.name}, from ${r.from}`); b.append(emblem(i), el("span", "", i ? String(r.from) : "Start")); row.append(b); });
  const r = R[at]; return el("section", "sz-ranks", row, el("div", "sz-brings", el("div", "grow", el("b", "", r.name), el("span", "dim", r.title ? `And the title ${r.name} of the ${S.me.season.name}` : "For everybody who fought enough duels")), purse(r)));
}
export function ladder(L, value = r => r.rating, more = r => plural(r.wins || 0, "win"), under = r => r.title || `Level ${r.level}`, empty = ["Nobody has fought yet", "The first ranked duel of the season puts you on top of the ladder."]) {
  if (!L.rows.length) return [el("div", "sz-empty", emblem(2), el("b", "", empty[0]), el("p", "dim", empty[1]))];
  const say = n => (L.season ? String(n) : num(n)), top = el("div", "podium-row sz-podium"), list = el("ol", "sz-list"), rows = L.rows, podium = rows.length > 2; let last = podium ? 3 : 0;
  if (podium) top.append(...[1, 0, 2].map(i => { const r = rows[i]; return el("div", `stand s${i + 1}` + (r.you ? " you" : ""), el("span", "medal", String(i + 1)), named(r.username, r), el("span", "dim", under(r)), el("div", "block", el("b", "", say(value(r))), r.rank != null && L.season ? emblem(r.rank) : null)); }));
  for (const r of rows.slice(last)) {
    if (r.place > last + 1) list.append(el("li", "gap", el("span", "", "Around you"))); last = r.place; const li = el("li", r.you ? "you" : "", el("span", "at", String(r.place)), L.season ? emblem(r.rank) : null, el("span", "grow", named(r.username, r), el("small", "", under(r))), el("span", "dim", more(r)), el("b", "num", say(value(r)))); list.append(li);
  }
  const me = rows.findIndex(r => r.you), over = me > 0 ? rows[me - 1] : null, gap = over ? value(over) - value(rows[me]) + 1 : 0;
  return [podium ? top : null, list.childNodes.length ? list : null, over ? el("p", "sz-chase", `${plural(gap, "point")} and you pass ${over.username}.`) : null, L.players > rows.length ? el("p", "dim", `${num(L.players)} ninja in all.`) : null].filter(Boolean);
}
function titles(L) {
  if (!L.titles.length) return []; const wear = (id, b) => deal(b, () => again(api("PUT", "/api/title", { id })), () => (id ? "Everybody sees it now." : "You wear no title."));
  return [el("h3", "", "Your titles"), el("div", "sz-titles", ...[{ id: "", name: "No title", rank: -1 }, ...L.titles].map(t => { const on = (L.title || "") === t.id, b = btn(on ? "on" : "", null, () => !on && wear(t.id, b)); b.setAttribute("aria-pressed", on); if (t.rank >= 0) b.append(emblem(t.rank)); b.append(el("span", "", t.name)); return b; }))];
}
function rules(d) {
  const x = el("details", "fold"); x.open = !!D.rules; x.addEventListener("toggle", () => { D.rules = x.open; });
  x.append(el("summary", "", "How the season works"), el("ul", "facts sz-rules", ...[`A season lasts four weeks. Your reward follows the highest rank you held, once you have fought ${d.need} ranked duels.`, "Only public duels between people count. Private rooms, rematches and bots don't.", "Beat somebody stronger and you gain more. Lose to somebody weaker and you lose more.", "The same opponent again on the same day counts less each time.", "Whoever walks out loses points. A duel that is over within three rounds moves nobody's rating.", "A new season brings everybody half the way back to 1000.", "Rewards and titles never make a fighter stronger."].map(t => el("li", "", t)))); return x;
}

/* ---------- everybody ---------- */
function everyone() {
  const d = D.all, head = scene("img/vista-day-m.webp", "Everyone", "By level and experience, whatever they fight."); if (!d) return [head, wait()];
  return [head, ...ladder({ rows: d.rows.map((r, i) => ({ ...r, place: i + 1, you: r.username === d.you })), players: 0 }, r => r.level, r => (r.floor ? `Tower ${r.floor}` : ""), r => `${plural(r.wins || 0, "fight")} won`).filter(x => !x.classList.contains("sz-chase"))];
}
