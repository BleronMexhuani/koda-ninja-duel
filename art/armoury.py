"""Which parts of forge.py make which weapon and which back item, in what colours, for what price and with what bonus.
python art/armoury.py  writes web/static/armoury.js and internal/game/armoury.go"""
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
# metal, bright edge, fittings, wood or lacquer, cord, cloth, glow, dark metal, second cloth
COLOURS = {k: v.split() for k, v in dict(
    steel="M#99a2ad M#eef4fa M#b8924a P#141218 C#23262f C#8c1f1c G#8fc8ff M#3b3732 C#ece2c8",
    blue="M#5f7fae M#dcebff M#c9d3da P#16233f C#1f3f78 C#2d5a9a G#6fb7ff M#26324a C#e6eef6",
    black="M#2c2f36 M#a9b2c0 M#7c828c P#0f0f14 C#17181d C#2b2d35 G#d8dde6 M#17181d C#8c1f1c",
    gold="M#d6a53e M#fff0b8 M#e6c06a P#5a1216 C#8c1f1c C#a8241c G#ffd25e M#6a4a1c C#f6ead2",
    bronze="M#a9743c M#f0cf9a M#6d5a34 D#4a2d1b C#3f5a3a C#5f7a45 G#ffb648 M#4a3520 C#e6d6ab",
    copper="M#c0683a M#ffd0a8 M#3f8a78 D#5a3420 C#1f5a64 C#2f8a86 G#7ae0c8 M#5a2c1a C#f2e6da",
    rose="M#d89aa8 M#fff0f2 M#c9a24a P#5a2f3a C#c9627e C#e8a0b8 G#ff8fb0 M#7a4a56 C#fff4ee",
    white="M#dfe5ec M#ffffff M#d6b05a P#e8e6e0 C#cfd6de C#f4f4f0 G#dff2ff M#9aa4b0 C#6f9ac0",
    jade="K#4fae86 K#c8f4dc M#d6b05a D#23382e C#2f6a4a C#3f8a62 G#8fffc0 M#2a5a46 C#f0ead0",
    bone="X#d9cdb0 X#f6efdc M#6b5136 D#3a2a20 C#6b4c33 C#7a2f22 G#ff7a3a X#8f8168 C#e2d8bf",
    wood="D#8a5c36 D#c9965c M#6d6a62 D#6b4427 C#e6dcc4 C#5f8f45 G#ffe08a D#4a3222 C#f0e4c4",
    ice="M#a9dcee M#f4fdff M#cfe3f2 P#2a4a66 C#6fb7dd C#cfeaf6 G#a8ecff M#4d8cb0 C#f4fbff",
    ember="M#4a2a24 G#ff8a3a M#8a3a1c P#1c1010 C#6e1214 C#d9481c G#ff6a1e M#241514 C#ffb648",
    storm="M#6a70b8 M#f4f6ff M#ffd25e P#1a1a33 C#ffd25e C#3a3f78 G#ffe66a M#2c2f5c C#e6e8f2",
    violet="M#7a5fae M#f0e2ff M#c9b9e0 P#22143a C#5b3a92 C#7a4bb8 G#c79bff M#38264f C#efe6fa",
    blood="M#7d2a2a M#ffd4cc M#b8924a P#1a0c0e C#5a1014 C#a01c1c G#ff3a30 M#3a1416 C#17131f",
    moss="M#6d8a5a M#e4f4cc M#8a6a34 D#4a4a2a C#4a5a2a C#7a9a3a G#c8ff7a M#34452a C#e6d6ab",
    sea="M#4a9aa6 M#dcfaff M#c9d8d2 P#123a44 C#1f5a64 C#2f8aa0 G#7af0ff M#1f4a54 C#f0f6f0",
    sand="M#c9a86a M#fff0d0 M#8a5a2a D#7a5a34 C#c9b27a C#d9b56a G#ffdf9a M#6d5a3a C#8f3526",
    night="M#3a4266 M#c9d4ff M#aeb6c8 P#12142a C#23306e C#2b2a5a G#9ab0ff M#1a1f3a C#d9d2bf",
    pearl="M#e8dfe6 M#ffffff M#c9b0d0 P#f0e8ea C#d8b8d0 C#efe0ee G#ffd8f4 M#a898ac C#9adfd8",
    rust="M#9a5a3a M#d8a078 M#6d4a34 D#4a3a2c C#6b4c33 C#8f3526 G#ffa04a M#4a2a1c C#c9b27a",
    cherry="M#b9c1cc M#fff4f6 M#d8a0b0 P#7d1c2c C#f0b8c8 C#f2b4c4 G#ffc0d4 M#5a4a52 C#ffffff",
    meadow="M#c9a24a M#fff4c4 M#b8924a D#5a3a1c C#4a6a2a C#5a8f3a G#ffe27a D#3a2616 C#f5b923",
    sun="M#f0b83a M#fffbe0 M#d8782a P#f2e6c8 C#d8782a C#f0a028 G#fff08a M#9a6a1c C#fff8e4").items()}
STEP = {"tough": .011, "might": .010, "crit": .018, "dodge": .012, "heal": .05, "luck": .04, "aim": .04, "hp": .011, "leech": .012, "will": .09, "wash": .05, "start": 4, "speed": .007, "steel": .025, "edge": .05, "fire": .025, "wind": .025, "storm": .025, "earth": .025, "water": .025}
POWER = {1: .7, 2: 1.0, 3: 1.4, 4: 1.8}

BLADES = "moonblade straight jian sabre flamberge sawback leafsword cleaver ringdao hooktip needle drill broken twintine plume boneblade lightning shinai bokken shard talisman wavecut shears tigerclaw thornvine keysword serpent windowed fishspine goldleafed glassedge".split()
HEAVY = "kanabo ironhammer mallet flanged morningstar axe twinaxe beardaxe warpick rake oar brush broom parasol openparasol lantern anchor greatbell standbell".split()
SHEATH = {**{h: "sheath_curved" for h in "moonblade hooktip goldleafed glassedge bokken wavecut".split()}, **{h: "sheath_straight" for h in "straight jian needle twintine windowed plume shinai".split()}, **{h: "sheath_broad" for h in "sabre leafsword sawback flamberge broken".split()}}

# Name | head | colours | what it gives
WEAPONS = {
    "katana": """Reed Cutter|moonblade|moss|wind
Village Blade|straight|steel|steel
Sunday Sword|bokken|wood|hp
Bamboo Lesson|shinai|wood|start
Kitchen Justice|cleaver|steel|might
Woodcutter's Hatchet|axe|rust|earth
Drumstick of Tama|mallet|bronze|start
Ferryman's Sabre|sabre|copper|water
Two-Note Fork|twintine|steel|aim
Rainy Day Parasol|parasol|blue|dodge
Broom of the Tenth Step|broom|wood|wash
Student's Brush|brush|black|will
Willow Leaf|leafsword|jade|dodge
Fisher's Regret|fishspine|bone|water
Blue Hour|moonblade|blue|speed
Scholar's Edge|jian|white|will
Crab Pincer|shears|copper|edge
Rusted Oath|sawback|rust|leech
Sleeping Needle|needle|violet|luck
River Hook|hooktip|sea|water
Lamp for Lost People|lantern|bronze|heal
Goose Quill|plume|white|wind
Old Miller's Pick|warpick|rust|crit
Cathouse Claws|tigerclaw|rose|crit
Candle Flame|flamberge|ember|fire
Nine Rings of Goro|ringdao|bronze|tough
Thunder Splinter|lightning|storm|storm
Paper Verdict|talisman|cherry|luck
Rose Stem|thornvine|rose|leech
Tide Line|wavecut|sea|water steel
Key to the Cellar|keysword|bronze|luck
Glass Winter|glassedge|ice|water crit
Bone Whistle|boneblade|bone|leech
Garden Snake|serpent|moss|luck speed
Autumn Script|goldleafed|gold|heal
Half a Promise|broken|black|edge
Window to the Yard|windowed|night|dodge
Corkscrew Wind|drill|copper|aim
Quartz Tooth|shard|violet|will crit
Four Winds Mace|flanged|blue|wind
Pebble on a Chain|morningstar|steel|earth might
Twin Moons Axe|twinaxe|night|might
Snow Lotus Edge|jian|ice|water will
Lacquer Night|moonblade|black|crit steel
Orchard Thief|sabre|cherry|speed luck
Ash Tongue|flamberge|blood|fire leech
Copper Dragonfly|glassedge|copper|dodge aim
Judge of Small Things|straight|gold|aim edge
Whale Rib|boneblade|white|hp water
Firefly Script|goldleafed|night|luck will
Red Thread|moonblade|blood|leech crit
Last Light of Kurohama|glassedge|sun|fire edge""",
    "odachi": """Gate Bar|kanabo|wood|tough
Rice Pounder|mallet|wood|hp
Barge Oar|oar|wood|water
Quarry Hammer|ironhammer|steel|earth
Long Goodbye|moonblade|steel|steel
Butcher of Ino|cleaver|rust|might
Harbour Anchor|anchor|rust|tough water
Ox Horn Axe|beardaxe|bone|might
Night Watch Umbrella|openparasol|night|dodge
Calligrapher's Fury|brush|blood|will
Temple Bell Hammer|greatbell|bronze|will hp
Leaf Rake of Doom|rake|rust|luck
Red Demon Club|kanabo|blood|might
Mountain Saw|sawback|moss|earth
Sail Splitter|sabre|sea|wind water
Twin Peaks|twinaxe|steel|might earth
Winter's Long Tooth|glassedge|ice|water
Crooked Pine|serpent|moss|earth luck
Broken Bridge|broken|steel|edge
Festival Mallet|mallet|cherry|start luck
Pillar of Rings|ringdao|gold|tough
Star on a Stick|morningstar|night|crit
Bolt of the Fifth Drum|lightning|storm|storm
Pale Feather|plume|pearl|wind speed
Widow's Shears|shears|black|crit edge
Forge Heart|ironhammer|ember|fire
Door of the Tower|keysword|gold|will luck
Greenwood Greatblade|leafsword|jade|heal earth
Straw Storm|broom|sun|wind wash
Sun Umbrella|openparasol|sun|fire dodge
Skeleton Carp|fishspine|white|water leech
Burning Canal|flamberge|ember|fire might
Violet Monolith|shard|violet|will storm
Deep Sea Anchor|anchor|sea|water hp
King of Clubs|kanabo|gold|might tough
Thorn Wall|thornvine|blood|leech earth
Pagoda Splitter|goldleafed|blood|steel might
Horizon|moonblade|white|steel edge""",
    "daggers": """Sparrow Knives|straight|steel|speed
Bread and Butter|cleaver|wood|hp
Barn Sickles|hooktip|rust|leech
Garden Forks|trident|bronze|aim
Two Hatchets|axe|steel|might
Sewing Kit|needle|rose|crit
Pocket Shears|shears|steel|edge
Bamboo Pegs|bokken|jade|earth
Cat's Welcome|tigerclaw|black|crit
Folded Letters|talisman|white|luck
Twin Leaves|leafsword|moss|heal
Fishbone Pair|fishspine|bone|water
Wasp and Hornet|drill|sun|aim
Spare Keys|keysword|copper|luck
Little Mallets|mallet|cherry|start
Icicle Pair|shard|ice|water
Heron Feathers|plume|blue|wind
Lizard Tails|serpent|jade|dodge
Ember Tongues|flamberge|ember|fire
Quarter Moons|moonspade|night|dodge luck
Storm Forks|sasumata|storm|storm
Bee Stings|needle|gold|crit speed
Bandit Teeth|sawback|blood|leech
Ink Pens|brush|night|will
River Glass|glassedge|sea|water crit
Thorn Sisters|thornvine|rose|leech luck
Pepper and Salt|broken|black|edge steel
Sparks|lightning|violet|storm speed
Golden Needles|goldleafed|gold|heal aim
Last Two Words|wavecut|blood|crit edge""",
    "fan": """Market Fan|roundfan|wood|start
Kitchen Breeze|palmfan|moss|heal
Maple Hand|maplefan|rust|luck
Goose Fan|featherfan|white|wind
Pond Leaf|lotusleaf|jade|wash
Night Bat|batfan|black|dodge
Iron Petals|bladefan|steel|steel
Small Wave|wavefan|blue|water
Cabbage Butterfly|butterflyfan|pearl|speed
Silver Sickle Fan|mooncrescentfan|white|crit
Dancer of Ise|roundfan|cherry|will
Peacock Breath|featherfan|jade|wind luck
Red Leaf Duel|maplefan|blood|fire
Swallowtail|butterflyfan|sun|speed dodge
Nine Knives Smiling|bladefan|gold|crit steel
Great Tide|wavefan|sea|water wash
Belfry Bat|batfan|violet|will dodge
Phoenix Plume|featherfan|ember|fire heal
Moonrise Fan|mooncrescentfan|night|edge luck
Royal Palm|palmfan|gold|tough wind""",
    "scythe": """Rice Sickle|ricesickle|rust|hp
Hay Day|reaper|wood|start
Pruning Moon|moonscythe|steel|crit
Heron's Neck|gravehook|white|aim
Tooth of the Field|toothscythe|bone|leech
Red Maple Reaper|maplescythe|rust|luck
Low Tide|tidescythe|blue|water
Crow's Wing|wingscythe|black|dodge
Rib of the Hill|bonescythe|bone|earth
Two Harvests|twinreaper|steel|might
Orchard Queen|reaper|cherry|heal leech
Grave Hook|gravehook|blood|leech
Ice Crescent|moonscythe|ice|water crit
Seventh Autumn|maplescythe|gold|luck heal
Undertow|tidescythe|sea|water leech
Swan Song|wingscythe|pearl|wind will
Ember Harvest|reaper|ember|fire
Serrated Night|toothscythe|night|crit leech
Twin Eclipses|twinreaper|violet|will might
White Rib|bonescythe|white|hp leech""",
    "staff": """Fishing Trident|trident|bronze|water
Shepherd's Fork|sasumata|wood|tough
Lamp Post|lantern|steel|will
Shell Spear|straight|sand|steel
Forked Lightning|lightning|storm|storm
Crystal Root|crystals|violet|will
Brazier of the Pass|firebasket|rust|fire
Glacier Staff|crystals|ice|water
Comet Cage|cometball|night|luck
Carp Pole|carp|sun|water luck
Naginata of Ume|moonblade|cherry|steel
Moon Spade|moonspade|steel|earth
Horned Post|hornhead|bone|might
Sea King's Fork|trident|sea|water
Flame Glaive|flamberge|ember|fire
Star Lantern|lantern|gold|heal will
Thunder Cage|cometball|storm|storm aim
Bramble Staff|thornvine|moss|earth leech
Emerald Root|crystals|jade|heal earth
Eye of the Comet|cometball|blood|crit fire""",
    "ringstaff": """Pilgrim's Pennant|pennant|rust|start
Lotus Staff|lotusbud|rose|heal
Water Wheel|wheel|wood|water
Raccoon Drum|tanuki|wood|luck
Crane Staff|crane|white|wind
Sun Disc|sundisc|bronze|fire
Bell Ringer|standbell|copper|will
Night Lotus|lotusbud|violet|will heal
Battle Standard|pennant|blue|might
Wheel of Seasons|wheel|jade|wash
Black Crane|crane|black|dodge
Morning Disc|sundisc|gold|fire heal
Thunder Drum Staff|tanuki|storm|storm
Golden Carp Staff|carp|gold|luck start
Iron Wheel|wheel|steel|tough
Harvest Banner|pennant|sun|hp start
Snow Lotus|lotusbud|ice|water heal
Glass Sun|sundisc|sea|water aim
Temple Voice|standbell|gold|will wash
Red-Crowned Crane|crane|blood|wind speed"""}

# Name | piece | extra or - | colours | what it gives
BACKS = {
    "cloth": """Traveller's Cape|longcape|-|rust|tough
Shoulder Cloak|halfcape|-|blue|dodge
Forked Cape|splitcape|-|black|speed
Short Mantle|shortmantle|-|moss|hp
Straw Raincoat|strawcoat|-|sand|water
Two Ribbons|twinstreamers|-|cherry|luck
Three-Layer Cape|layeredcape|-|night|tough
Wolf Collar|furcape|-|steel|hp
Festival Knot|greatknot|-|rose|heal
Tattered Standard|tornbanner|-|blood|might
Rooster Cloak|feathercape|-|rust|wind
Rainbow Streamers|fourstreamers|-|sun|start
Snow Fox Collar|furcape|add_tassels|white|water
Duke's Cape|longcape|add_tassels|gold|tough will
Night Raven Cloak|feathercape|-|black|dodge crit
Storm Rider Cape|splitcape|add_bells|storm|storm
Sea Silk Cape|layeredcape|-|sea|water heal
Priest's Mantle|shortmantle|add_beads|pearl|will wash
Harvest Coat|strawcoat|add_rope|wood|earth hp
Empress Knot|greatknot|add_tassels|violet|luck heal
Swallow Tails|splitcape|-|white|speed dodge
Fire Bird Cloak|feathercape|-|ember|fire
Red Streamers|twinstreamers|add_bells|blood|crit
Cape of the Last King|furcape|add_tassels|gold|might tough""",
    "wings": """Dove Wings|dovewings|-|white|heal
Hawk Wings|hawkwings|-|rust|aim
Cabbage White|butterflywings|-|pearl|luck
Barn Bat|batwings|-|black|dodge
Paper Wings|paperwings|-|cherry|wind
Bamboo Glider|gliderwings|-|sand|speed
Pond Dragonfly|dragonflywings|-|sea|speed
Moth Wings|mothwings|-|bone|will
Oak Leaf Wings|leafwings|-|moss|earth
Two Great Fans|fanwings|-|blue|wind
Beetle Shell|beetleshell|-|jade|tough
Resting Wings|foldedwings|-|steel|hp
Single Black Wing|onewing|-|night|crit
Icicle Wings|icewings|-|ice|water
Little Fires|flamewings|-|ember|fire
Swallowtail Wings|butterflywings|-|sun|luck speed
Vampire Moth|mothwings|-|blood|leech
Dawn Hawk|hawkwings|add_tassels|gold|aim fire
Violet Bat|batwings|-|violet|dodge will
Maple Wings|leafwings|-|rust|luck earth
Golden Scarab|beetleshell|add_tassels|gold|tough luck
Letter Wings|paperwings|add_charms|white|will wind
Theatre Fans|fanwings|add_tassels|blood|might luck
Storm Dragonfly|dragonflywings|-|storm|storm speed
White Swan|foldedwings|add_beads|pearl|heal wind
Crimson Wing|onewing|-|blood|leech crit
Amethyst Wings|icewings|-|violet|will water
Blue Flame Wings|flamewings|-|blue|fire storm""",
    "halo": """Bead Ring|beadhalo|-|wood|will
Rising Sun|sunhalo|-|bronze|fire
Quarter Moon|moonhalo|-|steel|crit
Summer Clouds|cloudhalo|-|blue|wind
Lotus Throne|lotushalo|-|rose|heal
Maple Ring|maplehalo|-|rust|luck
Water Ring|wavehalo|-|sea|water
Iron Gears|gearhalo|-|steel|tough
Bronze Mirror|mirrordisc|-|bronze|aim
Snow Crystal|snowhalo|-|ice|water
Ring of Fire|flamehalo|-|ember|fire
Ring of Bolts|bolthalo|-|storm|storm
Ring of Swords|swordhalo|-|steel|steel
Watching Eye|eyehalo|-|violet|aim
River Dragon Ring|dragonring|-|jade|hp
Noon|sunhalo|add_beads|gold|fire heal
Blood Moon|moonhalo|-|blood|leech crit
Jade Beads|beadhalo|add_tassels|jade|will heal
Thunderheads|cloudhalo|add_bells|night|storm wind
Clockwork|gearhalo|-|copper|aim speed
Black Lotus|lotushalo|-|black|crit leech
Gold Leaf Ring|maplehalo|add_tassels|gold|luck start
Night Mirror|mirrordisc|add_charms|night|will dodge
Ten Golden Swords|swordhalo|-|gold|steel edge
Eye of the Desert|eyehalo|add_beads|sand|earth luck
Red Dragon Ring|dragonring|-|blood|might hp""",
    "shield": """Round Shield|roundshield|-|rust|tough
Pot Lid|roundshield|add_rope|wood|hp
Turtle Shell|turtleshield|-|moss|tough
Door of the House|towershield|-|wood|tough
Kite Shield|kiteshield|-|blue|tough
Drum Shield|drumshield|-|cherry|start
Great Leaf|leafshield|-|jade|heal
Crossed Axes|crossedaxes|-|steel|might
Cart Wheel|wheelshield|-|wood|earth
Sea Turtle|turtleshield|add_beads|sea|water tough
Gate Guard|towershield|add_charms|blood|tough will
Winter Leaf|leafshield|-|ice|water heal
Raider Axes|crossedaxes|add_feathers|black|might crit
Sun Shield|roundshield|add_tassels|gold|tough fire
Falcon Shield|kiteshield|add_feathers|white|tough wind
Millstone Wheel|wheelshield|add_rope|steel|earth tough""",
    "pack": """Bedroll|bedroll|-|moss|hp
Quiver|quiver|-|rust|aim
Berry Basket|bamboobasket|-|moss|heal
Medicine Chest|medicinechest|-|wood|heal
Three Scrolls|scrollrack|-|bronze|start
Book Seller|bookstack|-|rust|will
Water Barrel|barrel|-|wood|water
Tea Kettle|bigkettle|-|steel|start
Coin Chest|coinchest|-|gold|luck
Songbird Cage|birdcage|-|bronze|wind
Fishing Trip|fishrod|-|sea|water
Carpenter's Rack|toolrack|-|wood|earth
Little Stove|stove|-|steel|fire
Rice Shovel|riceshovel|-|sand|earth
Treasure Sack|treasurebag|-|moss|luck
Great White Scroll|giantscroll|-|steel|will start
Library|bookstack|add_lantern|violet|will aim
Storm Quiver|quiver|add_feathers|storm|storm aim
Pharmacist|medicinechest|add_charms|jade|heal wash
Camp Fire|stove|add_knives|ember|fire
Smuggler's Barrel|barrel|add_rope|black|luck dodge
Emperor's Kettle|bigkettle|add_tassels|gold|start heal
Forbidden Scroll|giantscroll|add_charms|blood|will leech
Archivist|scrollrack|add_charms|night|start will
Phoenix Cage|birdcage|add_tassels|ember|fire luck
Bandit's Loot|treasurebag|add_knives|blood|luck crit""",
    "flag": """War Banner|warbanner|-|blood|might
Twin Banners|twinbanners|-|blue|might
Five Flags|fiveflags|-|rust|start
Paper Wands|paperwand|-|white|wash
Pinwheels|pinwheels|-|cherry|wind
Carp Streamers|koistreamer|-|sun|luck
Back Parasol|backparasol|-|rose|dodge
Fan Standard|fanstandard|-|gold|might
Two Lanterns|twinlanterns|-|rust|will
Bell Frame|bellframe|-|bronze|will
Wind Chimes|windchimes|-|steel|wind
Red Gate|redgate|-|blood|will
Incense Burner|censer|-|bronze|wash
Lantern Tree|lanterntree|-|sun|heal
Night Market|lanterntree|add_tassels|violet|luck will
Commander's Banner|warbanner|add_feathers|black|might tough
Moon Parasol|backparasol|add_bells|night|dodge will
Sea Festival|koistreamer|add_beads|sea|water luck
Temple Bell|bellframe|add_rope|gold|will wash
Blue Gate|redgate|-|sea|water will
Snow Lanterns|twinlanterns|add_charms|ice|water heal
Black and White|twinbanners|-|black|crit might""",
    "music": """Lute|biwa|-|wood|heal
Long Zither|koto|-|bronze|will
War Drum|wardrum|-|blood|storm
Gong|biggong|-|gold|will
Three Flutes|flutes|-|jade|wind
Three-String Banjo|shamisen|-|rust|luck
Moonlight Lute|biwa|add_tassels|night|heal will
Thunder Drum|wardrum|add_bells|storm|storm start
Silver Gong|biggong|add_rope|white|will aim
Court Zither|koto|add_tassels|cherry|will heal
Night Player|shamisen|add_charms|violet|luck dodge""",
    "wild": """Fox Tail|foxtail|-|rust|luck
Stag Antlers|antlers|-|bone|might
Plum Bough|plumbough|-|cherry|heal
Pine Bough|pinebough|-|moss|earth
Bamboo Bundle|bamboobundle|-|jade|earth
Mushroom Garden|mushrooms|-|blood|leech
Crystal Growth|crystalback|-|violet|will
Coral|coralback|-|rose|water
Icicles|icicles|-|ice|water
Thorn Branches|thornback|-|rust|edge
Sunflowers|sunflowers|-|meadow|heal
Lily Pads|lotuspads|-|moss|water
Spider Legs|spiderlegs|-|black|crit
Scorpion Tail|scorpiontail|-|sand|crit
Scallop Shell|shellback|-|pearl|tough
Ginkgo Branch|gingkoback|-|sun|luck
Three White Tails|threetails|-|white|luck will
Silver Stag|antlers|add_beads|white|might heal
Winter Plum|plumbough|add_charms|ice|heal water
Emerald Growth|crystalback|-|jade|earth heal
Deep Coral|coralback|-|sea|water hp
Rose Thorns|thornback|-|cherry|leech edge
Queen Spider|spiderlegs|-|blood|leech crit
Ghost Mushrooms|mushrooms|-|ice|wash leech
Black Scorpion|scorpiontail|-|night|crit edge
Five Gold Tails|fivetails|-|sun|luck fire
Five Night Tails|fivetails|-|violet|will luck""",
    "odd": """Four Swords|fourblades|-|rust|steel
Bundle of Spears|spearbundle|-|wood|aim
Wind-up Key|windupkey|-|bronze|speed
Clock Face|clockface|-|white|speed
Diamond Kite|diamondkite|-|blue|wind
Mask Totem|masktotem|-|blood|will
Puppet|puppet|-|wood|luck
Locked Chains|lockedchains|-|steel|tough
Coffin|coffinback|-|wood|leech
Spirit Flames|spiritflames|-|blue|will
Giant Key|giantkey|-|bronze|luck
Giant Brush|giantbrush|-|black|will
Rope and Hook|ropecoil|-|sand|dodge
Midnight Clock|clockface|add_beads|night|speed crit
Dragon Kite|diamondkite|add_tassels|ember|fire wind
Black Coffin|coffinback|add_charms|black|leech will
Golden Chains|lockedchains|-|gold|tough luck
Red Spirits|spiritflames|-|ember|fire will
Swords of the Fallen|fourblades|add_charms|night|steel crit
Dancing Puppet|puppet|add_bells|cherry|luck start"""}
HEAD = "Made by art/armoury.py. Change the tables there and run it again."


def ident(name, taken):
    i = re.sub(r"[^a-z0-9]", "", name.lower())[:22]
    while i in taken:
        i += "x"
    taken.add(i); return i


def terms(i, n, gives, dear=1.0):
    """Tier, price, level and bonus of the i-th of n."""
    t = i / max(1, n - 1); tier = 1 + (t > .28) + (t > .58) + (t > .84); level = round(11 * t ** 1.15); B = gives.split(); k = POWER[tier] / (1 if len(B) == 1 else 1.55)
    give = [(b, max(1, round(STEP[b] * k)) if b == "start" else max(.005, round(STEP[b] * k * 200) / 200)) for b in B]
    price = ("t", round((18 + 60 * (t - .84) / .16) * dear)) if tier == 4 else ("r", round((180 + 4200 * t ** 1.5) * dear / 50) * 50)
    return level, price, give


def rows():
    arms, packs, taken = [], [], {"katana", "daggers", "fan", "staff", "odachi", "ringstaff", "scythe", "titan", "colossus"}; seen = set()
    for kind, table in WEAPONS.items():
        L = [l.split("|") for l in table.splitlines()]
        for i, (name, head, pal, gives) in enumerate(L):
            blade, heavy = head in BLADES, head in HEAVY; assert pal in COLOURS, pal; G = ["guard_lobed", "guard_square", "guard_petal", "guard_curl", "guard_star", "guard_cross", "guard_horn", "guard_wing", "guard_moon", "guard_skirt"]; H = ["hang_tassel", "hang_charm", "hang_twin", "hang_beads", "hang_chain", "hang_feather", "hang_bells", "hang_ribbon"]; g, h = G[(i * 7 + len(name)) % 10], H[(i * 5 + len(name)) % 8]
            if kind == "katana":
                parts = [["hilt_" + ("silk", "leather", "cane", "chain")[i % 4 if not head in ("bokken", "shinai", "broom") else 2], 0, 1], [head, .107, 1], [h, -.160, 1]] + ([[g, .101, 1]] if blade and head not in ("shears", "thornvine", "talisman") else [])
            elif kind == "odachi":
                parts = [["hilt_long", 0, 1], [head, .150, 1.45 if blade else 1.42], [h, -.232, 1.1]] + ([[g, .144, 1.35]] if blade else [])
            elif kind == "daggers":
                parts = [["hilt_dagger", 0, 1], [head, .066, .40 if blade else .62 if not heavy else .46], [h, -.092, .8]]
            elif kind == "fan":
                parts = [["hilt_fan", 0, 1], [head, .030, 1.08], [h, -.106, .9]]
            else:
                parts = [["pole_" + ("ring", "bamboo", "spiral", "branch", "iron")[(i * 3 + len(head)) % 5], 0, 1], [head, .62 if head == "standbell" else .78 if not heavy else .46, .62 if blade else 1.12 if not heavy else 1.0], [h, .70, 1.0]]
            look = (kind, head, pal); assert look not in seen, look; seen.add(look); level, price, give = terms(i, len(L), gives); cover = SHEATH.get(head) if kind in ("katana", "odachi") else None
            arms.append(dict(id=ident(name, taken), name=name, kind=kind, parts=parts, pal=pal, cover=cover, level=level, price=price, give=give))
    taken, order = {"scarf", "cape", "scroll", "wings", "drums", "titan", "ribs", "ribbon"}, set()
    for style, table in BACKS.items():
        L = [l.split("|") for l in table.splitlines()]
        for i, (name, base, more, pal, gives) in enumerate(L):
            assert pal in COLOURS, pal; assert (base, pal) not in order, (base, pal); order.add((base, pal)); level, price, give = terms(i, len(L), gives, .9); packs.append(dict(id=ident(name, taken), name=name, style=style, parts=[[base, 0, 1]] + ([[more, 0, 1]] if more != "-" else []), pal=pal, level=level, price=price, give=give))
    return arms, packs


if __name__ == "__main__":
    arms, packs = rows(); num = lambda v: ("%g" % v).replace("0.", ".", 1) if abs(v) < 1 and v else "%g" % v; js = lambda P: "[" + ", ".join(f'["{a}", {num(b)}, {num(c)}]' if (b, c) != (0, 1) else f'["{a}"]' for a, b, c in P) + "]"
    with open(os.path.join(ROOT, "web/static/armoury.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"// {HEAD}\n// the nine colours of a set: metal, edge, fittings, wood, cord, cloth, glow, dark metal, second cloth\nexport const COLOURS = {{\n" + "".join(f'  {k}: "{" ".join(v)}",\n' for k, v in COLOURS.items()) + "};\n// of: how it is held; parts: [name, how far along the grip, size]; cover: its sheath\nexport const ARMS = {\n")
        f.write("".join(f'  {a["id"]}: {{ of: "{a["kind"]}", pal: "{a["pal"]}", parts: {js(a["parts"])}' + (f', cover: "{a["cover"]}"' if a["cover"] else "") + " },\n" for a in arms) + "};\nexport const PACKS = {\n" + "".join(f'  {a["id"]}: {{ pal: "{a["pal"]}", parts: {js(a["parts"])} }},\n' for a in packs) + "};\n")
    with open(os.path.join(ROOT, "internal/game/armoury.go"), "w", encoding="utf-8", newline="\n") as f:
        f.write("// Code generated by art/armoury.py. DO NOT EDIT.\n\npackage game\n\n// armoury holds the weapons and back items put together from the parts of art/forge.py.\nvar armoury = []Item{\n")
        for kind, table in (("weapon", arms), ("back", packs)):
            for a in table:
                t, n = a["price"]; head = f'rare("{kind}", "{a["id"]}", "{a["name"]}", {n}, {a["level"]}, "")' if t == "t" else f'item("{kind}", "{a["id"]}", "{a["name"]}", {n})' + (f'.at({a["level"]}, "")' if a["level"] else ""); f.write(f'\t{head}.give({", ".join(f"{chr(34)}{k}{chr(34)}, {v:g}" for k, v in a["give"])}).as("{a["kind"] if kind == "weapon" else a["style"]}"),\n')
        f.write("}\n")
    used = {p[0] for a in arms + packs for p in a["parts"]} | {a["cover"] for a in arms if a["cover"]}; have = {n[2:-4] for n in os.listdir(os.path.join(ROOT, "web/static/parts")) if n.startswith("k_")}
    print(len(arms), "weapons,", len(packs), "back items; unknown parts:", sorted(used - have), "unused:", sorted(have - used))
