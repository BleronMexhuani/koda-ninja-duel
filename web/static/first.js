// The first hour: what a new player does next, one thing at a time. Everything here follows from what the player
// has already done, so nothing has to be remembered and nothing comes twice.
import { $, el, btn, img, api, fail, S, tech, plural } from "./ui.js";
import { ask, look, select, spare } from "./hub.js";
import { store } from "./door.js";
const cleared = () => S.me.missions.filter(m => m.clears).length;
export const newcomer = () => cleared() < 5 && S.me.player.level < 5;
// A technique worth buying first: it hits, it is of a nature of the player's own, and there is enough money for it
function worth() {
  const me = S.me, gift = Object.values(me.natures.first), P = me.player; if (me.techniques.some(t => t.owned && !t.starter && !gift.includes(t.id))) return null;
  const can = me.techniques.filter(t => !t.owned && !t.locked && !t.closed && t.price > 0 && !t.tokens && !t.gems && t.price <= P.ryo && t.hits); const mine = t => me.natures.chosen.includes(t.element) && (!t.with || me.natures.chosen.includes(t.with)); return can.sort((a, b) => mine(b) - mine(a) || b.price - a.price)[0] || null;
}
export function firstStep(on) {
  const me = S.me; if (!newcomer()) return null; const n = cleared(), lesson = me.missions.find(m => m.id === "lesson");
  if (!lesson.clears) { const go = btn("primary", "Fight", () => on.mission(lesson, go)); return { over: "Start here", head: lesson.name, text: "Hana shows you how to fight. It takes a minute.", go }; }
  if (!me.natures.chosen.length || n < 2 && !me.player.losses) return null; const t = worth(); // the second fight comes first, see below
  if (t) return { over: "New technique", head: `Learn ${t.name}`, text: `You have ${me.player.ryo} ryo, and it costs ${t.price}. It goes into your loadout at once.`, go: btn("primary", "Look", () => look(t.id)) };
  if (!store.get("koda-trained") && spare() > 0 && !Object.keys(me.body.split || {}).length && !Object.keys(me.paths.split || {}).length) return { over: `Level ${me.player.level}`, head: "Decide what grows", text: `${plural(spare(), "point")} to give in Training. You can move them later for free.`, go: btn("primary", "Train", () => { store.set("koda-trained", 1); select("training"); }) };
  if (!store.get("koda-dressed")) return { over: "Your look", head: "Make this ninja yours", text: "Faces, hair and many colours are free.", go: btn("primary", "Dress", () => { store.set("koda-dressed", 1); select("wardrobe"); }) };
  return null;
}
// Right after the natures are chosen: here is what you got, and here is somebody to try it on
export function armed(natures, on) {
  const m = S.me.missions.find(x => x.unlocked && !x.clears && x.id !== "lesson"), ids = natures.map(n => S.me.natures.first[n]).filter(id => S.me.allTechniques[id]); if (!m || !ids.length || !newcomer()) return;
  ask("Your first techniques", `${ids.map(id => tech(id).name).join(" and ")} ${ids.length > 1 ? "are" : "is"} in your loadout. ${m.enemyInfo.name} is a good first test.`, `Fight ${m.enemyInfo.name}`, async () => { $("askDialog").close(); await on.mission(m); }, [el("div", "wel-got", ...ids.map(id => el("span", "", img(`img/t/${id}.webp`), el("b", "", tech(id).name))))]);
}

/* ---------- a duel among friends begins by itself ---------- */
// The host's page starts it a moment after everybody is there. A page nobody looks at waits until its player is back.
let due = { key: "", at: 0 }, title = "";
export function countdown(room) {
  const line = el("p", "fill"), key = room.code + room.seats.map(s => s?.name).join(), friend = room.seats.find(s => s && s.side !== room.you), T = 3500; if (due.key !== key) due = { key, at: performance.now() + T };
  let born = 0; const tick = async () => {
    if (due.key !== key || S.room?.code !== room.code || S.room.state !== "lobby" || born++ && !line.isConnected) return;
    if (document.hidden) { due.at = performance.now() + T; title ||= document.title; document.title = `${friend.name} is here`; } else if (title) { document.title = title; title = ""; }
    const left = Math.ceil((due.at - performance.now()) / 1000); line.textContent = `${friend.name} is here. The duel starts in ${Math.max(1, left)}.`;
    if (left > 0) { setTimeout(tick, 250); return; } due.key = "started"; try { await api("POST", "/api/arena/start"); } catch (e) { if (e.status !== 409) fail(e); }
  }; setTimeout(tick, 0); return line;
}
