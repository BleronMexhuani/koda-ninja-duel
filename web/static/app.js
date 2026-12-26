// Starts the game: loading, signing in, and the settings menu.
import "./engine.js";
import { $, api, fail, show, S } from "./ui.js";
import { enterHub, loadMe, wire } from "./hub.js";
import { startMission, resumeMission, enterRoom, leaveLobby, openStream } from "./battle.js";
const Engine = window.KodaEngine, HERO = { face: "calm", hair: "spiky", outfit: "crow", back: "scarf", weapon: "katana", skin: "sand", hairC: "#15131a", eyes: "#c0161a", a: "#1a1b22", b: "#8f1f2c", t: "#b9a26a" };
wire({ mission: startMission, resume: resumeMission, room: enterRoom, leave: leaveLobby });
Engine.mount($("stage")); Engine.start();

/* ---------- signing in ---------- */
let fresh = false;
function mode(isNew) { fresh = isNew; $("modeLogin").setAttribute("aria-selected", !isNew); $("modeRegister").setAttribute("aria-selected", isNew); $("authSubmit").textContent = isNew ? "Create my ninja" : "Log in"; $("authHint").textContent = isNew ? "Choose a name with 3 to 20 letters or numbers, and a password with 8 or more characters." : ""; $("password").autocomplete = isNew ? "new-password" : "current-password"; $("authError").textContent = ""; }
$("modeLogin").addEventListener("click", () => mode(false)); $("modeRegister").addEventListener("click", () => mode(true));
function showAuth() { S.me = S.fight = S.room = null; mode(false); show("auth"); const tall = innerHeight > innerWidth; Engine.setInset(tall ? { bottom: innerHeight * .5 } : { left: innerWidth * .34 }); Engine.showcase(HERO, { theme: "dusk" }); }
$("authForm").addEventListener("submit", async e => {
  e.preventDefault(); $("authError").textContent = ""; $("authSubmit").disabled = true;
  try { await api("POST", fresh ? "/api/auth/register" : "/api/auth/login", { username: $("username").value.trim(), password: $("password").value }); $("password").value = ""; await begin(); } catch (x) { $("authError").textContent = x.message; } finally { $("authSubmit").disabled = false; }
});
$("logout").addEventListener("click", async () => { try { await api("POST", "/api/auth/logout"); document.querySelector(".menu").open = false; showAuth(); } catch (e) { fail(e); } });

/* ---------- settings ---------- */
const NAMES = ["Lowest", "Low", "High", "Highest"], store = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* storage blocked */ } } };
const labels = () => { const s = Engine.isMuted() ? "Sound off" : "Sound on"; $("mute").textContent = s; $("muteB").textContent = s; $("gfx").textContent = `Graphics: ${NAMES[Engine.quality].toLowerCase()}`; };
for (const id of ["mute", "muteB"]) $(id).addEventListener("click", () => { Engine.setMuted(!Engine.isMuted()); labels(); });
$("gfx").addEventListener("click", () => { Engine.setQuality((Engine.quality + 1) % 4); store.set("koda-gfx", Engine.quality); labels(); });
document.addEventListener("pointerdown", e => { const m = document.querySelector(".menu"); if (m.open && !m.contains(e.target)) m.open = false; });

/* ---------- start ---------- */
async function begin() { await loadMe(); await enterHub(location.hash.slice(1) || "fight"); Engine.preload(); if (S.me.inRoom) openStream(); }
(async () => {
  const q = store.get("koda-gfx"); if (q !== null && !location.search.includes("q=")) Engine.setQuality(+q); labels();
  try { await Engine.load(p => { $("bootBar").style.width = Math.round(p * 100) + "%"; }); } catch (e) { console.error(e); $("bootMsg").textContent = "The game could not be loaded. Check your connection and reload the page."; return; }
  try { await begin(); } catch (e) { showAuth(); if (e.status !== 401) $("authError").textContent = e.message; }
})();
