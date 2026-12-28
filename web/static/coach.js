// Hana talks a new player through the first fight. She suggests, the player decides. What she says depends on how
// the fight stands, not on the number of the turn, and nothing is said twice.
import { $, el, btn, img } from "./ui.js";
const KEY = "koda-coached", knows = () => { try { return !!localStorage.getItem(KEY); } catch { return false; } }, learnt = () => { try { localStorage.setItem(KEY, 1); } catch { /* storage blocked */ } };
let on = false, said = new Set(), duel = false;
// when: does it fit now? { me, foe, can } hold the two fighters and what the player is able to use
const STEPS = [
  { id: "strike", n: 1, text: "Attack with your weapon first. It is free, it is always there, and it gives you energy.", when: () => true },
  { id: "guard", n: 4, text: "A storm is gathering, and it lands next turn. Guard, and you take only a third of it.", when: c => c.foe?.status.charging && c.can("guard") },
  { id: "meditate", text: "You are hurt. Meditate heals you and clears what ails you.", when: c => c.me.hp < c.me.maxHp * .45 && c.can("meditate") },
  { id: "fireball", n: 2, text: () => duel ? "Now something bigger. I lent you four techniques for this duel. They cost energy, the blue bar." : "Now something bigger. I lend you my Fireball. Techniques cost energy, the blue bar.", when: c => c.can("fireball") },
  { id: "focus", n: 3, text: "That used up your energy. Techniques you can't pay for are dark. Charge fills the blue bar again.", when: c => c.me.energy < 35 && said.has("fireball") && !c.foe?.status.charging },
  { key: "end", id: "fireball", text: "Well done. Now finish it with everything you have. Hold a technique to read what it does.", when: c => said.has("focus") && said.has("guard") && c.can("fireball") },
];
export const coaching = () => on;
export function begin(inDuel) { on = !knows(); said = new Set(); duel = !!inDuel; }
export function hush() { $("coach").hidden = true; for (const b of document.querySelectorAll(".mv.try")) b.classList.remove("try"); }
export function end() { on = false; hush(); }
// The fight is over: whoever has seen everything won't be told again
export function done(won) { if (on && (won || said.size > 3)) learnt(); end(); }
// Called when it is the player's turn. can(id) says whether a technique can be used now
export function turn(me, can, foe) {
  if (!on) return; hush(); const c = { me, foe, can }, s = STEPS.find(x => !said.has(x.key || x.id) && x.when(c)); if (!s) return; said.add(s.key || s.id);
  const box = $("coach"), stop = btn("soft", "Skip the lesson", () => { learnt(); end(); }); box.replaceChildren(img("img/e/hana.webp"), el("div", "", el("b", "", "Hana", s.n ? el("span", "dim wel-step", `Lesson ${s.n} of 4`) : null), el("p", "", typeof s.text === "function" ? s.text() : s.text), stop)); box.hidden = false; document.querySelector(`.mv[data-id=${s.id}]`)?.classList.add("try");
}
