// What is only made in the Workshop: put together from the same parts and cuts as everything in armoury.js and robes.js.
import { ARMS, PACKS } from "./armoury.js";
import { ROBES } from "./robes.js";
const Q = { q: ["kikko", .14, .9, 0], r: ["shippo", .12, .8, 0] };
Object.assign(ARMS, {
  twoshortstorms: { of: "daggers", pal: "storm", parts: [["hilt_dagger"], ["lightning", .066, .4], ["hang_twin", -.092, .8]] },
  lanterneel: { of: "katana", pal: "sea", parts: [["hilt_silk"], ["serpent", .107, 1], ["hang_bells", -.16, 1], ["guard_moon", .101, 1]] },
  kilnbreath: { of: "fan", pal: "ember", parts: [["hilt_fan"], ["maplefan", .03, 1.08], ["hang_charm", -.106, .9]] },
  gullharvest: { of: "scythe", pal: "sea", parts: [["pole_spiral"], ["wingscythe", .78, 1.12], ["hang_feather", .7, 1]] },
  coalgarden: { of: "staff", pal: "ember", parts: [["pole_branch"], ["crystals", .78, 1.12], ["hang_charm", .7, 1]] },
  thundermill: { of: "ringstaff", pal: "storm", parts: [["pole_iron"], ["wheel", .78, 1.12], ["hang_ribbon", .7, 1]] },
  rimequill: { of: "katana", pal: "ice", parts: [["hilt_cane"], ["plume", .107, 1], ["hang_feather", -.16, 1], ["guard_star", .101, 1]], cover: "sheath_straight" },
  walkinghill: { of: "odachi", pal: "jade", parts: [["hilt_long"], ["cleaver", .15, 1.45], ["hang_beads", -.232, 1.1], ["guard_horn", .144, 1.35]] },
});
Object.assign(PACKS, {
  oldriverbed: { pal: "sand", parts: [["turtleshield"], ["add_rope"]] },
  embermoth: { pal: "ember", parts: [["mothwings"]] },
  kiteweather: { pal: "ice", parts: [["fourstreamers"], ["add_bells"]] },
  fiverivers: { pal: "ice", parts: [["fivetails"]] },
  stormcrown: { pal: "violet", parts: [["bolthalo"]] },
});
Object.assign(ROBES, {
  bellowscoat: { cut: "brigand", add: ["belts", "gauntlets"], sewn: { a: ["kikko", .17, 0, .22], b: ["net", .1, 0, .22], ...Q } },
  loomofnight: { cut: "kimono", add: ["mirror"], sewn: { a: ["kumo", .33, 0, .22], b: ["shippo", .15, 0, .22], ...Q, hem: ["clouds", .165, .3, 4, "A"], cuff: ["clouds", .275, .13], art: ["moon", 0, 1.24, .26] } },
  starplate: { cut: "vanguard", add: ["wings", "tassets"], sewn: { a: ["asanoha", .15, 0, .28], b: ["net", .1, 0, .2], ...Q }, plates: ["#3b4a78", "#cfe6ff"] },
});
