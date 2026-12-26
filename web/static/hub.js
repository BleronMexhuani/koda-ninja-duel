// The menus around the fighting: duels, missions, techniques, wardrobe, rewards and ranking.
import { $, el, btn, img, roman, num, plural, coin, price, api, toast, fail, show, phone, S, ELEMENT, GLYPH, NATURES, COMBO_TEXT, cond, tech, facts, energyText, waitText } from "./ui.js";
const Engine = window.KodaEngine, TABS = ["fight", "techniques", "wardrobe", "rewards", "ranking"];
const V = { tab: "fight", fight: "duels", school: "all", open: "", kind: "outfit", try: null, run: 0 }; // what is open right now
let on = {}; export const wire = h => { on = h; }; // battle and room actions, handed over by app.js

export async function loadMe() { S.me = await api("GET", "/api/me"); return S.me; }
export async function enterHub(tab) { S.fight = null; await loadMe(); V.try = null; V.open = ""; show("hub"); select(tab || V.tab); }
export async function refresh() { await loadMe(); render(); }
const inHub = () => document.body.dataset.view === "hub";

/* ---------- the ninja beside the menu ---------- */
export function layout() {
  if (!inHub()) return; const d = $("detail"), H = innerHeight, p = $("panel").getBoundingClientRect(), t = document.querySelector(".top").offsetHeight;
  if (phone()) Engine.setInset({ firm: true, top: t, bottom: H - p.top }); else { const low = innerHeight < 480; Engine.setInset({ firm: true, top: t, left: p.right, bottom: !d.hidden && !low ? H - d.getBoundingClientRect().top : 0 }); }
}
addEventListener("resize", () => requestAnimationFrame(layout));
export function stand(look = V.try || S.me.player.look, o = {}) { V.run++; layout(); return Engine.showcase(look, { theme: "dusk", zoom: 0, ...o }); }

/* ---------- frame ---------- */
export function select(tab) {
  if (!TABS.includes(tab)) tab = "fight"; const from = V.tab; V.tab = tab; V.open = ""; if (tab !== "wardrobe") V.try = null; $("panel").scrollTop = 0;
  if (location.hash !== "#" + tab) history.replaceState(null, "", "#" + tab);
  render(); stand(undefined, tab === "wardrobe" && from !== tab ? zoomFor() : {});
}
for (const b of document.querySelectorAll(".rail button")) b.addEventListener("click", () => { Engine.sfx("click"); select(b.dataset.tab); });
const claimable = g => !g.claimed && g.have >= g.need;
export function render() {
  const me = S.me; if (!me || !inHub()) return; const p = me.player;
  $("meLevel").textContent = p.level; $("meName").textContent = p.username; $("meRyo").textContent = num(p.ryo); $("meTokens").textContent = num(p.tokens); $("meXp").style.transform = `scaleX(${p.xpInto / p.xpNeed})`; $("meXp").parentNode.title = `${p.xpInto} of ${p.xpNeed} experience`;
  for (const b of document.querySelectorAll(".rail button")) { b.setAttribute("aria-selected", b.dataset.tab === V.tab); b.classList.toggle("news", b.dataset.tab === "rewards" && (!me.gift.taken || [...me.goals, ...me.daily].some(claimable))); }
  const top = $("panel").scrollTop; $("panel").replaceChildren(...{ fight: fightTab, techniques: techTab, wardrobe: wardrobeTab, rewards: rewardsTab, ranking: rankingTab }[V.tab]()); $("panel").scrollTop = top; renderDetail(); layout();
}
const segment = (items, cur, pick) => { const s = el("div", "seg"); s.setAttribute("role", "tablist"); for (const [id, name] of items) { const b = btn("", name, () => { Engine.sfx("click"); pick(id); }); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", id === cur); s.append(b); } return s; };
const stick = (...k) => el("div", "stick", ...k);
// Runs one purchase or claim, then shows the new state
async function deal(b, call, said, after) { b.disabled = true; try { const r = await call(); await loadMe(); after?.(r); render(); Engine.sfx("gong"); toast(said(r)); } catch (e) { fail(e); b.disabled = false; } }
const afford = t => (t.tokens ? S.me.player.tokens - t.tokens : S.me.player.ryo - t.price);
const shortBy = t => { const n = -afford(t); return n > 0 ? `You need ${num(n)} more ${t.tokens ? "tokens" : "ryo"}.` : ""; };

/* ---------- fight ---------- */
function fightTab() {
  const me = S.me, out = [];
  if (S.room && S.room.state === "lobby") return [lobby()];
  if (me.activeBattle) { const n = el("div", "note-bar", el("div", "grow", el("b", "", `You are still fighting ${me.activeBattle.enemy}.`))); n.append(btn("primary", "Resume", on.resume), btn("soft", "Give up", async e => deal(e.currentTarget, () => api("POST", `/api/battles/${me.activeBattle.id}/forfeit`), () => "You gave up that fight."))); out.push(n); }
  out.push(stick(segment([["duels", "Duels"], ["story", "Story"], ["tower", "Tower"], ["hunts", "Hunts"]], V.fight, id => { V.fight = id; $("panel").scrollTop = 0; render(); })));
  return out.concat({ duels, story: () => [el("div", "list", ...me.missions.map(mission))], tower, hunts }[V.fight]());
}
function duels() {
  const mode = (m, name, text, pic) => { const b = btn("mode", null, () => { Engine.sfx("click"); on.room({ mode: m }); }); b.append(img(pic), el("span", "", el("b", "", name), text)); b.disabled = !!S.me.activeBattle; return b; };
  const f = el("form", "join"), i = el("input"); i.placeholder = "Room code"; i.maxLength = 5; i.autocomplete = "off"; i.autocapitalize = "characters"; i.setAttribute("aria-label", "Room code"); const go = el("button", "soft", "Join"); f.append(i, go); f.addEventListener("submit", e => { e.preventDefault(); const code = i.value.trim().toUpperCase(); if (code) on.room({ code }); });
  const p = S.me.player;
  return [el("div", "modes", mode("1v1", "1 vs 1", "Against one other player", "img/t/bolt.webp"), mode("2v2", "2 vs 2", "You and a partner", "img/t/starfall.webp")),
    el("p", "dim", `Rating ${p.rating}, ${plural(p.duelWins, "win")} and ${plural(p.duelLosses, "loss", "losses")}. If nobody comes, the seats can be filled with bots.`),
    el("h2", "", "Play with friends"), el("div", "row", btn("soft", "Private 1 vs 1", () => on.room({ mode: "1v1", private: true })), btn("soft", "Private 2 vs 2", () => on.room({ mode: "2v2", private: true }))), f];
}
function mission(m) {
  const row = el("article", "foe-row" + (m.unlocked ? "" : " locked")), body = el("div"), act = el("div", "act"), info = el("span", "grow"), e = m.enemyInfo;
  body.append(el("h3", "", el("span", "rank " + m.rank, m.rank), m.name), el("p", "dim", m.brief), act);
  if (!m.unlocked) act.append(el("span", "lock", m.lockReason));
  else {
    info.append(coin("ryo", m.ryo + (m.clears || m.mode ? 0 : m.firstBonus))); if (m.tokens) info.append(coin("tokens", m.tokens)); info.append(el("span", "dim", `${e.name}, ${e.maxHp} health` + (m.bestTurns ? `, your best ${plural(m.bestTurns, "turn")}` : "")));
    const b = btn(m.clears ? "soft" : "primary", m.clears ? "Again" : "Fight", () => on.mission(m, b)); b.disabled = !!S.me.activeBattle || !!S.room || (m.mode === "hunt" && !S.me.hunts.left); act.append(info, b);
  }
  row.append(img(`img/e/${m.enemy}.webp`), body); return row;
}
function tower() {
  const t = S.me.tower, n = +t.next.id.split(":")[1], keeper = Math.ceil(n / 5) * 5, hp = t.hp || S.me.player.maxHp;
  return [el("div", "tower", el("div", "floor", String(n)), el("div", "", el("h3", "", n === keeper ? "A keeper guards this floor" : `Keeper on floor ${keeper}`), el("p", "dim", `You enter with ${Math.min(hp, S.me.player.maxHp)} of ${S.me.player.maxHp} health. Your highest floor is ${t.best}.`))), mission(t.next),
    el("p", "dim", "The tower never ends, and each floor is harder. Your wounds come with you. Every fifth floor has a keeper who pays tokens the first time. If you fall, you start again below the last keeper you beat.")];
}
function hunts() { const h = S.me.hunts; return [el("p", "dim", h.left ? `You can hunt ${plural(h.left, "more time", "more times")} today. Hunted opponents have a new strength and pay tokens.` : "No hunts left today. They return tomorrow."), el("div", "list", ...h.list.map(mission))]; }
function lobby() {
  const room = S.room, box = el("div", "list"), two = room.mode === "2v2", sides = two ? ["a1", "b1", "a2", "b2"] : ["a1", "b1"], free = room.seats.filter(s => !s).length;
  box.append(el("h2", "", room.private ? `Private ${two ? "2 vs 2" : "1 vs 1"}` : free ? "Looking for players" : "Everyone is here"));
  if (room.private) { const c = btn("code", room.code, async () => { try { await navigator.clipboard.writeText(room.code); toast("Code copied."); } catch { toast(`The code is ${room.code}.`); } }); c.title = "Copy the code"; box.append(el("div", "row", c, el("span", "dim", "Send this code to your friends."))); }
  const seats = el("div", "seats", el("h4", "", "Team one"), el("h4", "", "Team two"));
  sides.forEach((side, i) => { const s = room.seats[i]; if (!s) { const b = btn("seat free", two ? "Free, sit here" : "Waiting for a player", async () => { try { await api("POST", "/api/arena/switch", { side }); } catch (e) { fail(e); } }); b.disabled = !two; seats.append(b); return; } seats.append(el("div", "seat" + (s.side === room.you ? " you" : ""), el("b", "", s.name), el("span", "dim", `Level ${s.level}, rating ${s.rating}`))); });
  const start = btn("primary big", free ? "Start with bots" : "Start the duel", async () => { try { await api("POST", "/api/arena/start"); } catch (e) { fail(e); } }); start.hidden = !room.host;
  box.append(seats, el("p", "dim", free ? "Duels with bots don't change your rating and pay less." : room.host ? "" : "Waiting for the host to start."), el("div", "row", start, btn("soft big", "Leave", on.leave))); return box;
}

/* ---------- techniques ---------- */
const mine = () => S.me.techniques.filter(t => t.slot != null).sort((a, b) => a.slot - b.slot);
function techTab() {
  const me = S.me, eq = mine(), slots = el("div", "slots");
  for (let i = 0; i < me.maxSlots; i++) { const t = eq[i], b = btn("slot" + (t && t.id === V.open ? " on" : ""), null, () => open(t.id)); if (t) { b.append(img(`img/t/${t.id}.webp`)); b.title = t.name; b.setAttribute("aria-label", t.name); } else b.disabled = true; slots.append(b); }
  const list = me.techniques.filter(t => V.school === "all" || (V.school === "mine" ? t.owned : t.school === V.school)).sort((a, b) => b.owned - a.owned || a.locked - b.locked || (a.tokens || 0) - (b.tokens || 0) || a.price - b.price);
  return [stick(el("div", "row", el("h2", "grow", "Techniques"), btn("soft", "How fighting works", () => open("?"))), slots, segment([["all", "All"], ["mine", "Yours"], ["body", "Body"], ["nature", "Nature"], ["illusion", "Genjutsu"], ["support", "Support"]], V.school, id => { V.school = id; $("panel").scrollTop = 0; render(); })),
    el("p", "dim", `You take up to ${me.maxSlots} techniques into a fight. Tap one to see it performed.`), el("div", "grid", ...list.map(card))];
}
function card(t) {
  const b = btn("tcard" + (t.id === V.open ? " on" : "") + (t.locked && !t.owned ? " locked" : ""), null, () => open(t.id)); b.dataset.e = t.element; const g = el("span", "glyph", GLYPH[t.element]); g.title = ELEMENT[t.element];
  b.append(img(`img/t/${t.id}.webp`), g, el("span", "t", el("h3", "", t.name), el("span", "f", el("span", "", energyText(t)), t.owned ? el("span", "own", t.slot != null ? "Equipped" : `Rank ${roman(t.rank)}`) : t.locked ? el("span", "lock", "Locked") : price(t)))); return b;
}
function open(id) { V.open = id; Engine.sfx("click"); render(); $("detail").scrollTop = 0; if (id !== "?") preview(id); }
function closeDetail() { V.open = ""; render(); stand(); }
function renderDetail() {
  const d = $("detail"); d.hidden = !V.open || V.tab !== "techniques"; if (d.hidden) { d.replaceChildren(); return; }
  const x = btn("close", "×", closeDetail); x.setAttribute("aria-label", "Close"); if (V.open === "?") { d.replaceChildren(el("header", "", el("div", "", el("h2", "", "How fighting works")), x), guide()); return; }
  const t = S.me.techniques.find(k => k.id === V.open), g = el("span", "glyph", GLYPH[t.element]), act = el("div", "row"), ul = el("ul", "facts"); d.dataset.e = t.element;
  for (const [k, text, more] of facts(t, t.rank || 1)) ul.append(el("li", k === "dmg" ? "dmg-f" : k, text, more ? el("small", "", more) : null));
  if (!t.owned) { if (t.locked) act.append(el("span", "lock grow", t.lockReason), price(t)); else { const b = btn("primary", "Buy", () => deal(b, () => api("POST", "/api/shop/buy", { technique: t.id }), () => `You learned ${t.name}.`)); b.append(price(t)); b.disabled = afford(t) < 0; act.append(b); if (b.disabled) act.append(el("span", "dim grow", shortBy(t))); } }
  else {
    const eq = mine().map(k => k.id), has = eq.includes(t.id), b = btn(has ? "soft" : "primary", has ? "Take off" : "Equip", () => deal(b, () => api("PUT", "/api/loadout", { slots: has ? eq.filter(k => k !== t.id) : [...eq, t.id] }), () => (S.room ? "Saved. It counts from your next room." : has ? `${t.name} stays home.` : `${t.name} is equipped.`))); b.disabled = has ? eq.length < 2 : eq.length >= S.me.maxSlots; act.append(b);
    if (t.upgradeCost) { const u = btn("soft", `Rank ${roman(t.rank + 1)}`, () => deal(u, () => api("POST", `/api/techniques/${t.id}/upgrade`), r => `${t.name} is now rank ${roman(r.rank)}.`)); u.append(coin("ryo", t.upgradeCost)); u.title = "Each rank adds 12% to damage and healing"; u.disabled = S.me.player.ryo < t.upgradeCost; act.append(u); }
    if (!has && b.disabled) act.append(el("span", "dim grow", "All 8 slots are full. Take one off first."));
  }
  act.append(btn("soft", "Show again", () => preview(t.id)));
  d.replaceChildren(el("header", "", g, el("div", "", el("h2", "", t.name), el("span", "dim", [ELEMENT[t.element], energyText(t), waitText(t), t.owned ? `rank ${roman(t.rank)}` : ""].filter(Boolean).join(", "))), x), act, el("p", "", t.desc), ul);
}
function guide() {
  const g = el("div", "guide"), w = el("div", "wheel"); NATURES.forEach((n, i) => { const s = el("span", "glyph", GLYPH[n]); s.dataset.e = n; w.append(s, el("b", "", ELEMENT[n]), i < 4 ? "beats" : "beats fire"); });
  const list = o => { const dl = el("dl"); for (const [k, v] of o) dl.append(el("dt", "", k), el("dd", "", v)); return dl; }, c = Object.values(S.me.conditions);
  g.append(el("p", "", "You take turns. Every technique costs or gives energy, and strong ones need a few turns of rest."), el("h3", "", "Nature"), w, el("p", "dim", "A fighter takes on the nature of the last technique they used. The badge next to their name shows it. Attack with the nature that beats it to hit harder."),
    el("h3", "", "Combinations"), list([["Shatter", "Steel or earth on a frozen target. " + COMBO_TEXT.Shatter], ["Conduct", "Storm on a soaked target. " + COMBO_TEXT.Conduct], ["Blast", "Fire on a poisoned target. " + COMBO_TEXT.Blast], ["Wildfire", "Wind on a burning target. " + COMBO_TEXT.Wildfire], ["Steam", "Water on a burning target. " + COMBO_TEXT.Steam]]),
    el("h3", "", "What can happen to an opponent"), list(c.filter(k => !k.good).map(k => [k.name, k.text])), el("h3", "", "What can protect you"), list(c.filter(k => k.good && k.name !== cond("charging").name).map(k => [k.name, k.text]))); return g;
}

// Performs a technique against a sparring partner. Nothing is sent to the server.
const PARTNER = { face: "worn", hair: "topknot", outfit: "rogue", weapon: "katana", skin: "honey", hairC: "#1c1512", eyes: "#4a3421", a: "#3d4a5c", b: "#2a3038", t: "#9aa7b5" };
const NIGHT = ["void", "illusion", "water"];
export function sample(t, look) {
  const base = { maxHp: 170, energy: 100, cooldowns: {}, status: {} }, hits = [], n = Math.max(1, t.hits || 1), fx = (t.effects || []);
  if (t.attack) for (let i = 0; i < n; i++) hits.push({ target: "e", amount: t.lo ? Math.round((t.lo + t.hi) / 2) : 0, effects: i === n - 1 ? fx.filter(e => !e.self).map(e => ({ id: e.id, turns: Math.max(1, e.turns) })) : [] });
  return { list: [{ ...base, side: "p", name: "", look, hp: 110, moves: [{ id: t.id, rank: 1 }] }, { ...base, side: "e", name: "Partner", look: PARTNER, hp: 170, moves: [] }], theme: NIGHT.includes(t.element) ? "night" : t.element === "storm" ? "storm" : t.element === "wind" || t.element === "earth" || t.element === "steel" ? "day" : "dusk",
    ev: { kind: "move", actor: "p", target: "e", move: t.id, gain: t.gain, blood: t.blood, hits, heals: t.heal ? [{ target: "p", amount: t.heal }] : [], buffs: fx.filter(e => e.self).map(e => ({ target: "p", id: e.id, turns: Math.max(1, e.turns) })), cleansed: t.cleanse ? ["p"] : [] } };
}
async function preview(id) {
  const run = ++V.run, t = tech(id), s = sample(t, S.me.player.look); layout(); if (["void", "illusion"].includes(t.element)) Engine.preload();
  await Engine.setup(s.list, { theme: s.theme }); layout(); await new Promise(r => setTimeout(r, 450)); if (run !== V.run || !inHub()) return;
  await Engine.playEvents([s.ev]); await new Promise(r => setTimeout(r, 1500)); if (run === V.run && inHub() && V.open === id) preview(id); // keeps showing it while the card is open
}

/* ---------- wardrobe ---------- */
const KINDS = [["outfit", "Clothes"], ["hair", "Hair"], ["face", "Face"], ["gear", "Head"], ["back", "Back"], ["weapon", "Weapon"], ["colours", "Colours"]];
const SKIN = { ivory: "#f3cdb0", sand: "#e2ae86", honey: "#c98d60", bronze: "#9c6440", umber: "#6b4029", ash: "#c3b7b4" };
const PAINT = { hairC: ["Hair", "#2a1c16", "#0f0f14", "#6a3a1c", "#a8451f", "#d9b56a", "#d8dde6", "#7d1c2c", "#2f4a86", "#3d6b57", "#7a4b9a"], eyes: ["Eyes", "#7a4a1e", "#3a2a1c", "#3f8f88", "#4d6b8c", "#6fb7dd", "#6d8a3a", "#c0161a", "#8a5fd0", "#ffd25e"],
  a: ["Main cloth", "#8f3526", "#1f4a4a", "#2d4a78", "#3b2c5c", "#17161b", "#b9c9da", "#d9d2bf", "#5c6b2e", "#c46a1c", "#7a2a4c"], b: ["Second cloth", "#2a3247", "#1b1c24", "#3a3f34", "#6e1214", "#3c5878", "#2f6a62", "#5a4632", "#8f97a3", "#e6e2d8"], t: ["Trim", "#b98d4c", "#d6a53e", "#cfd8c8", "#eef3f8", "#8f8a80", "#c8263a", "#4fa3a0", "#101218"] };
const zoomFor = () => ({ zoom: ["hair", "face", "gear"].includes(V.kind) ? .8 : 0 });
const itemOf = (kind, part) => S.me.wardrobe.find(i => i.kind === kind && i.part === part);
const owns = look => ["face", "hair", "outfit", "gear", "back", "weapon"].every(k => !look[k] || itemOf(k, look[k])?.owned);
let saving = 0;
function wear(change) {
  const look = V.try = { ...S.me.player.look, ...V.try, ...change }; for (const k of ["gear", "back"]) if (!look[k]) delete look[k]; render(); stand(look, zoomFor());
  if (!owns(look)) return; clearTimeout(saving); saving = setTimeout(async () => { try { await api("PUT", "/api/look", look); S.me.player.look = look; if (V.try === look) V.try = null; } catch (e) { fail(e); } }, 350);
}
function wardrobeTab() {
  const look = V.try || S.me.player.look, fresh = V.try ? S.me.wardrobe.filter(i => look[i.kind] === i.part && !i.owned) : [];
  const head = stick(el("h2", "", "Wardrobe"), segment(KINDS, V.kind, id => { V.kind = id; $("panel").scrollTop = 0; render(); Engine.frameShow({ shift: 0, ...zoomFor() }); }));
  for (const i of fresh) { const bar = el("div", "note-bar", el("div", "grow", el("b", "", i.name), el("div", "dim", i.lockReason || shortBy(i) || "You are trying it on."))); if (!i.lockReason) { const b = btn("primary", "Buy", () => deal(b, () => api("POST", `/api/wardrobe/${i.id}/buy`), () => `${i.name} is yours.`, () => { const l = V.try; if (l && owns(l)) wear({}); })); b.append(price(i)); b.disabled = afford(i) < 0; bar.append(b); } bar.append(btn("soft", "Put back", () => wear({ [i.kind]: S.me.player.look[i.kind] || "" }))); head.append(bar); }
  if (V.kind === "colours") return [head, colours(look)];
  const tiles = S.me.wardrobe.filter(i => i.kind === V.kind).map(i => { const b = btn("piece" + (look[i.kind] === i.part ? " on" : "") + (i.owned ? " owned" : ""), null, () => { Engine.sfx("click"); wear({ [i.kind]: i.part }); }); b.append(img(`img/w/${i.kind}-${i.part}.webp`), el("span", "t", i.name, i.owned ? null : i.lockReason ? el("small", "", i.lockReason) : price(i))); return b; });
  if (V.kind === "gear" || V.kind === "back") { const b = btn("piece owned" + (look[V.kind] ? "" : " on"), null, () => wear({ [V.kind]: "" })); b.append(el("span", "none", "None"), el("span", "t", "Nothing")); tiles.unshift(b); }
  const w = V.kind === "weapon" && itemOf("weapon", look.weapon), note = { weapon: w ? `${w.name}: ${w.text}` : "", outfit: "Clothes change how you look, not how strong you are." }[V.kind];
  return [head, note ? el("p", "dim", note) : "", el("div", "pieces", ...tiles)].filter(Boolean);
}
function colours(look) {
  const box = el("div", "colours"), sw = (c, on, fn, name) => { const b = btn(on ? "on" : "", null, fn); b.style.setProperty("--c", c); b.setAttribute("aria-label", name); b.title = name; return b; };
  box.append(el("b", "", "Skin"), el("div", "sw", ...Object.entries(SKIN).map(([k, c]) => sw(c, look.skin === k, () => wear({ skin: k }), k))));
  for (const [k, [name, ...cs]] of Object.entries(PAINT)) { const own = el("label", cs.includes(look[k]) ? "" : "on"), i = el("input"); i.type = "color"; i.value = look[k]; i.setAttribute("aria-label", `${name}, any colour`); own.title = "Any colour"; i.addEventListener("change", () => wear({ [k]: i.value.toLowerCase() })); own.append(i); box.append(el("b", "", name), el("div", "sw", ...cs.map(c => sw(c, look[k] === c, () => wear({ [k]: c }), `${name} ${c}`)), own)); }
  return box;
}

/* ---------- rewards ---------- */
const pay = g => { const p = el("span", "pay"); if (g.ryo) p.append(coin("ryo", g.ryo)); if (g.tokens) p.append(coin("tokens", g.tokens)); return p; };
const got = r => "You received " + [r.ryo ? `${num(r.ryo)} ryo` : "", r.tokens ? plural(r.tokens, "token") : ""].filter(Boolean).join(" and ") + ".";
function goal(g, kind) {
  const c = el("article", "goal" + (g.claimed ? " done" : "")), b = el("span", "bar"), i = el("i"); i.style.transform = `scaleX(${g.have / g.need})`; b.append(i); const take = btn("gold", "Collect", () => deal(take, () => api("POST", "/api/claim", { kind, id: g.id }), got));
  c.append(el("div", "", el("h3", "", g.name), el("span", "dim", g.text)), claimable(g) ? take : g.claimed ? el("span", "dim", "Collected") : pay(g), b); b.title = `${num(g.have)} of ${num(g.need)}`; b.setAttribute("aria-label", b.title); if (g.claimed) b.remove(); return c;
}
function rewardsTab() {
  const me = S.me, g = me.gift, gift = el("div", "gift", el("div", "grow", el("h3", "", `Day ${g.day} in a row`), el("span", "dim", g.taken ? "Come back tomorrow for the next one." : "Your gift for today. The seventh day pays the most.")), g.taken ? el("span", "dim", "Collected") : pay(g));
  if (!g.taken) { const b = btn("gold", "Collect", () => deal(b, () => api("POST", "/api/claim", { kind: "gift", id: "" }), got)); gift.append(b); }
  const order = x => (claimable(x) ? 0 : x.claimed ? 2 : 1), by = (a, b) => order(a) - order(b), n = me.goals.filter(x => x.claimed).length;
  return [el("h2", "", "Rewards"), gift, el("h3", "", "Today"), el("div", "list", ...[...me.daily].sort(by).map(x => goal(x, "daily"))), el("h3", "", `Achievements, ${n} of ${me.goals.length}`), el("div", "list", ...[...me.goals].sort(by).map(x => goal(x, "goal")))];
}

/* ---------- ranking ---------- */
function rankingTab() {
  const t = el("table"), h = el("tr"); for (const x of ["", "Ninja", "Rating", "Duels won", "Tower", "Level"]) h.append(el("th", "", x)); const body = el("tbody"); t.append(el("thead", "", h), body);
  api("GET", "/api/leaderboard").then(d => body.replaceChildren(...d.rows.map((r, i) => { const tr = el("tr", r.username === d.you ? "you" : ""); for (const x of [i + 1, r.username, r.rating, r.duelWins, r.floor, r.level]) tr.append(el("td", "", String(x))); return tr; }))).catch(fail); return [el("h2", "", "Ranking"), t];
}
