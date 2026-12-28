package game

import "strings"

// Four more chapters. The first of them runs beside the road north and opens
// early, the others carry on where the older ones end.

// foe is one opponent of the tales. look: face, hair, outfit, gear, back,
// weapon, pet, mark, skin, then the colours of hair, eyes and the three cloths.
func foe(id, name, title string, hp int, power, swift float64, rank int, moves, look string) Enemy {
	l := strings.Fields(look)
	at := func(i int) string {
		if l[i] == "0" {
			return ""
		}
		return l[i]
	}
	return Enemy{ID: id, Name: name, Title: title, MaxHP: hp, Power: power, Swift: swift, Energy: 45, Rank: rank, Moves: strings.Fields(moves),
		Look: Look{Face: at(0), Hair: at(1), Outfit: at(2), Gear: at(3), Back: at(4), Weapon: at(5), Pet: at(6), Mark: at(7), Skin: at(8), HairC: at(9), Eyes: at(10), A: at(11), B: at(12), T: at(13)}}
}

func init() {
	Chapters = append(Chapters,
		Chapter{"The Paper Lantern Road", "A smaller story, beside the big one: six people, one stolen festival, and a kettle that won't stop singing."},
		Chapter{"The Merchants' War", "Two trading houses, one salt road. Neither of them fights in person."},
		Chapter{"The Broken Season", "Spring didn't come. Somebody has locked it in, and lost the key on purpose."},
		Chapter{"The Tower without Stairs", "It stands in no map. Everybody who has been inside says that it was smaller from the outside."},
	)
	for _, e := range []Enemy{
		foe("mameko", "Mameko", "Runaway festival drummer", 165, 0.79, .05, 1, "strike drumheart fourthbeat bolt shuriken", "young bows drumcamp 0 wardrum carppole cat freckles sand #a8451f #c98a2c #c81e24 #1b1c24 #ffd25e"),
		foe("kamaji", "Old Kamaji", "Kettle mender", 160, 1.09, -.05, 1, "strike guard kilnbreath cindercloak burningwheel", "worn scruff kiln wrap littlestove brazierofthepass toad stubble honey #b9b4aa #8a5a2a #b5521e #3a2a22 #e6b04a"),
		foe("hotaru", "Hotaru", "Who sells lights by the riverside", 190, 0.92, 0, 2, "strike paperlights emberbees fireball smoke", "gentle ribbon lampboy blossom twolanterns marketfan owl 0 ivory #3a2a22 #e0a13c #d98a1c #3a2a22 #7d1c2c"),
		foe("gonta", "Gonta", "Champion of the harvest ring", 205, 0.95, -.06, 2, "strike boarrush millstone ironstance risingheel", "bold topknot quarry bandana millstonewheel quarryhammer wolf plaster bronze #1c1a1a #6d4a2a #5a5148 #3a322a #c9b27a"),
		foe("shino", "Shino", "The girl under the fox umbrella", 205, 1.04, .05, 2, "strike rainveil tidetrident glassjelly windblade springrain", "soft hime lanternfox 0 backparasol heronfeathers fox mole ivory #0f0f14 #b04a7a #d8622a #f0eee8 #f6ead2"),
		foe("daigo", "Daigo", "The thief of the festival", 222, 1.08, .03, 2, "strike luckycoin fishhook behindyou lodecoins smoke", "sharp undercut catalley halfmask coinchest catswelcome cat 0 sand #7a4b9a #5fb88a #5a2a9a #1b1424 #d6a53e"),

		foe("banri", "Banri", "Clerk with the iron abacus", 240, 1.23, 0, 2, "strike lodecoins luckycoin tailorscut guard starnails", "steady crop thunderclerk spectacles library shepherdsfork owl 0 sand #2a1c16 #5a7ac0 #1f2a6a #15161c #e6c05a"),
		foe("oyuki", "Captain Oyuki", "Of the salt barges", 275, 1.15, 0, 2, "strike deepanchor ninthwave tidetrident kingcrab undertow", "bold ponytail saltwalker bandana fishingtrip harbouranchor turtle scar bronze #1d2b33 #3f9fd0 #e8ecec #2f6a8a #1f4a6a"),
		foe("ushio", "Ushio", "The ox of the loading yard", 290, 0.95, -.06, 2, "strike boarrush oldgrudge fallenpillar mountainfist oldshell", "fierce shaved oxhorn horns smugglersbarrel oxhornaxe wolf claws umber #1c1a1a #c0561a #6e1c1c #23201e #d6a53e"),
		foe("sumire", "Sumire", "Poisoner of the tea house", 275, 1.36, .02, 2, "strike viperkiss sleepcaps emberbees widowsbell purify", "fair halfup teahouse blossom pharmacist pondleaf crow mole ivory #6a3a1c #6d9a3a #5fa83a #f0eee0 #e6c05a"),
		foe("genba", "Genba", "Master of the dust caravan", 275, 0.92, 0, 3, "strike dunewave sandglass strayaxe foldinggale crystalcave", "elder long dustcaravan desert travellerscape toothofthefield owl shade honey #8f8a80 #c98a2c #c9a86a #5a3a22 #8c1f1c"),
		foe("lady_ito", "Lady Ito", "Who bought both sides", 295, 1.13, .02, 3, "strike threadsoffate tailorscut soulchain silkparlour puppetstrings prismward", "refined princess goldcarp 0 theatrefans royalpalm dragon kabuki ivory #0f0f14 #d6a53e #d69a2a #6e1420 #f6ead2"),

		foe("fubuki", "Fubuki", "Courier of the late snow", 285, 1.20, .05, 3, "strike whiteout icetailor frostlance needlewind wintercrown", "young feathered snowcourier wrap snowfoxcollar iciclepair fox freckles ivory #d8dde6 #6fb7dd #dfeaf4 #2f4f7a #ffffff"),
		foe("morimasa", "Morimasa", "Keeper of the old cedars", 255, 1.39, -.04, 3, "strike oldcedar rootgrave ironroot mangrove bamboosea", "wise mane mossback straw pinebough wheelofseasons turtle runes sand #6d7a4a #7fb84a #4a5a2a #3a2f22 #c9b27a"),
		foe("benkei", "Brother Tanso", "The monk who eats thunder", 330, 1.10, 0, 3, "staff thunderbull drumheart stormpillar ironthunder skynail", "stern shaved bellringer 0 bellframe templevoice wolf band umber #1c1a1a #8fb4ff #e8dfc8 #8a5a2a #c9963c"),
		foe("nadeshiko", "Nadeshiko", "Spring's jailer", 350, 1.37, .02, 3, "strike sunfield springprayer coralcrown drowsyfield thorngarden", "gentle rose springcourt blossom plumbough cabbagebutterfly owl 0 ivory #c98a9a #7fb84a #e8a0b8 #6a9a4a #fff0c8"),
		foe("reiga", "Reiga", "Hunter of the white stag", 335, 1.17, .04, 3, "strike whitestag arrowstorm hawksdescent whitearrow butcherbird", "fierce wildtail hawkmaster 0 stagantlers mountainsaw wolf fang bronze #7d1c2c #d8782a #5a3a22 #2a1f18 #d6a53e"),
		foe("fuyuo", "Fuyuo", "The one who kept the winter", 310, 1.51, 0, 3, "strike wintercrown icekirin glaciertomb whiteout stillwater twelfthhour", "elder cascade frostqueen horns cape icecrescent dragon tears ash #e8f2ff #8fd4f8 #e8f0f6 #3f7aa8 #cfe3f2"),

		foe("porter", "The Doorman", "First floor, or perhaps the last", 330, 1.44, -.05, 3, "strike silentcoffin coffinnails towerseal guard fallenpillar", "calm bowl magistrate bowler doorofthehouse lamppost owl shade ash #17161b #8f8a80 #1b1c24 #6e7480 #d6a53e"),
		foe("twin", "Aoi and Aoi", "Two sisters, one shadow", 355, 1.16, .04, 3, "strike sevenveils behindyou hungryshade twinaxes blackarms", "sharp twintails spiderloom halfmask spiderlegs sewingkit cat claws ivory #2f4a86 #8a5fd0 #2a2236 #17131f #b9b4d0"),
		foe("clockmaker", "The Clockmaker", "Who took the stairs out", 380, 1.23, 0, 3, "strike twelfthhour stolenhour endlessstairs temperedwheel stormchariot", "worn slant bronzebell spectacles clockwork cometcage owl 0 honey #b9b4aa #d6a53e #6a4422 #2a1f18 #f0cd80"),
		foe("dreamer", "Yume", "Asleep since the ninth floor", 395, 1.61, 0, 3, "strike moonjellies drowsyfield lanternmaze butterflydream starnails", "soft cloud moonpriest 0 cabbagewhite moonrisefan owl moon ivory #b8a0ff #ffb0e8 #f0eef8 #4a4a8a #c9b8f0"),
		foe("general", "General Hagane", "Guard of an empty throne", 425, 1.35, -.03, 3, "strike smithsblow kilntiger ironthunder palmofheaven oldgrudge", "stern topknot warlord kabuto commandersbanner pillarofrings dragon scar bronze #1c1a1a #ff8a3a #17151a #7d1c18 #f0cd80"),
		foe("architect", "The Architect", "It has your face, but older", 370, 1.41, .03, 3, "strike starvingstar moonthief pagodadrop allseeing emptycoffin nightfall lanternfeast", "refined onlooker whiteregent 0 tengoldenswords judgeofsmallthings dragon moon ash #f2f4f8 #c79bff #f0eee8 #2b3a6a #d6a53e"),
	} {
		Enemies[e.ID] = e
	}
	add := func(chapter int, id, rank, name, brief string, level int, before string, ryo, xp, tokens, first int, place string, more ...func(*Mission)) {
		m := Mission{Chapter: chapter, ID: id, Rank: rank, Name: name, Brief: brief, Enemy: id, Ryo: ryo, XP: xp, Tokens: tokens, FirstBonus: first, ReqLevel: level, ReqMission: before, Place: place, Par: 9}
		for _, f := range more {
			f(&m)
		}
		Missions = append(Missions, m)
	}
	rule := func(id string, turns int) func(*Mission) { return func(m *Mission) { m.Rule, m.RuleTurns = id, turns } }
	twist := func(id string, turns int) func(*Mission) {
		return func(m *Mission) { m.Twist, m.TwistTurns = id, turns }
	}

	add(4, "mameko", "C", "A Drum Runs Away", "The festival is tomorrow and the drummer has left with the drum. She only wants to be chased.", 3, "kunoichi", 260, 160, 0, 260, "day")
	add(4, "kamaji", "C", "The Singing Kettle", "Kamaji mends kettles, and one of them won't stop singing. He thinks you have come to complain. Water helps.", 4, "mameko", 310, 200, 0, 320, "dusk")
	add(4, "hotaru", "B", "Lights for Sale", "Her lanterns come back to her every night, with other people's things in them. Don't let them settle on you.", 5, "kamaji", 370, 240, 1, 420, "night")
	add(4, "gonta", "B", "The Harvest Ring", "One ring, two people, no dodging. Those are the rules, and Gonta made them.", 6, "hotaru", 440, 300, 1, 520, "day", rule("root", 3))
	add(4, "shino", "B", "Rain with Sunshine", "When it rains while the sun is out, a fox is getting married. She says you weren't invited.", 7, "gonta", 520, 360, 1, 640, "storm")
	add(4, "daigo", "A", "The Stolen Festival", "He took the music, the lights and the prizes, all in one night, and left a coin for each. He is hard to catch at first.", 8, "shino", 640, 450, 2, 900, "night", twist("evasion", 2))

	add(5, "banri", "B", "Ink and Interest", "You owe the house of Ito for the air you breathed on their road. Banri has worked out how much.", 9, "kuro", 760, 560, 1, 1000, "day")
	add(5, "oyuki", "A", "Salt on the Water", "Her barges don't stop for toll boats. They don't stop for anything. Mind the anchor.", 10, "banri", 840, 640, 1, 1200, "storm")
	add(5, "ushio", "A", "The Loading Yard", "He carries what four others can't. The more it hurts, the harder he works.", 11, "oyuki", 900, 700, 2, 1300, "dusk", twist("bulwark", 3))
	add(5, "sumire", "A", "Bitter Tea", "Three cups stand on the table. She says that one of them is only tea. Your wounds won't close in here.", 12, "ushio", 980, 780, 2, 1500, "day", rule("wound", 5))
	add(5, "genba", "S", "Where the Road Ends", "The caravan never arrives, and still it gets paid. In the dust, half of all attacks find nothing.", 13, "sumire", 1060, 860, 2, 1700, "dusk", rule("blind", 3))
	add(5, "lady_ito", "S", "Both Sides", "She sold swords to one house and shields to the other. Now there is only one customer left.", 14, "genba", 1250, 960, 3, 2500, "night", twist("warded", 4))

	add(6, "fubuki", "A", "The Last Letter of Winter", "He has been delivering the same snow since the year began, and nobody will sign for it.", 15, "kiku", 1150, 950, 2, 1800, "storm", rule("chill", 4))
	add(6, "morimasa", "A", "The Forest That Said No", "The trees have closed the road. Morimasa only speaks for them. Fire is rude, but it works.", 16, "fubuki", 1200, 1000, 2, 1900, "day", twist("regen", 4))
	add(6, "benkei", "S", "Thunder for Breakfast", "He sits on the highest rock with his mouth open, and the storm has begun to avoid him.", 17, "morimasa", 1280, 1050, 3, 2000, "storm", twist("kindled", 3))
	add(6, "nadeshiko", "S", "Spring's Jailer", "Everything blooms in her garden, and only there. She is sorry about it. She isn't sorry enough.", 18, "benkei", 1350, 1100, 3, 2200, "day")
	add(6, "reiga", "S", "The White Stag", "If he catches it, winter ends. He has known that for a year, and he has slowed down.", 19, "nadeshiko", 1450, 1200, 3, 2500, "dusk", twist("keen", 3))
	add(6, "fuyuo", "S", "The Key to the Season", "He locked spring in because somebody he loved wouldn't live to see it. Great words freeze on your lips at first.", 20, "reiga", 1800, 1500, 5, 5000, "night", rule("seal", 3))

	add(7, "porter", "S", "Leave Your Name at the Door", "He takes coats, weapons and names, in that order.", 21, "zenko", 1500, 1250, 3, 2400, "night", twist("bulwark", 3))
	add(7, "twin", "S", "Two Sisters, One Shadow", "Count the shadows, not the people.", 22, "porter", 1560, 1300, 3, 2600, "dusk", twist("smoke", 1))
	add(7, "clockmaker", "S", "Who Took the Stairs", "He needed the wood for a clock. It has thirteen hours, and you have arrived in the last one.", 23, "twin", 1620, 1350, 3, 2800, "day", twist("haste", 4))
	add(7, "dreamer", "S", "The Ninth Floor Is Asleep", "Yume lay down for a moment. The floor is still waiting for her to wake, and it holds its breath.", 24, "clockmaker", 1700, 1400, 4, 3000, "night")
	add(7, "general", "S", "An Empty Throne", "There has been no king for two hundred years. Nobody has told the general, because nobody has got past him.", 25, "dreamer", 1800, 1500, 4, 3500, "dusk", twist("steady", 99))
	add(7, "architect", "S", "The Room at the Top", "It built the tower to meet you. It would like to know if it was worth it.", 26, "general", 2500, 2000, 8, 8000, "night", twist("veil", 2))
}
