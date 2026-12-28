// The fight screen, for missions against the computer and live duels.
import { $, el, btn, img, roman, plural, coin, api, toast, fail, show, S, ELEMENT, GLYPH, edge, tech, cond, comboFor, COMBO_TEXT, NATURES, costOf, petOf, forecast, stale, appetite, facts, energyText, waitText, formName, named, glyphs, purse, GRADES } from "./ui.js";
import { enterHub, loadMe, render, select, spare } from "./hub.js";
import { openRanking } from "./season.js";
import { scored } from "./trial.js";
import { struck } from "./clan.js";
import { loot } from "./workshop.js";
import * as coach from "./coach.js";
import { track, shareCard } from "./card.js";
import { newcomer } from "./first.js";
const Engine = window.KodaEngine, FOCUS = "focus", WAIT = "wait", pause = ms => new Promise(r => setTimeout(r, ms));
let stream = null, serial = 0, target = null, open = false, busy = false, deadline = 0;

const you = () => S.fight && Engine.bySide(S.fight.you);
const foes = () => { const y = you(); return y ? Engine.fighters.filter(f => f.team !== y.team && f.hp > 0) : []; };
const inBattle = () => document.body.dataset.view === "battle";

/* ---------- words ---------- */
export function log(text, kind = "n") { const L = $("log"); L.append(el("div", kind, text)); while (L.childNodes.length > 300) L.firstChild.remove(); L.scrollTop = L.scrollHeight; }
function say(text, kind = "") { const p = $("prompt"), tall = p.offsetHeight; p.className = "prompt " + kind; p.textContent = text; if (p.offsetHeight !== tall && inBattle() && $("endcard").hidden) layout(); }
Engine.setHooks({ hud: updateHud, log, moveName: (id, awake) => tech(id, "", awake).name, condition: cond, acting: (f, move, awake) => { if (inBattle()) say(`${f.name || "You"}: ${tech(move, "", awake).name}`); }, target: s => setTarget(s),
  petLine: (id, name, big) => `${name}'s ${petOf(id).name} uses ${doing(id, big)}.`, petting: (f, id, big) => { if (inBattle()) say(`${petOf(id).name}: ${doing(id, big)}`); }, petMove: doing, element: (id, awake) => tech(id, "", awake).element, note: text => { if (inBattle()) say(text, "warn"); } });

/* ---------- names, health and conditions ---------- */
function buildHud() {
  const team = S.fight.kind === "duel" ? S.fight.you[0] : "p"; $("hudL").replaceChildren(); $("hudR").replaceChildren();
  for (const f of Engine.fighters) {
    const foe = f.team !== team, box = $(foe ? "hudR" : "hudL"), b = el("div", "fbar" + (box.children.length ? " second" : "")), nm = el("span", "nm", el("b", "", named(f.name, f)), el("span", "glyph"), el("span", "hpn")), hp = el("span", "track", el("i", "gh"), el("i", "hp")), en = el("span", "track en", el("i"), el("b", "enn"));
    b.dataset.side = f.side; hold(nm, () => scout(f.side)); if (f.wears.pet) { const p = btn("pet", null); p.append(img(`img/w/pet-${f.wears.pet}.webp`), el("b", "")); nm.firstChild.after(p); hold(p, () => petCard(f), true); } b.append(nm, hp, en, el("span", "tags")); if (foe) b.addEventListener("click", () => setTarget(f.side)); box.append(b);
  }
  updateHud();
}
function updateHud() {
  if (!S.fight || !inBattle()) return;
  for (const b of document.querySelectorAll(".fbar")) {
    const f = Engine.bySide(b.dataset.side); if (!f) continue; const k = Math.max(0, f.hp) / f.maxHp, q = s => b.querySelector(s), g = q(".glyph");
    q(".hp").style.transform = q(".gh").style.transform = `scaleX(${k})`; q(".hp").classList.toggle("low", k < .28); q(".en i").style.transform = `scaleX(${Math.min(1, f.energy / (f.maxEnergy || 100))})`; q(".enn").textContent = `${f.energy}/${f.maxEnergy || 100}`; q(".hpn").textContent = `${Math.max(0, f.hp)}/${f.maxHp}`;
    g.hidden = !GLYPH[f.stance]; g.textContent = GLYPH[f.stance] || ""; g.dataset.e = f.stance || ""; const pet = q(".pet b"); if (pet) pet.textContent = f.petIn || "";
    b.classList.toggle("down", f.hp <= 0); b.classList.toggle("target", open && f.side === target && foes().length > 1); b.classList.toggle("pick", open && f.hp > 0 && foes().length > 1); b.classList.toggle("active", S.fight.kind === "duel" && !S.fight.over && S.room?.duel?.active === f.side);
    const ids = Object.keys(f.status).filter(i => f.status[i] > 0), sig = ids.map(i => i + f.status[i]).join(); if (b.dataset.sig === sig) continue; b.dataset.sig = sig;
    q(".tags").replaceChildren(...ids.map(i => { const c = cond(i), t = btn("tag" + (c.good ? " good" : ""), c.name + (f.status[i] > 1 && f.status[i] < 50 ? ` ${f.status[i]}` : "")); hold(t, () => el("div", "", el("h3", "", c.name), el("p", "", c.text), el("p", "dim", f.status[i] < 50 ? `${plural(f.status[i], "turn")} left` : "The whole fight")), true); return t; }));
  }
  order(); renderMoves();
}
function setTarget(s) { const f = Engine.bySide(s), y = you(); if (!f || !y || f.team === y.team || f.hp <= 0) return; target = s; if (open && foes().length > 1) { Engine.setTarget(s); Engine.sfx("click"); ask(); } updateHud(); }

// Everything there is to know about a fighter: training, techniques and companion
function scout(side) {
  const f = Engine.bySide(side), box = el("div", "guide scout"); if (!f) return box; const P = NATURES.filter(n => Math.round(f.paths[n] || 0) > 0);
  box.append(el("div", "", el("h3", "", f.name), el("span", "dim", [f.title, f.stance && GLYPH[f.stance] ? `${ELEMENT[f.stance]} nature right now` : ""].filter(Boolean).join(", "))));
  if (P.length) box.append(el("div", "row", el("span", "dim", "Trained in"), ...P.map(n => { const s = el("span", "trained", el("span", "glyph", GLYPH[n]), String(Math.round(f.paths[n]))); s.dataset.e = n; return s; })));
  const ul = el("ul", "known"); for (const m of f.moves) { const t = tech(m.id, m.form, m.awake), cd = f.cooldowns[m.id]; ul.append(el("li", cd > 0 || f.energy < costOf(f, t) ? "off" : "", img(`img/t/${m.id}.webp`), el("b", "", formName(t, m.form) + (m.rank > 1 ? " " + roman(m.rank) : "")), el("span", "dim", cd > 0 ? `in ${plural(cd, "turn")}` : energyText(t)))); } if (f.moves.length) box.append(ul);
  if (f.wears.pet) box.append(...petCard(f).childNodes); return box;
}
function doing(id, big) { return (big ? petOf(id).big : petOf(id)).move; }
const petCard = f => { const p = petOf(f.wears.pet), next = f.petBig ? p.big : p; return el("div", "", el("h3", "", p.name), el("p", "", el("b", "", p.move + ". "), p.text), el("p", "", el("b", "", p.big.move + ". "), p.big.text), el("p", "dim", f.petIn > 0 ? `${next.move} in ${plural(f.petIn, "turn")}.` : "")); };

/* ---------- a card that explains what you point at or hold ---------- */
let holdT = 0, heldAt = 0;
function tip(at, make) { const t = $("tip"); t.replaceChildren(make()); t.hidden = false; const r = at.getBoundingClientRect(), w = t.offsetWidth, h = t.offsetHeight; t.style.left = Math.max(10, Math.min(innerWidth - w - 10, r.left + r.width / 2 - w / 2)) + "px"; t.style.top = (r.top > h + 14 ? r.top - h - 10 : Math.min(innerHeight - h - 8, r.bottom + 10)) + "px"; }
const untip = () => { clearTimeout(holdT); $("tip").hidden = true; };
function hold(e, make, tap = false) {
  e.addEventListener("pointerenter", ev => { if (ev.pointerType === "mouse") { clearTimeout(holdT); holdT = setTimeout(() => tip(e, make), 280); } }); e.addEventListener("pointerleave", untip);
  e.addEventListener("pointerdown", ev => { if (ev.pointerType !== "mouse") { clearTimeout(holdT); holdT = setTimeout(() => { heldAt = performance.now(); tip(e, make); }, tap ? 0 : 380); } }); for (const k of ["pointerup", "pointercancel"]) e.addEventListener(k, ev => { if (ev.pointerType !== "mouse" && !tap) untip(); }); e.addEventListener("contextmenu", ev => ev.preventDefault());
}
addEventListener("pointerdown", e => { if (!e.target.closest?.(".tag,.mv,.nm")) untip(); });

/* ---------- moves ---------- */
const as = (f, id) => { const m = f?.moves.find(k => k.id === id); return tech(id, m?.form, m?.awake); }; // the technique the way this fighter performs it
const canUse = (f, id) => !whyNot(f, id);
function whyNot(f, id) { if (f.pouch && id in f.pouch && f.pouch[id] < 1) return "Used up in this fight."; const cd = f.cooldowns[id], t = as(f, id); if (cd > 0) return `Ready in ${plural(cd, "turn")}.`; if (f.status.seal && t.cost >= 40) return "Sealed: nothing that costs 40 energy or more."; if (f.status.root && t.melee) return "Rooted: you can't run in."; const cost = costOf(f, t); return f.energy < cost ? `Needs ${cost} energy.` : ""; }
const things = () => Object.keys(you()?.pouch || {}).map(id => ({ id, rank: 1, thing: true }));
const plainMoves = () => { const s = (you()?.moves || []).find(m => m.id === "strike"); return [...(s ? [{ ...s, word: "Attack" }] : []), { id: FOCUS, rank: 1 }, { id: WAIT, rank: 1, word: "Skip" }, ...things()]; };
const myMoves = () => [...(you()?.moves || []).filter(m => m.id !== "strike"), ...plainMoves()];
function moveTip(m) {
  const t = tech(m.id, m.form, m.awake), f = Engine.bySide(target), y = you(), ul = el("ul", "facts"), box = el("div", "guide"); for (const [k, text] of facts(t, m.rank)) ul.append(el("li", k === "dmg" ? "dmg-f" : k, text));
  box.append(el("div", "", el("h3", "", formName(t, m.form) + (m.rank > 1 ? " " + roman(m.rank) : "")), el("span", "dim", [ELEMENT[t.element], energyText(t), waitText(t)].filter(Boolean).join(", "))), ul); if (!ul.children.length) ul.remove();
  const now = forecast(y, f, t, m.rank); if (now && f.hp > 0) box.append(el("p", "now", "Right now ", el("b", "", now[0] === now[1] ? String(now[0]) : `${now[0]} to ${now[1]}`), ` damage to ${f.name}`)); const c = f && comboFor(t, f.status), k = f && t.hits ? edge(t.element, f.stance) : 0; if (c) box.append(el("p", "", el("b", "", c + ". "), COMBO_TEXT[c])); if (k) box.append(el("p", "", k > 0 ? `${ELEMENT[t.element]} beats ${f.name}'s ${ELEMENT[f.stance].toLowerCase()} nature.` : `${f.name}'s ${ELEMENT[f.stance].toLowerCase()} nature resists this.`)); if (y && t.hits && stale(y, t) < 1) box.append(el("p", "lock", `${f?.name || "They"} has just seen this: ${Math.round(100 - stale(y, t) * 100)}% less damage. Do something else in between.`)); if (y && t.heal && y.healed) box.append(el("p", "lock", `You were healed ${y.healed === 1 ? "once" : y.healed + " times"} already, so this gives ${Math.round(100 - appetite(y) * 100)}% less.`)); if (m.thing) box.append(el("p", "dim", "From your pouch. Once a fight, and it takes your turn.")); const why = y && whyNot(y, m.id); if (why) box.append(el("p", "lock", why)); return box;
}
const energyWord = (f, t) => (t.id === WAIT ? "Next sooner" : f?.pouch && t.id in f.pouch && !t.gain ? "Once" : energyText(t));
function buildMoves() {
  const y0 = you();
  const ms = myMoves(), jutsu = ms.length - plainMoves().length; $("moves").style.setProperty("--n", Math.max(4, jutsu)); const made = ms.map((m, i) => { const t = tech(m.id, m.form, m.awake), b = btn("mv", null, () => { if (performance.now() - heldAt < 700) return; choose(m.id); }), g = el("span", "glyph", GLYPH[t.element]); b.dataset.id = m.id; b.dataset.e = t.element; b.append(img(`img/t/${m.id === WAIT ? "smoke" : m.id}.webp`), g, el("span", "key", String(i + 1)), el("b", "", formName(t, m.form) + (m.rank > 1 ? " " + roman(m.rank) : "")), el("span", "en", energyWord(y0, t)), el("span", "hint"), el("span", "cd")); b.firstChild.loading = "eager"; const w = b; hold(w, () => moveTip(m)); b.classList.toggle("plain", i >= jutsu); if (m.word) b.querySelector(":scope > b").textContent = m.word; return b; });
  $("moves").replaceChildren(...made.slice(0, jutsu)); $("basics").replaceChildren(...made.slice(jutsu)); if (S.fight.ally) $("basics").append(allyBtn(S.fight.ally));
  renderMoves(); requestAnimationFrame(layout);
}
function renderMoves() {
  const y = you(); if (!y) return; const f = Engine.bySide(target); $("moves").classList.toggle("off", !open);
  $("basics").classList.toggle("off", !open); for (const b of [...$("moves").children, ...$("basics").children]) { if (b.id === "callAlly") { b.disabled = S.fight.ally?.used ?? true; continue; } const t = as(y, b.dataset.id), why = whyNot(y, t.id), h = b.querySelector(".hint"), c = f && comboFor(t, f.status), k = f && t.hits ? edge(t.element, f.stance) : 0; b.disabled = !!why; b.setAttribute("aria-disabled", !open || !!why); b.querySelector(".cd").textContent = y.cooldowns[t.id] > 0 ? y.cooldowns[t.id] : ""; const seen = t.hits && stale(y, t) < 1; h.textContent = seen ? "Seen" : c || (k > 0 ? "Strong" : k < 0 ? "Weak" : ""); h.hidden = !h.textContent; h.className = "hint" + (seen || !c && k < 0 ? " weak" : ""); const en = b.querySelector(".en"), cost = costOf(y, t); en.textContent = cost > t.cost ? `${cost} energy` : energyWord(y, t); en.classList.toggle("up", cost > t.cost); }
}
export function layout() { if (!inBattle()) return; if (!$("endcard").hidden) { /* the winner stands beside the card, never behind it */ const c = $("endcard").firstElementChild, tall = innerHeight > innerWidth; Engine.setInset(tall ? { bottom: c.offsetHeight + 12, hold: true } : { right: c.offsetWidth + innerWidth * .06, hold: true }); return; } const d = $("deck").offsetHeight, h = document.querySelector(".hud").offsetHeight; document.documentElement.style.setProperty("--deck", d + "px"); const tall = innerHeight > innerWidth; Engine.setInset({ top: tall ? h : h * .5, bottom: tall ? d + ($("coach").hidden ? 0 : $("coach").offsetHeight) : d * .72 }); }
addEventListener("resize", () => requestAnimationFrame(layout));
function closeTurn() { open = false; if (!$("coach").hidden) { coach.hush(); layout(); } Engine.setSelectable(null); Engine.setTarget(null); untip(); if (S.fight) updateHud(); }
// The hardest thing an opponent could do next, when it would really hurt
function threat(F) {
  const y = you(); let worst = null; if (!y) return "";
  for (const f of F) { if (f.status.stun || f.status.freeze || f.status.sleep) continue; for (const m of f.moves) { const t = tech(m.id, m.form, m.awake); if (!t.hits || (f.cooldowns[m.id] || 0) > 1 || f.energy + 8 < costOf(f, t) || f.status.seal && t.cost >= 40) continue; const d = forecast({ ...f, last: f.last, status: { ...f.status } }, { ...y, status: { ...y.status, guard: 0, poised: 0 } }, t, m.rank); if (d && (!worst || d[1] > worst.d)) worst = { f, t, d: d[1] }; } }
  if (!worst) return ""; if (worst.d >= y.hp) return `Careful: ${worst.f.name}'s ${worst.t.name} could finish you, up to ${worst.d} damage.`;
  return worst.d >= y.maxHp * .28 ? `${worst.f.name} is ready for ${worst.t.name}, up to ${worst.d} damage.` : "";
}
// Who acts next, worked out the way the server lets the gauges run
function order() {
  const box = $("order"), F = Engine.fighters.filter(f => f.hp > 0 && !f.guest), me = you(); if (!me || F.length < 2 || S.fight.over) { box.replaceChildren(); box.dataset.sig = ""; return; }
  const g = F.map(f => f.gauge || 0), now = open ? F.indexOf(me) : F.reduce((b, f, i) => ((f.gauge || 0) < g[b] ? i : b), 0), out = [now]; g[now] = 0; let last = now;
  while (out.length < 6) { let n = -1, best = 1e9; for (let k = 1; k <= F.length; k++) { const i = (last + k) % F.length, t = (1000 - g[i]) / (F[i].speed || 1); if (t < best - 1e-6) { best = t; n = i; } } F.forEach((f, i) => { g[i] = Math.min(1000, g[i] + best * (f.speed || 1)); }); g[n] = 0; last = n; out.push(n); }
  const sig = out.map(i => F[i].side).join(); if (box.dataset.sig === sig) return; box.dataset.sig = sig;
  box.replaceChildren(...out.map((i, k) => { const f = F[i], li = el("li", (f.team === me.team ? "ours" : "theirs") + (k ? "" : " now"), f === me ? "You" : [...f.name][0]); li.title = k ? `${f.name}, in ${k}` : `${f.name}'s turn`; return li; }));
}
function ask() {
  const F = foes(), c = F.find(f => f.status.charging); if (c) return say(`${c.name}'s storm lands next turn. Break it, guard, or finish the fight.`, "warn");
  const who = f => (F.length > 1 ? f.name : "Your opponent"), held = F.find(f => f.status.stun || f.status.freeze || f.status.sleep); if (held) return say(`${who(held)} ${held.status.sleep ? "is asleep" : held.status.freeze ? "is frozen" : "is stunned"} and loses the next turn. ${held.status.sleep ? "A hit wakes them up." : "Use it."}`, "you");
  const w = threat(F); if (w) return say(w, "warn");
  const shut = F.find(f => f.status.seal && f.moves.some(m => tech(m.id, m.form, m.awake).cost >= 40)); if (shut) return say(`${who(shut)} is sealed: no big techniques for ${plural(shut.status.seal, "turn")}.`, "you");
  say(F.length > 1 ? `Your turn, against ${Engine.bySide(target).name}` : "Your turn", "you");
}
function openTurn() {
  if (!S.fight || S.fight.over) return; open = true; const F = foes(); if (!F.some(f => f.side === target)) target = F[0] && F[0].side; Engine.setSelectable(F.length > 1 ? F.map(f => f.side) : null); Engine.setTarget(F.length > 1 ? target : null); updateHud();
  if (S.fight.kind === "duel") { Engine.sfx("turn"); navigator.vibrate?.(30); }
  if (S.fight.kind === "mission" && $("auto").checked) { const r = runScript(true); if (r.ok) { say(`Your script picks ${tech(r.id).name}.`); setTimeout(() => choose(r.id), 450); return; } $("auto").checked = false; }
  ask(); coach.turn(you(), id => myMoves().some(m => m.id === id) && canUse(you(), id), foes()[0]); if (!$("coach").hidden) layout();
}
async function choose(id) {
  const y = you(), f = S.fight; if (!open || busy || !y || (id ? !canUse(y, id) : !f.ally || f.ally.used)) return; busy = true; if (id) { const tally = f.tally ||= {}; tally[id] = (tally[id] || 0) + 1; } closeTurn(); Engine.sfx("click"); let again = false;
  try {
    if (f.kind === "duel") { await api("POST", "/api/arena/move", { move: id, target: target || "" }); return; }
    const d = await api("POST", `/api/battles/${f.id}/${id ? "turn" : "ally"}`, { move: id || undefined, at: f.moves }); if (!id) { f.ally = d.battle.state.ally; const b = $("callAlly"); if (b) b.querySelector(".en").textContent = "Has helped"; } f.moves = d.battle.state.moves; f.turns = d.battle.state.turn; track(f, d.events); await Engine.playEvents(d.events); if (f !== S.fight) return; $("turnNo").textContent = `Turn ${d.battle.state.turn}`;
    if (d.reward) finish(d.reward); else again = true;
  } catch (e) { if (f !== S.fight) return; if (f.kind === "mission" && (!e.status || e.status === 404 || e.status === 409)) { if (await catchUp(f, e)) return; } again = f.kind === "mission" || S.room?.duel?.active === f.you; if (again) { busy = false; openTurn(); again = false; } say(e.message, "err"); }
  finally { busy = false; if (again && f === S.fight) openTurn(); }
}

// Somebody who stands by: comes once, and the turn is still yours
function allyBtn(a) {
  const t = tech(a.move), b = btn("mv plain call", null, () => { if (performance.now() - heldAt < 700) return; choose(null); }); b.id = "callAlly"; b.append(img(`img/t/${a.move}.webp`), el("span", "key", "C"), el("b", "", a.name), el("span", "en", a.used ? "Has helped" : "Once, free")); b.firstChild.loading = "eager";
  hold(b, () => { const ul = el("ul", "facts"); for (const [k, text] of facts(t, 1)) if (k !== "dmg") ul.append(el("li", k, text)); return el("div", "guide", el("h3", "", `Call ${a.name}`), el("p", "", `Jumps in with ${t.name}, at 70% strength.`), ul, el("p", "dim", "Once a fight, and it doesn't take your turn. Use it when your opponent is open.")); }); return b;
}
// The answer to a move got lost, or the fight went on somewhere else: ask the server how it stands
async function catchUp(f, e) {
  for (let i = 0; i < 6; i++) {
    try {
      const d = await api("GET", "/api/battles/active"); if (f !== S.fight) return true; if (d.battle.id === f.id && d.battle.state.moves === f.moves) return false;
      await enterMission(d.battle); busy = false; openTurn(); return true;
    } catch (x) {
      if (f !== S.fight) return true; if (x.status === 404) { await enterHub("fight"); toast("The fight had already ended. Your rewards are in."); return true; } if (x.status) return false;
      if (i === 0) toast("The connection is gone. Trying again.", true); await pause(1500);
    }
  }
  return false;
}

/* ---------- the end ---------- */
// After a defeat: the one thing that would have helped most
function advice(f) {
  const y = you(), e = Engine.fighters.find(x => x.team !== y?.team), n = f.tally || {}; if (!y || !e) return "";
  const count = {}; for (const m of e.moves) { const k = tech(m.id, m.form, m.awake).element; if (NATURES.includes(k)) count[k] = (count[k] || 0) + 1; } const main = Object.keys(count).sort((a, b) => count[b] - count[a])[0];
  const lent = f.missionId?.startsWith("trial:"); if (main && !lent) { const by = NATURES[(NATURES.indexOf(main) + 4) % 5], have = y.moves.some(m => { const t = tech(m.id, m.form, m.awake); return t.hits && t.element === by; }); if (!have) return `${e.name} fights mostly with ${ELEMENT[main].toLowerCase()}. ${ELEMENT[by]} beats it, so a ${ELEMENT[by].toLowerCase()} technique would hit harder.`; }
  const pts = lent ? 0 : spare(); if (pts > 0) return `You have ${plural(pts, "training point")} left. Spend them in Training before you try again.`;
  if (!n.guard && y.moves.some(m => m.id === "guard")) return "You never guarded. A guard keeps 70% of a blow away, and your next attack hits 25% harder.";
  if (Object.keys(f.pouch0 || y.pouch || {}).some(id => y.pouch[id] > 0)) return "You still had something in your pouch. It can turn a close fight.";
  return "The same technique twice in a row is weaker. Mix them, and look for combos: soak a target, then strike with storm.";
}
function finish(r, error) {
  const f = S.fight; if (!f || f.over) return; f.over = true; closeTurn(); coach.done(!!r?.won); say(""); drawers(); const ul = $("endRewards"); ul.replaceChildren(); $("endcard").classList.toggle("lost", !(r && r.won)); $("endTitle").textContent = r ? (r.won ? "Victory" : "Defeat") : "Finished";
  const li = (k, v) => ul.append(el("li", "", el("span", "", k), typeof v === "string" ? el("b", "", v) : v));
  if (error) ul.append(el("li", "", error));
  else { if (r.grade) li("New grade", GRADES[r.grade]); if (r.ryo) li(r.firstClear ? `Reward, with ${r.bonus} for the first time` : "Reward", coin("ryo", r.ryo)); if (r.extra) li("Of that, as a member", coin("ryo", r.extra)); if (r.tokens) li("Tokens", coin("tokens", r.tokens)); if (r.gems) li("Gems", coin("gems", r.gems)); for (const v of r.vows || []) li("Vow kept", v); if (r.xp) li("Experience", `+${r.xp}`); if (r.ranked) li("Rating", (r.rating >= 0 ? "+" : "−") + Math.abs(r.rating)); if (r.rank) li("New rank", r.rank); if (r.trial) scored(r.trial, li); if (r.clan) { $("endTitle").textContent = "Well fought"; $("endcard").classList.remove("lost"); struck(r.clan, li); } if (r.levelTo > r.levelFrom) li("New level", String(r.levelTo)); for (const g of r.goals || []) li("Achievement", g); if (r.loot?.length) li("Found", loot(r.loot)); }
  const hint = r && !r.won && !error ? advice(f) : ""; $("endTip").textContent = hint; $("endTip").hidden = !hint;
  $("endAgain").textContent = f.kind === "duel" ? "Next duel" : f.missionId.startsWith("tower:") && r?.won ? "Next floor" : f.missionId.startsWith("exam:") ? "Next fight" : f.missionId.startsWith("trial:") ? "Try again" : "Fight again"; $("endAgain").hidden = f.kind === "duel" ? f.private : f.missionId.startsWith("contract:") ? !!r?.won : f.missionId.startsWith("clan:") || f.missionId.startsWith("exam:") && (!r?.won || !!r.grade); rematch(); $("endBack").textContent = f.first && r?.won ? "Choose your natures" : "Continue"; if (f.first && r?.won) $("endAgain").hidden = true; $("endShare").hidden = !r?.won || !!f.first || !!S.me.solo; $("endcard").hidden = false; layout(); $("endBack").focus({ preventScroll: true });
}
// Another one against the same people: it starts when everybody wants it, and it is only for honour
function rematch() {
  const b = $("endRematch"), f = S.fight, room = S.room, on = f?.kind === "duel" && f.over && room?.state === "over"; b.hidden = !on; if (!on) return;
  const others = room.seats.filter(x => x && x.side !== room.you && !x.left && (x.again || !x.bot || x.online)), mine = room.seats.find(x => x?.side === room.you), alone = !room.private && !others.length;
  b.hidden = alone; b.disabled = !!mine?.again; b.textContent = mine?.again ? "Waiting for the others" : others.some(x => x.again) ? "Accept rematch" : "Rematch"; if (others.some(x => x.again) && !mine?.again) { $("endTip").textContent = `${others.find(x => x.again).name} wants a rematch.`; $("endTip").hidden = false; }
}
$("endRematch").addEventListener("click", async e => { const b = e.currentTarget; b.disabled = true; try { await api("POST", "/api/arena/again"); } catch (x) { b.disabled = false; fail(x); } });
$("backBtn").addEventListener("click", async () => { try { await api("POST", "/api/arena/back"); $("backBtn").hidden = true; } catch (e) { fail(e); } });
$("endBack").addEventListener("click", async () => { try { const f = S.fight, first = f?.missionId === "lesson" && f.first; if (f?.kind === "duel" && S.room?.state !== "lobby") await leaveRoom(); const house = /^(trial|clan):/.exec(f?.missionId || ""); if (house) { await enterHub("ranking"); openRanking(house[1]); return; } await enterHub(S.room?.state === "lobby" ? "fight" : first ? "techniques" : f?.kind === "mission" && newcomer() ? "village" : "fight"); } catch (e) { fail(e); } });
// The card needs somebody to fight: a private room, open to whoever gets the link
async function challenge() { if (S.room?.state === "lobby" && S.room.private) return S.room.code; if (S.room) await leaveRoom(); S.room = (await api("POST", "/api/arena/enter", { mode: "1v1", private: true })).room; openStream(); return S.room.code; }
$("endShare").addEventListener("click", async () => {
  const f = S.fight, b = $("endShare"), E = Engine.fighters.filter(x => x.team !== you()?.team && x.side !== "ally"); if (!f || b.disabled || !E.length) return; b.disabled = true; f.foe = { name: E.map(x => x.name).join(" and "), title: f.kind === "mission" ? E[0].title : "", pic: f.kind === "mission" ? `img/e/${E[0].kind}.webp` : "" };
  try { await loadMe(); if (await shareCard(f, challenge) && f === S.fight) { $("endAgain").hidden = $("endRematch").hidden = true; $("endBack").textContent = "To your room"; } } catch (e) { fail(e); } finally { b.disabled = false; }
});
$("endAgain").addEventListener("click", async () => {
  const f = S.fight, b = $("endAgain"); if (!f || b.disabled) return; b.disabled = true; try { if (f.kind === "duel") { await leaveRoom(); await enterHub("fight"); await enterRoom({ mode: f.mode }); return; } await loadMe(); if (f.missionId.startsWith("exam:")) { const e = S.me.exams.find(x => x.stage > 0); if (!e) { await enterHub("fight"); return; } await startMission({ id: `exam:${e.id}:${e.stage}` }); return; } if (f.missionId.startsWith("trial:")) { await startMission({ id: f.missionId }); return; } const id = f.missionId.startsWith("tower:") ? S.me.tower.next.id : f.missionId, m = [...S.me.missions, ...S.me.hunts.list, S.me.tower.next, S.me.contract].find(x => x.id === id); await startMission(m); } catch (e) { fail(e); } finally { b.disabled = false; }
});
$("forfeitBtn").addEventListener("click", async e => {
  const f = S.fight, b = e.currentTarget; if (!f || f.over) return; if (!b.dataset.sure) { b.dataset.sure = 1; b.textContent = "Really give up?"; setTimeout(() => { delete b.dataset.sure; b.textContent = "Give up"; }, 2600); return; } delete b.dataset.sure; b.textContent = "Give up";
  try { if (f.kind === "duel") await leaveRoom(); else await api("POST", `/api/battles/${f.id}/forfeit`); } catch { /* it may have ended already */ } try { await enterHub("fight"); toast("You gave up. It counts as a loss."); } catch (x) { fail(x); }
});

/* ---------- missions, tower and hunts ---------- */
const PLACE = { lesson: "dusk", bandit: "day", acolyte: "dusk", kunoichi: "night", yuki: "day", varga: "storm", doku: "night", ikaru: "storm", onimaru: "dusk", kuro: "night" };
const placeOf = m => { const id = m.split(":"); return id[0] === "tower" ? ["dusk", "night", "storm", "day"][Math.floor((id[1] - 1) / 5) % 4] : id[0] === "exam" ? ["night", "day", "dusk", "storm"][(id[2] - 1) % 4] : id[0] === "contract" ? ["dusk", "night", "day", "storm"][(+id[1].slice(-2) + +id[2]) % 4] : id[0] === "trial" || id[0] === "clan" ? S.me.season?.[id[0]].place || "dusk" : S.me.missions.find(x => x.id === id[0])?.place || PLACE[id[1] || id[0]] || "dusk"; };
function enterFight(f, list, o) { S.fight = f; $("log").replaceChildren(); $("endcard").hidden = true; drawers(); open = false; coach.hush(); show("battle"); say("Get ready"); if (!f.first) Engine.preload(list.flatMap(x => (x.moves || []).map(m => m.id))); const p = Engine.setup(list, o); buildHud(); buildMoves(); layout(); return p; }
// Whoever has a slow connection waits in front of a painting, not in an empty arena
const curtain = async p => { const t = setTimeout(() => document.body.classList.add("door-wait"), 400); try { return await p; } finally { clearTimeout(t); document.body.classList.remove("door-wait"); } };
function enterMission(b) {
  const st = b.state, first = st.lesson > 0; if (first) coach.begin(); else coach.end(); target = "e"; $("autoBtn").hidden = false; $("clock").textContent = ""; $("turnNo").textContent = `Turn ${st.turn}`;
  Engine.expect(st.ally); return curtain(enterFight({ kind: "mission", you: "p", id: b.id, ally: st.ally, missionId: st.missionId, moves: st.moves, first, over: false }, [{ ...st.p, name: S.me.player.username, look: st.p.look || S.me.player.look }, st.e], { team: "p", theme: placeOf(st.missionId) }));
}
export async function startMission(m, b) {
  if (busy) return; if (S.room) { toast("You are waiting for a duel. Leave the room first.", true); return; } busy = true; if (b) b.disabled = true; let mineF = null, again = false;
  try {
    const d = await api("POST", "/api/battles", { mission: m.id }), ready = enterMission(d.battle); mineF = S.fight; await ready; log(`${d.battle.state.e.name}, ${d.battle.state.e.title}`, "t"); Engine.sfx("gong"); Engine.banner(d.battle.state.e.name, true); await pause(1300); await Engine.playEvents(d.events || []);
  } catch (e) { fail(e); if (b) b.disabled = false; mineF = null; if (!inBattle()) { await S.reload().catch(() => {}); if (!e.status && S.me?.activeBattle) again = true; } } finally { busy = false; }
  if (again) return resumeMission(); if (mineF && mineF === S.fight) openTurn();
}
export async function resumeMission() { try { const d = await api("GET", "/api/battles/active"); await enterMission(d.battle); openTurn(); } catch (e) { fail(e); await enterHub("fight"); } }

/* ---------- rooms and live duels ---------- */
function closeStream() { if (stream) { stream.abort(); stream = null; } }
// Asks for news of the room again and again; the server answers as soon as there is some. That works where an endless stream is held back.
export async function openStream() {
  closeStream(); const mine = stream = new AbortController(); let at = "", fails = 0;
  while (mine === stream) {
    let d; try { d = await api("GET", "/api/arena/news" + at, null, { signal: mine.signal }); fails = 0; }
    catch (e) { if (mine !== stream) return; if (e.status === 401) { stream = null; S.room = null; await enterHub("fight").catch(() => {}); fail(e); return; } if (++fails === 2) toast("The connection is gone. Trying again.", true); await pause(Math.min(4000, 400 * fails)); continue; }
    if (mine !== stream) return;
    if (!d.room) { stream = null; S.room = null; if (S.fight?.kind === "duel" && !S.fight.over) enterHub("fight").then(() => toast("The duel ended while you were away.", true)).catch(fail); else if (!inBattle()) render(); return; }
    at = `?room=${d.room}&since=${d.since}`; for (const m of d.news) onRoom(m).catch(fail);
  }
}
const filling = () => { S.fillAt = S.room?.fillIn ? performance.now() + S.room.fillIn : 0; };
export async function enterRoom(body) { if (S.room || busy) return; busy = true; try { S.room = (await api("POST", "/api/arena/enter", body)).room; filling(); select("fight"); openStream(); } catch (e) { fail(e); if (e.status === 409) { await S.reload().catch(() => {}); if (S.me?.inRoom) openStream(); } } finally { busy = false; } }
export async function leaveRoom() { closeStream(); S.room = null; try { await api("POST", "/api/arena/leave"); } catch (e) { if (e.status !== 409) throw e; } }
export const leaveLobby = async () => { try { await leaveRoom(); } catch (e) { fail(e); } render(); };
const placeFor = code => ["dusk", "night", "day", "storm"][[...code].reduce((s, c) => s + c.charCodeAt(0), 0) % 4];
async function enterDuel(room) {
  if (room.seats.find(s => s?.side === room.you)?.lent) coach.begin(true); else coach.end(); target = null; $("autoBtn").hidden = true; $("auto").checked = false; $("turnNo").textContent = `Turn ${room.duel.turn}`;
  await curtain(enterFight({ kind: "duel", you: room.you, code: room.code, over: false, mode: room.mode, private: room.private }, room.duel.fighters, { team: room.you[0], theme: placeFor(room.code) }));
}
async function onRoom(msg) {
  if (msg.type === "reward") { await Engine.flushed(); if (S.fight?.kind === "duel") finish(msg.reward, msg.error); return; }
  const was = S.room, room = S.room = msg.room, n = msg.type === "room" ? serial : ++serial; if (room.timeLeft) deadline = performance.now() + room.timeLeft; filling();
  if (room.state === "lobby") { if (!inBattle()) render(); else if (S.fight?.over && room.seats.every(Boolean)) { $("cardDialog").close(); await enterHub("fight"); } if (was && was.seats.filter(Boolean).length < room.seats.filter(Boolean).length) Engine.sfx("turn"); return; }
  $("backBtn").hidden = room.state !== "play" || !room.seats.find(x => x?.side === room.you)?.bot; if (msg.type === "room" && room.state === "over") rematch();
  const begins = msg.type === "start", joins = msg.type === "sync" && room.state === "play";
  if (begins || joins) { await enterDuel(room); if (begins) { Engine.sfx("gong"); Engine.banner(room.mode === "2v2" ? "Two on two" : "Duel"); await pause(1300); } }
  else if (msg.type === "sync") { await leaveRoom().catch(() => {}); if (!inBattle()) render(); return; }
  if (S.fight?.kind !== "duel" || msg.type === "room") return; closeTurn(); if (room.state === "over") say(""); const f = S.fight; track(f, msg.events); f.turns = room.duel.turn; await Engine.playEvents(msg.events || []);
  if (f !== S.fight || n !== serial || S.room?.state !== "play") return; $("turnNo").textContent = `Turn ${room.duel.turn}`; updateHud();
  if (room.duel.active === f.you) openTurn(); else { const a = Engine.bySide(room.duel.active), down = you()?.hp <= 0; say(a ? `${down ? "You are down, but your partner fights on. " : ""}${a.name} is choosing` : ""); }
}
setInterval(() => {
  const c = $("clock"), r = S.room, f = S.fight; if (!f || f.kind !== "duel" || f.over || r?.state !== "play") { if (c.textContent) c.textContent = ""; return; }
  const s = Math.max(0, Math.ceil((deadline - performance.now()) / 1000)), a = r.seats.find(x => x && x.side === r.duel.active); c.textContent = s <= 30 && a && !a.bot ? s : ""; c.className = s <= 8 ? "low" : "";
}, 200);

/* ---------- side drawers, keys ---------- */
function drawers(which) { for (const [b, d] of [["logBtn", "logDrawer"], ["autoBtn", "autoDrawer"]]) { const on = d === which && $(d).hidden; $(d).hidden = !on; $(b).setAttribute("aria-expanded", on); } $("log").scrollTop = 1e6; }
$("logBtn").addEventListener("click", () => drawers("logDrawer")); $("autoBtn").addEventListener("click", () => drawers("autoDrawer"));
document.addEventListener("keydown", e => {
  if (!S.fight || S.fight.over || !inBattle() || e.ctrlKey || e.metaKey || e.altKey || e.target.closest?.("textarea,input")) return; const m = myMoves()["123456789".indexOf(e.key)];
  if (e.key.toLowerCase() === "c" && S.fight.ally) { choose(null); return; } if (m) { choose(m.id); e.preventDefault(); } else if (e.key.toLowerCase() === "t" && open && foes().length > 1) { const F = foes(); setTarget(F[(F.findIndex(f => f.side === target) + 1) % F.length].side); e.preventDefault(); }
});

/* ---------- autoplay script for missions ---------- */
const SAMPLE = `// Runs at the start of each of your turns, in missions only.
// Return the id of a technique you have equipped, or "focus".
// me and foe have: hp, maxHp, energy, maxEnergy, nature and has("burn")
// me.can("fireball") is true when you can use it now.

if (foe.has("charging")) {
  if (me.can("shuriken")) return "shuriken"
  if (me.can("guard")) return "guard"
}
if (me.hp < me.maxHp * 0.4 && me.can("meditate")) return "meditate"
if (me.can("phoenix")) return "phoenix"
if (me.can("fireball") && !foe.has("burn")) return "fireball"
if (foe.has("burn") && me.can("windblade")) return "windblade"
if (me.can("shuriken") && me.energy > 40) return "shuriken"
return me.can("strike") ? "strike" : "focus"
`;
const KEY = "koda-script-4", store = { get: () => { try { return localStorage.getItem(KEY); } catch { return null; } }, set: v => { try { v == null ? localStorage.removeItem(KEY) : localStorage.setItem(KEY, v); } catch { /* storage blocked */ } } };
const src = $("strategy"), note = (t, bad) => { $("stratMsg").textContent = t; $("stratMsg").className = "dim" + (bad ? " error" : ""); }; src.value = store.get() || SAMPLE; src.addEventListener("input", () => store.set(src.value));
const view = f => ({ hp: f.hp, maxHp: f.maxHp, energy: f.energy, maxEnergy: f.maxEnergy || 100, nature: f.stance || "", has: id => f.status[id] > 0 });
function runScript(live) {
  const P = you(), E = Engine.bySide("e"), ids = myMoves().map(m => m.id);
  try {
    if (!P || !E) throw new Error("Start a mission to test the script."); const id = new Function("me", "foe", src.value)({ ...view(P), can: x => ids.includes(x) && canUse(P, x) }, view(E));
    if (!ids.includes(id)) throw new Error(`It returned ${JSON.stringify(id)}, which you haven't equipped. You have ${ids.join(", ")}.`); const why = whyNot(P, id); if (why) throw new Error(`It returned "${id}", but you can't use that now. ${why}`); note(`The script picks "${id}".`); return { ok: true, id };
  } catch (e) { note(e.message + (live ? "\nAutoplay is off. Fix the script and switch it on again." : ""), true); if (live && $("autoDrawer").hidden) drawers("autoDrawer"); return { ok: false }; }
}
$("testStrat").addEventListener("click", () => runScript(false)); $("resetStrat").addEventListener("click", () => { src.value = SAMPLE; store.set(null); note("Example restored."); });
$("auto").addEventListener("change", () => { if ($("auto").checked && open && !busy) { const r = runScript(true); if (r.ok) choose(r.id); else $("auto").checked = false; } });
