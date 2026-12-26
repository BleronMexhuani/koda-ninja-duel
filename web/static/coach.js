// Hana talks a new player through the first fight. She suggests, the player decides.
import { $, el, btn, img } from "./ui.js";
let on = false, n = 0;
const STEPS = [
  { id: "strike", text: "Strike first. It costs nothing, and it gives you energy for bigger techniques." },
  { id: "shuriken", text: "You have the energy now. Throw your shuriken. A wound can keep bleeding after the hit." },
  { id: "guard", text: "My staff is coming down. Guard, and you only take a third of it. Guarding gives you energy too." },
  { text: "Hold any technique to read it. The card also tells you how much damage it would do right now." },
  { text: "See the badge beside a name? That is a nature. Fire beats wind, wind beats storm, storm beats earth, earth beats water, and water beats fire." },
];
const HURT = { id: "meditate", text: "You are hurt. Meditate heals you and clears what ails you." };
let healed = false;
export const coaching = () => on;
export function begin() { on = true; n = 0; healed = false; }
export function hush() { const c = $("coach"); c.hidden = true; for (const b of document.querySelectorAll(".mv.try")) b.classList.remove("try"); }
export function end() { on = false; hush(); }
// Called when it is the player's turn. usable(id) says whether a technique can be used now
export function turn(me, usable) {
  if (!on) return; let s; if (!healed && me.hp < me.maxHp * .6 && usable("meditate")) { s = HURT; healed = true; } else { s = STEPS[n++]; if (s?.id && !usable(s.id)) s = STEPS[n++]; } hush(); if (!s) return;
  const c = $("coach"), stop = btn("soft", "I know how to fight", end); c.replaceChildren(img("img/e/hana.webp"), el("div", "", el("b", "", "Hana"), el("p", "", s.text), stop)); c.hidden = false; if (s.id) document.querySelector(`.mv[data-id=${s.id}]`)?.classList.add("try");
}
