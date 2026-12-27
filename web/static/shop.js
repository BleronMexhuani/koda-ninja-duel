// The shop: membership, gems, and what gems can be turned into.
import { $, el, btn, img, api, fail, toast, S, coin, purse, num, plural, inWords, lacks, crest } from "./ui.js";
import { deal, ask, look } from "./hub.js";
const Engine = window.KodaEngine, pic = id => img(`img/s/${id}.webp`), date = s => new Date(s).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
export const money = c => new Intl.NumberFormat("en-IE", { style: "currency", currency: S.me.treasury.currency }).format(c / 100);
export const shopNews = () => S.me.player.member && !S.me.treasury.gift.taken;
export function shopTab() {
  const T = S.me.treasury, p = S.me.player, out = [el("div", "stick", el("div", "row", el("h2", "grow", "Shop"), el("span", "have", "You have ", coin("gems", p.gems)))), circle(T, p)];
  const secret = S.me.techniques.filter(t => t.gems && !t.owned); if (secret.length) out.push(el("h3", "", "Circle techniques"), el("div", "two", ...secret.map(t => { const b = btn("mode", null, () => look(t.id)); b.append(img(`img/t/${t.id}.webp`), el("span", "", el("b", "", t.name), el("i", "ask", purse(t.ask)))); return b; })));
  if (!S.me.solo) {
    out.push(el("h3", "", "Gems"), el("p", "dim", T.pay === "" ? "Gems can't be bought yet. You can already see what they will cost." : T.pay === "test" ? "This is a test shop. No money is taken." : "You only pay for what you see here. Nothing renews by itself."));
    out.push(el("div", "packs", ...T.packs.map(k => { const b = btn("pack" + (k.best ? " best" : ""), null, () => checkout(k)); b.append(pic(k.id), el("b", "", k.name), el("span", "g", coin("gems", k.gems), k.more ? el("i", "", `${k.more}% more`) : null), el("span", "eur", money(k.cents))); b.disabled = !T.pay; return b; })));
  }
  out.push(el("h3", "", "Turn gems into"), el("div", "packs", ...T.swaps.map(x => { const b = btn("pack", null, () => ask(`Get ${inWords(x.gets)}?`, `It costs ${plural(x.gems, "gem")}. You have ${num(p.gems)}.`, "Yes, swap", go => deal(go, () => api("POST", "/api/swap", { id: x.id }), () => `You received ${inWords(x.gets)}.`))); const short = lacks({ gems: x.gems }); b.append(pic(x.id), purse(x.gets), el("span", "eur", coin("gems", x.gems))); if (short) { b.classList.add("short"); b.title = short; } return b; })));
  out.push(el("p", "dim", "What counts in a duel: your techniques, their forms, your natures, and small bonuses from eyes and clothes. All of that can be earned by playing. Membership gives nothing extra in a duel.")); return out;
}
function circle(T, p) {
  const c = el("section", "circle-card" + (p.member ? " in" : "")), end = p.memberUntil && date(p.memberUntil); c.append(el("header", "", pic("crest"), el("div", "", el("h3", "", "The Storm Circle", crest(p.member)), el("p", "dim", p.member ? `You are a member until ${end}. It ends by itself.` : "Membership for people who play a lot. It ends by itself, nothing renews."))));
  if (p.member) { const g = btn("gold", T.gift.taken ? "Collected today" : "Collect today's gift", () => deal(g, () => api("POST", "/api/member/gift"), r => `You received ${inWords(r)}.`)); g.disabled = T.gift.taken; c.append(el("div", "row", g, purse(T.gift.purse))); }
  c.append(el("ul", "perks", ...T.perks.map(k => el("li", "", el("b", "", k.name), el("span", "dim", k.text)))), el("div", "row", ...T.plans.map(k => { const b = btn(k.id === "season" ? "gold" : "soft", p.member ? `${k.name} more` : k.name, () => ask(p.member ? "Stay longer?" : "Join the Storm Circle?", `${k.name} cost ${plural(k.gems, "gem")}. You have ${num(p.gems)}.`, p.member ? "Stay" : "Join", go => deal(go, () => api("POST", "/api/member", { id: k.id }), r => `You are a member until ${date(r.until)}.`))); b.append(coin("gems", k.gems)); return b; }))); return c;
}
async function checkout(k) {
  Engine.sfx("click"); if (S.me.player.guest) { toast("Save your fighter first, so your gems can't get lost."); $("saveMe").click(); return; }
  ask(`${num(k.gems)} gems for ${money(k.cents)}`, S.me.treasury.pay === "test" ? "Test shop: you get the gems and no money is taken." : "", "Buy", go => deal(go, async () => { const o = await api("POST", "/api/orders", { pack: k.id }); return api("POST", `/api/orders/${o.order.id}/pay`); }, () => `${num(k.gems)} gems are yours.`));
}
