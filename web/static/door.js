// The door: signing in, and the wait for the game behind it. This file and the page are all a visitor needs to see
// who they are and to choose a name; the game itself (app.js) comes in the background while they do that.
import { $, api, goOnline, show, S } from "./ui.js";
const shelfOf = s => ({ get: k => { try { return s().getItem(k); } catch { return null; } }, set: (k, v) => { try { s().setItem(k, v); } catch { /* storage blocked */ } } });
export const store = shelfOf(() => localStorage), shelf = shelfOf(() => sessionStorage);
// The PC app opens the page with ?app, and with ?solo when the whole game runs on this computer: nobody logs in there.
const asks = new URLSearchParams(location.search); export const SOLO = asks.has("solo"), APP = SOLO || asks.has("app");

/* ---------- fetching the game ---------- */
// Every file of the game, so that the browser asks for all of them at once instead of finding them one after the other (web/door_test.go keeps this complete)
const GAME = "app first card engine hub battle vendor/three.module vendor/GLTFLoader vendor/SkeletonUtils vendor/EffectComposer vendor/RenderPass vendor/ShaderPass vendor/UnrealBloomPass lens drawn vendor/OutputPass fx look pets petarts spirits blend mirror world moves arts awake legends sfx train rites shop village coach workshop crafted season trial clan vendor/three.core vendor/BufferGeometryUtils vendor/CopyShader vendor/MaskPass vendor/Pass vendor/LuminosityHighPassShader vendor/OutputShader robes armoury forms greats rares genjutsu kit".split(" ");
let game = null;
export const load = () => game ||= (() => { for (const n of GAME) { const l = document.createElement("link"); l.rel = "modulepreload"; l.href = new URL(`./${n}.js`, import.meta.url).href; document.head.append(l); } return import("./app.js").then(async g => { await g.ready; return g; }); })();
// The two typefaces come from somewhere else and must not hold anything up
function letters() { const l = document.createElement("link"); l.rel = "stylesheet"; l.href = "https://fonts.googleapis.com/css2?family=Dela+Gothic+One&family=Zen+Kaku+Gothic+New:wght@400;500;700;900&display=swap"; document.head.append(l); }

/* ---------- the wait ---------- */
const FACTS = ["An attack with your weapon is free, and it gives a little energy back.", "Fire beats wind, wind beats storm, storm beats earth, earth beats water, water beats fire.", "A guard keeps most of a heavy blow away, and your next attack hits harder.", "Soak a target with water, then strike with storm.", "The same technique twice in a row is weaker. Mix them.", "Every technique you see was choreographed for this game."];
let done = 0, fact = Math.floor(Math.random() * FACTS.length); export const progress = p => { done = Math.max(done, p); $("bootBar").style.width = Math.round(done * 100) + "%"; };
const goal = matchMedia("(pointer: coarse)").matches ? 5.2e6 : 9e6;
(function wait(n) { if (n % 9 === 0) $("bootFact").textContent = FACTS[fact++ % FACTS.length]; if (done < 1 && document.body.dataset.view === "boot") progress(Math.min(.95, performance.getEntriesByType("resource").reduce((k, r) => k + (r.encodedBodySize || 0), 0) / goal)); setTimeout(wait, 500, n + 1); })(0);
const broke = e => { console.error(e); const text = e?.said || "The game could not be loaded. Check your connection and reload the page."; $("bootMsg").textContent = text; if (document.body.dataset.view === "auth") $("authError").textContent = text; };

/* ---------- invitations ---------- */
// The code of the room a link leads to: /c/CODE, or #join=CODE from older links and the PC app
export const invited = () => (document.body.dataset.join || (location.hash.match(/^#join=([a-z0-9]{4,8})$/i) || [])[1] || "").toUpperCase();
export const accept = () => { delete document.body.dataset.join; history.replaceState(null, "", "#fight"); };

/* ---------- signing in ---------- */
let fresh = false; const big = s => s ? s[0].toUpperCase() + s.slice(1) + (/[.!?]$/.test(s) ? "" : ".") : "";
function mode(isNew) {
  fresh = isNew; $("modeLogin").setAttribute("aria-selected", !isNew); $("modeRegister").setAttribute("aria-selected", isNew); $("authSubmit").textContent = isNew ? "Create my ninja" : "Log in"; $("nameLabel").textContent = isNew ? "Name of your ninja" : "Name";
  $("authHint").textContent = isNew ? "3 to 20 letters or numbers. Others see it. The password needs 8 characters or more." : ""; $("password").autocomplete = isNew ? "new-password" : "current-password"; $("authError").textContent = "";
}
$("modeLogin").addEventListener("click", () => mode(false)); $("modeRegister").addEventListener("click", () => mode(true));
$("peek").addEventListener("click", () => { const p = $("password"), on = p.type === "password"; p.type = on ? "text" : "password"; $("peek").textContent = on ? "Hide" : "Show"; $("peek").setAttribute("aria-pressed", on); p.focus(); });
export function showAuth() {
  S.me = S.fight = S.room = null; const code = invited(), shut = S.door?.guests === false, known = store.get("koda-known"); mode(!known && shut);
  $("playNow").textContent = code ? "Join the duel" : "Play now"; $("playNow").hidden = shut; document.querySelector("#account summary").hidden = shut; $("account").open = shut || !!known;
  const say = host => { const who = host || "A friend"; $("playHint").textContent = code ? `${who} is waiting for you in the arena. ${shut ? (known ? "Log in to fight." : "Create your ninja and fight.") : "No account needed."}` : SOLO ? "Your fighter is saved on this computer." : shut ? (known ? "Welcome back." : "3D ninja duels. You fight right away.") : "No account needed. You can save your fighter later."; }; say();
  if (code) api("GET", "/api/door/" + code).then(d => { if (d.open) say(d.host); else $("playHint").textContent = `${d.host ? d.host + " challenged you, but the room has closed." : "This room has closed."} Come in anyway, and send a challenge back.`; }).catch(() => {});
  if (SOLO) $("account").hidden = true; show("auth"); $("authSubmit").disabled = false; if (shut && matchMedia("(pointer: fine)").matches) $("username").focus({ preventScroll: true }); game?.then(g => g.stage()).catch(() => {});
}
// The account is there; the game may still be on its way
async function walkIn(isNew) { if (document.body.dataset.view === "auth") { document.activeElement?.blur(); $("bootMsg").textContent = isNew ? "Your ninja is getting ready." : ""; show("boot"); } try { const g = await load(); $("bootMsg").textContent = ""; await g.begin(isNew); } catch (e) { if (!e.status) { broke(e); return; } showAuth(); $("authError").textContent = big(e.message); } }
$("authForm").addEventListener("submit", async e => {
  e.preventDefault(); const name = $("username").value.trim(), pass = $("password").value, no = (text, at) => { $("authError").textContent = text; $(at).focus(); }; $("authError").textContent = "";
  if (fresh && !/^[A-Za-z0-9_]{3,20}$/.test(name)) return no(name ? "Use 3 to 20 letters, numbers or underscores for the name, without spaces." : "Choose a name for your ninja.", "username"); if (!name) return no("Type your name.", "username");
  if (fresh && (pass.length < 8 || pass.length > 128)) return no("Choose a password with 8 characters or more.", "password"); if (!pass) return no("Type your password.", "password");
  $("authSubmit").disabled = true; try { await api("POST", fresh ? "/api/auth/register" : "/api/auth/login", { username: name, password: pass }); } catch (x) { $("authError").textContent = big(x.message) + (fresh && x.status === 409 ? " Try another, or log in." : ""); return; } finally { $("authSubmit").disabled = false; }
  $("password").value = ""; store.set("koda-known", 1); await walkIn(fresh);
});
$("playNow").addEventListener("click", async () => { $("authError").textContent = ""; $("playNow").disabled = true; try { await api("POST", "/api/auth/guest"); await walkIn(true); } catch (x) { if (SOLO) $("playHint").textContent = x.message; else { $("account").open = true; $("authError").textContent = big(x.message); } } finally { $("playNow").disabled = false; } });

/* ---------- start ---------- */
if (APP && !SOLO) goOnline(); // online from the PC app: this computer has the art, the shared server has the duel
(async () => {
  const door = async () => { S.door = document.body.dataset.guests === "closed" ? { guests: false } : await api("GET", "/api/door").catch(() => null); };
  if (document.body.dataset.view === "auth") { // the server saw that nobody is logged in here
    await door(); showAuth(); const pic = document.querySelector("#doorPic img"); await Promise.race([pic.decode().catch(() => {}), new Promise(r => setTimeout(r, 2500))]); letters(); load().then(g => { if (document.body.dataset.view === "auth") return g.stage(); }).catch(broke); return;
  }
  load().catch(broke); letters();
  for (let i = 0; ; i++) { try { S.me = await api("GET", "/api/me"); $("bootMsg").textContent = ""; break; } catch (e) { if (e.status === 401) break; $("bootMsg").textContent = "The server doesn't answer. Trying again."; await new Promise(r => setTimeout(r, Math.min(8000, 1500 + i * 1000))); } } // never offer a new fighter to somebody who only lost the connection
  await door(); if (S.me) await walkIn(false); else showAuth();
})();
