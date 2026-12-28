// The game behind the door (door.js): the stage, the settings menu and the way into the village.
import "./engine.js";
import { $, api, fail, toast, S } from "./ui.js";
import { enterHub, loadMe, refresh, wire } from "./hub.js";
import { startMission, resumeMission, enterRoom, leaveLobby, leaveRoom, openStream } from "./battle.js";
import { APP, SOLO, store, shelf, invited, accept, progress, showAuth } from "./door.js";
const Engine = window.KodaEngine;
// Who stands at the door is who everybody starts as, and the first opponent is Hana (web/door_test.go compares both with the server)
const HERO = { face: "calm", hair: "spiky", outfit: "wanderer", back: "scarf", weapon: "katana", pet: "cat", skin: "sand", hairC: "#2a1c16", eyes: "#7a4a1e", a: "#8f3526", b: "#2a3247", t: "#b98d4c" };
const HANA = { face: "wise", hair: "topknot", outfit: "kimono", back: "berrybasket", weapon: "staff", skin: "honey", hairC: "#b9b4aa", eyes: "#5d7a4a", a: "#6f8a5a", b: "#e6dcc4", t: "#b07a3c" };
wire({ mission: startMission, resume: resumeMission, room: enterRoom, leave: leaveLobby });
try { Engine.mount($("stage")); Engine.start(); } catch (e) { e.said = "This browser can't show 3D graphics. Update it, turn on hardware acceleration in its settings, or try another browser."; throw e; }
// Phones take the graphics away when memory runs short, and the arena would stay white. The page opens again
// by itself and goes on where it was, a fight included; with fewer details when it keeps happening.
let gone = false; $("stage").addEventListener("webglcontextlost", () => {
  if (gone) return; gone = true; const before = JSON.parse(shelf.get("koda-lost") || "[]").filter(t => Date.now() - t < 300000);
  if (before.length > 3) { toast("The graphics stopped. Close other tabs and reload the page.", true); return; }
  shelf.set("koda-lost", JSON.stringify([...before, Date.now()])); if (before.length) store.set("koda-gfx", Math.max(0, Engine.quality - 1));
  if (S.fight && !S.fight.over && S.fight.kind === "mission") shelf.set("koda-resume", 1); toast("One moment, the picture is coming back.");
  const again = () => { if (document.hidden) document.addEventListener("visibilitychange", again, { once: true }); else setTimeout(() => location.reload(), 700); }; again();
}, true);

/* ---------- signing in ---------- */
if (APP) { $("quit").hidden = false; $("quit").addEventListener("click", () => window.close()); addEventListener("contextmenu", e => { if (!e.target.closest("input, textarea")) e.preventDefault(); }); }
// Online from the PC app: this computer has the art, the shared server has the duel.
const ONLINE = APP && !SOLO; if (ONLINE) { api("GET", "/app/online").then(d => { S.server = d.server; }).catch(() => {}); for (const id of ["offline", "offlineB"]) { $(id).hidden = false; $(id).addEventListener("click", () => { location.href = "/?solo"; }); } }
if (SOLO) { $("account").hidden = $("logout").hidden = document.querySelector("[data-tab=ranking]").hidden = $("keepPass").hidden = document.querySelector("label[for=keepPass]").hidden = true; document.querySelector("#keepDialog h2").textContent = "Name your fighter"; document.querySelector("#keepDialog p").textContent = "3 to 20 letters or numbers."; $("saveMe").textContent = "Name my fighter"; }
// The hero steps in front of the painting at the door
export async function stage() {
  const tall = innerHeight > innerWidth; Engine.setInset(tall ? { bottom: innerHeight * .5 } : { left: innerWidth * .34 }); await Engine.showcase(HERO, { theme: "dusk" }); requestAnimationFrame(() => requestAnimationFrame(() => document.body.classList.add("door-live")));
  if (!store.get("koda-known")) { Engine.loadLook(HANA).catch(() => {}); } // the first fight begins without a wait
}
$("saveMe").addEventListener("click", () => { document.querySelector(".menu").open = false; $("keepError").textContent = ""; $("keepDialog").showModal(); }); $("keepLater").addEventListener("click", () => $("keepDialog").close());
$("keepForm").addEventListener("submit", async e => {
  e.preventDefault(); $("keepError").textContent = ""; $("keepGo").disabled = true;
  try { await api("POST", "/api/auth/keep", { username: $("keepName").value.trim(), password: $("keepPass").value }); $("keepPass").value = ""; $("keepDialog").close(); await refresh(); toast(`Saved. Your name is ${S.me.player.username}.`); } catch (x) { $("keepError").textContent = x.message; } finally { $("keepGo").disabled = false; }
});
$("logout").addEventListener("click", async () => {
  if (S.me?.player.guest) { document.querySelector(".menu").open = false; $("keepError").textContent = "If you log out as a guest, this fighter is gone. Save it first."; $("keepDialog").showModal(); return; }
  try { if (S.room) await leaveRoom(); await api("POST", "/api/auth/logout"); document.querySelector(".menu").open = false; showAuth(); } catch (e) { fail(e); }
});

/* ---------- settings ---------- */
const NAMES = ["Lowest", "Low", "High", "Highest", "Ultra"];
const labels = () => { const s = Engine.isMuted() ? "Sound off" : "Sound on"; $("mute").textContent = s; $("muteB").textContent = s; $("gfx").textContent = `Graphics: ${NAMES[Engine.quality].toLowerCase()}`; };
for (const id of ["mute", "muteB"]) $(id).addEventListener("click", () => { Engine.setMuted(!Engine.isMuted()); labels(); });
const PACE = [1, 1.5, 2], pace = v => { Engine.setSpeed(PACE.includes(v) ? v : 1); $("speedB").textContent = `Speed ${Engine.speed}×`; };
pace(Number(store.get("koda-speed"))); $("speedB").addEventListener("click", () => { pace(PACE[(PACE.indexOf(Engine.speed) + 1) % 3]); store.set("koda-speed", Engine.speed); });
$("gfx").addEventListener("click", () => { Engine.setQuality((Engine.quality + 1) % 5); store.set("koda-gfx", Engine.quality); labels(); });
document.addEventListener("pointerdown", e => { const m = document.querySelector(".menu"); if (m.open && !m.contains(e.target)) m.open = false; });

/* ---------- start ---------- */
const resumed = () => { const r = shelf.get("koda-resume"); shelf.set("koda-resume", ""); return r; };
export async function begin(newcomer) {
  const code = invited(); if (!S.me) await loadMe(); if (S.me.player.guest && S.door?.guests === false) { await enterHub("fight", true); $("keepLater").hidden = true; $("keepError").textContent = "Guests can't play here any more. Choose a name and a password, and your fighter stays yours."; $("keepDialog").showModal(); return; } if (code) accept();
  if (code && !S.me.inRoom) { await enterHub("fight", true); await enterRoom({ code }); if (S.room) { Engine.preload(); return; } }
  if (newcomer && !S.me.inRoom) { const m = S.me.missions.find(x => x.id === "lesson" && !x.clears); if (m) { await startMission(m); if (S.fight) { Engine.preload(); return; } } } // straight into the first fight
  if (!code) await enterHub(location.hash.slice(1) || "village", true); Engine.preload(); if (S.me.inRoom) { openStream(); return; }
  if (resumed() && S.me.activeBattle) await resumeMission();
}
addEventListener("hashchange", () => { const code = invited(); if (!code || !S.me || S.fight || S.room) return; accept(); enterRoom({ code }); });
export const ready = (async () => { const q = store.get("koda-gfx"); if (q !== null && !location.search.includes("q=")) Engine.setQuality(+q); labels(); await Engine.load(p => progress(.5 + p * .5)); })();
