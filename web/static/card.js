// The card of a won fight: a picture made here in the browser, with a link that challenges whoever opens it.
// Nothing leaves this computer before the player presses a button.
import { $, el, btn, img, toast, fail, S, tech, plural, GRADES } from "./ui.js";
import { fileAt } from "./at.js";
const Engine = window.KodaEngine, W = 1080, H = 1350, DISPLAY = '"Dela Gothic One","Arial Black",sans-serif', BODY = '"Zen Kaku Gothic New",system-ui,"Segoe UI",sans-serif';

// The hardest single move of the player, taken from what the server sends
export function track(f, events) { for (const e of events || []) if (e.actor === f.you && e.move) { const n = (e.hits || []).filter(h => h.target !== f.you).reduce((k, h) => k + (h.amount || 0), 0); if (n > (f.best?.n || 0)) f.best = { n, move: e.move }; } }
export const inviteLink = code => `${S.server || location.origin}/${code ? "c/" + code : ""}`;

const picture = src => new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = fileAt(src); });
// Writes one line and makes the letters smaller until it fits
function line(g, text, x, y, size, most, font, weight = 400) { let s = size; do { g.font = `${weight} ${s}px ${font}`; s -= 2; } while (g.measureText(text).width > most && s > 18); g.fillText(text, x, y); }
async function draw(f, code, link) {
  await Promise.all([document.fonts.load(`80px "Dela Gothic One"`), document.fonts.load(`700 40px "Zen Kaku Gothic New"`)]).catch(() => {});
  const c = Object.assign(document.createElement("canvas"), { width: W, height: H }), g = c.getContext("2d"), hero = Engine.snap(W, H, f.you), p = S.me.player, foe = f.foe, face = foe.pic && await picture(foe.pic);
  g.fillStyle = "#120a0c"; g.fillRect(0, 0, W, H); if (hero) g.drawImage(hero, 0, -60);
  let s = g.createLinearGradient(0, 0, 0, 330); s.addColorStop(0, "#120a0ce0"); s.addColorStop(1, "#120a0c00"); g.fillStyle = s; g.fillRect(0, 0, W, 330); s = g.createLinearGradient(0, 720, 0, 1010); s.addColorStop(0, "#120a0c00"); s.addColorStop(1, "#120a0cf5"); g.fillStyle = s; g.fillRect(0, 720, W, H - 720);
  g.textBaseline = "alphabetic"; g.fillStyle = "#fbf3e4"; line(g, "Koda", 60, 122, 76, 400, DISPLAY); g.fillStyle = "#c9b79f"; line(g, "Path of the Storm", 62, 164, 30, 400, BODY, 700);
  g.textAlign = "right"; g.fillStyle = "#f2c14e"; line(g, "Victory", W - 60, 122, 76, 480, DISPLAY); g.textAlign = "left";
  const x = face ? 262 : 60; if (face) { g.save(); g.beginPath(); g.roundRect(60, 930, 172, 172, 20); g.clip(); g.drawImage(face, 60, 930, 172, 172); g.restore(); g.lineWidth = 4; g.strokeStyle = "#d8a84e"; g.beginPath(); g.roundRect(60, 930, 172, 172, 20); g.stroke(); }
  g.fillStyle = "#fbf3e4"; line(g, p.username, x, 1000, 64, W - x - 60, DISPLAY); g.fillStyle = "#c9b79f"; line(g, `defeated ${foe.name}${foe.title ? ", " + foe.title.toLowerCase().replace(/^(your|the) /, "$1 ") : ""}`, x, 1052, 36, W - x - 60, BODY, 700);
  const stats = [["Turns", String(f.turns || 1)], ["Best hit", f.best ? String(f.best.n) : "None", f.best && tech(f.best.move).name], S.me.grade ? ["Rank", GRADES[S.me.grade], `Level ${p.level}`] : ["Rank", GRADES[0], `Level ${p.level}`], ...(p.duelWins ? [["Rating", String(p.rating), plural(p.duelWins, "duel") + " won"]] : [])], w = (W - 120) / stats.length;
  g.strokeStyle = "#d8a84e55"; g.lineWidth = 2; g.beginPath(); g.moveTo(60, 1130); g.lineTo(W - 60, 1130); g.stroke();
  stats.forEach(([k, v, more], i) => { const at = 60 + i * w; g.fillStyle = "#c9b79f"; line(g, k, at, 1168, 26, w - 16, BODY, 700); g.fillStyle = "#fbf3e4"; line(g, v, at, 1222, 48, w - 16, DISPLAY); if (more) { g.fillStyle = "#c9b79f"; line(g, more, at, 1254, 24, w - 16, BODY, 500); } });
  g.fillStyle = "#d92b42"; g.fillRect(0, H - 72, W, 72); g.fillStyle = "#fff"; line(g, `Fight me: ${new URL(link).host}${code ? "/c/" + code : ""}`, 60, H - 25, 32, W - 120, BODY, 700);
  return new Promise(ok => c.toBlob(ok, "image/jpeg", .9));
}

// open() makes the room the link leads to, or says why there is none
export async function shareCard(f, open) {
  let code = ""; try { code = await open(); } catch (e) { fail(e); } const link = inviteLink(code), blob = await draw(f, code, link); if (!blob) throw new Error("The picture could not be made.");
  const file = new File([blob], "koda-victory.jpg", { type: "image/jpeg" }), url = URL.createObjectURL(blob), d = $("cardDialog"), words = `I defeated ${f.foe.name} in Koda${f.turns ? ` in ${plural(f.turns, "turn")}` : ""}. Fight me!`, pic = el("img", "card-pic"); pic.src = url; pic.alt = `Your victory over ${f.foe.name}`;
  const copy = async () => { try { await navigator.clipboard.writeText(link); toast("Link copied. Send it to a friend."); } catch { toast(link); } }, save = () => { const a = el("a"); a.href = url; a.download = file.name; a.click(); };
  const can = !S.server && navigator.canShare?.({ files: [file] }), send = btn("primary big", "Share", async () => { try { await navigator.share({ files: [file], title: "Koda", text: `${words} ${link}` }); } catch (e) { if (e.name !== "AbortError") { save(); copy(); } } });
  d.replaceChildren(pic, el("p", "dim", code ? "Whoever opens the link fights you. Your room stays open while you keep the game open." : "The link leads to the game."), el("div", "row", ...(can ? [send] : []), btn(can ? "soft big" : "primary big", "Copy the link", copy), btn("soft big", "Save the picture", save)), btn("soft", "Close", () => d.close()));
  d.addEventListener("close", () => URL.revokeObjectURL(url), { once: true }); d.showModal(); return code;
}
