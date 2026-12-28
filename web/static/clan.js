// The clan: who is in it, its crest, and the boss everybody wears down together.
import { $, el, btn, img, api, S, coin, purse, num, plural, named, inWords, toast } from "./ui.js";
import { ask, deal, render, scene, meter } from "./hub.js";
import { until, wait, again } from "./season.js";
import { startMission, resumeMission } from "./battle.js";
const Engine = window.KodaEngine, C = { name: "", crest: null, open: "", edit: false, find: "", found: false };
const ROLES = ["Member", "Officer", "Leader"];

/* ---------- the crest: a field, a sign and two colours ---------- */
const TONES = ["#8f1d2c", "#d8a84e", "#1f3f6e", "#1e6b5c", "#4b2a78", "#23181b", "#efe6d2", "#c2571d", "#6d8f3a", "#6f8fae"], NAMES = ["Red", "Gold", "Blue", "Jade", "Violet", "Black", "Paper", "Copper", "Moss", "Steel"];
const FIELDS = ['<circle cx="32" cy="32" r="29"/>', '<path d="M5 6h54v26c0 14-11 23-27 29C16 55 5 46 5 32z"/>', '<path d="M32 2l30 30-30 30L2 32z"/>', '<path d="M32 2l26 15v30L32 62 6 47V17z"/>', '<path d="M8 3h48v58L32 49 8 61z"/>', '<path d="M32 3c5 0 7 5 11 6s9-1 12 3 1 8 2 12 6 6 6 11-5 7-6 11 2 9-2 12-8 0-12 2-6 6-11 6-7-5-11-6-9 2-12-2 0-8-2-12-6-6-6-11 5-7 6-11-1-9 3-12 8-1 12-2 5-7 10-7z"/>'];
const SIGNS = [
  '<path d="M14 23h36v5H14zM18 14c9 3 19 3 28 0l3 6c-11 3-23 3-34 0zM19 28h5v22h-5zM40 28h5v22h-5zM24 33h16v4H24z"/>', '<path d="M32 11c3 9 12 12 12 23a12 12 0 0 1-24 0c0-6 4-8 5-14 3 2 4 4 4 7 3-4 4-9 3-16z"/>', '<path d="M36 10L18 35h11l-4 19 21-27H34z"/>', '<path d="M12 40c7-14 13-20 20-20s13 6 20 20c-5-3-8-4-10-4s-3 3-10 3-8-3-10-3-5 1-10 4z"/>',
  '<path d="M10 27c8-7 15-7 22 0s14 7 22 0v8c-8 7-15 7-22 0s-14-7-22 0zM10 41c8-7 15-7 22 0s14 7 22 0v7c-8 7-15 7-22 0s-14-7-22 0z"/>', '<path d="M41 12a21 21 0 1 0 9 31 17 17 0 1 1-9-31z"/>', '<path d="M32 10l5.5 15h16L41 35l5 16-14-10-14 10 5-16-12.5-10h16z"/>', '<path d="M32 53V36M32 36c-11 1-17-5-18-17 12 0 18 6 18 17zm0-5c0-9 6-15 18-16 0 12-7 17-18 16z"/><path d="M30 34h4v20h-4z"/>',
  '<path d="M30 9h4l2 31h-8zM20 40h24v4H20zM29.5 44h5v10h-5z"/>', '<path d="M14 45l6-26 9 10 3-14 3 14 9-10 6 26zM14 47h36v5H14z"/>'];
export function crestOf(c, cls = "") {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), b = TONES[c.back], f = TONES[c.front]; s.setAttribute("viewBox", "0 0 64 64"); s.setAttribute("class", "cl-crest " + cls); s.setAttribute("aria-hidden", "true");
  s.innerHTML = `<g fill="${b}" stroke="${f}" stroke-width="2.5" stroke-linejoin="round">${FIELDS[c.field]}</g><g fill="${f}" transform="translate(32 32) scale(${[2, 4].includes(c.field) ? .68 : .8}) translate(-32 ${c.field === 1 || c.field === 4 ? -35 : -32})">${SIGNS[c.sign]}</g>`; return s;
}
const anyCrest = () => { const n = k => Math.floor(Math.random() * k), back = n(TONES.length); return { field: n(FIELDS.length), sign: n(SIGNS.length), back, front: back === 6 || back === 1 ? 5 : 6 }; };
// Every part has a row of its own, and all of it shows right away
function editor(c) {
  const row = (name, list, key, show, label) => { const r = el("div", "cl-picks"); r.setAttribute("role", "group"); r.setAttribute("aria-label", name); list.forEach((_, i) => { const b = btn(c[key] === i ? "on" : "", null, () => { Engine.sfx("click"); if (key === "back" && i === c.front) c.front = c.back; if (key === "front" && i === c.back) c.back = c.front; c[key] = i; render(); }); b.setAttribute("aria-label", label(i)); b.setAttribute("aria-pressed", c[key] === i); b.append(show(i)); r.append(b); }); return el("div", "", el("span", "dim", name), r); };
  const dot = i => { const d = el("i", "cl-dot"); d.style.background = TONES[i]; return d; };
  return el("div", "cl-editor", row("Shape", FIELDS, "field", i => crestOf({ ...c, field: i }), i => `Shape ${i + 1}`), row("Sign", SIGNS, "sign", i => crestOf({ ...c, sign: i }), i => `Sign ${i + 1}`), row("Background", TONES, "back", dot, i => NAMES[i]), row("Sign colour", TONES, "front", dot, i => NAMES[i]));
}

/* ---------- the page ---------- */
const go = (b, path, body, said) => deal(b, () => again(api("POST", `/api/clan${path}`, body)), typeof said === "function" ? said : () => said);
export const clanFind = () => C.find;
export function clanPage(d) {
  if (!d) return [scene("img/vista-night-m.webp", "Clans", "Up to thirty ninja under one crest."), wait()];
  return d.mine ? home(d) : outside(d);
}
const waits = d => (d.week.stages ? el("article", "sz-past", img("img/s/chest.webp"), el("div", "grow", el("span", "over", "The clan boss"), el("h3", "", `${plural(d.week.stages, "stage")} fell`), el("p", "dim", "Everybody who took part gets this."), purse(d.week.waits)), (() => { const b = btn("gold big", "Collect", () => go(b, "/claim", {}, r => `You received ${inWords(r)}.`)); return b; })()) : null);

function outside(d) {
  const head = scene("img/vista-night-m.webp", "Clans", `Up to ${d.most} ninja under one crest. Every week you wear a boss down together.`), out = [head, waits(d)];
  if (d.guest) return [...out, el("div", "note-bar", el("div", "grow", el("b", "", "Save your fighter to join a clan"), el("span", "dim", "Then your clan can recognise you.")), btn("primary", "Save", () => $("saveMe").click())), ...board(d)].filter(Boolean);
  if (d.locked) return [...out, el("p", "dim", `Clans open at level ${d.door}.`), ...board(d)].filter(Boolean);
  const f = el("form", "join"), i = el("input"), b = el("button", "soft", "Join"); i.placeholder = "Code of a clan"; i.maxLength = 9; i.autocomplete = "off"; i.setAttribute("aria-label", "Code of a clan"); f.append(i, b); f.addEventListener("submit", e => { e.preventDefault(); if (i.value.trim()) go(b, "/join", { code: i.value }, "Welcome to the clan."); });
  return [...out, el("h3", "", "You have a code"), f, ...board(d, true), foundation(d)].filter(Boolean);
}
function board(d, join) {
  const f = el("form", "join"), i = el("input", "link"), b = el("button", "soft", "Search"); i.placeholder = "Name of a clan"; i.maxLength = 18; i.value = C.find; i.autocomplete = "off"; i.setAttribute("aria-label", "Name of a clan"); f.append(i, b); f.addEventListener("submit", e => { e.preventDefault(); C.find = i.value.trim(); again(); render(); });
  const list = el("ol", "sz-list"); d.clans.forEach(c => { const mine = d.mine?.id === c.id, li = el("li", mine ? "you" : "", crestOf(c.crest), el("span", "grow", el("span", "", c.name), el("small", "", `${c.members}/${d.most} members, stage ${c.stage}`))); if (join) { const a = btn(c.asked ? "soft" : "primary", c.asked ? "Take back" : c.members >= d.most ? "Full" : "Ask to join", () => go(a, "/ask", { clan: c.id, yes: !c.asked }, c.asked ? "You took your request back." : "They will see your request.")); a.disabled = !c.asked && c.members >= d.most; li.append(a); } list.append(li); });
  return [el("h3", "", join ? "Find a clan" : "Clans this week"), d.clans.length || C.find ? f : null, d.clans.length ? list : el("div", "sz-empty", crestOf({ field: 3, sign: 0, back: 5, front: 1 }), el("b", "", C.find ? "No clan has that in its name" : "There is no clan yet"), el("p", "dim", C.find ? "Try a shorter part of the name." : join ? "Found the first one below." : "It needs somebody to begin."))].filter(Boolean);
}
function foundation(d) {
  const x = el("details", "fold cl-found"); x.open = C.found || !d.clans.length && !C.find; x.addEventListener("toggle", () => { C.found = x.open; }); C.crest ??= anyCrest(); const c = C.crest, name = el("input"), show = el("b", "", C.name || "Your clan"), b = btn("gold big", null, () => ask(`Found ${C.name.trim()}?`, `It costs ${num(d.price)} ryo. The name can't be changed later.`, "Found it", g => go(g, "", { name: C.name, crest: c }, () => { C.crest = null; C.name = ""; C.found = false; return "Your clan stands. Share its code to fill it."; })));
  const short = S.me.player.ryo < d.price, check = () => { b.disabled = short || C.name.trim().length < 3; }; b.append("Found the clan ", coin("ryo", d.price)); name.placeholder = "Name of your clan"; name.maxLength = 18; name.value = C.name; name.autocomplete = "off"; name.className = "cl-name"; name.setAttribute("aria-label", "Name of your clan"); name.addEventListener("input", () => { C.name = name.value; show.textContent = C.name || "Your clan"; check(); }); check();
  x.append(el("summary", "", "Found your own clan"), el("div", "cl-new", el("div", "cl-show", crestOf(c, "big"), show), name, editor(c), el("p", "dim", short ? `You need ${num(d.price)} ryo and have ${num(S.me.player.ryo)}.` : "3 to 18 letters and numbers. You can change the crest whenever you like."), b)); return x;
}

function home(d) {
  const m = d.mine, lead = m.role === 2, officer = m.role > 0, edit = lead && C.edit; if (edit) C.crest ??= { ...m.crest };
  const top = el("article", "cl-head", crestOf(edit ? C.crest : m.crest, "big"), el("div", "grow", el("span", "over", ROLES[m.role]), el("h2", "", m.name), el("p", "dim", `${m.members} of ${d.most} members.` + (m.clans > 1 ? ` Place ${m.place} of ${m.clans} clans this week.` : ""))), lead ? btn("soft", edit ? "Cancel" : "Crest", () => { C.edit = !C.edit; C.crest = null; render(); }) : null);
  const save = edit ? el("div", "cl-new", editor(C.crest), (() => { const b = btn("gold big", "Use this crest", () => go(b, "/crest", { crest: C.crest }, () => { C.edit = false; C.crest = null; return "The new crest is up."; })); return b; })()) : null;
  return [top, save, waits(d), boss(d), own(d), officer && m.requests.length ? asks(d) : null, el("h3", "", "Members"), mates(d), officer ? invite(d) : null, ...board(d), leave(d)].filter(Boolean);
}
function boss(d) {
  const m = d.mine, w = d.week, B = d.boss, run = S.me.activeBattle, none = w.tries < 1, b = run ? btn("primary big", "Resume your fight", resumeMission) : btn("primary big", none ? "Come back tomorrow" : "Fight", () => startMission({ id: d.id }, b)); b.disabled = !!S.room || !run && (none || w.other);
  return el("article", "poster tr-poster cl-boss", img(`img/e/${B.enemy}.webp`), el("div", "", el("span", "over", `Clan boss, leaves in ${until(d.end)}`), el("h3", "", B.name), el("p", "", B.text), el("div", "cl-hp", el("div", "", el("b", "", `Stage ${m.stage}`), el("span", "", `${num(m.hp)} / ${num(d.stageHp)}`)), meter(m.hp / d.stageHp)),
    el("p", "dim", w.other ? "You fought for another clan this week. From Monday on you fight here." : none ? "You have used both tries for today." : `${plural(w.tries, "try", "tries")} left today. You won't beat it alone, every bit of damage stays.`), b, S.room ? el("p", "dim", "Leave the duel room first.") : null));
}
function own(d) {
  const w = d.week, i = d.steps.findIndex((_, k) => k >= w.paid), s = d.steps[i], next = d.bounties[d.mine.stage - 1]; if (w.other) return null;
  return el("section", "cl-pay", el("div", "", el("span", "dim", "Your damage this week"), el("b", "", num(w.damage)), s ? el("div", "", meter(Math.min(1, w.damage / s.damage)), el("p", "dim", `Next at ${num(s.damage)}: `, purse(s))) : el("p", "dim", "You have reached every reward.")), el("div", "", el("span", "dim", "When this stage falls"), el("b", "", `Stage ${d.mine.stage}`), next ? el("p", "dim", "For everybody who took part: ", purse(next)) : el("p", "dim", "Nothing more to earn, only glory.")));
}
function asks(d) {
  return el("section", "cl-asks", el("h3", "", "They want to join"), el("ol", "sz-list", ...d.mine.requests.map(r => { const yes = btn("primary", "Let in", () => go(yes, "/answer", { name: r.username, yes: true }, `${r.username} is one of you now.`)), no = btn("soft", "No", () => go(no, "/answer", { name: r.username, yes: false }, `${r.username} was turned down.`)); return el("li", "", el("span", "grow", named(r.username, r), el("small", "", `Level ${r.level}`)), no, yes); })));
}
// A tap on a member shows what the leader or an officer can do
function mates(d) {
  const m = d.mine, list = el("ol", "sz-list"); m.mates.forEach((x, i) => {
    const can = !x.you && m.role > x.role, open = can && C.open === x.username, body = [el("span", "at", String(i + 1)), el("span", "grow", named(x.username, x), el("small", "", `${ROLES[x.role]}, level ${x.level}`)), el("b", "num", num(x.damage))], li = el("li", (x.you ? "you" : "") + (can ? " can" : ""));
    if (can) { const b = btn("cl-mate", null, () => { Engine.sfx("click"); C.open = open ? "" : x.username; render(); }); b.setAttribute("aria-expanded", open); b.append(...body); li.append(b); } else li.append(...body); list.append(li); if (!open) return;
    const role = (to, name, title, text) => btn("soft", name, () => ask(title, text, name, g => go(g, "/role", { name: x.username, role: to }, () => { C.open = ""; return "Done."; }))), acts = el("li", "cl-acts");
    if (m.role === 2) acts.append(x.role ? role(0, "Make a member", `Make ${x.username} a member again?`, "They can no longer let people in or send them away.") : role(1, "Make an officer", `Make ${x.username} an officer?`, "Officers let people in, see the code and can send members away."), role(2, "Hand over", `Make ${x.username} the leader?`, "You become an officer. Only they can give the lead back."));
    acts.append(btn("soft danger", "Send away", () => ask(`Send ${x.username} away?`, "What they have earned stays theirs.", "Send away", g => go(g, "/kick", { name: x.username }, () => { C.open = ""; return `${x.username} is no longer in the clan.`; })))); list.append(acts);
  }); return list;
}
function invite(d) {
  const code = d.mine.code, copy = btn("primary", "Copy", async () => { try { await navigator.clipboard.writeText(code); toast("Copied. Send it to whoever should join."); } catch { toast(`The code is ${code}.`); } }), fresh = btn("soft", "New code", () => ask("Make a new code?", "The old one stops working.", "New code", g => go(g, "/code", {}, "Here is the new code.")));
  return el("section", "cl-code", el("div", "grow", el("span", "dim", "Whoever has this code can join at once"), el("b", "", code)), fresh, copy);
}
function leave(d) {
  const last = d.mine.members === 1, b = btn("soft danger", last ? "Dissolve the clan" : "Leave the clan", () => ask(last ? "Dissolve the clan?" : "Leave the clan?", last ? `You are the last one. ${d.mine.name} will be gone, and founding a new one costs ${num(d.price)} ryo.` : (d.mine.role === 2 ? "The officer who has been here the longest becomes the leader. " : "") + (d.week.damage ? "You can't fight another clan's boss before Monday." : "You can join another clan right away."), last ? "Dissolve" : "Leave", g => go(g, "/leave", {}, "You have left."))); return el("div", "cl-leave", b);
}
// How a fight against the boss went, for the card at its end
export const struck = (r, li) => { if (r.out) { li("Damage", "It doesn't count, you left the clan"); return; } li("Damage", num(r.damage)); li("This week", num(r.total)); if (r.felled) li("The boss", r.felled > 1 ? `${r.felled} stages fell!` : "A stage fell!"); if (r.paid.ryo) li(plural(r.steps, "reward") + " reached", coin("ryo", r.paid.ryo)); if (r.paid.tokens) li("Tokens", coin("tokens", r.paid.tokens)); };
