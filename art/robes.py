"""One hundred outfits: which cut, which pieces on it, which cloth, embroidery and colours, what it costs and what it gives.
Writes web/static/robes.js (how they look) and internal/game/robes.go (what they cost). No Blender needed: python art/robes.py"""
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
# Where a cut has room for embroidery: hem (lowest point, height, times around, cloth), cuff (from the shoulder, height), back (height, size)
CUT = {
    "haori": ((.545, .16, 5, "A"), (.295, .085), (1.27, .26)), "tunic": ((.825, .10, 6, "A"), None, (1.28, .22)), "scout": (None, None, (1.28, .17)), "tabard": ((.462, .17, 5, "A"), None, (1.27, .22)),
    "ranger": ((.445, .18, 5, "A"), (.345, .080), (1.27, .25)), "pilgrim": ((.155, .22, 5, "B"), (.285, .11), (1.26, .25)), "dancer": ((.155, .22, 5, "B"), None, (1.27, .24)), "courtier": ((.605, .15, 5, "A"), (.295, .11), (1.29, .22)),
    "brigand": (None, None, (1.27, .22)), "marshal": ((.305, .25, 4, "A"), (.310, .085), (1.25, .27)), "kimono": ((.165, .30, 4, "A"), (.275, .13), (1.24, .26)), "duelist": ((.16, .22, 5, "B"), (.285, .10), (1.255, .27)),
    "wanderer": ((.800, .11, 6, "A"), (.235, .080), (1.285, .20)), "monk": ((.410, .13, 6, "A"), (.325, .075), (1.25, .26)), "samurai": (None, None, None), "vanguard": (None, None, None), "regent": ((.665, .10, 6, "A"), None, None), "rogue": (None, None, None), "shinobi": (None, None, (1.275, .17)), "crow": ((.25, .34, 3, "A"), (.36, .10), (1.22, .28)),
}
LIGHT, COAT, ARMOUR = {"tunic", "scout", "brigand", "rogue", "shinobi", "wanderer"}, {"ranger", "marshal", "crow", "tabard", "haori"}, {"samurai", "vanguard", "regent"}
WEAVE = {"seigaiha": .26, "asanoha": .20, "shippo": .15, "kikko": .17, "karakusa": .27, "kumo": .33, "lacing": .11, "plume": .18, "net": .10}
# How much one step of a boon is; the tier says how many steps an outfit has
STEP = {"tough": .015, "might": .013, "crit": .018, "dodge": .012, "heal": .05, "luck": .04, "aim": .04, "hp": .018, "leech": .015, "will": .09, "wash": .05, "start": 4, "speed": .008, "steel": .025, "edge": .05, "fire": .025, "wind": .025, "storm": .025, "earth": .025, "water": .025}
STEPS = {1: 1.0, 2: 1.6, 3: 2.3, 4: 3.0}
# id | name | cut | pieces | main cloth, second cloth, trim | weaves | hem | back | tier | price or t:tokens | level or goal | boons
TABLE = """
reedcutter|Reed cutter|tunic||#7d8a3c #4a4030 #d9c59a|karakusa asanoha|bamboo||1|250|0|heal
harbour|Harbour hand|brigand||#2d5a78 #2b2f38 #c9b27a|seigaiha net|||1|300|0|water
kiln|Kiln keeper|tunic|gourds|#a5663f #3a2a22 #e0a13c|kikko net|flames||1|350|0|fire
millhand|Mill hand|brigand|belts|#8d7a58 #3a3f34 #6e1c2c|net kikko|||1|380|0|hp
fieldrun|Field runner|scout||#4a5a34 #2a2f22 #c9b27a|net asanoha|||1|400|0|speed
nightferry|Night ferry|scout|belts|#1c2230 #0f1118 #8f97a3|asanoha net|||1|450|0|dodge
lampboy|Lamp bearer|tunic|scrolls|#d98f1e #3b2a1e #6e1214|kumo asanoha|clouds||1|450|0|luck
saltwalker|Salt walker|haori||#cfd8c8 #55606e #2d5a78|seigaiha shippo|waves||1|500|0|water
plumgarden|Plum garden|kimono||#c9627e #5a2f58 #f2e6da|karakusa shippo|petals|moon|1|550|0|heal
rainwatch|Rain watch|ranger||#3c5878 #23262f #a9b6c4|kumo net|clouds||1|550|0|wash
barley|Barley festival|dancer||#d9b56a #6e1c2c #f2e6da|karakusa asanoha|petals|lotus|1|600|0|start
snowcourier|Snow courier|ranger|fur|#d8dde6 #3c5878 #6fb7dd|asanoha net|snow||1|650|2|water
teahouse|Tea house|kimono|bigbow|#5f8f45 #e6e2d8 #c9963c|shippo karakusa|bamboo||1|650|0|heal
quarry|Quarryman|brigand|onepad|#6b6256 #2b2622 #c9963c|kikko net|||1|700|2|earth
pinegate|Pine gate guard|tabard||#2f5a3e #23262f #d6a53e|asanoha net|ridges|gate|1|700|2|tough
kiterider|Kite rider|haori||#8fb0cc #e6e2d8 #b3201c|kumo shippo|clouds|cranes|1|750|2|wind
drumcamp|War drummer|dancer|belts|#b3201c #1b1c24 #e2c67a|lacing asanoha|bolts||1|800|2|storm
inkpupil|Ink pupil|pilgrim||#eef1f4 #17191f #55606e|shippo net|waves||1|800|2|will
catalley|Cat alley|scout|gourds|#5b3a92 #17131f #d8a0c0|net asanoha||moon|1|850|2|crit
riverside|Riverside duelist|duelist||#1f5a64 #e6e2d8 #d98a6a|seigaiha shippo|waves|koi|1|900|2|water
mossback|Moss back|haori|mantle|#4a5a34 #5a4632 #c9b27a|karakusa asanoha|bamboo||2|1000|3|earth
cinderhand|Cinder hand|tunic|onepad|#2a2024 #6e1214 #ff8a3c|kikko net|flames||2|1100|3|fire
thunderclerk|Thunder clerk|pilgrim|stole|#2b3a6e #17191f #ffd25e|kumo asanoha|bolts|dragon|2|1150|3|storm
galesmith|Gale smith|brigand|gauntlets|#3d6b57 #20262e #cfe8dc|plume net|||2|1200|3|wind
orchardlord|Orchard keeper|courtier||#c8553a #f2e6da #5f8f45|karakusa shippo|petals|lotus|2|1200|3|heal hp
tidepriest|Tide priest|monk||#2d5a9a #cfd8c8 #eef3f8|seigaiha kikko|waves|koi|2|1250|3|water wash
maplecourt|Maple court|kimono||#b3421c #3a1a1c #e2c67a|karakusa kikko|maple|moon|2|1300|3|luck
bamboohall|Bamboo hall|duelist|stole|#3d6b57 #e6e2d8 #c9a24a|asanoha shippo|bamboo||2|1300|3|dodge
wolfroad|Wolf road|ranger|darkfur|#4a4e57 #23201e #a98a4c|net kikko|ridges||2|1350|3|leech
sparrow|Sparrow step|scout|mantle|#a5663f #2b2622 #f2e6da|plume net|||2|1350|3|speed
stonebridge|Stone bridge|tabard|plates|#6e7480 #2b323c #c9963c|kikko asanoha|ridges|gate|2|1400|4|tough
goldcarp|Gold carp|haori||#e0a13c #6e1c2c #fff0d0|seigaiha shippo|waves|koi|2|1450|4|luck start
kettle|Kettle and drum|dancer|bigbow|#5a2f58 #d98f1e #f2e6da|shippo karakusa|petals|lotus|2|1450|4|start
frostgarden|Frost garden|kimono|fur|#a9dcea #3c5878 #eef3f8|asanoha shippo|snow|cranes|2|1500|4|water will
silkroad|Silk road|pilgrim|hiprope|#d9b56a #7a3b22 #1f5a64|karakusa kikko|ridges||2|1500|4|wash
raftsman|Raft captain|marshal||#2d5a78 #c9b27a #eef3f8|seigaiha net|waves||2|1550|4|water aim
firewatch|Fire watch|marshal||#7d1c18 #23262f #e0a13c|kikko net|flames|phoenix|2|1600|4|no:fire tough
bellringer|Bell ringer|monk|shimenawa|#d9d2bf #6e1c2c #c9963c|shippo kikko|petals|lotus|2|1600|4|will
mothwing|Moth wing|dancer|feathers|#c9b9a0 #4a4038 #e6d6ab|plume asanoha|clouds|moon|2|1650|4|dodge
hawkmaster|Hawk master|ranger|gauntlets|#5a4632 #2b2622 #d6a53e|plume net|flock||2|1700|4|aim crit
paperstorm|Paper storm|pilgrim|scrolls|#f2ede0 #8f3526 #2b323c|net shippo|flock||2|1700|4|wind
irontea|Iron tea|courtier|gourds|#4a5a34 #2a2f22 #d9c59a|shippo karakusa|bamboo||2|1750|4|heal wash
blackreed|Black reed|scout|train|#17191f #2f3a2c #8aa06a|asanoha net|bamboo||2|1800|4|dodge crit
lanternfox|Lantern fox|haori|fur|#d9682c #f2e6da #3a2a22|kumo asanoha|clouds|moon|2|1850|5|luck will
minekeeper|Mine keeper|brigand|breast|#7a5a34 #2b2622 #d6a53e|kikko net|||2|1900|5|earth hp
spearline|Spear line|tabard|lames|#8f3526 #1b1c24 #d6a53e|lacing net|ridges||2|1950|5|tough steel
harvestmoon|Harvest moon|duelist|bigbow|#2b2a4a #d9b56a #f2e6da|kumo shippo|clouds|moon|2|2000|5|luck
quietwell|Quiet well|courtier|beads|#3c5878 #17191f #a9dcea|seigaiha asanoha|waves||2|2000|5|will wash
saltsword|Salt sword|haori|belts|#eef1f4 #2b323c #b3201c|seigaiha net|waves|crow|2|2100|5|steel
dustcaravan|Dust caravan|ranger|mantle|#c9b27a #6b4c33 #8f3526|karakusa kikko|ridges||2|2200|5|earth wash
emberdance|Ember dance|dancer|gauntlets|#ff7a2c #3a1214 #ffd98a|kikko asanoha|flames|phoenix|3|2400|5|fire
stormpilot|Storm pilot|marshal|onepad|#23306e #15131a #ffd25e|kumo net|bolts|dragon|3|2500|5|storm aim
whitepine|White pine|samurai|fur|#e6e2d8 #2f5a3e #c9963c|lacing asanoha|||3|2600|5|tough hp
rivergeneral|River general|vanguard|mantle|#1f5a8a #17191f #cfe3f2|seigaiha net|||3|2700|5|water tough
oxhorn|Ox horn|brigand|plates tassets|#6e1c1c #23201e #d6a53e|kikko net|||3|2800|5|might hp
lotuspriest|Lotus priest|monk|beads|#c9627e #f2e6da #d6a53e|shippo kikko|petals|lotus|3|2800|5|heal wash
magistrate|Magistrate|duelist|wings|#23262f #55606e #d6a53e|kikko shippo|ridges|gate|3|2900|5|will aim
springcourt|Spring court|courtier|bigbow|#f0b8c4 #8fb86a #fff4e6|karakusa shippo|petals|cranes|3|3000|6|heal luck
nightheron|Night heron|kimono|feathers|#23306e #8f97a3 #cfd8c8|plume seigaiha|flock|cranes|3|3000|6|dodge will
bronzebell|Bronze bell|pilgrim|mirror|#7a5a34 #3a2418 #f0cd80|kikko shippo|petals||3|3100|6|earth will
copperlion|Copper crest|samurai|mirror|#b0602c #2b1a16 #f0cd80|lacing kikko|||3|3200|6|fire tough
blackharbour|Black harbour|marshal|chains|#15181f #2d5a78 #b9bec8|net seigaiha|waves|koi|3|3300|6|water crit
greywarden|Grey warden|tabard|breast plates|#6e7480 #1b1c24 #cfd8c8|asanoha net|snow|gate|3|3400|6|tough
thornrose|Thorn rose|courtier|gauntlets|#7a1230 #1a1016 #e2a0b0|karakusa asanoha|petals||3|3500|6|crit leech
skybridge|Sky bridge|haori|shimenawa|#6fb7dd #eef3f8 #d6a53e|kumo shippo|clouds|cranes|3|3500|6|wind speed
jadewell|Jade well|kimono|stole|#2fae86 #123a34 #f0e6c0|shippo karakusa|waves|koi|3|3600|6|heal start
ravenscout|Raven scout|scout|feathers gauntlets|#26262e #15131a #8f8a80|plume net||crow|3|3700|6|dodge steel
bonewhite|White wolf|ranger|fur greaves|#e6e2d8 #4a4e57 #8fb0cc|net asanoha|snow||3|3800|6|leech speed
suntemple|Sun temple|monk|shimenawa beads|#e0a13c #fff0d0 #b3201c|kumo kikko|flames|phoenix|3|3900|6|fire heal
bannerman|Banner man|tabard|wings|#b3201c #e6e2d8 #1b1c24|lacing shippo|ridges|gate|3|4000|6|might start
steelpetal|Steel petal|dancer|breast|#d8a0b0 #3a2a3a #f2e6da|shippo asanoha|petals|lotus|3|4000|6|crit tough
lakeghost|Lake ghost|pilgrim|train|#cfe3ea #55708a #eef3f8|seigaiha asanoha|waves|moon|3|4100|6|dodge water
ashwalker|Ash walker|haori|darkfur chains|#4a4644 #1a1716 #c8553a|kikko net|flames||3|4200|7|fire leech
hillfort|Hill fort|samurai|darkfur|#4a5a34 #2a2218 #c9b27a|lacing karakusa|||3|4300|7|earth tough
silkassassin|Silk and steel|duelist|gauntlets belts|#5a1a2a #17131a #d8c39a|shippo asanoha|maple||3|4400|7|crit edge
windpilgrim|Wind pilgrim|pilgrim|mantle beads|#8fc4b0 #e6e2d8 #4a6a5a|plume kumo|clouds|cranes|3|4500|7|wind wash
ironboar|Iron boar|brigand|lacquer greaves|#5a3a2a #23201e #b8924a|kikko net|||3|4600|7|hp might
starwatcher|Star watcher|courtier|mantle|#1f2350 #3a3f78 #f0e6c0|asanoha kumo|clouds|moon|3|4700|7|luck aim
bridgeduel|Bridge duelist|haori|lacquer|#c9d6de #7d1c18 #d6a53e|shippo asanoha|maple|crow|3|4800|7|steel crit
seawall|Sea wall|vanguard|tassets|#2f6a62 #17252a #e2c67a|kikko seigaiha|||3|5000|7|tough water
spiderloom|Spider loom|scout|chains stole|#2a1f3a #120e18 #c9b9e0|net asanoha||web|4|t:45|7|crit leech
phoenixrobe|Phoenix robe|kimono|bigbow feathers|#d9481c #6e1214 #ffd98a|karakusa kikko|flames|phoenix|4|t:50|7|fire heal
dragonboat|Dragon boat|marshal|plates|#1f6a5a #15201f #f0cd80|seigaiha kikko|waves|dragon|4|t:50|7|water start
thunderbeast|Thunder beast|tunic|darkfur gauntlets greaves|#3a3f78 #17191f #ffd25e|kumo net|bolts||4|t:55|8|storm speed
moonpriest|Moon priest|monk|mantle mirror|#e6e8f2 #3a3f5c #b9bec8|asanoha kikko|clouds|moon|4|t:55|8|will wash
mountainking|Mountain lord|samurai|darkfur greaves|#5a4632 #1a1512 #f0cd80|lacing kikko|||4|t:60|8|earth tough
frostqueen|Frost crown|courtier|fur chains|#dff2fa #4d8cb0 #cfe3f2|asanoha shippo|snow|cranes|4|t:60|8|water will
windlord|Lord of kites|duelist|wings feathers|#e6f0ea #2f6a5a #d6a53e|plume shippo|clouds|cranes|4|t:65|8|wind dodge
firstblade|First blade|haori|lacquer stole|#17191f #7d1c18 #f0cd80|shippo net|maple|dragon|4|t:65|9|steel edge
lastlantern|Last lantern|pilgrim|hiprope mirror|#2a1c3a #c8791c #ffe0a0|kumo asanoha|flames|moon|4|t:70|9|luck leech
warmonk|War monk|monk|lacquer greaves|#8f3526 #23201e #f0cd80|kikko shippo|flames|lotus|4|t:70|9|might hp
nightregent|Night regent|regent|train|#1c1f4a #3a1230 #cfd8f0|karakusa asanoha|clouds||4|t:80|9|might will
goldregent|Golden dawn|regent|fur|#e0b040 #7d1c18 #fff0c0|karakusa kikko|flames||4|t:85|10|tough hp
whiteregent|White reign|regent|mantle|#eef1f4 #2d5a9a #f0cd80|shippo kikko|snow||4|t:85|10|tough heal
warlord|War lord's lacquer|samurai|lacquer mantle|#17151a #7d1c18 #f0cd80|lacing kikko|||4|t:90|10|might tough
tigerstripe|Road king|vanguard|darkfur chains|#c8791c #17151a #f0cd80|kikko net|||4|t:90|10|might crit
owlnight|Owl night|crow|mirror|#3a2a22 #6b5136 #d9c59a|plume net|flock||3|4400|7|dodge luck
drumlord|Drum lord|dancer|lacquer shimenawa|#5b3a92 #1a1226 #ffd25e|lacing kumo|bolts|dragon|4|t:60|8|storm might
inkmaster|Ink master|haori|scrolls beads|#e9e4d8 #15131a #6e1c2c|net shippo|flock|koi|3|4600|7|will aim
desertking|Desert crown|ranger|wings hiprope|#e6cf96 #8f3526 #1f5a64|karakusa kikko|ridges|phoenix|4|t:65|9|earth wash
hollowknight|Pale guard|vanguard|fur apron|#dfe3ea #2b2f3a #8fb0cc|net asanoha|||4|t:75|9|tough will
koipond|Koi pond|courtier|stole|#e8623a #e6f0f2 #1f5a64|seigaiha shippo|waves|koi|3|3200|6|water luck
chuninvest|Chunin's vest|shinobi|belts greaves|#23382e #3f5a3a #cfd8c8|net asanoha|||3|0|chunin|dodge aim
jonincoat|Jonin's coat|marshal|wings gauntlets|#23306e #17191f #e6e8f2|asanoha net|bolts|gate|4|0|jonin|speed might
towerplate|Tower guard|vanguard|lacquer train|#4a4e57 #6e1214 #f0cd80|net kikko|||4|0|tower25|tough start
"""
HEAD = "Made by art/robes.py. Change the table there and run it again."


def rows():
    out = []
    for l in TABLE.strip().split("\n"):
        i, name, cut, add, dye, weave, hem, back, tier, price, need, boons = [x.strip() for x in l.split("|")]; h, c, b = CUT[cut]; wa, wb = weave.split(); tier = int(tier); add = add.split()
        sewn = {"a": [wa, WEAVE[wa], 0, .22], "b": [wb, WEAVE[wb], 0, .22], "q": ["kikko" if tier % 2 else "shippo", .14, .9, 0], "r": ["shippo", .12, .8, 0]}
        if cut in ARMOUR:
            sewn["a"][2] = .55
        if hem and h:
            sewn["hem"] = [hem, *h]
            if c:
                sewn["cuff"] = [hem, *c]
        if back and b:
            sewn["art"] = [back, 0, *b]
        elif cut in ("scout", "shinobi", "marshal") or tier > 2 and cut not in ARMOUR:
            sewn["crest"] = ["gate", .080, 1.325, .046]
        B = boons.split(); n = STEPS[tier] / (1 if len(B) == 1 else 1.55); give = []
        for x in B:
            s = .05 if x.startswith("no:") else STEP[x]; v = s * n; give.append((x, max(1, round(v)) if x == "start" else max(.005, round(v * 200) / 200)))
        style = "armour" if cut in ARMOUR or {"breast", "lames", "plates", "lacquer"} & set(add) else "light" if cut in LIGHT else "coat" if cut in COAT else "robe"
        out.append(dict(id=i, name=name, cut=cut, add=add, dye=dye.split(), sewn=sewn, price=price, need=need, give=give, style=style))
    ids = [r["id"] for r in out]; assert len(set(ids)) == len(ids), [i for i in ids if ids.count(i) > 1]; looks = [(r["cut"], *r["add"], *r["dye"]) for r in out]; assert len(set(looks)) == len(looks)
    return out


def js(v):
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{k}: {js(x)}" for k, x in v.items()) + " }"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(js(x) for x in v) + "]"
    return f'"{v}"' if isinstance(v, str) else ("%g" % v).replace("0.", ".", 1) if isinstance(v, float) and 0 < v < 1 else "%g" % v


if __name__ == "__main__":
    R = rows()
    with open(os.path.join(ROOT, "web/static/robes.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"// {HEAD}\n// cut: whose shape it has; add: the pieces on it; sewn: weaves and embroidery (see SEWN in look.js)\nexport const ROBES = {{\n")
        for r in R:
            f.write(f'  {r["id"]}: {{ cut: "{r["cut"]}", add: {js(r["add"])}, sewn: {js(r["sewn"])} }},\n')
        f.write("};\n")
    with open(os.path.join(ROOT, "internal/game/robes.go"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"// Code generated by art/robes.py. DO NOT EDIT.\n\npackage game\n\n// robes are the outfits put together from cuts and pieces.\nvar robes = []Item{{\n")
        for r in R:
            t = r["price"].startswith("t:"); goal = r["need"] if not r["need"].isdigit() else ""; lvl = int(r["need"]) if r["need"].isdigit() else 0
            head = f'rare("outfit", "{r["id"]}", "{r["name"]}", {r["price"][2:] if t else 0}, {lvl}, "{goal}")' if t or goal else f'item("outfit", "{r["id"]}", "{r["name"]}", {r["price"]})' + (f'.at({lvl}, "")' if lvl else "")
            give = ", ".join(f'"{k}", {v:g}' for k, v in r["give"]); f.write(f'\t{head}.give({give}).sewn("{r["dye"][0]}", "{r["dye"][1]}", "{r["dye"][2]}").as("{r["style"]}"),\n')
        f.write("}\n")
    print(len(R), "outfits;", {s: sum(r["style"] == s for r in R) for s in ("light", "robe", "coat", "armour")})
