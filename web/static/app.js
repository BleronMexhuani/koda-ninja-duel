// App shell: accounts, the hub, live duels and missions. All game state lives on the server.
import "./engine.js";

const Engine = window.KodaEngine;
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const btn = (cls, text, fn) => { const b = el("button", cls, text); b.type = "button"; if (fn) b.addEventListener("click", fn); return b; };
const roman = n => ["", "I", "II", "III"][n] || String(n);
const GLYPH = { steel: "鋼", fire: "火", wind: "風", storm: "雷", water: "水", earth: "土", spirit: "心", void: "虚" };
const FOCUS = "focus";

/* ---------- API ---------- */
async function api(method, path, body) {
  const opts = { method, credentials: "same-origin", headers: {} };
  if (method !== "GET") { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body ?? {}); }
  let res;
  try { res = await fetch(path, opts); } catch { throw new Error("Can't reach the server. Check your connection and try again."); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) { const e = new Error(data.error || `Request failed (${res.status})`); e.status = res.status; throw e; }
  return data;
}

/* ---------- state ---------- */
let me = null;          // /api/me response
let fight = null;       // { kind: "mission"|"duel", you, id, missionId, over }
let room = null;        // latest room from the server
let stream = null;
let choiceOpen = false, busy = false, target = null, deadline = 0, loadoutDraft = [], previewing = 0, serial = 0;
const tech = id => (me && me.allTechniques[id]) || { id, name: id, short: "", cost: 0, gain: 0, element: "steel" };
const myId = () => (fight ? fight.you : "p");
const you = () => Engine.bySide(myId());

function show(view) { document.body.dataset.view = view; $("endcard").hidden = true; if (view !== "battle") { $("logDrawer").hidden = $("autoDrawer").hidden = true; } Engine.start(); }
function toast(msg, isErr = false) { const t = $("toast"); t.textContent = msg; t.className = "toast" + (isErr ? " err" : ""); clearTimeout(toast.t); toast.t = setTimeout(() => { t.textContent = ""; }, 4000); }
const fail = e => toast(e.message, true);

/* ---------- auth ---------- */
let mode = "login";
function setMode(m) {
  mode = m; const login = m === "login";
  $("modeLogin").setAttribute("aria-selected", login); $("modeRegister").setAttribute("aria-selected", !login);
  $("authSubmit").textContent = login ? "Log in" : "Create account"; $("password").autocomplete = login ? "current-password" : "new-password";
  $("authHint").textContent = login ? "" : "Username: 3–20 letters, numbers or underscores. Password: at least 8 characters."; $("authError").textContent = "";
}
$("modeLogin").addEventListener("click", () => setMode("login")); $("modeRegister").addEventListener("click", () => setMode("register"));
$("authForm").addEventListener("submit", async e => {
  e.preventDefault(); $("authError").textContent = ""; $("authSubmit").disabled = true;
  try { await api("POST", mode === "login" ? "/api/auth/login" : "/api/auth/register", { username: $("username").value.trim(), password: $("password").value }); $("password").value = ""; await enterHub("play"); }
  catch (err) { $("authError").textContent = err.message; } finally { $("authSubmit").disabled = false; }
});
function showAuth() { closeStream(); me = fight = room = null; show("auth"); setMode("login"); Engine.showcase("koda", "dusk", innerWidth > 1100 ? -.55 : 0); }
$("logout").addEventListener("click", async () => { try { if (room) await api("POST", "/api/arena/leave"); } catch { /* not in a room */ } try { await api("POST", "/api/auth/logout"); } catch { /* already out */ } location.hash = ""; showAuth(); });
function renderMute() { $("mute").textContent = Engine.isMuted() ? "Sound off" : "Sound on"; }
$("mute").addEventListener("click", () => { Engine.setMuted(!Engine.isMuted()); renderMute(); Engine.sfx("click"); });

/* ---------- hub ---------- */
const TABS = ["play", "missions", "techniques", "loadout", "characters", "ranking"];
async function loadMe() {
  me = await api("GET", "/api/me"); const p = me.player;
  $("meName").textContent = p.username; $("meLevel").textContent = p.level; $("meRyo").textContent = p.ryo.toLocaleString(); $("meRating").textContent = p.rating;
  $("meXp").style.width = Math.round(p.xpInto / p.xpNeed * 100) + "%"; $("meXpText").textContent = `${p.xpInto}/${p.xpNeed} XP`; return me;
}
const mySkin = () => me.skins.find(k => k.id === me.player.skin) || me.skins[0];
function stageMe(id = me.player.skin) { previewing++; const k = me.skins.find(s => s.id === id); $("heroName").textContent = k.name; $("heroTitle").textContent = k.title; Engine.showcase(id, "dusk"); }
async function enterHub(tab) { await loadMe(); fight = null; choiceOpen = false; show("hub"); stageMe(); renderHub(); selectTab(tab || "play"); }
function selectTab(tab) {
  for (const b of document.querySelectorAll(".tabs-nav button")) b.setAttribute("aria-selected", b.dataset.tab === tab);
  for (const t of TABS) $("tab-" + t).hidden = t !== tab;
  if (location.hash !== "#" + tab) history.replaceState(null, "", "#" + tab);
  if (tab === "ranking") loadBoard();
  if (tab === "loadout") { loadoutDraft = me.techniques.filter(t => t.slot != null).sort((a, b) => a.slot - b.slot).map(t => t.id); renderLoadout(); }
}
for (const b of document.querySelectorAll(".tabs-nav button")) b.addEventListener("click", () => { Engine.sfx("click"); selectTab(b.dataset.tab); });
document.querySelector(".brand").addEventListener("click", e => { e.preventDefault(); if (me && document.body.dataset.view === "hub") selectTab("play"); });

function renderHub() { const a = me.activeBattle; $("resumeBar").hidden = !a; if (a) $("resumeFoe").textContent = a.enemy; renderMissions(); renderTechniques(); renderSkins(); renderLobby(); }
const portrait = id => { const i = el("img"); i.src = `img/${id}.webp`; i.alt = ""; i.loading = "lazy"; return i; };
function renderMissions() {
  $("missionList").replaceChildren(...me.missions.map(m => {
    const card = el("article", "mission" + (m.unlocked ? "" : " locked")), body = el("div"), meta = el("div", "m-meta"), act = el("div", "m-act");
    const foe = el("span"); foe.append(el("b", null, m.enemyInfo.name), `, ${m.enemyInfo.title}, ${m.enemyInfo.maxHp} HP`); const rw = el("span"); rw.append(el("b", null, `${m.ryo} ryo`), " and ", el("b", null, `${m.xp} XP`));
    meta.append(foe, rw, m.clears ? el("span", null, `Cleared ${m.clears}×, best ${m.bestTurns} turns`) : el("span", "first", `First clear: +${m.firstBonus} ryo`));
    body.append(el("h3", null, m.name), el("p", null, m.brief), meta);
    if (!m.unlocked) act.append(el("span", "lock", m.lockReason)); else { const b = btn("primary", m.clears ? "Fight again" : "Start", () => startMission(m.id, b)); b.disabled = !!me.activeBattle || !!room; act.append(b); }
    card.append(portrait(m.enemyInfo.palette), body, act); return card;
  }));
}
function renderTechniques() {
  $("techList").replaceChildren(...me.techniques.map(t => {
    const card = el("article", "tech"), foot = el("div", "tech-foot"), info = el("span", "grow"); card.dataset.e = t.element; card.dataset.g = GLYPH[t.element] || "";
    card.append(el("h3", null, t.name), el("div", "stat", `${t.short}${t.cost ? `, costs ${t.cost} energy` : `, gives ${t.gain} energy`}`), el("p", null, t.desc), foot); foot.append(info, btn("ghost small", "Preview", () => preview(t.id)));
    if (t.owned) {
      info.append(`Rank ${roman(t.rank)}`); const p = el("span", "pips"); for (let i = 1; i <= me.maxRank; i++) p.append(el("i", i <= t.rank ? "on" : "")); info.append(p);
      if (t.upgradeCost) { const b = btn("ghost small", `Upgrade, ${t.upgradeCost} ryo`, () => spend(b, () => api("POST", `/api/techniques/${t.id}/upgrade`), r => `${t.name} is now rank ${roman(r.rank)}.`)); b.disabled = me.player.ryo < t.upgradeCost; foot.append(b); }
    } else if (t.locked) info.textContent = `${t.lockReason}. ${t.price} ryo`;
    else { const short = t.price - me.player.ryo; info.textContent = short > 0 ? `${short} ryo short` : ""; const b = btn("primary small", `Buy, ${t.price} ryo`, () => spend(b, () => api("POST", "/api/shop/buy", { technique: t.id }), () => `You learned ${t.name}.`)); b.disabled = short > 0; foot.append(b); }
    return card;
  }));
}
function renderSkins() {
  $("skinList").replaceChildren(...me.skins.map(k => {
    const card = el("article", "skin" + (k.id === me.player.skin ? " on" : "")), pic = btn("pic", null, () => stageMe(k.id)), t = el("div", "t"); pic.append(portrait(k.id)); pic.setAttribute("aria-label", `Look at ${k.name}`); t.append(el("h3", null, k.name), el("span", null, k.title));
    if (k.id === me.player.skin) t.append(el("span", "chip", "Fighting as"));
    else if (k.owned) t.append(btn("ghost small", "Fight as", async e => { e.target.disabled = true; try { await api("POST", `/api/skins/${k.id}/wear`); await loadMe(); renderHub(); stageMe(); } catch (err) { fail(err); e.target.disabled = false; } }));
    else { const b = btn("primary small", `Buy, ${k.price} ryo`, () => spend(b, () => api("POST", `/api/skins/${k.id}/buy`), () => `${k.name} joins you.`, stageMe)); b.disabled = me.player.ryo < k.price; t.append(b); }
    card.append(pic, t); return card;
  }));
}
async function spend(b, call, msg, after) { b.disabled = true; try { const r = await call(); await loadMe(); renderHub(); Engine.sfx("gong"); toast(msg(r)); after?.(); } catch (e) { fail(e); b.disabled = false; } }
function renderLoadout() {
  $("slots").replaceChildren(...Array.from({ length: me.maxSlots }, (_, i) => {
    const t = me.techniques.find(x => x.id === loadoutDraft[i]), b = btn("slot" + (t ? " filled" : "")); b.append(el("span", null, `Key ${i + 1}`));
    if (t) { b.append(el("b", null, t.name), el("span", null, `Rank ${roman(t.rank)}, ${t.cost ? t.cost : "+" + t.gain} energy`)); b.title = "Remove"; b.addEventListener("click", () => { loadoutDraft.splice(i, 1); renderLoadout(); }); } else { b.append(el("span", null, "Empty")); b.disabled = true; } return b;
  }));
  $("ownedList").replaceChildren(...me.techniques.filter(x => x.owned).map(t => { const b = btn("ghost small", t.name, () => { loadoutDraft.push(t.id); renderLoadout(); }); b.disabled = loadoutDraft.includes(t.id) || loadoutDraft.length >= me.maxSlots; return b; }));
  $("saveLoadout").disabled = !loadoutDraft.length; $("loadoutMsg").textContent = loadoutDraft.length ? "" : "Equip at least one technique.";
}
$("saveLoadout").addEventListener("click", async () => { try { await api("PUT", "/api/loadout", { slots: loadoutDraft }); await loadMe(); renderHub(); renderLoadout(); $("loadoutMsg").textContent = room ? "Saved. It applies from your next room." : "Saved."; } catch (e) { $("loadoutMsg").textContent = e.message; } });
async function loadBoard() { try { const d = await api("GET", "/api/leaderboard"); $("board").replaceChildren(...d.rows.map((r, i) => { const tr = el("tr", r.username === d.you ? "you" : ""); for (const v of [i + 1, r.username, r.rating, r.duelWins, r.level]) tr.append(el("td", null, String(v))); return tr; })); } catch (e) { fail(e); } }

// Plays a technique on the hub stage against a sparring partner. Nothing is sent to the server.
const SAMPLE_HITS = { strike: [6, 6], shuriken: [6, 5, 6], fireball: [25], windblade: [18], phoenix: [46], thunderpalm: [31], frostlance: [8, 8, 9], stonefang: [23], mirage: [8, 7, 8, 7, 8], tidewyrm: [35], voidlotus: [62], bolt: [21], orbs: [6, 6, 6] };
const SAMPLE_HEALS = { meditate: 18, springrain: 24, orbs: 9 };
async function preview(id) {
  const run = ++previewing, st = { burn: 0 }, base = { maxHp: 160, energy: 100, cooldowns: {}, status: st }, own = me.techniques.find(t => t.id === id);
  $("heroName").textContent = tech(id).name; $("heroTitle").textContent = tech(id).short;
  Engine.setup([{ ...base, side: "p", name: me.player.username, palette: me.player.skin, hp: 100, moves: [{ id, rank: (own && own.rank) || 1 }] }, { ...base, side: "e", name: "Partner", palette: me.player.skin === "bandit" ? "koda" : "bandit", hp: 160, moves: [] }], { theme: ["fire", "void", "storm"].includes(tech(id).element) ? "night" : "dusk" });
  const hits = (SAMPLE_HITS[id] || []).map((amount, i, a) => ({ target: "e", amount, burn: id === "fireball" || id === "phoenix" ? 2 : 0, stun: id === "frostlance" && i === a.length - 1 }));
  await new Promise(r => setTimeout(r, 700)); if (run !== previewing) return;
  await Engine.playEvents([{ kind: "move", actor: "p", move: id, target: hits.length ? "e" : "", hits, heals: SAMPLE_HEALS[id] ? [{ target: "p", amount: SAMPLE_HEALS[id] }] : [] }]);
  await new Promise(r => setTimeout(r, 900)); if (run === previewing && document.body.dataset.view === "hub") stageMe();
}

/* ---------- lobby and live duels ---------- */
function closeStream() { if (stream) { stream.close(); stream = null; } }
function openStream() {
  closeStream(); const s = stream = new EventSource("/api/arena/stream");
  s.onmessage = e => { if (s === stream) onRoom(JSON.parse(e.data)); };
  s.onerror = () => { if (s !== stream || s.readyState !== EventSource.CLOSED) return; stream = null; room = null; if (fight && fight.kind === "duel" && !fight.over) { enterHub("play").then(() => toast("The duel ended while you were away.", true)).catch(showAuth); } else if (me) renderLobby(); };
}
async function enterRoom(body) {
  if (room) return; for (const b of document.querySelectorAll(".mode,[data-room]")) b.disabled = true;
  try { room = (await api("POST", "/api/arena/enter", body)).room; renderHub(); openStream(); } catch (e) { fail(e); } finally { for (const b of document.querySelectorAll(".mode,[data-room]")) b.disabled = false; }
}
async function leaveRoom() { closeStream(); room = null; try { await api("POST", "/api/arena/leave"); } catch (e) { if (e.status !== 409) throw e; } }
for (const b of document.querySelectorAll(".mode")) b.addEventListener("click", () => { Engine.sfx("click"); enterRoom({ mode: b.dataset.mode }); });
for (const b of document.querySelectorAll("[data-room]")) b.addEventListener("click", () => enterRoom({ mode: b.dataset.room, private: true }));
$("joinForm").addEventListener("submit", e => { e.preventDefault(); const code = $("joinCode").value.trim(); if (code) enterRoom({ code }); });
$("lobbyLeave").addEventListener("click", async () => { try { await leaveRoom(); } catch (e) { fail(e); } renderHub(); });
$("lobbyStart").addEventListener("click", async () => { try { await api("POST", "/api/arena/start"); } catch (e) { fail(e); } });
$("lobbyCode").addEventListener("click", async () => { try { await navigator.clipboard.writeText(room.code); toast("Code copied."); } catch { toast(`The code is ${room.code}.`); } });
function renderLobby() {
  const inLobby = !!room && room.state === "lobby"; $("lobby").hidden = !inLobby; $("playMenu").hidden = inLobby; if (!inLobby) return;
  const free = room.seats.filter(s => !s).length, order = room.mode === "2v2" ? [0, 1, 2, 3] : [0, 1], sides = room.mode === "2v2" ? ["a1", "b1", "a2", "b2"] : ["a1", "b1"];
  $("lobbyTitle").textContent = room.private ? `Private ${room.mode.replace("v", " vs ")} room` : free ? "Looking for ninja…" : "Get ready"; $("lobbyCode").textContent = room.code; $("lobbyCode").hidden = !room.private;
  $("seats").replaceChildren(el("h4", null, "Team one"), el("h4", null, "Team two"), ...order.map(i => {
    const s = room.seats[i]; if (!s) { const b = btn("seat free", room.mode === "2v2" ? "Free, sit here" : "Waiting for a player", async () => { try { await api("POST", "/api/arena/switch", { side: sides[i] }); } catch (e) { fail(e); } }); b.disabled = room.mode !== "2v2"; return b; }
    const d = el("div", "seat" + (s.side === room.you ? " you" : "")), t = el("div"); t.append(el("b", null, s.name), el("span", "hint", `Level ${s.level}, rating ${s.rating}${s.host ? ", host" : ""}`)); d.append(portrait(s.skin), t); return d;
  }));
  $("lobbyStart").hidden = !room.host; $("lobbyStart").textContent = free ? "Start now with bots" : "Start the duel";
  $("lobbyHint").textContent = free ? (room.private ? "Share the code with your friends. Free seats can be filled with bots." : "The duel starts as soon as every seat is taken. Duels with bots are unranked and pay less.") : room.host ? "Everyone is here." : "Waiting for the host to start.";
}
const themeFor = code => ["dusk", "night", "day", "storm"][[...code].reduce((s, c) => s + c.charCodeAt(0), 0) % 4];
function enterDuel() {
  previewing++; fight = { kind: "duel", you: room.you, code: room.code, over: false, mode: room.mode, private: room.private }; $("log").replaceChildren(); setPrompt("Get ready.");
  show("battle"); Engine.setup(room.duel.fighters, { team: room.you[0], theme: themeFor(room.code) }); target = null; buildHud(); buildMoves();
  $("autoBtn").hidden = true; $("auto").checked = false; $("turnNo").textContent = `Turn ${room.duel.turn}`; $("endAgain").hidden = room.private;
}
async function onRoom(msg) {
  if (msg.type === "reward") { await Engine.flushed(); if (fight) finish(msg.reward, msg.error); return; }
  const was = room; room = msg.room; const n = ++serial;
  if (room.timeLeft) deadline = performance.now() + room.timeLeft;
  if (room.state === "lobby") { if (document.body.dataset.view === "hub") renderLobby(); if (was && was.seats.filter(Boolean).length < room.seats.filter(Boolean).length) Engine.sfx("turn"); return; }
  if (msg.type === "start" || (msg.type === "sync" && room.state === "play")) {
    const fresh = room.duel; if (msg.type === "start") { for (const f of fresh.fighters) f.energy = Math.min(f.energy, 28); }
    enterDuel(); if (msg.type === "start") { Engine.sfx("gong"); Engine.banner(room.mode === "2v2" ? "Two on two" : "Duel"); await new Promise(r => setTimeout(r, 1300)); }
  } else if (msg.type === "sync") { await leaveRoom().catch(() => {}); if (document.body.dataset.view === "hub") renderHub(); return; }
  if (!fight || msg.type === "room") return;
  closeChoice(); const mine = fight;
  await Engine.playEvents(msg.events || []);
  if (mine !== fight || n !== serial || !room || room.state !== "play") return;
  $("turnNo").textContent = `Turn ${room.duel.turn}`; updateHud();
  if (room.duel.active === fight.you) openChoice(); else { const f = Engine.bySide(room.duel.active); const down = you() && you().hp <= 0; setPrompt(f ? `${down ? "You are down, but the duel goes on. " : ""}${f.name} is choosing.` : "", ""); }
}
setInterval(() => {
  const c = $("clock"); if (!fight || fight.kind !== "duel" || fight.over || !room || room.state !== "play") { c.textContent = ""; return; }
  const s = Math.max(0, Math.ceil((deadline - performance.now()) / 1000)); const seat = room.seats.find(x => x && x.side === room.duel.active); c.textContent = s <= 30 && seat && !seat.bot ? s : ""; c.className = s <= 8 ? "low" : "";
}, 200);

/* ---------- battle HUD ---------- */
Engine.mount($("stage"));
Engine.setHooks({ hud: updateHud, log, moveName: id => tech(id).name, acting: (f, move) => { if (document.body.dataset.view === "battle") setPrompt(`${f.name} uses ${tech(move).name}.`); }, target: s => setTarget(s) });
function log(text, kind = "n") { const L = $("log"); L.append(el("div", kind, text)); while (L.childNodes.length > 300) L.firstChild.remove(); L.scrollTop = L.scrollHeight; }
function setPrompt(text, kind = "") { $("prompt").className = "prompt " + kind; $("promptText").textContent = text; }
function tags(f) {
  const t = [], s = f.status; if (s.guard) t.push(["guard", f.monk ? "Barrier" : "Guard"]); if (s.smoke) t.push(["smoke", "Hidden"]); if (s.burn) t.push(["burn", `Burn ${s.burn}`]); if (s.stun) t.push(["stun", "Can't move"]); if (s.charging) t.push(["storm", "Storm gathering"]); return t;
}
function buildHud() {
  const mineTeam = fight.kind === "duel" ? fight.you[0] : "p"; $("hudL").replaceChildren(); $("hudR").replaceChildren();
  for (const f of Engine.fighters) {
    const foe = f.team !== mineTeam, box = $(foe ? "hudR" : "hudL"), b = btn("fbar" + (box.children.length ? " second" : "")), nm = el("span", "nm"), hp = el("span", "track"), en = el("span", "track en");
    b.dataset.side = f.side; hp.style.display = en.style.display = "block"; nm.append(el("b", null, f.name), el("span")); hp.append(el("i", "gh"), el("i", "hp")); en.append(el("i")); b.append(nm, hp, en, el("span", "tags")); if (foe) b.addEventListener("click", () => setTarget(f.side)); else b.tabIndex = -1; box.append(b);
  }
  updateHud();
}
function updateHud() {
  if (!fight) return;
  for (const b of document.querySelectorAll(".fbar")) {
    const f = Engine.bySide(b.dataset.side); if (!f) continue; const k = Math.max(0, f.hp) / f.maxHp;
    b.querySelector(".hp").style.transform = b.querySelector(".gh").style.transform = `scaleX(${k})`; b.querySelector(".en i").style.transform = `scaleX(${f.energy / 100})`;
    b.querySelector(".nm span").textContent = `${Math.max(0, f.hp)} / ${f.maxHp}`; b.classList.toggle("down", f.hp <= 0); b.classList.toggle("target", choiceOpen && f.side === target && foes().length > 1); b.classList.toggle("pick", choiceOpen && f.hp > 0);
    const act = fight.kind === "duel" ? room && room.duel && room.duel.active === f.side : false; b.classList.toggle("active", !!act && !fight.over); b.querySelector(".tags").replaceChildren(...tags(f).map(([c, t]) => el("span", "tag " + c, t)));
  }
  renderMoves();
}
const foes = () => { const y = you(); return y ? Engine.fighters.filter(f => f.team !== y.team && f.hp > 0) : []; };
function setTarget(s) { const f = Engine.bySide(s), y = you(); if (!f || !y || f.team === y.team || f.hp <= 0) return; target = s; Engine.setTarget(s); updateHud(); if (choiceOpen && foes().length > 1) { Engine.sfx("click"); setPrompt(`Your turn. Attacks go to ${f.name}.`, "you"); } }
const canUse = (f, id) => { const t = tech(id); return f.energy >= t.cost && !(f.cooldowns[id] > 0); };
function whyNot(f, id) { const cd = f.cooldowns[id]; if (cd > 0) return `Ready in ${cd} turn${cd > 1 ? "s" : ""}`; return f.energy < tech(id).cost ? `Needs ${tech(id).cost} energy` : ""; }
const myMoves = () => [...(you() ? you().moves : []), { id: FOCUS, rank: 1 }];
function buildMoves() {
  $("movebar").replaceChildren(...myMoves().map((m, i) => {
    const t = tech(m.id), b = btn("mv", null, () => choose(m.id)), r = el("span", "r"); b.dataset.id = m.id; b.dataset.e = t.element; b.title = t.desc || "";
    r.append(el("span", null, String(i + 1)), el("span", null, t.cost ? `${t.cost} EN` : `+${t.gain} EN`)); b.append(r, el("b", null, t.name + (m.rank > 1 ? " " + roman(m.rank) : "")), el("span", "ds", t.short)); return b;
  })); renderMoves();
}
function renderMoves() { const y = you(); if (!y) return; $("movebar").classList.toggle("off", !choiceOpen); for (const b of $("movebar").children) { const why = whyNot(y, b.dataset.id); b.disabled = !choiceOpen || !!why; b.querySelector(".ds").textContent = choiceOpen && why ? why : tech(b.dataset.id).short; } }
function closeChoice() { choiceOpen = false; Engine.setSelectable(null); if (fight) updateHud(); }
function openChoice() {
  if (!fight || fight.over) return; choiceOpen = true; const F = foes(); if (!F.some(f => f.side === target)) target = F[0] && F[0].side; Engine.setSelectable(F.length > 1 ? F.map(f => f.side) : null); Engine.setTarget(F.length > 1 ? target : null); updateHud();
  if (fight.kind === "duel") Engine.sfx("turn");
  if (fight.kind === "mission" && $("auto").checked) { const r = runStrategy(true); if (r.ok) { setPrompt(`Your script picks ${tech(r.id).name}.`, "you"); setTimeout(() => choose(r.id), 450); return; } $("auto").checked = false; }
  const c = F.find(f => f.status.charging); if (c) setPrompt(`${c.name}'s storm lands next turn. Break it with Shuriken or Thunder Palm, guard, or race it.`, "warn");
  else setPrompt(F.length > 1 ? `Your turn. Attacks go to ${Engine.bySide(target).name}; click the other opponent to switch.` : "Your turn. Choose a technique.", "you");
}
async function choose(id) {
  const y = you(); if (!choiceOpen || busy || !y || !canUse(y, id)) return; busy = true; closeChoice(); const mine = fight; Engine.sfx("click");
  try {
    if (fight.kind === "duel") { await api("POST", "/api/arena/move", { move: id, target: tech(id).attack ? target : "" }); return; }
    const d = await api("POST", `/api/battles/${fight.id}/turn`, { move: id }); await Engine.playEvents(d.events); if (mine !== fight) return; $("turnNo").textContent = `Turn ${d.battle.state.turn}`;
    if (d.reward) finish({ ...d.reward }); else { busy = false; openChoice(); }
  } catch (e) { if (mine !== fight) return; setPrompt(e.message, "err"); if (e.status === 404) { setTimeout(() => enterHub("missions"), 1200); return; } busy = false; if (fight.kind === "mission" || (room && room.duel.active === fight.you)) { choiceOpen = true; updateHud(); } }
  finally { busy = false; }
}
function finish(r, error) {
  if (!fight) return; fight.over = true; closeChoice(); setPrompt(""); $("logDrawer").hidden = $("autoDrawer").hidden = true;
  $("endcard").classList.toggle("lost", !(r && r.won)); $("endTitle").textContent = r ? (r.won ? "Victory" : "Defeat") : "Finished"; const ul = $("endRewards"); ul.replaceChildren();
  const li = (label, val, cls) => { const x = el("li", cls); x.append(el("span", null, label), el("b", null, val)); ul.append(x); };
  if (error) ul.append(el("li", null, error)); else { if (r.ryo) li("Ryo", `+${r.ryo - (r.bonus || 0)}`); if (r.firstClear) li("First clear", `+${r.bonus} ryo`, "gold"); if (r.xp) li("Experience", `+${r.xp} XP`); if (r.ranked) li("Rating", (r.rating >= 0 ? "+" : "−") + Math.abs(r.rating)); if (r.levelTo > r.levelFrom) li("Level up", `${r.levelFrom} to ${r.levelTo}`, "gold"); }
  $("endcard").hidden = false; $("endBack").focus({ preventScroll: true });
}
$("endBack").addEventListener("click", async () => { const k = fight.kind; try { if (k === "duel") await leaveRoom(); await enterHub(k === "duel" ? "play" : "missions"); } catch (e) { fail(e); } });
$("endAgain").addEventListener("click", async () => { const f = fight; try { if (f.kind === "duel") { await leaveRoom(); await enterHub("play"); await enterRoom({ mode: f.mode }); } else { await loadMe(); await startMission(f.missionId); } } catch (e) { fail(e); } });
$("forfeitBtn").addEventListener("click", async e => {
  if (!fight || fight.over) return; const b = e.target; if (!b.dataset.sure) { b.dataset.sure = 1; b.textContent = "Give up?"; setTimeout(() => { delete b.dataset.sure; b.textContent = "Forfeit"; }, 2600); return; }
  delete b.dataset.sure; b.textContent = "Forfeit"; const f = fight;
  try { if (f.kind === "duel") await leaveRoom(); else await api("POST", `/api/battles/${f.id}/forfeit`); } catch { /* it may have ended already */ }
  await enterHub(f.kind === "duel" ? "play" : "missions").catch(showAuth); toast("You gave up. It counts as a loss.");
});
document.addEventListener("keydown", e => {
  if (!fight || fight.over || document.body.dataset.view !== "battle" || e.ctrlKey || e.metaKey || e.altKey || e.target.closest?.("textarea,input")) return; const i = "1234567".indexOf(e.key);
  if (i >= 0 && myMoves()[i]) { choose(myMoves()[i].id); e.preventDefault(); } else if (e.key === "Tab" && choiceOpen && foes().length > 1) { const F = foes(); setTarget(F[(F.findIndex(f => f.side === target) + 1) % F.length].side); e.preventDefault(); }
});
for (const [b, d, o, ob] of [["logBtn", "logDrawer", "autoDrawer", "autoBtn"], ["autoBtn", "autoDrawer", "logDrawer", "logBtn"]]) $(b).addEventListener("click", () => { $(d).hidden = !$(d).hidden; $(o).hidden = true; $(b).setAttribute("aria-expanded", !$(d).hidden); $(ob).setAttribute("aria-expanded", "false"); $("log").scrollTop = 1e6; });

/* ---------- missions ---------- */
const MISSION_THEME = { bandit: "day", acolyte: "dusk", kunoichi: "night", varga: "storm", ikaru: "storm" };
function enterMission(b) {
  previewing++; fight = { kind: "mission", you: "p", id: b.id, missionId: b.state.missionId, over: false }; $("log").replaceChildren(); show("battle"); Engine.setup([{ ...b.state.p, name: me.player.username }, b.state.e], { team: "p", theme: MISSION_THEME[b.state.missionId] || "dusk" });
  target = "e"; $("turnNo").textContent = `Turn ${b.state.turn}`; $("autoBtn").hidden = false; $("endAgain").hidden = false; closeChoice(); buildHud(); buildMoves();
}
async function startMission(id, b) {
  if (busy) return; busy = true; if (b) b.disabled = true;
  try { const d = await api("POST", "/api/battles", { mission: id }); enterMission(d.battle); const mine = fight; log(`${d.battle.state.e.name}, ${d.battle.state.e.title}`, "t"); Engine.sfx("gong"); Engine.banner(d.battle.state.e.name, true); setPrompt("Get ready."); await new Promise(r => setTimeout(r, 1300)); await Engine.playEvents(d.events); busy = false; if (mine === fight) openChoice(); }
  catch (e) { fail(e); if (b) b.disabled = false; } finally { busy = false; }
}
async function resumeMission() { try { const d = await api("GET", "/api/battles/active"); enterMission(d.battle); log("Mission resumed.", "t"); openChoice(); } catch (e) { await enterHub("missions"); fail(e); } }
$("resumeBtn").addEventListener("click", resumeMission);
$("forfeitHub").addEventListener("click", async () => { try { await api("POST", `/api/battles/${me.activeBattle.id}/forfeit`); await loadMe(); renderHub(); toast("Mission forfeited."); } catch (e) { fail(e); } });

/* ---------- strategy script ---------- */
const SAMPLE = `// Runs at the start of each of your turns in missions.
// Return the id of a technique in your loadout, or "focus".
// me / foe have: hp, maxHp, energy, burn, stunned, guarding, charging, hidden
// me.can("fireball") is true when it's equipped, affordable and off cooldown.

if (foe.charging) {
  if (me.can("thunderpalm")) return "thunderpalm"
  return me.can("shuriken") ? "shuriken" : "guard"
}
if (me.hp < me.maxHp * 0.35 && me.can("meditate")) return "meditate"
if (me.can("voidlotus")) return "voidlotus"
if (me.can("phoenix")) return "phoenix"
if (foe.guarding && me.can("windblade")) return "windblade"
if (me.can("fireball") && foe.burn === 0) return "fireball"
if (me.energy < 20 && me.hp < me.maxHp * 0.6 && me.can("guard")) return "guard"
return me.can("strike") ? "strike" : "focus"
`;
const store = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* storage blocked */ } } };
const stratEl = $("strategy"), stratMsg = $("stratMsg"); stratEl.value = store.get("koda-strategy-v3") || SAMPLE;
stratEl.addEventListener("input", () => store.set("koda-strategy-v3", stratEl.value));
const view = f => ({ hp: f.hp, maxHp: f.maxHp, energy: f.energy, burn: f.status.burn || 0, stunned: !!f.status.stun, guarding: !!f.status.guard, charging: !!f.status.charging, hidden: !!f.status.smoke });
function runStrategy(live) {
  const P = you(), E = Engine.bySide("e"), ids = myMoves().map(m => m.id);
  try {
    if (!P || !E) throw new Error("Start a mission to test the script.");
    const id = new Function("me", "foe", stratEl.value)({ ...view(P), can: x => ids.includes(x) && canUse(P, x) }, view(E));
    if (!ids.includes(id)) throw new Error(`Returned ${JSON.stringify(id)}, which isn't in your loadout (${ids.join(", ")}).`);
    if (!canUse(P, id)) throw new Error(`Returned "${id}", but it isn't available: ${whyNot(P, id).toLowerCase()}.`);
    stratMsg.className = "strat-msg"; stratMsg.textContent = `The script picks "${id}".`; return { ok: true, id };
  } catch (e) { stratMsg.className = "strat-msg err"; stratMsg.textContent = (e.name === "SyntaxError" ? "Syntax error: " : "") + e.message + (live ? "\nAutoplay is off. Fix the script and switch it back on." : ""); if (live) { $("autoDrawer").hidden = false; log("Script error. Autoplay is off.", "w"); } return { ok: false }; }
}
$("testStrat").addEventListener("click", () => runStrategy(false));
$("resetStrat").addEventListener("click", () => { stratEl.value = SAMPLE; store.set("koda-strategy-v3", null); stratMsg.className = "strat-msg"; stratMsg.textContent = "Example restored."; });
$("auto").addEventListener("change", () => { if ($("auto").checked && choiceOpen && !busy) { const r = runStrategy(true); if (r.ok) choose(r.id); else $("auto").checked = false; } });

/* ---------- boot ---------- */
(async () => {
  renderMute();
  try { await Engine.load(p => { $("bootBar").style.width = Math.round(p * 100) + "%"; }); }
  catch (e) { console.error(e); $("bootMsg").textContent = "The 3D models could not be loaded. Check your connection and reload the page."; return; }
  try {
    await loadMe(); const want = location.hash.slice(1); await enterHub(TABS.includes(want) ? want : "play");
    if (me.inRoom) openStream();
  } catch (e) { showAuth(); if (e.status !== 401) $("authError").textContent = e.message; }
})();
