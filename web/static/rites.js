// Choosing natures, the forms of a technique, and the exams.
import { $, el, btn, img, api, fail, toast, S, ELEMENT, GLYPH, NATURES, GRADES, glyphs, gradeMark, inWords, plural, purse, coin, num, bondOf, lacks } from "./ui.js";
import { deal, render, startExam, ask, tryOut } from "./hub.js";
const Engine = window.KodaEngine, SAYS = { fire: "Burns, blasts and the hardest single blows.", wind: "Many cuts, dodging and fire that spreads.", storm: "Critical hits, stuns and broken spells.", earth: "Armour, thorns and blows nothing stops.", water: "Healing, cold and patience." };
const N = { picks: null, seen: null, asked: 0 }, name = id => S.me.allTechniques[id].name;

/* ---------- natures ---------- */
export const unchosen = () => !S.me.natures.chosen.length;
export const openNatures = () => { N.picks = [...S.me.natures.chosen]; N.seen = null; };
const opened = picks => S.me.techniques.filter(t => NATURES.includes(t.element) && picks.includes(t.element) && (!t.with || picks.includes(t.with))).length;
export function naturesView(close) {
  const { chosen, limit, first, bonds, change } = S.me.natures; N.picks ||= [...chosen]; const P = N.picks, need = chosen.length ? Math.max(2, chosen.length) : 2, moved = P.length !== chosen.length || P.some(n => !chosen.includes(n));
  const pick = n => { Engine.sfx("click"); if (P.includes(n)) P.splice(P.indexOf(n), 1); else { if (P.length >= limit) P.shift(); P.push(n); } N.seen = null; const at = ++N.asked; render(); if (P.length >= need && (P.some(x => !chosen.includes(x)) || P.length !== chosen.length)) api("PUT", "/api/natures", { natures: P, try: true }).then(d => { if (at === N.asked) { N.seen = d; render(); } }).catch(e => { if (at === N.asked) { N.seen = { no: e.message }; render(); } }); };
  const tiles = NATURES.map(n => { const on = P.includes(n), b = btn("nature" + (on ? " on" : ""), null, () => pick(n)); b.dataset.e = n; b.setAttribute("aria-pressed", on); b.append(img(`img/t/${first[n]}.webp`), el("span", "glyph", GLYPH[n]), el("span", "t", el("b", "", ELEMENT[n]), el("span", "", SAYS[n]))); return b; });
  const out = [el("div", "stick", el("div", "row", el("h2", "grow", chosen.length ? "Your natures" : `Choose ${plural(limit, "nature").replace("2 ", "two ")}`), close ? btn("soft", "Back", close) : null)),
    el("p", "dim", chosen.length ? `You master ${limit} natures. Giving one up costs ${change} tokens, and you get back everything you paid for its techniques.` : "They decide how you fight. You can't learn techniques of the other three, and nobody can have everything. Steel, spirit, void and genjutsu are open to all."), el("div", "natures", ...tiles)];
  if (P.length >= 2) { const pairs = P.flatMap((a, i) => P.slice(i + 1).map(b => bonds[NATURES.filter(n => n === a || n === b).join("+")])).filter(Boolean);
    out.push(el("div", "list", ...pairs.map(id => { const t = S.me.allTechniques[id], c = el("article", "bond", img(`img/t/${id}.webp`), el("div", "", el("h3", "", glyphs(t), t.name), el("p", "dim", t.desc))); return c; })), el("p", "dim", `Together they open ${opened(P)} techniques of nature. ${pairs.length > 1 ? "The ones" : "The one"} above ${pairs.length > 1 ? "need" : "needs"} both.`)); }
  const s = N.seen; if (s?.no) out.push(el("p", "lock", s.no[0].toUpperCase() + s.no.slice(1) + "."));
  else if (s) { const l = el("ul", "facts"); if (s.add?.length) l.append(el("li", "good", `You learn ${s.add.map(name).join(" and ")} at once`)); if (s.drop?.length) l.append(el("li", "bad", `You forget ${s.drop.map(name).join(", ")}`)); if (s.back && Object.keys(s.back).length) l.append(el("li", "good", `You get back ${inWords(s.back)}`)); if (l.childNodes.length) out.push(l); }
  if (moved || !chosen.length) { const cost = s?.pay || {}, short = lacks(cost), go = btn("primary big", chosen.length ? "Change natures" : "This is my way", () => deal(go, () => api("PUT", "/api/natures", { natures: P }), () => `You are a ninja of ${P.map(n => ELEMENT[n].toLowerCase()).join(" and ")}.`, () => { const got = [...P]; N.picks = N.seen = null; close?.(); if (!chosen.length) setTimeout(() => tryOut(got), 900); })); if (cost.tokens) go.append(purse(cost)); go.disabled = !s || !!s.no || !!short; out.push(el("div", "row", go, short ? el("span", "lock grow", short) : P.length < 2 ? el("span", "dim grow", `Pick ${P.length ? "one more" : "two"}.`) : null)); }
  return out;
}

/* ---------- forms ---------- */
// Other ways to perform a technique: each is better at one thing and worse at another
export function formsView(t) {
  if (!t.owned || !t.forms?.length) return []; const known = t.learned || [], open = t.rank >= S.me.formRank, box = el("div", "forms"), use = async (b, id) => deal(b, () => api("PUT", `/api/techniques/${t.id}/form`, { form: id }), () => (id ? `${t.name} is performed ${S.me.forms.find(f => f.id === id).name.toLowerCase()} now.` : `${t.name} is performed as it was taught.`));
  const row = (id, title, text) => { const on = (t.form || "") === id, has = !id || known.includes(id), c = el("article", "form" + (on ? " on" : "")); let b;
    if (on) b = el("span", "own", "In use"); else if (has) b = btn("soft", "Use", () => use(b, id)); else { b = btn("soft", "Learn", () => deal(b, () => api("POST", `/api/techniques/${t.id}/form`, { form: id }), () => `You learned ${title} ${t.name}.`)); b.append(coin("ryo", t.formCost)); b.disabled = !open || S.me.player.ryo < t.formCost; }
    c.append(el("div", "", el("b", "", title), el("span", "dim", text)), b); return c; };
  box.append(row("", "As taught", "The way everybody learns it.")); for (const id of t.forms) { const f = S.me.forms.find(x => x.id === id); box.append(row(id, f.name, f.text)); }
  return [el("h3", "", `Forms, ${known.length} of ${t.forms.length} learned`), open ? el("p", "dim", "One form at a time. Change it as often as you like between fights.") : el("p", "lock", `Forms open at rank ${"I".repeat(S.me.formRank)}.`), box];
}

/* ---------- exams ---------- */
const X = { id: "", answers: [] };
const RULES = { blind: "Half of all attacks miss", root: "Nobody can dodge or run in", seal: "Nothing of 40 energy or more", chill: "Energy returns half as fast", wound: "Nothing heals", steady: "He can't be stunned, frozen or put to sleep" };
export function examsTab() {
  const head = el("header", "scene"), v = img("img/village-dusk-m.webp"); v.alt = ""; head.append(v, el("div", "", el("h2", "", "Exams"), el("p", "", "A higher grade opens techniques, eyes and dyes nobody else can have."), el("p", "left", "Your grade is ", el("b", "", GRADES[S.me.grade]))));
  const out = [head];
  for (const e of S.me.exams) out.push(exam(e)); return out;
}
function exam(e) {
  const c = el("section", "exam" + (e.passed ? " passed" : e.lockReason ? " locked" : "")), n = e.trials.length; c.append(el("header", "", el("span", "badge", gradeMark(e.grade)), el("div", "", el("h3", "", e.name), el("p", "dim", e.text))));
  if (e.passed) { c.append(el("p", "own", `You are ${GRADES[e.grade] === "Genin" ? "a" : "a"} ${GRADES[e.grade]}.`)); return c; }
  if (e.stage === 0 && e.questions) { c.append(questions(e)); return c; }
  const steps = el("ol", "trials"), li = (i, title, text, pic, pay) => { const st = e.stage, l = el("li", st > i ? "done" : st === i ? "now" : "", pic, el("div", "", el("b", "", title), el("span", "dim", text), pay || null)); steps.append(l); };
  li(0, plural(e.ask, "question"), `${e.need} right answers open the door. They are about how fighting works.`, el("span", "mark", "?"));
  e.trials.forEach((t, i) => li(i + 1, `${t.name}: ${t.foe.name}`, t.brief, img(`img/e/${t.foe.id}.webp`), el("span", "act", t.rule || t.twist ? el("span", "rule", RULES[t.rule || t.twist]) : null, coin("ryo", t.ryo))));
  c.append(steps); if (e.stage < 1) c.append(el("h4", "", "What it brings"), el("ul", "brings", ...e.brings.map(b => el("li", "", b))));
  if (e.lockReason) c.append(el("p", "lock", e.lockReason)); else if (e.stage > 0) { const t = e.trials[e.stage - 1], b = btn("primary big", `Fight ${t.foe.name}`, () => startExam(e, b)); b.disabled = !!S.me.activeBattle || !!S.room; c.append(el("div", "row", b, el("span", "dim grow", `You enter with ${e.hp || S.me.player.maxHp} of ${S.me.player.maxHp} health.`))); }
  else { const b = btn("primary big", "Sit the exam", async () => { b.disabled = true; try { await api("POST", `/api/exams/${e.id}`); X.answers = []; await S.reload(); $("panel").scrollTop = 0; } catch (x) { fail(x); b.disabled = false; } }); c.append(b); } return c;
}
function questions(e) {
  if (X.id !== e.id || X.answers.length !== e.questions.length) { X.id = e.id; X.answers = e.questions.map(() => -1); } const f = el("form", "paper"); f.append(el("p", "", `${e.need} of ${e.questions.length} have to be right. Take your time.`));
  const go = el("button", "primary big", "Hand it in"), check = () => { go.disabled = X.answers.includes(-1); };
  e.questions.forEach((q, i) => { const s = el("fieldset", ""), l = el("legend", "", `${i + 1}. ${q.text}`); s.append(l); q.options.forEach((o, k) => { const r = el("input"), b = el("label", "opt", r, o); r.type = "radio"; r.name = "q" + i; r.checked = X.answers[i] === k; r.addEventListener("change", () => { X.answers[i] = k; Engine.sfx("click"); check(); }); s.append(b); }); f.append(s); });
  f.append(go); check(); f.addEventListener("submit", async ev => { ev.preventDefault(); go.disabled = true; try { const r = await api("POST", `/api/exams/${e.id}/answers`, { answers: X.answers }), n = r.right.filter((x, i) => x === X.answers[i]).length; X.answers = []; await S.reload(); $("panel").scrollTop = 0; Engine.sfx("gong"); toast(r.passed ? `${n} right. The door opens.` : `${n} right, that is not enough. Read up under Techniques and come back.`, !r.passed); } catch (x) { fail(x); go.disabled = false; } }); return f;
}
