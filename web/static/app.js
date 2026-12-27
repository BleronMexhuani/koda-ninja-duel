// Starts the game: loading, signing in, and the settings menu.
import "./engine.js";
import { $, api, fail, goOnline, show, toast, S } from "./ui.js";
import { enterHub, loadMe, refresh, wire } from "./hub.js";
import { startMission, resumeMission, enterRoom, leaveLobby, leaveRoom, openStream } from "./battle.js";
const Engine = window.KodaEngine, HERO = { face: "calm", hair: "spiky", outfit: "crow", back: "scarf", weapon: "katana", skin: "sand", hairC: "#15131a", eyes: "#c0161a", a: "#1a1b22", b: "#8f1f2c", t: "#b9a26a" };
wire({ mission: startMission, resume: resumeMission, room: enterRoom, leave: leaveLobby });
try { Engine.mount($("stage")); Engine.start(); } catch (e) { $("bootMsg").textContent = "This browser can't show 3D graphics. Update it, turn on hardware acceleration in its settings, or try another browser."; throw e; }
// Phones take the graphics away when memory runs short, and the arena would stay white. The page opens again
// by itself and goes on where it was, a fight included; with fewer details when it keeps happening.
const shelf = { get: k => { try { return sessionStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { sessionStorage.setItem(k, v); } catch { /* storage blocked */ } } };
let gone = false; $("stage").addEventListener("webglcontextlost", () => {
  if (gone) return; gone = true; const before = JSON.parse(shelf.get("koda-lost") || "[]").filter(t => Date.now() - t < 300000);
  if (before.length > 3) { toast("The graphics stopped. Close other tabs and reload the page.", true); return; }
  shelf.set("koda-lost", JSON.stringify([...before, Date.now()])); if (before.length) store.set("koda-gfx", Math.max(0, Engine.quality - 1));
  if (S.fight && !S.fight.over && S.fight.kind === "mission") shelf.set("koda-resume", 1); toast("One moment, the picture is coming back.");
  const again = () => { if (document.hidden) document.addEventListener("visibilitychange", again, { once: true }); else setTimeout(() => location.reload(), 700); }; again();
}, true);

/* ---------- signing in ---------- */
// The PC app opens the page with ?app, and with ?solo when the whole game runs on this computer: nobody logs in there.
const asks = new URLSearchParams(location.search), SOLO = asks.has("solo"), APP = SOLO || asks.has("app");
if (APP) { $("quit").hidden = false; $("quit").addEventListener("click", () => window.close()); addEventListener("contextmenu", e => { if (!e.target.closest("input, textarea")) e.preventDefault(); }); }
// Online from the PC app: this computer has the art, the shared server has the duel.
const ONLINE = APP && !SOLO; if (ONLINE) { goOnline(); api("GET", "/app/online").then(d => { S.server = d.server; }).catch(() => {}); for (const id of ["offline", "offlineB"]) { $(id).hidden = false; $(id).addEventListener("click", () => { location.href = "/?solo"; }); } }
if (SOLO) { $("account").hidden = $("logout").hidden = document.querySelector("[data-tab=ranking]").hidden = $("keepPass").hidden = document.querySelector("label[for=keepPass]").hidden = true; document.querySelector("#keepDialog h2").textContent = "Name your fighter"; document.querySelector("#keepDialog p").textContent = "3 to 20 letters or numbers."; $("saveMe").textContent = "Name my fighter"; }
let fresh = false; const invited = () => (location.hash.match(/^#join=([a-z0-9]{4,8})$/i) || [])[1]?.toUpperCase();
function mode(isNew) { fresh = isNew; $("modeLogin").setAttribute("aria-selected", !isNew); $("modeRegister").setAttribute("aria-selected", isNew); $("authSubmit").textContent = isNew ? "Create my ninja" : "Log in"; $("authHint").textContent = isNew ? "Choose a name with 3 to 20 letters or numbers, and a password with 8 or more characters." : ""; $("password").autocomplete = isNew ? "new-password" : "current-password"; $("authError").textContent = ""; }
$("modeLogin").addEventListener("click", () => mode(false)); $("modeRegister").addEventListener("click", () => mode(true));
function showAuth() { S.me = S.fight = S.room = null; mode(false); const code = invited(); $("playNow").textContent = code ? "Join the duel" : "Play now"; $("playHint").textContent = code ? `A friend is waiting for you in room ${code}. No account needed.` : SOLO ? "Your fighter is saved on this computer." : "No account needed. You can save your fighter later."; const shut = S.door?.guests === false, known = store.get("koda-known"); $("playNow").hidden = shut; document.querySelector("#account summary").hidden = shut; $("account").open = shut; if (shut) { mode(!known); $("playHint").textContent = code ? `A friend is waiting for you in room ${code}. ${known ? "Log in" : "Create your ninja"} to join.` : known ? "Welcome back." : "Create your ninja to play. It takes a name and a password."; } show("auth"); const tall = innerHeight > innerWidth; Engine.setInset(tall ? { bottom: innerHeight * .5 } : { left: innerWidth * .34 }); Engine.showcase(HERO, { theme: "dusk" }); }
$("authForm").addEventListener("submit", async e => {
  e.preventDefault(); $("authError").textContent = ""; $("authSubmit").disabled = true;
  try { await api("POST", fresh ? "/api/auth/register" : "/api/auth/login", { username: $("username").value.trim(), password: $("password").value }); $("password").value = ""; store.set("koda-known", 1); await begin(fresh); } catch (x) { $("authError").textContent = x.message; } finally { $("authSubmit").disabled = false; }
});
$("playNow").addEventListener("click", async () => { $("authError").textContent = ""; $("playNow").disabled = true; try { await api("POST", "/api/auth/guest"); await begin(true); } catch (x) { if (SOLO) $("playHint").textContent = x.message; else { $("account").open = true; $("authError").textContent = x.message; } } finally { $("playNow").disabled = false; } });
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
const NAMES = ["Lowest", "Low", "High", "Highest", "Ultra"], store = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* storage blocked */ } } };
const labels = () => { const s = Engine.isMuted() ? "Sound off" : "Sound on"; $("mute").textContent = s; $("muteB").textContent = s; $("gfx").textContent = `Graphics: ${NAMES[Engine.quality].toLowerCase()}`; };
for (const id of ["mute", "muteB"]) $(id).addEventListener("click", () => { Engine.setMuted(!Engine.isMuted()); labels(); });
const PACE = [1, 1.5, 2], pace = v => { Engine.setSpeed(PACE.includes(v) ? v : 1); $("speedB").textContent = `Speed ${Engine.speed}×`; };
pace(Number(store.get("koda-speed"))); $("speedB").addEventListener("click", () => { pace(PACE[(PACE.indexOf(Engine.speed) + 1) % 3]); store.set("koda-speed", Engine.speed); });
$("gfx").addEventListener("click", () => { Engine.setQuality((Engine.quality + 1) % 5); store.set("koda-gfx", Engine.quality); labels(); });
document.addEventListener("pointerdown", e => { const m = document.querySelector(".menu"); if (m.open && !m.contains(e.target)) m.open = false; });

/* ---------- start ---------- */
async function begin(newcomer) {
  const code = invited(); await loadMe(); if (S.me.player.guest && S.door?.guests === false) { await enterHub("fight"); $("keepLater").hidden = true; $("keepError").textContent = "Guests can't play here any more. Choose a name and a password, and your fighter stays yours."; $("keepDialog").showModal(); return; } if (code) history.replaceState(null, "", "#fight"); await enterHub(location.hash.slice(1) || "village"); Engine.preload(); if (S.me.inRoom) { openStream(); return; }
  if (shelf.get("koda-resume")) { shelf.set("koda-resume", ""); if (S.me.activeBattle) { await resumeMission(); return; } }
  if (code) await enterRoom({ code }); else if (newcomer) { const m = S.me.missions.find(x => x.id === "lesson" && !x.clears); if (m) await startMission(m); }
}
addEventListener("hashchange", () => { const code = invited(); if (!code || !S.me || S.fight || S.room) return; history.replaceState(null, "", "#fight"); enterRoom({ code }); });
(async () => {
  const q = store.get("koda-gfx"); if (q !== null && !location.search.includes("q=")) Engine.setQuality(+q); labels();
  try { await Engine.load(p => { $("bootBar").style.width = Math.round(p * 100) + "%"; }); } catch (e) { console.error(e); $("bootMsg").textContent = "The game could not be loaded. Check your connection and reload the page."; return; }
  for (let i = 0; ; i++) { try { await loadMe(); break; } catch (e) { if (e.status === 401) break; $("bootMsg").textContent = "The server doesn't answer. Trying again."; await new Promise(r => setTimeout(r, Math.min(8000, 1500 + i * 1000))); } } // never offer a new fighter to somebody who only lost the connection
  S.door = await api("GET", "/api/door").catch(() => null);
  try { await begin(); } catch (e) { showAuth(); if (e.status !== 401) $("authError").textContent = e.message; }
})();
