// The menus around the fighting: duels, missions, techniques, wardrobe, rewards and ranking.
import { $, el, btn, img, roman, num, plural, coin, price, api, toast, fail, show, phone, S, ELEMENT, GLYPH, NATURES, COMBOS, COMBO_TEXT, STATE, plays, cond, tech, facts, energyText, waitText } from "./ui.js";
import { trainTab } from "./train.js";
const Engine = window.KodaEngine, TABS = ["fight", "techniques", "training", "wardrobe", "rewards", "ranking"];
const V = { tab: "fight", fight: "duels", school: "all", open: "", kind: "outfit", page: -1, try: null, run: 0 }; // what is open right now
let on = {}; export const wire = h => { on = h; }; // battle and room actions, handed over by app.js

export async function loadMe() { S.me = await api("GET", "/api/me"); return S.me; }
export async function enterHub(tab) { S.fight = null; await loadMe(); V.try = null; V.open = ""; show("hub"); select(tab || V.tab); }
export async function refresh() { await loadMe(); render(); }
const inHub = () => document.body.dataset.view === "hub";

/* ---------- the ninja beside the menu ---------- */
export function layout() {
  if (!inHub()) return; const d = $("detail"), H = innerHeight, p = $("panel").getBoundingClientRect(), t = document.querySelector(".top").offsetHeight;
  const y = $("tray"), buy = y.hidden ? 0 : y.offsetHeight + 8; if (phone()) Engine.setInset({ firm: true, top: t, bottom: H - p.top + buy }); else { const low = innerHeight < 480; Engine.setInset({ firm: true, top: t, left: p.right, bottom: !d.hidden && !low ? H - d.getBoundingClientRect().top : buy * .8 }); }
}
addEventListener("resize", () => requestAnimationFrame(() => { layout(); if (inHub() && V.tab === "wardrobe" && V.kind !== "colours") shelve(); }));
export function stand(look = V.try || S.me.player.look, o = {}) { V.run++; layout(); return Engine.showcase(look, { theme: "dusk", zoom: 0, ...o }); }

/* ---------- frame ---------- */
export function select(tab) {
  if (!TABS.includes(tab)) tab = "fight"; const from = V.tab; V.tab = tab; document.body.dataset.tab = tab; V.page = -1; V.open = ""; if (tab !== "wardrobe") V.try = null; $("panel").scrollTop = 0;
  if (location.hash !== "#" + tab) history.replaceState(null, "", "#" + tab);
  render(); stand(undefined, tab === "wardrobe" && from !== tab ? zoomFor() : {});
}
for (const b of document.querySelectorAll(".rail button")) b.addEventListener("click", () => { Engine.sfx("click"); select(b.dataset.tab); });
const spare = () => S.me.paths.points - Object.values(S.me.paths.split || {}).reduce((n, x) => n + x, 0);
const claimable = g => !g.claimed && g.have >= g.need;
export function render() {
  const me = S.me; if (!me || !inHub()) return; const p = me.player;
  $("meLevel").textContent = p.level; $("meName").textContent = p.username; $("meRyo").textContent = num(p.ryo); $("meTokens").textContent = num(p.tokens); $("meXp").style.transform = `scaleX(${p.xpInto / p.xpNeed})`; $("meXp").parentNode.title = `${p.xpInto} of ${p.xpNeed} experience`;
  for (const b of document.querySelectorAll(".rail button")) { b.setAttribute("aria-selected", b.dataset.tab === V.tab); b.classList.toggle("news", (b.dataset.tab === "rewards" && (!me.gift.taken || [...me.goals, ...me.daily].some(claimable))) || (b.dataset.tab === "training" && spare() > 0)); }
  const top = $("panel").scrollTop; $("panel").replaceChildren(...{ fight: fightTab, techniques: techTab, training: () => trainTab(render), wardrobe: wardrobeTab, rewards: rewardsTab, ranking: rankingTab }[V.tab]()); $("panel").scrollTop = top; if (V.tab === "wardrobe" && V.kind !== "colours") shelve(); renderDetail(); $("saveMe").hidden = !p.guest; const t = V.tab === "wardrobe" ? tray(V.try || p.look) : null; $("tray").hidden = !t; if (t) $("tray").replaceChildren(...t.childNodes); layout();
}
const segment = (items, cur, pick) => { const s = el("div", "seg"); s.setAttribute("role", "tablist"); for (const [id, name] of items) { const b = btn("", name, () => { Engine.sfx("click"); pick(id); }); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", id === cur); s.append(b); } return s; };
const stick = (...k) => el("div", "stick", ...k);
// Runs one purchase or claim, then shows the new state
async function deal(b, call, said, after) { b.disabled = true; try { const r = await call(); await loadMe(); after?.(r); render(); Engine.sfx("gong"); toast(said(r)); } catch (e) { fail(e); b.disabled = false; } }
const afford = t => (t.tokens ? S.me.player.tokens - t.tokens : S.me.player.ryo - t.price);
const shortBy = t => { const n = -afford(t); return n > 0 ? `You need ${num(n)} more ${t.tokens ? "tokens" : "ryo"}.` : ""; };

/* ---------- a guest keeps the fighter ---------- */
const keepBar = () => el("div", "note-bar keep", el("div", "grow", el("b", "", S.me.solo ? "Name your fighter" : "Keep this fighter"), el("div", "dim", S.me.solo ? `Right now you are ${S.me.player.username}.` : "Choose a name and a password, and you can play on any device.")), btn("primary", S.me.solo ? "Choose a name" : "Save", () => $("saveMe").click()));

/* ---------- fight ---------- */
function fightTab() {
  const me = S.me, out = []; if (me.player.guest && me.player.xp > 0) out.push(keepBar());
  if (S.room && S.room.state === "lobby") return [...out, lobby()];
  if (me.activeBattle) { const n = el("div", "note-bar", el("div", "grow", el("b", "", `You are still fighting ${me.activeBattle.enemy}.`))); n.append(btn("primary", "Resume", on.resume), btn("soft", "Give up", async e => deal(e.currentTarget, () => api("POST", `/api/battles/${me.activeBattle.id}/forfeit`), () => "You gave up that fight."))); out.push(n); }
  out.push(stick(segment([["duels", "Duels"], ["story", "Story"], ["tower", "Tower"], ["hunts", "Hunts"]], V.fight, id => { V.fight = id; $("panel").scrollTop = 0; render(); })));
  return out.concat({ duels, story: () => [el("div", "list", ...me.missions.map(mission))], tower, hunts }[V.fight]());
}
function duels() {
  const mode = (m, name, text, pic) => { const b = btn("mode", null, () => { Engine.sfx("click"); on.room({ mode: m }); }); b.append(img(pic), el("span", "", el("b", "", name), text)); b.disabled = !!S.me.activeBattle; return b; };
  const f = el("form", "join"), i = el("input"); i.placeholder = "Room code"; i.maxLength = 5; i.autocomplete = "off"; i.autocapitalize = "characters"; i.setAttribute("aria-label", "Room code"); const go = el("button", "soft", "Join"); f.append(i, go); f.addEventListener("submit", e => { e.preventDefault(); const code = i.value.trim().toUpperCase(); if (code) on.room({ code }); });
  const p = S.me.player, record = `Rating ${p.rating}, ${plural(p.duelWins, "win")} and ${plural(p.duelLosses, "loss", "losses")}.`;
  if (S.me.solo) return [el("h2", "", "Against real people"), ...online(), el("h2", "", "Against the computer"), el("div", "modes", mode("1v1", "1 vs 1", "You against one opponent", "img/t/bolt.webp"), mode("2v2", "2 vs 2", "The computer fights beside you too", "img/t/starfall.webp")), el("p", "dim", record)];
  if (!S.crowd) crowd().catch(() => {});
  return [el("div", "modes", mode("1v1", "1 vs 1", "Against one other player", "img/t/bolt.webp"), mode("2v2", "2 vs 2", "You and a partner", "img/t/starfall.webp")),
    el("p", "crowd", el("i"), el("span", "", crowdText())), el("p", "dim", `${record} If nobody comes, bots take the free seats.`),
    el("h2", "", "Play with friends"), el("div", "row", btn("soft", "Private 1 vs 1", () => on.room({ mode: "1v1", private: true })), btn("soft", "Private 2 vs 2", () => on.room({ mode: "2v2", private: true }))), f];
}
// The way from the game on this computer to other people
function online() {
  const f = el("form", "join"), i = el("input"), go = el("button", "soft", "Join"), said = el("p", "error"), big = btn("mode wide", null, () => { Engine.sfx("click"); call({}); }); said.setAttribute("role", "alert");
  const call = async body => { big.disabled = go.disabled = true; said.textContent = ""; try { location.href = (await api("POST", "/app/online", body)).open; } catch (e) { said.textContent = e.message[0].toUpperCase() + e.message.slice(1) + "."; big.disabled = go.disabled = false; } };
  big.append(img("img/t/thunderhawk.webp"), el("span", "", el("b", "", "Play online"), "Find an opponent or invite a friend")); i.className = "link"; i.placeholder = "Invite link from a friend"; i.autocomplete = "off"; i.spellcheck = false; i.setAttribute("aria-label", "Invite link from a friend"); f.append(i, go);
  f.addEventListener("submit", e => { e.preventDefault(); if (i.value.trim()) call({ link: i.value.trim() }); });
  return [big, f, said, el("p", "dim", "Online you have a second fighter who starts from zero, like everybody else there.")];
}
// How many people are there, and whether one of them is waiting for an opponent
const crowdText = () => { const c = S.crowd; if (!c) return "Looking who is online"; const n = c.online - 1, w = c.waiting["1v1"] ? "1 vs 1" : c.waiting["2v2"] ? "2 vs 2" : ""; return w ? `Someone is waiting for a ${w} right now.` : n > 0 ? `${plural(n, "other player", "other players")} online.` : "Nobody else is online right now. Invite a friend."; };
async function crowd() {
  if (!S.me || S.me.solo || S.room || document.hidden || !inHub()) return; const had = S.crowd?.waiting; S.crowd = await api("GET", "/api/arena"); const w = S.crowd.waiting, line = document.querySelector(".crowd");
  if (line) { line.lastChild.textContent = crowdText(); line.classList.toggle("on", !!(w["1v1"] || w["2v2"])); } else if (had) for (const m of ["1v1", "2v2"]) if (w[m] && !had[m] && !S.room) toast(`Someone is looking for a ${m.replace("v", " vs ")}. Open Fight to join.`);
}
setInterval(() => crowd().catch(() => {}), 8000);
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
  if (room.private && free) {
    const link = `${S.server || location.origin}/#join=${room.code}`, share = navigator.share && !S.server, send = btn("primary", share ? "Invite a friend" : "Copy the invite link", async () => { try { if (share) await navigator.share({ title: "Koda", text: "Fight me in Koda", url: link }); else { await navigator.clipboard.writeText(link); toast("Link copied. Send it to your friend."); } } catch (e) { if (e.name !== "AbortError") toast(`The code is ${room.code}.`); } });
    box.append(el("div", "row", send, el("b", "code", room.code)), el("p", "dim", "Your friend opens the link and is in the room. No account needed. The code works too."));
  }
  if (S.fillAt && free) { const n = el("b", ""), tick = () => { if (!box.isConnected && n.textContent) return; n.textContent = Math.max(0, Math.ceil((S.fillAt - performance.now()) / 1000)); setTimeout(tick, 250); }; box.append(el("p", "fill", "If nobody comes, bots take the free seats in ", n, " s.")); tick(); }
  const seats = el("div", "seats", el("h4", "", "Team one"), el("h4", "", "Team two"));
  sides.forEach((side, i) => { const s = room.seats[i]; if (!s) { const b = btn("seat free", two ? "Free, sit here" : room.private ? "Waiting for your friend" : "Waiting for a player", async () => { try { await api("POST", "/api/arena/switch", { side }); } catch (e) { fail(e); } }); b.disabled = !two; seats.append(b); return; } seats.append(el("div", "seat" + (s.side === room.you ? " you" : ""), el("b", "", s.name), el("span", "dim", `Level ${s.level}, rating ${s.rating}`))); });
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
  const t = S.me.techniques.find(k => k.id === V.open), g = el("span", "glyph", GLYPH[t.element]), act = el("div", "row"), rank = t.rank || 1, more = t.owned && rank < S.me.maxRank; d.dataset.e = t.element;
  if (!t.owned) { if (t.locked) act.append(el("span", "lock grow", t.lockReason), price(t)); else { const b = btn("primary", "Buy", () => deal(b, () => api("POST", "/api/shop/buy", { technique: t.id }), () => `You learned ${t.name}.`)); b.append(price(t)); b.disabled = afford(t) < 0; act.append(b); if (b.disabled) act.append(el("span", "dim grow", shortBy(t))); } }
  else {
    const eq = mine().map(k => k.id), has = eq.includes(t.id), b = btn(has ? "soft" : "primary", has ? "Take off" : "Equip", () => deal(b, () => api("PUT", "/api/loadout", { slots: has ? eq.filter(k => k !== t.id) : [...eq, t.id] }), () => (S.room ? "Saved. It counts from your next room." : has ? `${t.name} stays home.` : `${t.name} is equipped.`))); b.disabled = has ? eq.length < 2 : eq.length >= S.me.maxSlots; act.append(b);
    if (more && t.upgradeCost) { const u = btn("soft", `Rank ${roman(t.rank + 1)}`, () => deal(u, () => api("POST", `/api/techniques/${t.id}/upgrade`), r => `${t.name} is now rank ${roman(r.rank)}.`)); u.append(coin("ryo", t.upgradeCost)); u.title = "Each rank adds 12% to damage and healing"; u.disabled = S.me.player.ryo < t.upgradeCost; act.append(u); }
    if (!has && b.disabled) act.append(el("span", "dim grow", `All ${S.me.maxSlots} slots are full. Take one off first.`));
  }
  act.append(btn("soft", "Show again", () => preview(t.id)));
  d.replaceChildren(el("header", "", g, el("div", "", el("h2", "", t.name), el("span", "dim", [ELEMENT[t.element], t.owned ? `rank ${roman(t.rank)}` : ""].filter(Boolean).join(", "))), x), act, el("p", "", t.desc), ...sheet(t, rank));
}
// The numbers of a technique, what it does to whom, and what it combines with
function sheet(t, rank) {
  const all = facts(t, rank), dmg = all.find(f => f[0] === "dmg"), stat = (k, v) => el("div", "", el("span", "dim", k), el("b", "", v)), you = f => /good|self/.test(f[0]), out = [];
  const reach = t.area === "enemies" ? "Every opponent" : t.area === "team" ? "Your team" : t.attack || t.hits ? (t.melee ? "Close" : "From afar") : "Yourself", k = 1 + .12 * (rank - 1), n = x => Math.round(x * k);
  out.push(el("div", "stats", stat(t.lo ? "Damage" : t.heal ? "Heals" : "Damage", t.lo ? (t.hits > 1 ? `${t.hits} × ${n(t.lo)}–${n(t.hi)}` : `${n(t.lo)}–${n(t.hi)}`) : t.heal ? String(n(t.heal)) : "None"), stat("Energy", t.cost ? `−${t.cost}` : t.gain ? `+${t.gain}` : "Free"), stat("Rest", t.cooldown ? plural(t.cooldown, "turn") : "None"), stat("Reach", reach)));
  const part = (name, list) => { if (!list.length) return; const ul = el("ul", "facts"); for (const [c, text, small] of list) ul.append(el("li", c, text, small ? el("small", "", small) : null)); out.push(el("h3", "", name), ul); };
  part("To the opponent", all.filter(f => f !== dmg && !you(f))); part("To you", all.filter(f => you(f) && !(t.heal && !t.lo && /^Heals \d/.test(f[1])))); const w = plays(t);
  if (w.length) { const dl = el("dl", "works"); for (const [name, text] of w) dl.append(el("dt", "", name), el("dd", "", text)); out.push(el("h3", "", "Works with"), dl); } return out;
}
function guide() {
  const g = el("div", "guide"), w = el("div", "wheel"); NATURES.forEach((n, i) => { const s = el("span", "glyph", GLYPH[n]); s.dataset.e = n; w.append(s, el("b", "", ELEMENT[n]), i < 4 ? "beats" : "beats fire"); });
  const list = o => { const dl = el("dl"); for (const [k, v] of o) dl.append(el("dt", "", k), el("dd", "", v)); return dl; }, c = Object.values(S.me.conditions);
  g.append(el("p", "", "You take turns. Every technique costs or gives energy, and strong ones need a few turns of rest."), el("h3", "", "Nature"), w, el("p", "dim", "A fighter takes on the nature of the last technique they used. The badge next to their name shows it. Attack with the nature that beats it to hit harder."),
    el("h3", "", "Combinations"), list(COMBOS.map(([name, on, by]) => [name, `${by.map((e, i) => (i ? ELEMENT[e].toLowerCase() : ELEMENT[e])).join(" or ")} on a ${STATE[on]} target. ${COMBO_TEXT[name]}`])),
    el("h3", "", "Know your opponent"), el("p", "dim", "Hold a fighter's name to see their training, their techniques and how long each one still rests. Hold your own technique to see the damage it would do right now."), el("h3", "", "Companions"), el("p", "dim", "A pet acts by itself every third turn. The number beside its picture counts down."),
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
  const run = ++V.run, t = tech(id), s = sample(t, S.me.player.look); layout(); await Engine.preload([id]); if (run !== V.run || !inHub()) return;
  await Engine.setup(s.list, { theme: s.theme }); layout(); await new Promise(r => setTimeout(r, 450)); if (run !== V.run || !inHub()) return;
  await Engine.playEvents([s.ev]); await new Promise(r => setTimeout(r, 1500)); if (run === V.run && inHub() && V.open === id) preview(id); // keeps showing it while the card is open
}

/* ---------- wardrobe ---------- */
const KINDS = [["legend", "Legends"], ["outfit", "Clothes"], ["hair", "Hair"], ["face", "Face"], ["mark", "Marks"], ["iris", "Eyes"], ["gear", "Head"], ["back", "Back"], ["weapon", "Weapon"], ["pet", "Pet"], ["colours", "Colours"]];
const BARE = { gear: "Nothing", back: "Nothing", mark: "No mark", iris: "Plain eyes", pet: "No pet" }; // what may be left off
const SKIN = { ivory: "#eec2a3", sand: "#e2ae86", honey: "#c98d60", bronze: "#9c6440", umber: "#6b4029", ash: "#c3b7b4" };
const PAINT = { hairC: ["Hair", "#2a1c16", "#0f0f14", "#6a3a1c", "#a8451f", "#d9b56a", "#d8dde6", "#7d1c2c", "#2f4a86", "#3d6b57", "#7a4b9a"], eyes: ["Eyes", "#7a4a1e", "#3a2a1c", "#3f8f88", "#4d6b8c", "#6fb7dd", "#6d8a3a", "#c0161a", "#8a5fd0", "#ffd25e"],
  a: ["Main cloth", "#8f3526", "#1f4a4a", "#2d4a78", "#3b2c5c", "#17161b", "#b9c9da", "#d9d2bf", "#5c6b2e", "#c46a1c", "#7a2a4c"], b: ["Second cloth", "#2a3247", "#1b1c24", "#3a3f34", "#6e1214", "#3c5878", "#2f6a62", "#5a4632", "#8f97a3", "#e6e2d8"], t: ["Trim", "#b98d4c", "#d6a53e", "#cfd8c8", "#eef3f8", "#8f8a80", "#c8263a", "#4fa3a0", "#101218"] };
const zoomFor = () => ({ zoom: ["hair", "face", "gear", "mark", "iris"].includes(V.kind) ? .8 : V.kind === "pet" ? -1 : 0 });
const flat = part => (part || "").replace(/_side$/, ""); // a mask worn on the side is the same mask
const itemOf = (kind, part) => S.me.wardrobe.find(i => i.kind === kind && i.part === flat(part));
const PARTS = KINDS.map(k => k[0]).filter(k => k !== "colours" && k !== "legend"), owns = look => PARTS.every(k => !look[k] || itemOf(k, look[k])?.owned);
const worn = look => PARTS.map(k => look[k] && itemOf(k, look[k])).filter(Boolean);
const whole = l => ({ ...Object.fromEntries(Object.keys(BARE).map(k => [k, ""])), ...l.look }), isLegend = (l, look) => Object.entries(whole(l)).every(([k, v]) => (look[k] || "") === v); // a legend sets every piece and colour at once
let saving = 0;
function wear(change, o = {}) {
  const look = V.try = { ...S.me.player.look, ...V.try, ...change }; for (const k in BARE) if (!look[k]) delete look[k]; render(); stand(look, { ...zoomFor(), ...o });
  if (!owns(look)) return; clearTimeout(saving); saving = setTimeout(async () => { try { await api("PUT", "/api/look", look); S.me.player.look = look; if (V.try === look) V.try = null; } catch (e) { fail(e); } }, 350);
}
function put(i) { // tries a piece on; a weapon shows a cut, a mask keeps its place on the head
  Engine.sfx("click"); const now = (V.try || S.me.player.look).gear || ""; wear({ [i.kind]: i.kind === "gear" && i.side && now.endsWith("_side") ? i.part + "_side" : i.part }, i.kind === "weapon" ? { clip: "slash" } : {});
}
function tile(i, look) {
  const on = flat(look[i.kind]) === i.part, b = btn("piece" + (on ? " on" : "") + (i.owned ? " owned" : ""), null, () => put(i)); b.setAttribute("aria-pressed", on);
  b.append(img(`img/w/${i.kind}-${i.part}.webp`), el("span", "t", el("span", "n", i.name), i.owned ? null : i.lockReason ? el("small", "", i.lockReason) : price(i))); b.firstChild.loading = "eager"; return b;
}
function legendTile(l, look) {
  const on = isLegend(l, look), fresh = worn(l.look).filter(i => !i.owned), b = btn("piece" + (on ? " on" : "") + (fresh.length ? "" : " owned"), null, () => { Engine.sfx("click"); wear(whole(l), { clip: "slash" }); }), cost = el("span", "cost"), ryo = fresh.reduce((n, i) => n + (i.tokens ? 0 : i.price), 0), tokens = fresh.reduce((n, i) => n + (i.tokens || 0), 0);
  if (ryo) cost.append(coin("ryo", ryo)); if (tokens) cost.append(coin("tokens", tokens)); b.setAttribute("aria-pressed", on); b.title = `${l.name}, ${l.title}`; b.append(img(`img/w/legend-${l.id}.webp`), el("span", "t", el("span", "n", l.name), fresh.length ? cost : null)); b.firstChild.loading = "eager"; return b;
}
function wardrobeTab() {
  const look = V.try || S.me.player.look, cats = el("div", "cats"); cats.setAttribute("role", "tablist");
  for (const [id, name] of KINDS) { const b = btn("", name, () => { Engine.sfx("click"); V.kind = id; V.page = -1; render(); Engine.frameShow({ shift: 0, ...zoomFor() }); }); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", V.kind === id); if (PARTS.includes(id) && look[id] && !itemOf(id, look[id])?.owned) b.className = "trying"; cats.append(b); }
  const head = el("div", "stick", el("h2", "", "Wardrobe"), cats), out = [head]; if (V.kind === "colours") return [...out, colours(look)];
  const cur = look[V.kind] && itemOf(V.kind, look[V.kind]), who = V.kind === "legend" && S.me.legends.find(l => isLegend(l, look)), note = el("p", "dim worn", V.kind === "legend" ? (who ? `${who.title}. ${who.text}` : "Complete looks of the people this world talks about.") : cur ? `${cur.name}. ${cur.text || ""}` : V.kind === "outfit" ? "" : BARE[V.kind] ? BARE[V.kind] + "." : "");
  if (V.kind === "gear" && cur?.side) { const side = look.gear.endsWith("_side"); note.append(segment([["", "On the face"], ["_side", "On the side"]], side ? "_side" : "", x => wear({ gear: cur.part + x }))); }
  out.push(el("div", "shelf", note, el("div", "pager")), el("div", "pieces")); return out;
}
// Fills the page: as many pieces as fit without scrolling, the rest on the next page
function shelve() {
  const on = document.querySelector(".cats [aria-selected=true]"); if (on) { const c = on.parentNode, a = on.getBoundingClientRect(), b = c.getBoundingClientRect(); c.scrollLeft += a.left - b.left - (b.width - a.width) / 2; }
  const box = document.querySelector(".pieces"), pager = document.querySelector(".pager"), P = $("panel"); if (!box) return; const look = V.try || S.me.player.look, all = V.kind === "legend" ? S.me.legends : S.me.wardrobe.filter(i => i.kind === V.kind), bare = BARE[V.kind], gap = 9, low = !phone() && innerHeight < 480, text = low ? 34 : phone() ? 40 : 50, least = low ? 66 : phone() ? 78 : 104;
  const W = box.clientWidth, st = getComputedStyle(P), kids = [...P.children].filter(k => k !== box && k.offsetHeight), room = P.clientHeight - kids.reduce((n, k) => n + k.offsetHeight, 0) - parseFloat(st.rowGap) * kids.length - parseFloat(st.paddingBottom) - 2; let cols = 3, rows = 1;
  for (let c = 3; (W - gap * (c - 1)) / c >= least; c++) { const r = Math.max(1, Math.floor((room + gap) / ((W - gap * (c - 1)) / c + text + gap))); if (c * r > cols * rows) { cols = c; rows = r; } } // the size that shows most of them
  const tileH = (W - gap * (cols - 1)) / cols + text, per = cols * rows, n = all.length + (bare ? 1 : 0), pages = Math.max(1, Math.ceil(n / per)); if (V.page < 0) V.page = Math.floor((Math.max(0, all.findIndex(i => V.kind === "legend" ? isLegend(i, look) : i.part === flat(look[V.kind]))) + (bare ? 1 : 0)) / per); V.page = Math.min(V.page, pages - 1);
  const tiles = all.map(i => () => (V.kind === "legend" ? legendTile : tile)(i, look)); if (bare) tiles.unshift(() => { const b = btn("piece owned" + (look[V.kind] ? "" : " on"), null, () => { Engine.sfx("click"); wear({ [V.kind]: "" }); }); b.append(el("span", "none", "None"), el("span", "t", bare)); return b; });
  box.style.gridTemplateColumns = `repeat(${cols},1fr)`; box.style.minHeight = rows * tileH + (rows - 1) * gap + "px"; box.replaceChildren(...tiles.slice(V.page * per, V.page * per + per).map(f => f()));
  const go = d => { const to = V.page + d; if (to < 0 || to >= pages) return; V.page = to; Engine.sfx("click"); shelve(); const nb = document.querySelector(".pieces"); nb.animate?.([{ transform: `translateX(${d * 36}px)`, opacity: .2 }, { transform: "none", opacity: 1 }], { duration: 190, easing: "cubic-bezier(.2,.8,.3,1)" }); };
  const a = btn("soft", "‹", () => go(-1)), b = btn("soft", "›", () => go(1)); a.setAttribute("aria-label", "Page before"); b.setAttribute("aria-label", "Next page"); a.disabled = !V.page; b.disabled = V.page >= pages - 1; pager.replaceChildren(a, el("b", "", `${V.page + 1} / ${pages}`), b); pager.hidden = pages < 2; V.turn = go;
  if (!box.dataset.swipe) { box.dataset.swipe = 1; let x = null, moved = false; box.addEventListener("pointerdown", e => { x = e.clientX; moved = false; }); box.addEventListener("pointermove", e => { if (x !== null && Math.abs(e.clientX - x) > 46) { const d = e.clientX < x ? 1 : -1; x = null; moved = true; V.turn(d); } }); addEventListener("pointerup", () => { x = null; }); box.addEventListener("click", e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true); }
}
document.addEventListener("keydown", e => { if (inHub() && V.tab === "wardrobe" && V.kind !== "colours" && !e.target.closest?.("input,textarea,dialog") && (e.key === "ArrowLeft" || e.key === "ArrowRight")) V.turn?.(e.key === "ArrowRight" ? 1 : -1); });
// Everything you are trying on, and one price for all of it
function tray(look) {
  const fresh = V.try ? worn(look).filter(i => !i.owned) : []; if (!fresh.length) return null; const box = el("div", "tray"), list = el("div", "row"), shut = fresh.find(i => i.lockReason), sum = { price: 0, tokens: 0 }, was = i => S.me.player.look[i.kind] || "";
  for (const i of fresh) { sum.tokens += i.tokens || 0; sum.price += i.tokens ? 0 : i.price; const b = btn("try", null, () => wear({ [i.kind]: was(i) })); b.append(img(`img/w/${i.kind}-${i.part}.webp`), el("span", "", i.name), el("i", "", "×")); b.title = `Put ${i.name} back`; b.setAttribute("aria-label", b.title); list.append(b); }
  const p = S.me.player, no = shut ? `${shut.name}: ${shut.lockReason}` : p.tokens < sum.tokens ? `You need ${plural(sum.tokens - p.tokens, "more token", "more tokens")}.` : p.ryo < sum.price ? `You need ${num(sum.price - p.ryo)} more ryo.` : "";
  const b = btn("primary", fresh.length > 1 ? "Buy all" : "Buy", () => deal(b, async () => { for (const i of fresh) await api("POST", `/api/wardrobe/${i.id}/buy`); }, () => (fresh.length > 1 ? `${fresh.length} pieces are yours.` : `${fresh[0].name} is yours.`), () => { if (V.try && owns(V.try)) wear({}); })); if (sum.price) b.append(coin("ryo", sum.price)); if (sum.tokens) b.append(coin("tokens", sum.tokens)); b.disabled = !!no;
  box.append(list, no ? el("p", "lock", no) : "", el("div", "row", b, btn("soft", "Put back", () => wear(Object.fromEntries(fresh.map(i => [i.kind, was(i)])))))); return box;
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
  return [el("h2", "", "Rewards"), me.player.guest ? keepBar() : "", gift, el("h3", "", "Today"), el("div", "list", ...[...me.daily].sort(by).map(x => goal(x, "daily"))), el("h3", "", `Achievements, ${n} of ${me.goals.length}`), el("div", "list", ...[...me.goals].sort(by).map(x => goal(x, "goal")))].filter(Boolean);
}

/* ---------- ranking ---------- */
function rankingTab() {
  const t = el("table"), h = el("tr"); for (const x of ["", "Ninja", "Rating", "Duels won", "Tower", "Level"]) h.append(el("th", "", x)); const body = el("tbody"); t.append(el("thead", "", h), body);
  api("GET", "/api/leaderboard").then(d => body.replaceChildren(...d.rows.map((r, i) => { const tr = el("tr", r.username === d.you ? "you" : ""); for (const x of [i + 1, r.username, r.rating, r.duelWins, r.floor, r.level]) tr.append(el("td", "", String(x))); return tr; }))).catch(fail); return [el("h2", "", "Ranking"), t];
}
