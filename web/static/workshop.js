// The Workshop: what opponents leave behind makes weapons stronger, becomes pieces nobody sells, and what is not wanted any more turns back into material.
import { el, btn, img, plural, coin, num, purse, api, lacks, S, phone } from "./ui.js";
const Engine = window.KodaEngine, W = { tab: "forge", kind: "weapon", pick: "", part: "", mat: "", page: 0, off: 0, far: false };
const KIT = { weapon: "Weapons", back: "Back items", outfit: "Outfits", gear: "Headgear" };
let on = {}; export const wireWorkshop = h => { on = h; }; // what hub.js lends: deal, ask, stand, segment, scene, stick, render, fight, toTabs
const shop = () => S.me.workshop, item = id => S.me.wardrobe.find(i => i.id === id), mat = id => shop().list.find(m => m.id === id), have = id => shop().have[id] || 0;
const pic = (i, n) => { const p = img(`img/w/${i.kind}-${i.part}.webp`); p.alt = ""; return n ? el("span", "ws-pic", p, el("b", "ws-plus", `+${n}`)) : el("span", "ws-pic", p); };
const dot = id => { const p = img(`img/m/${id}.webp`); p.alt = ""; return p; };
const wears = i => { const v = S.me.player.look[i.kind] || ""; return (v.endsWith("_side") ? v.slice(0, -5) : v) === i.part; };
const enough = b => Object.entries(b).every(([k, n]) => have(k) >= n), short = b => { const [k, n] = Object.entries(b).find(([k, n]) => have(k) < n) || []; return k ? `You need ${num(n - have(k))} more ${mat(k).name.toLowerCase()}.` : ""; };
const sorted = b => shop().list.filter(m => b[m.id]).map(m => [m.id, b[m.id]]);
// What something takes, each with how much of it is there. A tap shows where to find it
function needs(b) { const u = el("ul", "ws-needs"); for (const [k, n] of sorted(b)) { const x = btn(have(k) >= n ? "ok" : "", null, () => { Engine.sfx("click"); W.tab = "mats"; W.mat = k; on.render(); document.querySelector(".ws-where")?.scrollIntoView({ block: "nearest" }); }); x.append(dot(k), el("span", "", mat(k).name), el("b", "", `${num(Math.min(have(k), 9999))} / ${n}`)); x.setAttribute("aria-label", `${mat(k).name}: you have ${have(k)} of ${n}. Where to find it`); u.append(el("li", "", x)); } return u; }
// The same materials as a gain, for the result card and for taking apart
export const loot = list => { const s = el("span", "ws-loot"); for (const f of list) { const m = mat(f.id), k = el("span", f.sure ? "sure" : "", dot(f.id), el("b", "", `+${f.n}`), el("span", "sr", " " + (m?.name || f.id))); k.title = m?.name || f.id; s.append(k); } return s; };
// What a mission can leave, with the chance written beside it
export const drops = m => { if (!m.drops?.length || !shop()) return ""; const s = el("span", "ws-drops"); for (const d of m.drops) { const k = el("span", "", dot(d.id), `${d.chance}%`); k.title = `${mat(d.id).name}: ${d.n} at ${d.chance}% a win, for certain after ${plural(left(d), "more win")}`; s.append(k); } s.setAttribute("aria-label", "Can leave: " + m.drops.map(d => `${mat(d.id).name} ${d.chance}%`).join(", ")); return s; };
const left = d => Math.max(1, d.within - (shop().waits[d.id] || 0));
const pct = n => `${Math.round(n * 1000) / 10}%`, gives = (i, n) => i.kind === "weapon" ? `${pct(n * shop().step)} more damage` : `${pct(n * shop().step)} less damage taken`;
const rungs = n => { const p = el("span", "ws-rungs"); p.setAttribute("role", "img"); p.setAttribute("aria-label", `Step ${n} of ${shop().most}`); for (let i = 1; i <= shop().most; i++) p.append(el("i", i <= n ? "on" : i === n + 1 ? "soon" : "")); return p; };
const show = (i, n) => on.stand({ ...S.me.player.look, ...(i.kind === "outfit" && i.dress ? { a: i.dress[0], b: i.dress[1], t: i.dress[2] } : {}), [i.kind]: i.part, ...(i.kind === "weapon" ? { honed: n } : i.kind === "back" ? { bound: n } : {}) }, i.kind === "weapon" ? { clip: "slash" } : {});
// How far the weapon and the back item of a look are forged, for looks put together on the screen
export const stepOf = i => shop().pieces[i.id]?.step || 0;
export function mark(look) { for (const [k, f] of [["weapon", "honed"], ["back", "bound"]]) { const n = shop().pieces[`${k}:${look[k]}`]?.step; if (n) look[f] = n; else delete look[f]; } return look; }
export const news = () => { const w = shop(); return w.recipes.some(r => !r.lockReason && !item(r.item).owned && r.ryo <= S.me.player.ryo && enough(r.mats)); };
export const say = () => { const n = Object.values(shop().pieces).reduce((a, p) => a + (p.step || 0), 0), made = shop().recipes.filter(r => item(r.item).owned).length; return news() ? "Ready to make" : made || n ? `${made} of ${shop().recipes.length} recipes` : "Forge and make"; };

// A page of owned pieces to choose from: what you wear first, then what is forged already
function shelf(list, cur, choose, room) {
  const box = el("div", "ws-shelf"), per = phone() ? 8 : room, pages = Math.max(1, Math.ceil(list.length / per)); W.page = Math.min(W.page, pages - 1);
  for (const i of list.slice(W.page * per, W.page * per + per)) { const n = shop().pieces[i.id].step || 0, b = btn("ws-tile" + (i.id === cur ? " on" : ""), null, () => { Engine.sfx("click"); choose(i); }); b.append(pic(i, n), el("span", "n", i.name)); if (wears(i)) b.append(el("small", "", "Worn")); b.setAttribute("aria-pressed", i.id === cur); box.append(b); }
  if (pages < 2) return [box]; const go = d => { Engine.sfx("click"); W.page += d; on.render(); }, a = btn("soft", "‹", () => go(-1)), z = btn("soft", "›", () => go(1)); a.disabled = !W.page; z.disabled = W.page >= pages - 1; a.setAttribute("aria-label", "Page before"); z.setAttribute("aria-label", "Next page"); return [box, el("div", "pager ws-pager", a, el("b", "", `${W.page + 1} / ${pages}`), z)];
}
const worth = i => i.price + (i.tokens || 0) * 60 + (i.craft ? 1e4 : 0) + stepOf(i) * 1e4;
const owned = test => Object.keys(shop().pieces).map(item).filter(i => i && test(i, shop().pieces[i.id])).sort((a, b) => wears(b) - wears(a) || (shop().pieces[b.id].step || 0) - (shop().pieces[a.id].step || 0) || worth(b) - worth(a));

function forge() {
  const list = owned(i => i.kind === W.kind), i = list.find(x => x.id === W.pick) || list[0], kinds = on.segment([["weapon", "Weapons"], ["back", "Back items"]], W.kind, k => { W.kind = k; W.pick = ""; W.page = 0; W.far = false; on.render(); preview(); });
  if (!i) return [kinds, el("p", "dim", "You own nothing of this kind yet.")]; W.pick = i.id; const p = shop().pieces[i.id], n = p.step || 0, card = el("article", "ws-card"), now = el("div", "ws-now", el("div", "", el("small", "", "Now"), el("b", "", n ? gives(i, n) : "As it was made")));
  if (p.next) now.append(el("span", "ws-arrow", "›"), el("div", "ws-next", el("small", "", `Step ${n + 1}`), el("b", "", gives(i, n + 1))));
  const see = btn("soft", W.far ? "See it as it is" : `See step ${shop().most}`, () => { Engine.sfx("click"); W.far = !W.far; on.render(); show(i, W.far ? shop().most : n); });
  card.append(el("header", "", pic(i, n), el("div", "grow", el("h3", "", i.name), rungs(n), el("span", "dim", i.text || ""))), now);
  if (p.next) {
    const b = btn("primary", `Forge to step ${n + 1}`, () => on.deal(b, () => api("POST", `/api/workshop/${i.id}/forge`, { to: n + 1 }), () => `${i.name} is now +${n + 1}.`, () => { W.far = false; show(i, n + 1); })), no = short(p.next.mats) || lacks({ ryo: p.next.ryo }); b.append(coin("ryo", p.next.ryo)); b.disabled = !!no;
    card.append(needs(p.next.mats), el("div", "row", b, n < shop().most ? see : ""), no ? el("p", "dim", no) : "");
  } else card.append(el("p", "ws-full", "Forged to the end."));
  card.append(el("p", "ws-fair", el("b", "", "Counts in missions only. "), "In a duel everybody fights with pieces as they were made. There your steps are just for show."));
  return [kinds, card, ...shelf(list, i.id, x => { W.pick = x.id; W.far = false; on.render(); preview(); }, 12)];
}
function recipes() {
  const R = shop().recipes, order = r => item(r.item).owned ? 2 : r.lockReason ? 1 : 0;
  return [el("p", "dim", "Nobody sells these. What they give counts everywhere, like any other piece."), el("div", "ws-list", ...[...R].sort((a, b) => order(a) - order(b)).map(r => {
    const i = item(r.item), c = el("article", "ws-recipe" + (i.owned ? " done" : r.lockReason ? " locked" : "")), look = btn("ws-look", null, () => { Engine.sfx("click"); show(i, 0); if (phone()) document.getElementById("panel").scrollTo({ top: 0, behavior: "smooth" }); }), no = r.lockReason || short(r.mats) || lacks({ ryo: r.ryo }); look.append(pic(i)); look.setAttribute("aria-label", `See ${i.name} on your fighter`);
    c.append(look, el("div", "grow", el("h3", "", i.name), el("span", "dim", i.text))); if (i.owned) { c.append(el("span", "ws-done", "Yours")); return c; }
    const b = btn("primary", "Make", () => on.deal(b, () => api("POST", `/api/workshop/${i.id}/craft`), () => `${i.name} is yours. Put it on in the wardrobe.`, () => show(i, 0))); b.append(coin("ryo", r.ryo)); b.disabled = !!no; c.append(needs(r.mats), el("div", "row", b, no ? el("span", r.lockReason ? "lock" : "dim", r.lockReason || no) : "")); return c;
  }))];
}
// Where a material comes from right now: the best three fights that are open
function sources(id) {
  const me = S.me, all = [...me.missions, ...me.hunts.list, me.tower.next, ...(me.contract.done ? [] : [me.contract])].filter(m => m.unlocked && m.drops?.some(d => d.id === id)).map(m => ({ m, d: m.drops.find(d => d.id === id) }));
  return all.sort((a, b) => b.d.chance * b.d.n - a.d.chance * a.d.n || a.m.enemyInfo.maxHp - b.m.enemyInfo.maxHp).slice(0, 3);
}
function mats() {
  const box = el("div", "ws-mats"), cur = mat(W.mat) || shop().list[0]; W.mat = cur.id;
  for (const m of shop().list) { const b = btn("ws-mat" + (m.id === W.mat ? " on" : "") + (have(m.id) ? "" : " none") + (m.rare ? " rare" : ""), null, () => { Engine.sfx("click"); W.mat = m.id; on.render(); }); b.append(dot(m.id), el("b", "", num(have(m.id))), el("span", "", m.name)); b.setAttribute("aria-pressed", m.id === W.mat); b.setAttribute("aria-label", `${m.name}, you have ${have(m.id)}`); box.append(b); }
  const from = sources(cur.id), where = el("article", "ws-where", el("header", "", dot(cur.id), el("div", "grow", el("h3", "", cur.name), el("span", "dim", cur.text))));
  for (const { m, d } of from) { const b = btn("soft", "Fight", () => on.fight(m, b)); b.disabled = !!S.me.activeBattle || !!S.room || m.mode === "hunt" && !S.me.hunts.left; const who = img(`img/e/${m.enemy}.webp`); who.alt = ""; where.append(el("div", "ws-from", who, el("div", "grow", el("b", "", m.name), el("span", "dim", d.chance === 100 ? `${d.n} with every win` : `${d.n} at ${d.chance}% a win, for certain after ${plural(left(d), "more win")}`)), b)); }
  if (!from.length) where.append(el("p", "dim", "None of the fights open to you leaves it yet. Go on with the story."));
  return [Object.keys(shop().have).length ? "" : el("p", "ws-fair", el("b", "", "Your bag is empty. "), "Win any mission and the opponent leaves something behind."), box, where].filter(Boolean);
}
function apart() {
  const can = owned((i, p) => p.salvage), kinds = Object.keys(KIT).filter(k => can.some(i => i.kind === k)); if (!can.length) return [el("p", "ws-fair", el("b", "", "Nothing to take apart. "), "Pieces you buy or make can be turned back into materials here. What came free or for an achievement stays with you.")];
  if (!kinds.includes(W.part)) W.part = kinds[0]; const list = can.filter(i => i.kind === W.part).sort((a, b) => wears(a) - wears(b) || worth(a) - worth(b)), i = list.find(x => x.id === W.pick) || list.find(x => !wears(x)) || list[0]; W.pick = i.id;
  const p = shop().pieces[i.id], n = p.step || 0, got = sorted(p.salvage).map(([id, n]) => ({ id, n })), card = el("article", "ws-card", el("header", "", pic(i, n), el("div", "grow", el("h3", "", i.name), n ? rungs(n) : "", el("span", "dim", i.text || ""))), el("div", "ws-now", el("div", "", el("small", "", "It leaves"), loot(got))));
  const go = btn("primary", "Take apart", () => on.ask(`Take ${i.name} apart?`, `It is gone for good${n ? `, with its ${plural(n, "forged step")}` : ""}. ${i.craft ? "You can make it again." : i.lockReason ? "" : "You would have to buy it again."}`, "Take apart", b => on.deal(b, () => api("POST", `/api/workshop/${i.id}/dismantle`, { step: n }), () => `${i.name} is taken apart.`, () => { W.pick = ""; on.stand(); }), [loot(got)])); go.disabled = wears(i);
  card.append(el("div", "row", go, wears(i) ? el("span", "dim grow", "You are wearing it. Put on something else first.") : ""));
  return [el("p", "dim", "Ryo doesn't come back, and fallen stars are used up."), on.segment(kinds.map(k => [k, KIT[k]]), W.part, k => { W.part = k; W.pick = ""; W.page = 0; on.render(); }), card, ...shelf(list, i.id, x => { W.pick = x.id; on.render(); show(x, shop().pieces[x.id].step || 0); }, 12)];
}
export function preview() { if (W.tab !== "forge") return on.stand(); const i = item(W.pick); if (i) show(i, shop().pieces[i.id]?.step || 0); }
export function workshopTab() {
  const n = shop().recipes.filter(r => item(r.item).owned).length, tabs = on.segment([["forge", "Forge"], ["make", "Recipes"], ["mats", "Materials"], ["apart", "Take apart"]], W.tab, id => { W.tab = id; W.pick = ""; W.page = 0; W.far = false; on.toTabs(); on.render(); preview(); });
  return [on.scene("img/vista-dusk-m.webp", "Workshop", "What opponents leave behind, put to good use.", el("p", "left", `${n} of ${shop().recipes.length} recipes made`)), on.stick(tabs), ...{ forge, make: recipes, mats, apart }[W.tab]()];
}
