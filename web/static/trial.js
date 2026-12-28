// The trial of the week: one fight, the same for everybody, with a lent kit and its own ranking.
import { $, el, btn, img, S, coin, purse, num, plural, tech, facts, energyText, waitText } from "./ui.js";
import { scene, meter } from "./hub.js";
import { ladder, until, wait } from "./season.js";
import { startMission, resumeMission } from "./battle.js";
const Engine = window.KodaEngine, T = { tip: "" };

export const trialScene = (d, more) => { const s = scene(`img/vista-${d ? d.trial.place : "storm"}-m.webp`, "Weekly trial", "One fight, the same for everybody. Everything you need is lent to you.", el("p", "left", "Ends in ", el("b", "", until((d || S.me.season.trial).end)))); s.classList.add("sz-scene"); return s; };
export function trialPage(d, render) {
  if (!d) return [trialScene(), wait()];
  const L = d.ladder, t = d.trial, mine = L.score || L.tries;
  return [trialScene(d), poster(d), lent(d, render), el("h3", "", "What your best score earns"), steps(d), el("h3", "", "This week's ranking"),
    ...ladder(L, r => r.score, r => plural(r.turns, "turn"), r => `${r.health}% health left`, ["Nobody has a score yet", mine ? "Save your fighter to appear here." : "Be the first. A lost try counts too."]),
    L.last ? el("p", "dim", `Last week ${L.last.username} was best with ${num(L.last.score)}.`) : null, d.guest ? el("p", "dim", "Guests can fight and collect. Save your fighter to appear in the ranking.") : null].filter(Boolean);
}
function poster(d) {
  const t = d.trial, L = d.ladder, running = S.me.activeBattle, b = running ? btn("primary big", "Resume your fight", resumeMission) : btn("primary big", L.tries ? "Try again" : `Fight ${d.foe.name}`, () => startMission({ id: d.id }, b)); b.disabled = !!S.room;
  return el("article", "poster tr-poster", img(`img/e/${t.enemy}.webp`), el("div", "", el("h3", "", t.name), el("p", "dim", `Against ${d.foe.name}, ${num(d.foe.maxHp)} health`), el("p", "", t.brief), el("p", "tr-law", el("b", "", "The rule"), t.law),
    el("div", "tr-best", el("div", "", el("b", "", num(L.score)), el("span", "dim", `your best of ${num(d.most)}`)), el("div", "", el("b", "", String(L.tries)), el("span", "dim", L.tries === 1 ? "try" : "tries"))),
    d.locked ? el("span", "lock", `Opens at level ${d.door}`) : b, S.room ? el("p", "dim", "Leave the duel room first.") : running ? el("p", "dim", `Against ${running.enemy}. Finish it first, or give it up on the Fight page.`) : null));
}
// The kit everybody fights with; a tap says what a technique does
function lent(d, render) {
  const t = d.trial, all = [...t.kit, ...t.pouch], on = all.includes(T.tip) ? T.tip : "";
  const tile = id => { const x = tech(id), b = btn("tr-tile" + (id === on ? " on" : ""), null, () => { Engine.sfx("click"); T.tip = id === on ? "" : id; render(); }); b.setAttribute("aria-pressed", id === on); b.append(img(`img/t/${id}.webp`), el("span", "", x.name)); return b; };
  const say = on ? el("div", "tr-say", el("b", "", tech(on).name), el("span", "dim", [energyText(tech(on)), waitText(tech(on))].filter(Boolean).join(", ")), el("ul", "facts", ...facts(tech(on), t.pouch.includes(on) ? 1 : d.form).map(([k, x]) => el("li", k === "dmg" ? "dmg-f" : k, x)))) : el("p", "tr-say dim", "Tap a technique to see what it does. Your level, training and clothes don't count here.");
  return el("section", "tr-kit", el("header", "", el("h3", "grow", "Your kit for this trial"), el("span", "dim", `Level ${d.level}, ${d.health} health`)), el("div", "tr-tiles", ...t.kit.map(tile), ...t.pouch.map(tile)), say);
}
function steps(d) {
  const L = d.ladder, list = el("ol", "tr-steps");
  d.steps.forEach((s, i) => { const had = i < L.paid, li = el("li", had ? "had" : i === L.paid ? "up" : "", el("span", "at", had ? "✓" : num(s.score)), el("div", "grow", el("b", "", i ? `${num(s.score)} points` : "Take part"), had ? el("span", "dim", "Received") : i === L.paid ? meter(Math.min(1, L.score / s.score)) : null), purse(s)); list.append(li); });
  return el("div", "", list, el("p", "dim tr-how", "A win is worth 500. Up to 250 more for speed, 200 for the health you have left and 50 for energy. A loss counts for the damage you did. Rewards come right after the fight, each once a week."));
}
// How a try went, for the card at the end of the fight
export const scored = (r, li) => { li("Score", num(r.score) + (r.best ? ", your best yet" : "")); if (r.paid.ryo) li(plural(r.steps, "reward") + " reached", coin("ryo", r.paid.ryo)); if (r.paid.tokens) li("Tokens", coin("tokens", r.paid.tokens)); };
// The way in from the Fight page
export function trialCard(open) {
  const t = S.me.season?.trial; if (!t) return null; const b = btn("tr-card", null, open); b.append(img(`img/e/${t.enemy}.webp`), el("span", "grow", el("small", "", "Weekly trial"), el("b", "", t.name), el("span", "dim", t.law)), el("span", "tr-mark", t.tries ? el("b", "", num(t.score)) : el("b", "", "New"), el("span", "dim", t.tries ? "your best" : until(t.end)))); return b;
}
