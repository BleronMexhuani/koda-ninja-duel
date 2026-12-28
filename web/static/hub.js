// The menus around the fighting: duels, missions, techniques, wardrobe, rewards and ranking.
import { $, el, btn, img, roman, num, brief, plural, coin, price, purse, askOf, inWords, lacks, named, glyphs, bondOf, shape, formName, grownOf, crest, gradeMark, GRADES, api, toast, fail, show, phone, S, ELEMENT, GLYPH, NATURES, COMBOS, COMBO_TEXT, STATE, plays, cond, tech, facts, energyText, waitText } from "./ui.js";
import { trainTab } from "./train.js";
import { naturesView, openNatures, unchosen, formsView, examsTab } from "./rites.js";
import { shopTab, shopNews } from "./shop.js";
import { workshopTab, wireWorkshop, drops, mark, stepOf, news as workNews, say as workSay } from "./workshop.js";
import * as Village from "./village.js";
import { firstStep, armed, countdown, newcomer } from "./first.js";
import { inviteLink } from "./card.js";
const Engine = window.KodaEngine, TABS = ["village", "fight", "techniques", "training", "wardrobe", "workshop", "rewards", "shop", "ranking"];
const V = { tab: "village", fight: "", school: "all", open: "", kind: "outfit", page: -1, try: null, run: 0, rite: false, el: "", q: "", now: false, cut: "" }; // what is open right now
let on = {}; export const wire = h => { on = h; }; // battle and room actions, handed over by app.js

export async function loadMe() { S.me = await api("GET", "/api/me"); return S.me; }
export async function enterHub(tab, known) { if (!known) await loadMe(); S.fight = null; V.try = null; V.open = ""; show("hub"); select(tab || V.tab); }
export async function refresh() { await loadMe(); render(); }
export const tryOut = natures => armed(natures, on);
S.reload = refresh; export const startExam = (e, b) => on.mission({ id: `exam:${e.id}:${e.stage}` }, b);
// Asks before something is spent. go is the button, so that a deal can hold it down
export function ask(title, text, yes, act, more) { const d = $("askDialog"), old = $("askGo"), b = btn("primary big", yes, async () => { try { await act(b); } finally { if (!b.dataset.stay) d.close(); } }); b.id = "askGo"; old.replaceWith(b); $("askTitle").textContent = title; $("askText").textContent = text; $("askText").hidden = !text; $("askMore").replaceChildren(...(more || [])); d.showModal(); return b; }
$("askNo").addEventListener("click", () => $("askDialog").close());
export const look = id => { select("techniques"); open(id); };
$("meGemsB").addEventListener("click", () => { Engine.sfx("click"); select("shop"); });
const inHub = () => document.body.dataset.view === "hub";

/* ---------- the ninja beside the menu ---------- */
export function layout() {
  if (!inHub() || V.tab === "village") return; const d = $("detail"), H = innerHeight, p = $("panel").getBoundingClientRect(), t = document.querySelector(".top").offsetHeight;
  const y = $("tray"), buy = y.hidden ? 0 : y.offsetHeight + 8; if (phone()) Engine.setInset({ firm: true, top: t, bottom: H - p.top - (parseFloat(getComputedStyle($("panel"), "::before").height) || 0) + buy }); else { const low = innerHeight < 480; Engine.setInset({ firm: true, top: t, left: p.right, bottom: !d.hidden && !low ? H - d.getBoundingClientRect().top : buy * .8 }); }
}
addEventListener("resize", () => requestAnimationFrame(() => { layout(); if (inHub() && V.tab === "wardrobe" && V.kind !== "colours") shelve(); }));
export function stand(look = V.try || S.me.player.look, o = {}) { V.run++; layout(); return Engine.showcase(look, { theme: Village.time(), zoom: 0, ...o }); }

/* ---------- frame ---------- */
export function select(tab) {
  if (!TABS.includes(tab)) tab = "village"; const from = V.tab, home = tab === "village"; V.tab = tab; V.rite = false; document.body.dataset.tab = tab; V.page = -1; V.open = ""; if (tab !== "wardrobe") V.try = null; $("panel").scrollTop = 0;
  if (location.hash !== "#" + tab) history[from === "village" && !home && inHub() ? "pushState" : "replaceState"](null, "", "#" + tab); // so that Back leads to the village
  document.querySelector(".hub").classList.remove("going"); render();
  if (home) { V.run++; Village.open(from).then(() => { if (inHub() && V.tab === "village") Engine.stop(); }); return; }
  Engine.start(); Village.close(); stand(undefined, tab === "wardrobe" && from !== tab ? zoomFor() : {});
}
Village.init(tab => { Engine.sfx("click"); select(tab); });
$("homeB").addEventListener("click", () => { Engine.sfx("click"); select("village"); });
addEventListener("popstate", () => { const t = location.hash.slice(1); if (inHub() && TABS.includes(t) && t !== V.tab) select(t); });
addEventListener("keydown", e => { if (!inHub() || e.target.closest("input,textarea") || document.querySelector("dialog[open]")) return; if (e.key === "Escape" && V.tab !== "village") { if (!$("detail").hidden) return; select("village"); } else if (V.tab === "village" && e.key >= "1" && e.key <= "8") document.querySelectorAll(".signs button")[e.key - 1].click(); });
new MutationObserver(() => { if (!inHub()) { Village.close(); Engine.start(); } }).observe(document.body, { attributes: true, attributeFilter: ["data-view"] }); // a fight needs the stage back
// What each sign says under the name, and whether something new waits behind the door
function signs() {
  const me = S.me, p = me.player, gifts = (me.gift.taken ? 0 : 1) + [...me.goals, ...me.daily, ...me.weekly].filter(claimable).length + (me.back ? 1 : 0), pts = spare(), known = me.techniques.filter(t => t.owned).length, done = me.missions.filter(m => m.clears).length;
  const say = { fight: me.activeBattle ? "A fight is waiting" : done < me.missions.length ? `Story ${done} of ${me.missions.length}` : `Tower, floor ${me.tower.next.id.split(":")[1]}`, techniques: unchosen() ? "Choose your natures" : `${known} of ${me.techniques.length} learned`, training: pts > 0 ? plural(pts, "point") + " to spend" : "Nature training", wardrobe: `${me.wardrobe.filter(i => i.owned).length} pieces`, workshop: workSay(), rewards: gifts ? `${gifts} waiting` : "All collected", shop: p.member ? "Storm Circle" : "Gems and more", ranking: `Rating ${p.rating}` };
  const news = { fight: !!me.activeBattle, techniques: unchosen(), training: pts > 0, workshop: workNews(), rewards: gifts > 0, shop: shopNews() };
  for (const b of document.querySelectorAll(".signs button")) { b.querySelector("small").textContent = say[b.dataset.tab]; b.classList.toggle("news", !!news[b.dataset.tab]); }
}
// One thing worth doing now, for somebody who stands in the village and wonders
function nextStep() {
  const me = S.me, m = me.missions.find(x => x.unlocked && !x.clears), exam = me.exams?.find?.(x => x.open && !x.passed); let pic = "", head, text, go, over = ""; const first = !me.activeBattle && firstStep(on);
  if (me.activeBattle) { pic = "clash"; head = `You are still fighting ${me.activeBattle.enemy}`; text = "Go on where you left off."; go = btn("primary", "Resume", on.resume); }
  else if (first) ({ over, head, text, go } = first);
  else if (unchosen()) { head = "Choose your natures"; text = "Two of five. They decide which techniques you can learn."; go = btn("primary", "Choose", () => select("techniques")); }
  else if (me.back) { head = "Welcome back"; text = "Hana kept something for you while you were away."; go = btn("primary", "Collect", () => select("rewards")); }
  else if (!me.gift.taken) { head = "Today's gift is here"; text = "It grows with every day you come back."; go = btn("primary", "Collect", () => select("rewards")); }
  else if (m) { head = m.name; text = m.brief; go = btn("primary", "Fight", () => on.mission(m, go)); }
  else if (!me.contract.done) { pic = me.contract.enemy; head = me.contract.name; text = me.contract.brief; go = btn("primary", "Fight", () => on.mission(me.contract, go)); }
  else { const n = me.tower.next.id.split(":")[1]; head = `Tower, floor ${n}`; text = "Every floor is stronger than the last, and your wounds come with you."; go = btn("primary", "Climb", () => { V.fight = "tower"; select("fight"); }); }
  const b = $("next"); b.replaceChildren(el("div", "grow", el("span", "over", over || (me.activeBattle ? "Unfinished" : m && me.gift.taken && !unchosen() ? "Next in the story" : "Next")), el("h3", "", head), el("p", "", text)), go);
}
export const spare = () => [S.me.paths, S.me.body].reduce((k, P) => k + P.points - Object.values(P.split || {}).reduce((n, x) => n + x, 0), 0);
const claimable = g => !g.claimed && g.have >= g.need;
export function render() {
  const me = S.me; if (!me || !inHub()) return; const p = me.player;
  $("meLevel").textContent = p.level; $("meName").replaceChildren(named(p.username, { grade: me.grade, member: p.member })); $("meGems").textContent = brief(p.gems || 0); $("meRyo").textContent = brief(p.ryo); $("meTokens").textContent = brief(p.tokens); $("meXp").style.transform = `scaleX(${p.xpInto / p.xpNeed})`; $("meXp").parentNode.title = `${p.xpInto} of ${p.xpNeed} experience`;
  const home = V.tab === "village"; $("homeB").hidden = home; $("panel").hidden = home; $("next").hidden = !home; $("saveMe").hidden = !p.guest; if (home) { $("detail").hidden = $("tray").hidden = true; signs(); nextStep(); return; }
  const top = $("panel").scrollTop; const kids = { fight: fightTab, techniques: techTab, training: () => trainTab(render), wardrobe: wardrobeTab, workshop: workshopTab, rewards: rewardsTab, shop: shopTab, ranking: rankingTab }[V.tab](); $("panel").replaceChildren(...(V.tab === "wardrobe" ? kids : [el("div", "sheet", ...kids)])); $("panel").scrollTop = top; if (V.tab === "wardrobe" && V.kind !== "colours") shelve(); renderDetail(); $("saveMe").hidden = !p.guest; const t = V.tab === "wardrobe" ? tray(V.try || p.look) : null; $("tray").hidden = !t; if (t) $("tray").replaceChildren(...t.childNodes); layout();
}
const segment = (items, cur, pick) => { const s = el("div", "seg"); s.setAttribute("role", "tablist"); for (const [id, name] of items) { const b = btn("", name, () => { Engine.sfx("click"); pick(id); }); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", id === cur); s.append(b); } requestAnimationFrame(() => { const on = s.querySelector("[aria-selected=true]"); if (on && s.scrollWidth > s.clientWidth) s.scrollLeft = on.offsetLeft - s.offsetLeft - (s.clientWidth - on.offsetWidth) / 2; const ends = () => { s.classList.toggle("more", s.scrollLeft + s.clientWidth < s.scrollWidth - 4); s.classList.toggle("past", s.scrollLeft > 4); }; ends(); s.addEventListener("scroll", ends, { passive: true }); }); return s; };
// The painted head of a page: a view of the world, what the page is, and what matters there today
const scene = (pic, title, text, ...more) => { const s = el("header", "scene"), v = img(pic); v.alt = ""; s.append(v, el("div", "", el("h2", "", title), el("p", "", text), ...more)); return s; };
const pips = (n, of, name) => { const p = el("span", "pips"); p.setAttribute("role", "img"); p.setAttribute("aria-label", name); for (let i = 0; i < of; i++) p.append(el("i", i < n ? "on" : "")); return p; };
const stick = (...k) => el("div", "stick", ...k);
// Another category starts at its first entry, without sending somebody who has scrolled all the way back up
function toTabs() { const p = $("panel"), s = p.querySelector(".stick"); if (!s) return; s.style.position = "static"; const y = s.offsetTop + s.offsetParent.offsetTop * (s.offsetParent !== p ? 1 : 0) - 8; s.style.position = ""; p.scrollTop = Math.min(p.scrollTop, y); }
// Runs one purchase or claim, then shows the new state
export async function deal(b, call, said, after) { b.disabled = true; try { const r = await call(); await loadMe(); after?.(r); render(); Engine.sfx("gong"); toast(said(r)); } catch (e) { fail(e); b.disabled = false; await loadMe().then(render).catch(() => {}); } }
const shortBy = t => lacks(askOf(t));
wireWorkshop({ deal, ask, stand, segment, scene, stick, render, toTabs, fight: (m, b) => on.mission(m, b) });

/* ---------- a guest keeps the fighter ---------- */
const keepBar = () => el("div", "note-bar keep", el("div", "grow", el("b", "", S.me.solo ? "Name your fighter" : "Keep this fighter"), el("div", "dim", S.me.solo ? `Right now you are ${S.me.player.username}.` : "Choose a name and a password, and you can play on any device.")), btn("primary", S.me.solo ? "Choose a name" : "Save", () => $("saveMe").click()));

/* ---------- fight ---------- */
function fightTab() {
  const me = S.me, out = []; V.fight ||= newcomer() ? "story" : "duels"; if (me.player.guest && me.player.xp > 0) out.push(keepBar());
  if (S.room && S.room.state === "lobby") return [...out, lobby()];
  if (me.activeBattle) { const n = el("div", "note-bar", el("div", "grow", el("b", "", `You are still fighting ${me.activeBattle.enemy}.`))); n.append(btn("primary", "Resume", on.resume), btn("soft", "Give up", async e => deal(e.currentTarget, () => api("POST", `/api/battles/${me.activeBattle.id}/forfeit`), () => "You gave up that fight."))); out.push(n); }
  out.push(stick(segment([["duels", "Duels"], ["story", "Story"], ["contract", "Contract"], ["tower", "Tower"], ["hunts", "Hunts"], ["exams", "Exams"]], V.fight, id => { V.fight = id; toTabs(); render(); })));
  if (["story", "contract", "hunts"].includes(V.fight)) out.push(allies()); return out.concat({ duels, story, contract, tower, hunts, exams: examsTab }[V.fight]());
}
// Who comes along: one of the people of the story, or a friend's fighter
const allyPic = a => { const p = el("span", "ally-pic", img(a.friend ? `img/t/${a.move}.webp` : `img/e/${a.id}.webp`)); return p; };
function allies() {
  const A = S.me.allies, a = A.list.find(x => x.id === A.chosen), box = el("article", "ally-bar"), head = el("div", "ally-now", allyPic(a), el("div", "grow", el("b", "", a.name, " stands by"), el("span", "dim", A.left ? `Comes once a fight with ${tech(a.move).name}. ${plural(A.left, "call")} left today.` : "No calls left today. They come again tomorrow.")), btn("soft", V.ally ? "Done" : "Change", () => { V.ally = !V.ally; render(); })); box.append(head); if (!V.ally) return box;
  const pick = (x, b) => deal(b, () => api("PUT", "/api/ally", { id: x.id }), () => `${x.name} stands by.`);
  const row = x => { const b = btn("ally" + (x.id === a.id ? " on" : ""), null, () => x.id !== a.id && pick(x, b)); b.disabled = !!x.need; b.append(allyPic(x), el("span", "grow", x.friend ? named(x.name, x) : el("b", "", x.name), el("span", "dim", x.need ? `Win "${x.need}" first` : (x.level ? `Level ${x.level}, ` : "") + tech(x.move).name))); if (!x.friend) return b; const o = btn("icon", "×", e => deal(e.currentTarget, () => api("DELETE", `/api/friends/${encodeURIComponent(x.name)}`), () => `${x.name} is off your list.`)); o.setAttribute("aria-label", `Take ${x.name} off the list`); return el("div", "ally-row", b, o); };
  const mates = A.list.filter(x => x.friend); box.append(el("h4", "", "People of the story"), el("div", "ally-list", ...A.list.filter(x => !x.friend).map(row)));
  if (!S.me.solo) { const f = el("form", "join"), i = el("input"), go = el("button", "soft", "Add"); i.placeholder = "Name of a player"; i.maxLength = 20; i.autocomplete = "off"; i.className = "link"; i.setAttribute("aria-label", "Name of a player"); f.append(i, go); f.addEventListener("submit", e => { e.preventDefault(); const n = i.value.trim(); if (n) deal(go, () => api("POST", "/api/friends", { name: n }), () => `${n} is on your list.`); });
    box.append(el("h4", "", "Your friends' fighters"), mates.length ? el("div", "ally-list", ...mates.map(row)) : el("p", "dim", "Nobody yet. Add a player, and their fighter can help you with its strongest attack."), f, el("p", "dim", `When others call your fighter, you earn ${A.pay} ryo each time, up to ${A.payMost} a day.` + (A.lent ? ` Today: ${plural(A.lent, "call")}, ${Math.min(A.payMost, A.lent * A.pay)} ryo.` : ""))); }
  return box;
}
// The story by chapters: the one you are in is open, the others fold away
function story() {
  const me = S.me, of = i => me.missions.filter(m => m.chapter === i + 1); V.chapter ??= -1;
  const next = me.missions.filter(m => m.unlocked && !m.clears).slice(0, 2), bar = el("p", "dim", "Every mission has two vows. Keep one and it pays 100 ryo and a token, once.");
  return [...(next.length ? [el("h2", "", "Next up"), el("div", "list", ...next.map(mission)), el("h2", "", "Chapters")] : []), bar, ...me.chapters.map((c, i) => {
    const list = of(i), done = list.filter(m => m.clears).length, vows = list.flatMap(m => m.vows || []), kept = vows.filter(v => v.kept).length, open = V.chapter === i, shut = !list[0].unlocked;
    const b = btn("chapter" + (open ? " open" : "") + (shut ? " locked" : ""), null, () => { Engine.sfx("click"); V.chapter = open ? -1 : i; render(); }); b.setAttribute("aria-expanded", open);
    b.append(img(`img/e/${list.at(-1).enemy}.webp`), el("span", "", el("small", "", `Chapter ${roman(i + 1)}`), el("b", "", c.name), el("span", "dim", c.text), shut ? el("span", "count", list[0].lockReason) : el("span", "count", `${done} of ${list.length} missions, ${kept} of ${vows.length} vows`), meter(done / list.length)));
    return el("section", "part", b, open ? el("div", "list", ...list.map(mission)) : "");
  })];
}
const meter = k => { const m = el("span", "meter"), i = el("i"); i.style.width = `${Math.round(k * 100)}%`; m.append(i); m.setAttribute("aria-hidden", "true"); return m; };
function contract() {
  const c = S.me.contract, e = c.enemyInfo, left = el("b", ""), day = new Date().getUTCDate(), tick = () => { if (new Date().getUTCDate() !== day) { if (left.isConnected) refresh().catch(fail); return; } const m = Math.max(0, Math.ceil((Date.UTC(new Date().getUTCFullYear(), new Date().getUTCMonth(), new Date().getUTCDate() + 1) - Date.now()) / 6e4)); left.textContent = m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`; if (!left.dataset.on || left.isConnected) { left.dataset.on = 1; setTimeout(tick, 15000); } }; tick();
  const pay = el("div", "prize", coin("ryo", c.ryo), c.tokens ? coin("tokens", c.tokens) : "", c.gems ? coin("gems", c.gems) : ""), b = btn(c.done ? "soft big" : "primary big", c.done ? "Done today" : `Fight ${e.name}`, () => on.mission(c, b)); b.disabled = c.done || !c.unlocked || !!S.me.activeBattle || !!S.room;
  const poster = el("article", "poster" + (c.done ? " done" : ""), img(`img/e/${c.enemy}.webp`), el("div", "", el("span", "rank " + c.rank, c.rank), el("h3", "", e.name), el("p", "dim", `${e.maxHp} health`), el("h4", "", "The catch"), el("p", "", c.brief), el("h4", "", "It pays"), pay, c.unlocked ? b : el("span", "lock", c.lockReason)));
  return [scene("img/vista-storm-m.webp", "Today's contract", "One a day, made out to you. If you lose, you can try again.", el("p", "left", c.done ? "The next one comes in " : "Open for another ", left)), poster];
}
function duels() {
  const mode = (m, name, text, pic) => { const b = btn("mode", null, () => { Engine.sfx("click"); on.room({ mode: m }); }); b.append(img(pic), el("span", "", el("b", "", name), text)); b.disabled = !!S.me.activeBattle; return b; };
  const f = el("form", "join"), i = el("input"); i.placeholder = "Room code"; i.maxLength = 5; i.autocomplete = "off"; i.autocapitalize = "characters"; i.setAttribute("aria-label", "Room code"); const go = el("button", "soft", "Join"); f.append(i, go); f.addEventListener("submit", e => { e.preventDefault(); const code = i.value.trim().toUpperCase(); if (code) on.room({ code }); });
  const p = S.me.player, record = `Rating ${p.rating}, ${plural(p.duelWins, "win")} and ${plural(p.duelLosses, "loss", "losses")}.`;
  if (S.me.solo) return [el("h2", "", "Against real people"), ...online(), el("h2", "", "Against the computer"), el("div", "modes", mode("1v1", "1 vs 1", "You against one opponent", "img/t/bolt.webp"), mode("2v2", "2 vs 2", "The computer fights beside you too", "img/t/starfall.webp")), el("p", "dim", record)];
  if (!S.crowd) crowd().catch(() => {});
  return [el("div", "modes", mode("1v1", "1 vs 1", "Against one other player", "img/t/fallingleaf.webp"), mode("2v2", "2 vs 2", "You and a partner", "img/t/moonslash.webp")),
    el("p", "crowd", el("i"), el("span", "", crowdText())), el("div", "record", ...[["Rating", p.rating], [p.duelWins === 1 ? "Win" : "Wins", p.duelWins], [p.duelLosses === 1 ? "Loss" : "Losses", p.duelLosses]].map(([k, v]) => el("div", "", el("b", "", String(v)), el("span", "dim", k)))), el("p", "dim", "If nobody comes, bots take the free seats."),
    el("h2", "", "Play with friends"), el("div", "row", btn("soft", "Private 1 vs 1", () => on.room({ mode: "1v1", private: true })), btn("soft", "Private 2 vs 2", () => on.room({ mode: "2v2", private: true }))), f, ...alone()];
}
// While nobody is there: what else there is to fight
function alone() {
  const me = S.me, m = me.missions.find(x => x.unlocked && !x.clears), list = [m, me.contract.done ? null : me.contract, m ? null : me.tower.next].filter(Boolean); return list.length ? [el("h2", "", "Against the computer"), el("div", "list", ...list.map(mission))] : [];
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
  body.append(el("h3", "", el("span", "rank " + m.rank, m.rank), m.name), el("p", "dim", m.brief)); if (m.unlocked && m.vows) body.append(el("ul", "vows", ...m.vows.map(v => el("li", v.kept ? "kept" : "", v.name)))); if (m.unlocked) body.append(drops(m)); body.append(act);
  if (!m.unlocked) act.append(el("span", "lock", m.lockReason));
  else {
    info.append(coin("ryo", m.ryo + (m.clears || m.mode ? 0 : m.firstBonus))); if (m.tokens) info.append(coin("tokens", m.tokens)); if (m.gems) info.append(coin("gems", m.gems)); info.append(el("span", "dim", `${e.name}, ${e.maxHp} health` + (m.bestTurns ? `, your best ${plural(m.bestTurns, "turn")}` : "")));
    const b = btn(m.clears || m.done ? "soft" : "primary", m.done ? "Done today" : m.clears ? "Again" : "Fight", () => on.mission(m, b)); b.disabled = m.done || !!S.me.activeBattle || !!S.room || (m.mode === "hunt" && !S.me.hunts.left); act.append(info, b);
  }
  row.append(img(`img/e/${m.enemy}.webp`), body); return row;
}
function tower() {
  const t = S.me.tower, n = +t.next.id.split(":")[1], keeper = Math.ceil(n / 5) * 5, hp = t.hp || S.me.player.maxHp;
  const climb = el("ol", "climb"); for (let i = keeper - 4; i <= keeper; i++) { const f = el("li", (i < n ? "done" : i === n ? "now" : "") + (i === keeper ? " warden" : ""), el("b", "", String(i)), el("span", "", i < n ? "Cleared" : i === n ? "You are here" : i === keeper ? "Keeper" : "")); climb.append(f); }
  const max = S.me.player.maxHp, life = el("div", "life", el("span", "dim", "Health you enter with"), el("b", "", `${Math.min(hp, max)} of ${max}`), meter(Math.min(1, hp / max)));
  return [scene("img/vista-night-m.webp", `Floor ${n}`, n === keeper ? "A keeper guards this floor." : `The next keeper waits on floor ${keeper}.`, el("p", "left", "Your highest floor is ", el("b", "", String(t.best)))), climb, life, mission(t.next),
    el("p", "dim", "The tower never ends, and each floor is harder. Your wounds come with you. Every fifth floor has a keeper who pays tokens the first time. If you fall, you start again below the last keeper you beat.")];
}
function hunts() { const h = S.me.hunts; const all = Math.max(h.left, S.me.player.member ? 5 : 3); return [scene("img/vista-dusk-m.webp", "Hunts", "Old opponents with a new strength. They pay tokens.", el("p", "left", pips(h.left, all, `${h.left} of ${all} hunts left`), h.left ? `${plural(h.left, "hunt", "hunts")} left today` : "No hunts left today. They return tomorrow.")), el("div", "list", ...h.list.map(mission))]; }
function lobby() {
  const room = S.room, box = el("div", "list"), two = room.mode === "2v2", sides = two ? ["a1", "b1", "a2", "b2"] : ["a1", "b1"], free = room.seats.filter(s => !s).length;
  box.append(el("h2", "", room.private ? `Private ${two ? "2 vs 2" : "1 vs 1"}` : free ? "Looking for players" : "Everyone is here"));
  if (room.private && free) {
    const link = inviteLink(room.code), share = navigator.share && !S.server, send = btn("primary", share ? "Invite a friend" : "Copy the invite link", async () => { try { if (share) await navigator.share({ title: "Koda", text: "Fight me in Koda", url: link }); else { await navigator.clipboard.writeText(link); toast("Link copied. Send it to your friend."); } } catch (e) { if (e.name !== "AbortError") toast(`The code is ${room.code}.`); } });
    box.append(el("div", "row", send, el("b", "code", room.code)), el("p", "dim", S.door?.guests === false ? "Your friend opens the link, chooses a name and a password, and is in the room. The code works too." : "Your friend opens the link and is in the room. No account needed. The code works too."));
  }
  if (S.fillAt && free) { const n = el("b", ""), tick = () => { if (!box.isConnected && n.textContent) return; n.textContent = Math.max(0, Math.ceil((S.fillAt - performance.now()) / 1000)); setTimeout(tick, 250); }; box.append(el("p", "fill", "If nobody comes, bots take the free seats in ", n, " s.")); tick(); }
  const seats = el("div", "seats", el("h4", "", "Team one"), el("h4", "", "Team two"));
  sides.forEach((side, i) => { const s = room.seats[i]; if (!s) { const b = btn("seat free", two ? "Free, sit here" : room.private ? "Waiting for your friend" : "Waiting for a player", async () => { try { await api("POST", "/api/arena/switch", { side }); } catch (e) { fail(e); } }); b.disabled = !two; seats.append(b); return; } seats.append(el("div", "seat" + (s.side === room.you ? " you" : ""), named(s.name, s), el("span", "dim", `Level ${s.level}, rating ${s.rating}`))); });
  const quick = room.private && !two && !free; if (quick && room.host) box.append(countdown(room)); if (room.seats.some(s => s?.lent && s.side === room.you)) box.append(el("p", "wel-lent", "You are new here, so Hana lends you four techniques for this duel."));
  const start = btn("primary big", free ? "Start with bots" : "Start the duel", async () => { try { await api("POST", "/api/arena/start"); } catch (e) { fail(e); } }); start.hidden = !room.host;
  box.append(seats, el("p", "dim", free ? "Duels with bots don't change your rating and pay less." : room.host ? "" : quick ? "The duel starts in a moment." : "Waiting for the host to start."), el("div", "row", start, btn("soft big", "Leave", on.leave))); return box;
}

/* ---------- techniques ---------- */
const mine = () => S.me.techniques.filter(t => t.slot != null).sort((a, b) => a.slot - b.slot);
function techTab() {
  if (unchosen()) return naturesView(); if (V.rite) return naturesView(() => { V.rite = false; render(); }); const me = S.me, eq = mine(), slots = el("div", "slots");
  for (let i = 0; i < me.maxSlots; i++) { const t = eq[i], b = btn("slot" + (t && t.id === V.open ? " on" : ""), null, () => open(t.id)); if (t) { b.append(img(`img/t/${t.id}.webp`)); b.title = t.name; b.setAttribute("aria-label", t.name); } else b.disabled = true; slots.append(b); }
  const grid = el("div", "grid"), count = el("span", "dim"), P = me.player, can = t => !t.owned && !t.locked && !t.closed && (P.ryo >= (t.price || 0) && P.tokens >= (t.tokens || 0) && P.gems >= (t.gems || 0));
  const fill = () => { const q = V.q.trim().toLowerCase(), list = me.techniques.filter(t => (V.school === "all" || (V.school === "mine" ? t.owned : t.school === V.school)) && (!V.el || t.element === V.el || t.with === V.el) && (!V.now || can(t)) && (!q || `${t.name} ${t.desc} ${(t.effects || []).map(e => cond(e.id).name).join(" ")} ${t.prey ? cond(t.prey).name : ""}`.toLowerCase().includes(q))).sort((a, b) => b.owned - a.owned || !!a.closed - !!b.closed || a.locked - b.locked || (a.tokens || 0) - (b.tokens || 0) || a.price - b.price); grid.replaceChildren(...list.map(card)); if (!list.length) grid.append(el("p", "dim none-here", "Nothing fits. Try another word or take a filter off.")); count.textContent = plural(list.length, "technique", "techniques"); };
  const kinds = el("div", "kinds"), find = el("input", "find"); find.type = "search"; find.placeholder = "Search, for example burn or shark"; find.value = V.q; find.setAttribute("aria-label", "Search techniques"); find.addEventListener("input", () => { V.q = find.value; fill(); });
  for (const e of ["fire", "wind", "storm", "earth", "water", "steel", "spirit", "void", "illusion"]) { const b = btn("glyph", GLYPH[e], () => { V.el = V.el === e ? "" : e; for (const x of kinds.children) x.setAttribute("aria-pressed", x.dataset.e === V.el); Engine.sfx("click"); fill(); }); b.dataset.e = e; b.title = ELEMENT[e]; b.setAttribute("aria-label", ELEMENT[e]); b.setAttribute("aria-pressed", V.el === e); kinds.append(b); }
  const now = btn("soft small" + (V.now ? " on" : ""), "I can learn now", () => { V.now = !V.now; now.classList.toggle("on", V.now); now.setAttribute("aria-pressed", V.now); Engine.sfx("click"); fill(); }); now.setAttribute("aria-pressed", V.now); fill();
  return [el("div", "row", el("h2", "grow", "Techniques"), btn("soft", "How fighting works", () => open("?"))), slots, el("div", "row own-row", el("span", "dim", "Natures"), ...me.natures.chosen.map(n => { const g = el("span", "glyph", GLYPH[n]); g.dataset.e = n; g.title = ELEMENT[n]; return g; }), btn("soft small", me.natures.chosen.length < me.natures.limit ? "Choose another" : "Change", () => { openNatures(); V.rite = true; V.open = ""; render(); }), el("span", "grow"), ...sets()), stick(segment([["all", "All"], ["mine", "Yours"], ["body", "Body"], ["nature", "Nature"], ["illusion", "Genjutsu"], ["support", "Support"]], V.school, id => { V.school = id; toTabs(); render(); })), el("div", "sift", kinds, now, find),
    el("p", "dim", `You take up to ${me.maxSlots} techniques into a fight. The attack with your weapon is always there and needs no slot. Tap one to see it performed. `, count), grid];
}
function card(t) {
  const b = btn("tcard" + (t.id === V.open ? " on" : "") + (t.locked && !t.owned ? " locked" : "") + (t.closed && !t.owned ? " closed" : "") + (rare(t) ? " rare" : ""), null, () => open(t.id)); b.dataset.e = t.element; const g = glyphs(t);
  b.append(img(`img/t/${t.id}.webp`), g, el("span", "t", el("h3", "", formName(t, t.form)), el("span", "f", el("span", "", energyText(shape(t, t.form))), t.owned ? el("span", "own", t.id === "strike" ? "Always ready" : t.slot != null ? "Equipped" : `Rank ${roman(t.rank)}`) : t.closed ? el("span", "lock", `Only ${ELEMENT[(t.with && S.me.natures.chosen.includes(t.element) ? t.with : t.element)]}`) : t.locked ? el("span", "lock", "Locked") : prices(t)))); if (t.awake || grownOf(t.id)) { b.classList.add(t.awake ? "awake" : "grows"); b.title = t.awake ? "Awakened" : "Can be awakened"; } return b;
}
// A price, and what may be paid instead
const has = p => !!(p && (p.ryo || p.tokens || p.gems)), prices = t => { const s = price(t); if (has(t.or)) s.append(el("span", "or", "or"), purse(t.or)); return s; };
const rare = t => !!(t.with || t.gems || t.reqGoal || (t.tokens || 0) >= 25);
// Saved loadouts: a tap puts one on, a tap on a free one keeps what you wear now
function sets() {
  const T = S.me.treasury, now = mine().map(t => t.id), out = []; for (let i = 0; i < Math.min(T.setLimit + (S.me.player.member ? 0 : 1), T.setMost); i++) { const s = T.sets?.[i]?.filter(id => id !== "strike"), shut = i >= T.setLimit, same = s && s.length === now.length && s.every((x, k) => x === now[k]), b = btn("chip" + (same ? " on" : ""), String(i + 1), async () => { if (shut) { toast(`Members keep ${T.setMost} loadouts.`); return; } if (!s?.length) return deal(b, () => api("PUT", `/api/sets/${i}`, { slots: now }), () => `Saved as loadout ${i + 1}.`); if (same) return; ask(`Loadout ${i + 1}`, s.map(id => tech(id).name).join(", "), "Put it on", go => deal(go, () => api("PUT", "/api/loadout", { slots: s }), () => `Loadout ${i + 1} is on.`), [btn("soft", "Keep what I have on now here instead", () => { $("askDialog").close(); deal(b, () => api("PUT", `/api/sets/${i}`, { slots: now }), () => `Saved as loadout ${i + 1}.`); })]); });
    if (shut) b.classList.add("shut"); if (!s?.length) b.classList.add("empty"); b.title = shut ? "For members" : s?.length ? s.map(id => tech(id).name).join(", ") : "Free: tap to keep your loadout"; b.setAttribute("aria-label", `Loadout ${i + 1}. ${b.title}`); out.push(b); }
  return [el("span", "dim", "Loadouts"), ...out];
}
function open(id) { V.open = id; V.grown = false; Engine.sfx("click"); render(); $("detail").scrollTop = 0; if (id !== "?") preview(id); }
function closeDetail() { V.open = ""; render(); stand(); }
function renderDetail() {
  const d = $("detail"); d.hidden = !V.open || V.tab !== "techniques"; if (d.hidden) { d.replaceChildren(); return; }
  const x = btn("close", "×", closeDetail); x.setAttribute("aria-label", "Close"); if (V.open === "?") { d.replaceChildren(el("header", "", el("div", "", el("h2", "", "How fighting works")), x), guide()); return; }
  const t = S.me.techniques.find(k => k.id === V.open), g = glyphs(t), act = el("div", "row"), rank = t.rank || 1, more = t.owned && rank < S.me.maxRank; d.dataset.e = t.element;
  if (!t.owned) { if (t.locked) act.append(el("span", "lock grow", t.lockReason), prices(t)); else {
    const two = has(t.or), buy = (p, gems) => { const b = btn("primary", two ? "" : "Buy", () => deal(b, () => api("POST", "/api/shop/buy", { technique: t.id, gems }), () => `You learned ${t.name}.`)); b.append(purse(p)); b.setAttribute("aria-label", `Buy for ${inWords(p)}`); b.disabled = !!lacks(p); return b; }, list = [buy(askOf(t), false), ...(two ? [buy(t.or, true)] : [])];
    if (two) act.append(el("span", "dim", "Buy for"), list[0], el("span", "dim", "or"), list[1]); else act.append(list[0]); if (list.every(b => b.disabled)) act.append(el("span", "dim grow", shortBy(t))); } }
  else {
    const eq = mine().map(k => k.id), has = eq.includes(t.id), b = btn(has ? "soft" : "primary", has ? "Take off" : "Equip", () => deal(b, () => api("PUT", "/api/loadout", { slots: has ? eq.filter(k => k !== t.id) : [...eq, t.id] }), () => (S.room ? "Saved. It counts from your next room." : has ? `${t.name} stays home.` : `${t.name} is equipped.`))); b.disabled = has ? eq.length < 2 : eq.length >= S.me.maxSlots; if (t.id === "strike") act.append(el("span", "dim grow", "Always with you. It takes no slot.")); else act.append(b);
    if (more && t.upgradeCost) { const u = btn("soft", `Rank ${roman(t.rank + 1)}`, () => deal(u, () => api("POST", `/api/techniques/${t.id}/upgrade`), r => `${t.name} is now rank ${roman(r.rank)}.`)); u.append(coin("ryo", t.upgradeCost)); u.title = "Each rank adds 12% to damage and healing, except in duels"; u.disabled = S.me.player.ryo < t.upgradeCost; act.append(u); }
    if (!has && b.disabled && t.id !== "strike") act.append(el("span", "dim grow", `All ${S.me.maxSlots} slots are full. Take one off first.`));
  }
  act.append(btn("soft", "Show again", () => { V.grown = false; preview(t.id); }));
  d.replaceChildren(el("header", "", g, el("div", "", el("h2", "", formName(t, t.form)), el("span", "dim", [ELEMENT[t.element] + (t.with ? ` and ${ELEMENT[t.with].toLowerCase()}` : ""), rare(t) ? "rare" : "", t.owned ? `rank ${roman(t.rank)}` : "", t.awake ? "awakened" : ""].filter(Boolean).join(", "))), x), act, el("p", "", t.desc), ...sheet(shape(t, t.form), rank), more || t.rank > 1 ? el("p", "dim", "Ranks count in missions, the tower, hunts and exams. In duels every technique has rank I.") : "", ...growth(t), ...formsView(t));
}
// The few techniques that can become a greater version of themselves
function growth(t) {
  const a = grownOf(t.id); if (!a) return []; const box = el("div", "growth"), row = el("div", "row"); box.dataset.e = t.element;
  if (t.awake) { box.append(el("b", "", "Awakened"), el("p", "", a.text)); return [box]; }
  const need = S.me.player.level < a.reqLevel ? `Needs level ${a.reqLevel}.` : !t.owned ? "Learn the technique first." : t.rank < S.me.awakenRank ? `Raise it to rank ${roman(S.me.awakenRank)} first.` : lacks({ tokens: a.tokens }), see = btn("soft", V.grown ? "See it as it is" : "See it awakened", () => { V.grown = !V.grown; render(); preview(t.id); });
  const go = btn("primary", "Awaken", () => deal(go, () => api("POST", `/api/techniques/${t.id}/awaken`), () => `${a.to.name} is yours.`)); go.append(coin("tokens", a.tokens)); go.disabled = !!need; row.append(go, see); if (need) row.append(el("span", "dim grow", need));
  const old = facts(t).map(f => f[1]), fresh = facts(a.to).filter(f => !old.includes(f[1])), ul = el("ul", "facts"); for (const [k, text] of fresh) ul.append(el("li", k === "dmg" ? "dmg-f" : k, text));
  box.append(el("span", "dim", "Can awaken into"), el("b", "", a.to.name), el("p", "", a.text), ul, row); return [box];
}
// The numbers of a technique, what it does to whom, and what it combines with
function sheet(t, rank) {
  const all = facts(t, rank), dmg = all.find(f => f[0] === "dmg"), stat = (k, v) => el("div", "", el("span", "dim", k), el("b", "", v)), you = f => /good|self/.test(f[0]), out = [];
  const reach = t.area === "enemies" ? "Every opponent" : t.area === "team" ? "Your team" : t.attack || t.hits ? (t.melee ? "Close" : "From afar") : "Yourself", k = (1 + .12 * (rank - 1)) * (1 + (t.might || 0)), n = x => Math.round(x * k);
  out.push(el("div", "stats", stat(t.lo ? "Damage" : t.heal ? "Heals" : "Damage", t.lo ? (t.hits > 1 ? `${t.hits} × ${n(t.lo)}–${n(t.hi)}` : `${n(t.lo)}–${n(t.hi)}`) : t.heal ? String(n(t.heal)) : "None"), stat("Energy", t.cost ? `−${t.cost}` : t.gain ? `+${t.gain}` : "Free"), stat("Rest", t.cooldown ? plural(t.cooldown, "turn") : "None"), stat("Reach", reach)));
  const part = (name, list) => { if (!list.length) return; const ul = el("ul", "facts"); for (const [c, text, small] of list) ul.append(el("li", c, text, small ? el("small", "", small) : null)); out.push(el("h3", "", name), ul); };
  part("To the opponent", all.filter(f => f !== dmg && !you(f))); part("To you", all.filter(f => you(f) && !(t.heal && !t.lo && /^Heals \d/.test(f[1])))); const w = plays(t);
  if (w.length) { const dl = el("dl", "works"); for (const [name, text] of w) dl.append(el("dt", "", name), el("dd", "", text)); out.push(el("h3", "", "Works with"), dl); } return out;
}
function guide() {
  const g = el("div", "guide"), w = el("div", "wheel"); NATURES.forEach((n, i) => { const s = el("span", "glyph", GLYPH[n]); s.dataset.e = n; w.append(s, el("b", "", ELEMENT[n]), i < 4 ? "beats" : "beats fire"); });
  const list = o => { const dl = el("dl"); for (const [k, v] of o) dl.append(el("dt", "", k), el("dd", "", v)); return dl; }, c = Object.values(S.me.conditions);
  g.append(el("p", "", "You take turns. A fight begins with a full pool of energy, and the pool grows with every level. Little comes back by itself, so mix techniques with attacks of your weapon, which are free and give energy back. Charge gives the most. Strong techniques also need a few turns of rest. In a duel, whoever does not begin stands behind Guard and Bulwark until their own first turn."), el("h3", "", "Nature"), w, el("p", "dim", "A fighter takes on the nature of the last technique they used. The badge next to their name shows it. Attack with the nature that beats it to hit harder."),
    el("h3", "", "Combinations"), list(COMBOS.map(([name, on, by]) => [name, `${by.map((e, i) => (i ? ELEMENT[e].toLowerCase() : ELEMENT[e])).join(" or ")} on a ${STATE[on]} target. ${COMBO_TEXT[name]}`])),
    el("h3", "", "Know your opponent"), el("p", "dim", "Hold a fighter's name to see their training, their techniques and how long each one still rests. Hold your own technique to see the damage it would do right now."), el("h3", "", "Companions"), el("p", "dim", "A pet acts by itself every third turn. The number beside its picture counts down."),
    el("h3", "", "What can happen to an opponent"), list(c.filter(k => !k.good).map(k => [k.name, k.text])), el("h3", "", "What can protect you"), list(c.filter(k => k.good && k.name !== cond("charging").name).map(k => [k.name, k.text]))); return g;
}

// Performs a technique against a sparring partner. Nothing is sent to the server.
const PARTNER = { face: "worn", hair: "topknot", outfit: "rogue", weapon: "katana", skin: "honey", hairC: "#1c1512", eyes: "#4a3421", a: "#3d4a5c", b: "#2a3038", t: "#9aa7b5" };
const NIGHT = ["void", "illusion", "water"];
export function sample(t, look, awake) {
  const base = { maxHp: 170, energy: 100, cooldowns: {}, status: {} }, hits = [], n = Math.max(1, t.hits || 1), fx = (t.effects || []);
  if (t.attack) for (let i = 0; i < n; i++) hits.push({ target: "e", amount: t.lo ? Math.round((t.lo + t.hi) / 2) : 0, effects: i === n - 1 ? fx.filter(e => !e.self).map(e => ({ id: e.id, turns: Math.max(1, e.turns) })) : [] });
  return { list: [{ ...base, side: "p", name: "", look, hp: 110, moves: [{ id: t.id, rank: 1, awake: !!awake }] }, { ...base, side: "e", name: "Partner", look: PARTNER, hp: 170, moves: [] }], theme: NIGHT.includes(t.element) ? "night" : t.element === "storm" ? "storm" : t.element === "wind" || t.element === "earth" || t.element === "steel" ? "day" : "dusk",
    ev: { kind: "move", actor: "p", target: "e", move: t.id, gain: t.gain, blood: t.blood, hits, heals: t.heal ? [{ target: "p", amount: t.heal }] : [], buffs: fx.filter(e => e.self).map(e => ({ target: "p", id: e.id, turns: Math.max(1, e.turns) })), cleansed: t.cleanse ? ["p"] : [] } };
}
async function preview(id) {
  const run = ++V.run, own = S.me.techniques.find(k => k.id === id), awake = !!(own?.awake || V.grown), s = sample(tech(id, "", awake), S.me.player.look, awake); layout(); await Engine.preload([id]); if (run !== V.run || !inHub()) return;
  await Engine.setup(s.list, { theme: s.theme }); layout(); await new Promise(r => setTimeout(r, 450)); if (run !== V.run || !inHub()) return;
  await Engine.playEvents([s.ev]); await new Promise(r => setTimeout(r, 1500)); if (run === V.run && inHub() && V.open === id) preview(id); // keeps showing it while the card is open
}

/* ---------- wardrobe ---------- */
const KINDS = [["legend", "Legends"], ["outfit", "Clothes"], ["hair", "Hair"], ["face", "Face"], ["mark", "Marks"], ["iris", "Eyes"], ["gear", "Head"], ["back", "Back"], ["pose", "Stance"], ["weapon", "Weapon"], ["pet", "Pet"], ["colours", "Colours"]];
const SHELF = { // long lists come in shelves
  outfit: [["light", "Light"], ["robe", "Robes"], ["coat", "Coats"], ["armour", "Armour"]],
  weapon: [["katana", "Swords"], ["odachi", "Great"], ["daggers", "Pairs"], ["fan", "Fans"], ["staff", "Staffs"], ["ringstaff", "Rituals"], ["scythe", "Scythes"]],
  back: [["cloth", "Capes"], ["wings", "Wings"], ["halo", "Rings"], ["shield", "Shields"], ["pack", "Packs"], ["flag", "Banners"], ["music", "Music"], ["wild", "Wild"], ["odd", "Curious"]],
};
const BARE = { gear: "Nothing", back: "Nothing", mark: "No mark", iris: "Plain eyes", pet: "No pet" }; // what may be left off
const SKIN = { ivory: "#eec2a3", sand: "#e2ae86", honey: "#c98d60", bronze: "#9c6440", umber: "#6b4029", ash: "#c3b7b4" };
const CLOTH = { a: "Main cloth", b: "Second cloth", t: "Trim" };
const PAINT = { hairC: ["Hair", "#2a1c16", "#0f0f14", "#6a3a1c", "#a8451f", "#d9b56a", "#d8dde6", "#7d1c2c", "#2f4a86", "#3d6b57", "#7a4b9a"], eyes: ["Eyes", "#7a4a1e", "#3a2a1c", "#3f8f88", "#4d6b8c", "#6fb7dd", "#6d8a3a", "#c0161a", "#8a5fd0", "#ffd25e"] };
const dyes = () => S.me.wardrobe.filter(i => i.kind === "dye"), dyeOf = c => dyes().find(d => d.colour === c);
// The colours of a set of clothes that still have to be bought: not those it was sewn in, nor what the fighter wears already
function undyed(look) {
  const was = S.me.player.look, sewn = itemOf("outfit", look.outfit)?.dress || [], l = S.me.legends.some(x => isLegend(x, look)); if (l) return [];
  return [...new Set(Object.keys(CLOTH).map(k => look[k]).filter(c => !sewn.includes(c) && ![was.a, was.b, was.t].includes(c)))].map(dyeOf).filter(d => d && !d.owned);
}
const zoomFor = () => ({ zoom: ["hair", "face", "gear", "mark", "iris"].includes(V.kind) ? .8 : V.kind === "pet" ? -1 : 0 });
const flat = part => (part || "").replace(/_side$/, ""); // a mask worn on the side is the same mask
const itemOf = (kind, part) => S.me.wardrobe.find(i => i.kind === kind && i.part === flat(part));
const PARTS = KINDS.map(k => k[0]).filter(k => k !== "colours" && k !== "legend"), owns = look => PARTS.every(k => !look[k] || itemOf(k, look[k])?.owned) && !undyed(look).length;
const worn = look => PARTS.map(k => look[k] && itemOf(k, look[k])).filter(Boolean);
const whole = l => ({ ...Object.fromEntries(Object.keys(BARE).map(k => [k, ""])), ...l.look }), isLegend = (l, look) => Object.entries(whole(l)).every(([k, v]) => (look[k] || "") === v); // a legend sets every piece and colour at once
let saving = 0;
function wear(change, o = {}) {
  const sewn = change.outfit && !("a" in change) && itemOf("outfit", change.outfit)?.dress; if (sewn) change = { ...change, a: sewn[0], b: sewn[1], t: sewn[2] };
  const look = V.try = { ...S.me.player.look, ...V.try, ...change }; for (const k in BARE) if (!look[k]) delete look[k]; mark(look);
  if (!S.me.legends.some(l => isLegend(l, look))) { const p = S.me.player.look, s = itemOf("outfit", look.outfit)?.dress || []; for (const k in CLOTH) if (![p.a, p.b, p.t, ...s].includes(look[k]) && !dyeOf(look[k])) look[k] = look.outfit === p.outfit ? p[k] : s["abt".indexOf(k)] || p[k]; } // colours of a legend stay with the legend
  render(); stand(look, { ...zoomFor(), ...o });
  if (!owns(look)) return; clearTimeout(saving); saving = setTimeout(async () => { try { await api("PUT", "/api/look", look); S.me.player.look = look; if (V.try === look) V.try = null; } catch (e) { fail(e); } }, 350);
}
function put(i) { // tries a piece on; a weapon shows a cut, a mask keeps its place on the head
  Engine.sfx("click"); const now = (V.try || S.me.player.look).gear || ""; wear({ [i.kind]: i.kind === "gear" && i.side && now.endsWith("_side") ? i.part + "_side" : i.part }, i.kind === "weapon" ? { clip: "slash" } : {});
}
function tile(i, look) {
  const on = flat(look[i.kind]) === i.part, b = btn("piece" + (on ? " on" : "") + (i.owned ? " owned" : ""), null, () => put(i)); b.setAttribute("aria-pressed", on);
  b.append(img(`img/w/${i.kind}-${i.part}.webp`), el("span", "t", el("span", "n", stepOf(i) ? `${i.name} +${stepOf(i)}` : i.name), i.owned ? null : i.craft ? el("small", "", "Workshop") : i.lockReason ? el("small", "", i.lockReason) : price(i))); b.firstChild.loading = "eager"; return b;
}
function legendTile(l, look) {
  const on = isLegend(l, look), fresh = worn(l.look).filter(i => !i.owned), b = btn("piece" + (on ? " on" : "") + (fresh.length ? "" : " owned"), null, () => { Engine.sfx("click"); wear(whole(l), { clip: "slash" }); }), cost = el("span", "cost"), ryo = fresh.reduce((n, i) => n + (i.tokens ? 0 : i.price), 0), tokens = fresh.reduce((n, i) => n + (i.tokens || 0), 0);
  if (ryo) cost.append(coin("ryo", ryo)); if (tokens) cost.append(coin("tokens", tokens)); b.setAttribute("aria-pressed", on); b.title = `${l.name}, ${l.title}`; b.append(img(`img/w/legend-${l.id}.webp`), el("span", "t", el("span", "n", l.name), fresh.length ? cost : null)); b.firstChild.loading = "eager"; return b;
}
function wardrobeTab() {
  const look = V.try || S.me.player.look, cats = el("div", "cats"); cats.setAttribute("role", "tablist");
  for (const [id, name] of KINDS) { const b = btn("", name, () => { Engine.sfx("click"); V.kind = id; V.page = -1; V.cut = ""; render(); Engine.frameShow({ shift: 0, ...zoomFor() }); }); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", V.kind === id); if (PARTS.includes(id) && look[id] && !itemOf(id, look[id])?.owned) b.className = "trying"; cats.append(b); }
  const head = el("div", "stick", el("h2", "", "Wardrobe"), cats), out = [head]; if (V.kind === "colours") return [...out, colours(look)];
  const cur = look[V.kind] && itemOf(V.kind, look[V.kind]), who = V.kind === "legend" && S.me.legends.find(l => isLegend(l, look)), note = el("p", "dim worn", V.kind === "iris" && !cur ? "Plain eyes. A pattern gives you something in every fight while you wear it." : V.kind === "legend" ? (who ? `${who.title}. ${who.text}` : "Complete looks of the people this world talks about.") : cur ? `${cur.name}. ${cur.text || ""}` : V.kind === "outfit" ? "" : V.kind === "pose" ? "How you stand when nobody is fighting." : BARE[V.kind] ? BARE[V.kind] + "." : "");
  if (V.kind === "gear" && cur?.side) { const side = look.gear.endsWith("_side"); note.append(segment([["", "On the face"], ["_side", "On the side"]], side ? "_side" : "", x => wear({ gear: cur.part + x }))); }
  if (SHELF[V.kind]) head.append(segment([["", "All"], ["mine", "Yours"], ...SHELF[V.kind]], V.cut || "", id => { V.cut = id; V.page = V.cut ? 0 : -1; render(); }));
  out.push(el("div", "shelf", note, el("div", "pager")), el("div", "pieces")); return out;
}
// Fills the page: as many pieces as fit without scrolling, the rest on the next page
function shelve() {
  const on = document.querySelector(".cats [aria-selected=true]"); if (on) { const c = on.parentNode, a = on.getBoundingClientRect(), b = c.getBoundingClientRect(); c.scrollLeft += a.left - b.left - (b.width - a.width) / 2; }
  const box = document.querySelector(".pieces"), pager = document.querySelector(".pager"), P = $("panel"); if (!box) return; const look = V.try || S.me.player.look, all = V.kind === "legend" ? S.me.legends : S.me.wardrobe.filter(i => i.kind === V.kind && (!SHELF[V.kind] || !V.cut || (V.cut === "mine" ? i.owned : i.style === V.cut))), bare = BARE[V.kind], gap = 9, low = !phone() && innerHeight < 480, text = low ? 34 : phone() ? 40 : 50, least = low ? 66 : phone() ? 78 : all.length > 40 ? 84 : 104;
  const W = box.clientWidth, st = getComputedStyle(P), kids = [...P.children].filter(k => k !== box && k.offsetHeight), room = P.clientHeight - kids.reduce((n, k) => n + k.offsetHeight, 0) - parseFloat(st.rowGap) * kids.length - parseFloat(st.paddingBottom) - 2; let cols = 3, rows = 1;
  for (let c = 3; (W - gap * (c - 1)) / c >= least; c++) { const r = Math.max(1, Math.floor((room + gap) / ((W - gap * (c - 1)) / c + text + gap))); if (c * r > cols * rows) { cols = c; rows = r; } } if (phone() && all.length > 24) rows = Math.max(rows, 3); // the size that shows most of them; a long list on a phone scrolls a little
  const tileH = (W - gap * (cols - 1)) / cols + text, per = cols * rows, n = all.length + (bare ? 1 : 0), pages = Math.max(1, Math.ceil(n / per)); if (V.page < 0) V.page = Math.floor((Math.max(0, all.findIndex(i => V.kind === "legend" ? isLegend(i, look) : i.part === flat(look[V.kind]))) + (bare ? 1 : 0)) / per); V.page = Math.min(V.page, pages - 1);
  const tiles = all.map(i => () => (V.kind === "legend" ? legendTile : tile)(i, look)); if (bare) tiles.unshift(() => { const b = btn("piece owned" + (look[V.kind] ? "" : " on"), null, () => { Engine.sfx("click"); wear({ [V.kind]: "" }); }); b.append(el("span", "none", "None"), el("span", "t", bare)); return b; });
  box.style.gridTemplateColumns = `repeat(${cols},1fr)`; box.style.minHeight = rows * tileH + (rows - 1) * gap + "px"; box.replaceChildren(...tiles.slice(V.page * per, V.page * per + per).map(f => f()));
  const go = d => { const to = V.page + d; if (to < 0 || to >= pages) return; V.page = to; Engine.sfx("click"); shelve(); const nb = document.querySelector(".pieces"); nb.animate?.([{ transform: `translateX(${d * 36}px)`, opacity: .2 }, { transform: "none", opacity: 1 }], { duration: 190, easing: "cubic-bezier(.2,.8,.3,1)" }); };
  const a = btn("soft", "‹", () => go(-1)), b = btn("soft", "›", () => go(1)); a.setAttribute("aria-label", "Page before"); b.setAttribute("aria-label", "Next page"); a.disabled = !V.page; b.disabled = V.page >= pages - 1; pager.replaceChildren(a, el("b", "", `${V.page + 1} / ${pages}`), b); pager.hidden = pages < 2; V.turn = go;
  if (!box.dataset.swipe) { box.dataset.swipe = 1; let x = null, moved = false; box.addEventListener("pointerdown", e => { x = e.clientX; moved = false; }); box.addEventListener("pointermove", e => { if (x !== null && Math.abs(e.clientX - x) > 46) { const d = e.clientX < x ? 1 : -1; x = null; moved = true; V.turn(d); } }); for (const k of ["pointerup", "pointercancel", "pointerleave"]) box.addEventListener(k, () => { x = null; }); box.addEventListener("click", e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true); }
}
document.addEventListener("keydown", e => { if (inHub() && V.tab === "wardrobe" && V.kind !== "colours" && !e.target.closest?.("input,textarea,dialog") && (e.key === "ArrowLeft" || e.key === "ArrowRight")) V.turn?.(e.key === "ArrowRight" ? 1 : -1); });
// Everything you are trying on, and one price for all of it
function tray(look) {
  const fresh = V.try ? [...worn(look).filter(i => !i.owned), ...undyed(look)] : []; if (!fresh.length) return null; const box = el("div", "tray"), list = el("div", "row"), shut = fresh.find(i => i.lockReason || i.craft), sum = { price: 0, tokens: 0 }, was = i => S.me.player.look[i.kind] || "", off = i => (i.kind === "dye" ? Object.fromEntries(Object.keys(CLOTH).filter(k => look[k] === i.colour).map(k => [k, S.me.player.look[k]])) : { [i.kind]: was(i), ...(i.kind === "outfit" ? { a: S.me.player.look.a, b: S.me.player.look.b, t: S.me.player.look.t } : {}) });
  for (const i of fresh) { sum.tokens += i.tokens || 0; sum.price += i.tokens ? 0 : i.price; const b = btn("try", null, () => wear(off(i))); b.append(i.kind === "dye" ? chip(i.colour) : img(`img/w/${i.kind}-${i.part}.webp`), el("span", "", i.name), el("i", "", "×")); b.title = `Put ${i.name} back`; b.setAttribute("aria-label", b.title); list.append(b); }
  const p = S.me.player, no = shut ? `${shut.name}: ${shut.craft ? "only made in the Workshop" : shut.lockReason}` : p.tokens < sum.tokens ? `You need ${plural(sum.tokens - p.tokens, "more token", "more tokens")}.` : p.ryo < sum.price ? `You need ${num(sum.price - p.ryo)} more ryo.` : "";
  const b = btn("primary", fresh.length > 1 ? "Buy all" : "Buy", () => deal(b, async () => { for (const i of fresh) await api("POST", `/api/wardrobe/${i.id}/buy`); }, () => (fresh.length > 1 ? `${fresh.length} pieces are yours.` : `${fresh[0].name} is yours.`), () => { if (V.try && owns(V.try)) wear({}); })); if (sum.price) b.append(coin("ryo", sum.price)); if (sum.tokens) b.append(coin("tokens", sum.tokens)); b.disabled = !!no;
  box.append(list, no ? el("p", "lock", no) : "", el("div", "row", b, btn("soft", "Put back", () => wear(Object.assign({}, ...fresh.map(off)))))); return box;
}
const chip = c => { const s = el("span", "dab"); s.style.setProperty("--c", c); return s; };
function colours(look) {
  const box = el("div", "colours"), sw = (c, on, fn, name) => { const b = btn(on ? "on" : "", null, fn); b.style.setProperty("--c", c); b.setAttribute("aria-label", name); b.title = name; return b; };
  box.append(el("b", "", "Skin"), el("div", "sw", ...Object.entries(SKIN).map(([k, c]) => sw(c, look.skin === k, () => wear({ skin: k }), k))));
  const sewn = itemOf("outfit", look.outfit)?.dress || [], own = dyes().filter(d => d.owned && !sewn.includes(d.colour)), sale = dyes().filter(d => !d.owned && !sewn.includes(d.colour)), now = S.me.player.look;
  for (const [k, name] of Object.entries(CLOTH)) { const list = [...new Set([...sewn, now[k], ...own.map(d => d.colour)])]; box.append(el("b", "", name), el("div", "sw", ...list.map(c => sw(c, look[k] === c, () => wear({ [k]: c }), dyeOf(c)?.name || (sewn.includes(c) ? "As it was sewn" : "What you wear"))))); }
  const to = V.dye ||= "a", shelf = el("div", "dyes", el("div", "row", el("h3", "grow", "Dyes to buy"), segment(Object.entries(CLOTH), to, k => { V.dye = k; render(); })), el("div", "vats", ...sale.map(d => { const b = btn("vat" + (look[to] === d.colour ? " on" : "") + (d.lockReason ? " locked" : ""), null, () => { Engine.sfx("click"); wear({ [to]: look[to] === d.colour ? now[to] : d.colour }); }); b.append(chip(d.colour), el("span", "", el("b", "", d.name), d.lockReason ? el("small", "", d.lockReason) : price(d))); return b; })));
  for (const [k, [name, ...cs]] of Object.entries(PAINT)) { const own = el("label", cs.includes(look[k]) ? "" : "on"), i = el("input"); i.type = "color"; i.value = look[k]; i.setAttribute("aria-label", `${name}, any colour`); own.title = "Any colour"; i.addEventListener("change", () => wear({ [k]: i.value.toLowerCase() })); own.append(i); box.append(el("b", "", name), el("div", "sw", ...cs.map(c => sw(c, look[k] === c, () => wear({ [k]: c }), `${name} ${c}`)), own)); }
  if (sale.length) return el("div", "dyeing", box, shelf); return box;
}

/* ---------- rewards ---------- */
const pay = purse, got = r => `You received ${inWords(r)}.`;
function goal(g, kind) {
  const c = el("article", "goal" + (g.claimed ? " done" : "")), b = el("span", "bar"), i = el("i"); i.style.transform = `scaleX(${g.have / g.need})`; b.append(i); const take = btn("gold", "Collect", () => deal(take, () => api("POST", "/api/claim", { kind, id: g.id }), got));
  c.append(el("div", "", el("h3", "", g.name), el("span", "dim", g.text)), claimable(g) ? take : g.claimed ? el("span", "dim", "Collected") : pay(g), b); b.title = `${num(g.have)} of ${num(g.need)}`; b.setAttribute("aria-label", b.title); if (g.claimed) b.remove(); return c;
}
// What has been collected folds away, so what is left to do stands at the top
function kept(list) { const d = el("details", "fold"); d.open = !!V.kept; d.append(el("summary", "", `Collected, ${list.length}`), el("div", "list", ...list.map(x => goal(x, "goal")))); d.addEventListener("toggle", () => { V.kept = d.open; }); return d; }
function rewardsTab() {
  const me = S.me, g = me.gift, gift = el("div", "gift", el("div", "grow", el("h3", "", `Day ${g.day} in a row`), el("span", "dim", (g.taken ? "Come back tomorrow for the next one. " : "Your gift for today. The seventh day pays the most. ") + (g.grace ? "The day you missed this week was forgiven." : "You may miss one day a week."))), g.taken ? el("span", "dim", "Collected") : pay(g));
  if (!g.taken) { const b = btn("gold", "Collect", () => deal(b, () => api("POST", "/api/claim", { kind: "gift", id: "" }), got)); gift.append(b); }
  const day = (g.day - 1) % 7 + 1, week = el("ol", "week"); for (let i = 1; i <= 7; i++) { const past = i < day || i === day && g.taken; week.append(el("li", (past ? "had" : i === day ? "now" : "") + (i === 7 ? " best" : ""), el("span", "", i === 7 ? "Best" : `Day ${i}`), el("b", "", past ? "✓" : i === 7 ? "★" : String(i)))); }
  const T = Math.max(...me.weekly.map(x => x.have)), most = me.weekly.at(-1).need, bar = el("div", "chests", meter(T / most), ...me.weekly.map(x => { const b = btn("chest" + (x.claimed ? " had" : claimable(x) ? " ripe" : ""), null, () => deal(b, () => api("POST", "/api/claim", { kind: "week", id: x.id }), got)); b.style.left = `${x.need / most * 100}%`; b.disabled = !claimable(x); b.append(el("b", "", x.claimed ? "✓" : String(x.need)), pay(x)); b.setAttribute("aria-label", `${x.text}: ${inWords(x)}`); return b; }));
  const hello = me.back ? el("div", "gift", el("div", "grow", el("h3", "", "Welcome back"), el("span", "dim", "Hana kept this for you.")), pay(me.back), btn("gold", "Collect", e => deal(e.currentTarget, () => api("POST", "/api/claim", { kind: "back", id: "" }), got))) : "";
  const order = x => (claimable(x) ? 0 : x.claimed ? 2 : 1), by = (a, b) => order(a) - order(b), n = me.goals.filter(x => x.claimed).length;
  return [scene("img/vista-day-m.webp", "Rewards", "A gift every day, three tasks, and achievements that stay.", el("p", "left", n < me.goals.length ? `${n} of ${me.goals.length} achievements` : "Every achievement is yours")), me.player.guest ? keepBar() : "", hello, week, gift, el("h3", "", "This week"), el("p", "dim", T >= most ? "Every task of the week is done. New ones on Monday." : `Collect daily tasks: ${T} of ${most} so far. It starts again on Monday.`), bar, el("h3", "", "Today"), el("div", "list", ...[...me.daily].sort(by).map(x => goal(x, "daily"))), el("h3", "", `Achievements, ${n} of ${me.goals.length}`), el("div", "list", ...[...me.goals].filter(x => !x.claimed).sort(by).map(x => goal(x, "goal"))), n ? kept(me.goals.filter(x => x.claimed)) : ""].filter(Boolean);
}

/* ---------- ranking ---------- */
function rankingTab() {
  const t = el("table"), h = el("tr"); for (const x of ["", "Ninja", "Rating", "Duels won", "Tower", "Level"]) h.append(el("th", "", x)); const body = el("tbody"); t.append(el("thead", "", h), body);
  const top = el("div", "podium-row"), me = el("b", "");
  api("GET", "/api/leaderboard").then(d => { const at = d.rows.findIndex(r => r.username === d.you); me.textContent = at >= 0 ? `Place ${at + 1}` : "Not in the list yet"; top.replaceChildren(...[1, 0, 2].filter(i => d.rows[i]).map(i => { const r = d.rows[i]; return el("div", `stand s${i + 1}` + (r.username === d.you ? " you" : ""), el("span", "medal", String(i + 1)), named(r.username, r), el("span", "dim", `Level ${r.level}`), el("div", "block", el("b", "", String(r.rating)))); })); body.replaceChildren(...d.rows.map((r, i) => { const tr = el("tr", (r.username === d.you ? "you" : "") + (i < 3 ? ` podium t${i + 1}` : "")); for (const x of [i < 3 ? el("span", "medal", String(i + 1)) : i + 1, named(r.username, r), r.rating, r.duelWins, r.floor, r.level]) tr.append(el("td", "", x)); return tr; }).slice(3)); }).catch(fail); return [scene("img/vista-dusk-m.webp", "Ranking", "Duels against real people move your rating.", el("p", "left", me)), top, t];
}
