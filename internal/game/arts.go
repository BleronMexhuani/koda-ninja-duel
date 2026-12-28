package game

// The hundred arts. Every one has its own rules here and its own scene in
// web/static/arts.js. Two things only these can do: hunt prey that already
// carries a condition, and hit harder out of spite when their owner is hurt.

type mod func(*Technique)

func area(t *Technique)     { t.Area = "enemies" }
func forTeam(t *Technique)  { t.Area = "team" }
func sure(t *Technique)     { t.Sure = true }
func melee(t *Technique)    { t.Melee = true }
func half(t *Technique)     { t.Pierce = "half" }
func full(t *Technique)     { t.Pierce = "full" }
func shatters(t *Technique) { t.Shatter = true }
func stops(t *Technique)    { t.Interrupt = true }
func tears(t *Technique)    { t.Disperse = true }
func steals(t *Technique)   { t.Steal = true }
func cleans(t *Technique)   { t.Cleanse = true }

func marks(e ...Effect) mod      { return func(t *Technique) { t.Effects = e } }
func bond(second string) mod     { return func(t *Technique) { t.With = second } }
func drains(n int) mod           { return func(t *Technique) { t.Drain = n } }
func leeches(share float64) mod  { return func(t *Technique) { t.Leech = share } }
func heals(n int) mod            { return func(t *Technique) { t.Heal = n } }
func bleeds(n int) mod           { return func(t *Technique) { t.Blood = n } }
func gains(n int) mod            { return func(t *Technique) { t.Gain = n } }
func rewinds(n int) mod          { return func(t *Technique) { t.Rewind = n } }
func delays(n int) mod           { return func(t *Technique) { t.Delay = n } }
func finishes(by float64) mod    { return func(t *Technique) { t.Finish = by } }
func spiteful(by float64) mod    { return func(t *Technique) { t.Spite = by } }
func hunts(condition string) mod { return func(t *Technique) { t.Prey = condition } }
func forTokens(n int) mod        { return func(t *Technique) { t.Tokens, t.Price = n, 0 } }
func forGems(n int) mod          { return func(t *Technique) { t.Gems = n } }
func after(goal string) mod      { return func(t *Technique) { t.ReqGoal = goal } }

// preyBonus is how much harder a hunter hits what it hunts.
const preyBonus = .4

// art is one technique: price and level, energy and rest, blows and damage.
func art(id, name, school, element string, price, level, cost, rest, hits, lo, hi int, desc string, mods ...mod) Technique {
	t := Technique{ID: id, Name: name, Desc: desc, School: school, Element: element, Price: price, ReqLevel: level, Cost: cost, Cooldown: rest, Hits: hits, Lo: lo, Hi: hi, Attack: school != "support", Shop: true}
	for _, m := range mods {
		m(&t)
	}
	return t
}

func init() {
	for _, t := range []Technique{
		// ---- fire ----
		art("redrooster", "Red Rooster", "nature", "fire", 900, 3, 40, 1, 2, 10, 13, "It crows once, and the sun comes up in the wrong place.", marks(fx("burn", 2), fx("blind", 1, .4))),
		art("burningwheel", "Burning Wheel", "nature", "fire", 1250, 4, 45, 2, 1, 21, 26, "Somebody's cart lost it on the mountain road a hundred years ago. It is still rolling.", area, shatters, marks(fx("burn", 2))),
		art("kilnbreath", "Kiln Breath", "nature", "fire", 1400, 4, 50, 2, 4, 6, 7, "A potter's whole winter of heat, let out in one breath. What is already burning burns better.", hunts("burn"), marks(fx("burn", 3))),
		art("skyflowers", "Sky Flowers", "nature", "fire", 1700, 5, 55, 2, 4, 6, 8, "Four rockets, four colours. Festivals are more dangerous than people remember.", area, marks(fx("blind", 1, .5))),
		art("paperlights", "Hundred Lanterns", "nature", "fire", 1500, 5, 40, 3, 3, 4, 5, "They drift over so slowly that nobody thinks of running.", sure, marks(fx("tag", 2), fx("burn", 2))),
		art("cindergeyser", "Cinder Geyser", "nature", "fire", 1900, 5, 55, 2, 1, 25, 30, "The ground has been holding its breath as well.", stops, marks(fx("burn", 2), fx("expose", 2))),
		art("smithsblow", "Smith's Blow", "nature", "fire", 2400, 6, 60, 3, 1, 29, 35, "A club from the forge that never got to cool. It was made for opening doors, and people.", shatters, marks(fx("burn", 1), fx("stun", 1, .3))),
		art("cindercloak", "Cinder Cloak", "support", "fire", 1100, 4, 30, 4, 0, 0, 0, "Wear the fire on the outside for once. Whoever comes close finds out.", marks(own("thorns", 3), own("kindled", 2))),
		art("sunfield", "Sun Field", "nature", "fire", 2100, 6, 55, 3, 1, 20, 25, "Sunflowers turn toward the light. These turn toward you, and the light comes with them.", area, sure, marks(fx("burn", 2), fx("wither", 1))),
		art("emberbees", "Ember Bees", "nature", "fire", 1300, 4, 40, 2, 5, 3, 4, "Kick the hive. Then remember that you are the one they like.", marks(fx("burn", 2), fx("poison", 2))),
		art("kilntiger", "Kiln Tiger", "nature", "fire", 3200, 7, 65, 3, 2, 16, 18, "Baked out of clay, still red inside, and it has not eaten since it was made.", half, marks(fx("burn", 3), fx("wound", 2))),
		art("lastcoal", "Last Coal", "nature", "fire", 2600, 6, 50, 3, 3, 7, 9, "The smaller the fire gets, the hotter it burns. Ask anyone who has nothing left.", melee, spiteful(.6), marks(fx("burn", 2))),

		// ---- wind ----
		art("foldinggale", "Folding Gale", "nature", "wind", 950, 3, 40, 2, 1, 16, 20, "Open the fan, and everything in front of it remembers another appointment.", area, tears, marks(fx("weak", 1))),
		art("hawksdescent", "Hawk's Descent", "nature", "wind", 1450, 4, 45, 1, 1, 25, 30, "First the shadow. Then only the foot.", half, marks(fx("bleed", 2))),
		art("ironmaple", "Iron Maple", "nature", "wind", 1200, 4, 40, 2, 4, 5, 7, "A child's toy with a grown-up's edge. It takes the long way through.", area, marks(fx("bleed", 2))),
		art("batcloud", "Bat Cloud", "nature", "wind", 1150, 4, 40, 2, 5, 4, 5, "They don't need to see you. That is rather the point.", leeches(.35), marks(fx("blind", 1, .6))),
		art("needlewind", "Needle Wind", "nature", "wind", 1000, 3, 35, 1, 4, 5, 6, "All of the wind, through a hole the size of a grain of rice.", half, stops, marks(fx("expose", 2))),
		art("skyladder", "Sky Ladder", "nature", "wind", 1800, 5, 50, 2, 4, 7, 9, "Every kick is a rung. The way down has none.", melee, hunts("expose"), marks(fx("weak", 2))),
		art("calmeye", "Calm Eye", "nature", "wind", 2200, 6, 55, 3, 3, 7, 9, "In the middle it is perfectly quiet. You stand in the middle.", area, sure, marks(own("evasion", 2))),
		art("millsails", "Mill Sails", "nature", "wind", 1900, 5, 55, 2, 1, 28, 33, "Six broad blades that used to grind barley. Barley complained less.", shatters, marks(fx("bleed", 3))),
		art("cranestep", "Crane Step", "support", "wind", 1050, 4, 25, 4, 0, 0, 0, "Stand on one leg until the other one has already left.", marks(own("swift", 3), own("keen", 1))),
		art("strayaxe", "Stray Axe", "nature", "wind", 1350, 4, 40, 1, 2, 12, 15, "You let it go once. It has been coming back ever since.", sure, marks(fx("bleed", 2))),
		art("stolenbreath", "Stolen Breath", "nature", "wind", 2050, 6, 45, 3, 1, 17, 21, "For three heartbeats there is no air where they are standing.", drains(18), marks(fx("chill", 2), fx("seal", 1))),

		// ---- storm ----
		art("thunderbull", "Thunder Bull", "nature", "storm", 1600, 5, 50, 2, 1, 25, 30, "It has seen red. It has also seen blue, and white, and then it was here.", area, stops, marks(fx("stun", 1, .25))),
		art("skynail", "Sky Nail", "nature", "storm", 2300, 6, 55, 2, 1, 30, 36, "One nail holds the storm up. You have just pulled it out.", hunts("wet"), marks(fx("static", 2))),
		art("sparkweb", "Spark Web", "nature", "storm", 1250, 4, 35, 3, 1, 18, 22, "Nothing to see until the first step. Then a great deal.", area, sure, marks(fx("root", 1), fx("static", 2))),
		art("eelgrip", "Eel Grip", "nature", "storm", 1700, 5, 50, 3, 3, 8, 10, "They live in the dark under the stage. They are very pleased to meet you.", drains(12), marks(fx("root", 2))),
		art("fourthbeat", "Fourth Beat", "nature", "storm", 1500, 5, 45, 1, 4, 7, 8, "Three beats to learn the rhythm. The fourth one breaks it.", melee, hunts("static"), marks(fx("static", 2))),
		art("lodecoins", "Lode Coins", "nature", "storm", 1150, 4, 35, 2, 5, 4, 5, "A whole purse of iron money, and suddenly it all wants to be on the other side of them.", half, marks(fx("expose", 2))),
		art("stormray", "Storm Ray", "nature", "storm", 1950, 5, 55, 2, 1, 27, 33, "It swims through the air as if nobody had told it, with a thunderhead on its tail.", drains(14), marks(fx("blind", 1))),
		art("balllightning", "Ball Lightning", "nature", "storm", 1800, 5, 45, 2, 1, 26, 31, "It comes slowly. It turns corners. It knows your name.", sure, marks(fx("stun", 1, .2))),
		art("livewire", "Live Wire", "nature", "storm", 1400, 4, 40, 2, 3, 6, 8, "One end is in your hand. The other end is in a cloud.", stops, drains(8), marks(fx("weak", 2))),
		art("drumheart", "Drum Heart", "support", "storm", 1300, 4, 30, 4, 0, 0, 0, "Your heart finds the rhythm of the thunder, and the thunder keeps up.", marks(own("haste", 2), own("steady", 2), own("fury", 1))),
		art("whitearrow", "White Arrow", "nature", "storm", 2700, 6, 60, 3, 1, 33, 39, "You hear the string after you have been hit.", full, marks(fx("expose", 2))),
		art("stormpillar", "Storm Pillar", "nature", "storm", 3300, 7, 70, 3, 1, 34, 40, "Lightning goes up as well. People rarely stand where they can tell you about it.", area, marks(fx("static", 3), fx("seal", 1, .5))),

		// ---- water and ice ----
		art("sharkbite", "Dry Land Shark", "nature", "water", 1350, 4, 45, 1, 1, 25, 31, "There is no water for miles. It was told, and it didn't mind.", hunts("bleed"), marks(fx("bleed", 3))),
		art("whalefall", "Whale Fall", "nature", "water", 3500, 8, 75, 4, 1, 42, 48, "For a moment it is dark, and somebody far above is singing.", area, shatters, marks(fx("wet", 3), fx("stun", 1, .25))),
		art("deepanchor", "Deep Anchor", "nature", "water", 1650, 5, 50, 2, 1, 26, 32, "Ships are held by less.", marks(fx("root", 2), fx("wet", 2))),
		art("tidetrident", "Tide Trident", "nature", "water", 1200, 3, 40, 1, 1, 24, 29, "Three points: one for the high tide, one for the low, and one for you.", half, marks(fx("wet", 2))),
		art("glassjelly", "Glass Jellies", "nature", "water", 1300, 4, 35, 3, 4, 4, 5, "Beautiful. Don't touch them. Too late.", area, sure, marks(fx("poison", 3), fx("weak", 1))),
		art("ninthwave", "Ninth Wave", "nature", "water", 2250, 6, 60, 2, 1, 28, 34, "Sailors count them. Eight you can ride.", area, tears, marks(fx("wet", 2))),
		art("coralcrown", "Coral Crown", "nature", "water", 1500, 4, 45, 2, 3, 7, 9, "It takes a thousand years to grow, or one bad moment.", marks(fx("bleed", 2), fx("root", 1))),
		art("kingcrab", "King Crab", "nature", "water", 1750, 5, 50, 2, 1, 27, 33, "The claw came up first. Nobody waited for the rest.", shatters, marks(fx("weak", 2))),
		art("icetailor", "Ice Tailor", "nature", "water", 1900, 5, 50, 2, 2, 13, 16, "Two blades of winter, and you are the cloth.", hunts("chill"), marks(fx("chill", 2), fx("wound", 1))),
		art("whiteout", "Whiteout", "nature", "water", 2000, 5, 55, 3, 1, 24, 29, "First you can't see your enemy. Then you can't see your hands.", area, marks(fx("chill", 2), fx("blind", 1, .7))),
		art("wintercrown", "Winter Crown", "nature", "water", 2500, 6, 55, 3, 1, 26, 31, "It grows where you stand. If you stand long enough, it grows around you.", hunts("wet"), marks(fx("chill", 2), fx("freeze", 1, .35))),
		art("hotspring", "Hot Spring", "support", "water", 1100, 4, 35, 4, 0, 0, 0, "Behind the bath house, up the stairs, mind the monkeys. You feel better already.", heals(16), cleans, marks(own("regen", 2))),
		art("deeparms", "Deep Arms", "nature", "water", 2600, 6, 60, 3, 4, 8, 10, "Eight of them, counted by candlelight. The candle has gone out.", drains(10), marks(fx("wet", 2), fx("chill", 1))),
		art("rainveil", "Rain Veil", "support", "water", 1000, 3, 25, 4, 0, 0, 0, "Every drop shows somebody who looks like you.", marks(own("smoke", 1), own("regen", 2))),

		// ---- earth ----
		art("millstone", "Millstone", "nature", "earth", 1150, 3, 40, 1, 1, 20, 25, "It has ground a mountain of rice. It isn't particular.", area, shatters, marks(fx("weak", 1))),
		art("boarrush", "Boar Rush", "nature", "earth", 1050, 3, 35, 1, 1, 21, 26, "It only knows one direction, and it is that one.", stops, marks(fx("expose", 2))),
		art("oldcedar", "Old Cedar", "nature", "earth", 1900, 5, 55, 2, 1, 29, 35, "Four hundred years of standing there, and then one step to the side.", area, marks(fx("stun", 1, .2))),
		art("rootgrave", "Root Grave", "nature", "earth", 1600, 5, 45, 3, 3, 6, 8, "The forest keeps what falls in it. You don't have to have fallen yet.", leeches(.4), marks(fx("root", 2))),
		art("beetlemarch", "Beetle March", "nature", "earth", 1200, 4, 35, 2, 5, 4, 5, "One of them is funny. There has never been one of them.", half, marks(fx("poison", 2), fx("wound", 1))),
		art("fallenpillar", "Fallen Pillar", "nature", "earth", 1750, 5, 50, 2, 1, 27, 33, "The temple can spare one. Probably.", hunts("root"), marks(fx("expose", 2))),
		art("pagodadrop", "Pagoda Drop", "nature", "earth", 3600, 8, 75, 4, 1, 41, 47, "Four floors, a good view, and all of it on top of you.", shatters, marks(fx("root", 1), fx("weak", 1))),
		art("oldshell", "Old Shell", "support", "earth", 1250, 4, 20, 4, 0, 0, 0, "Something very slow and very old lends you its roof.", marks(own("bulwark", 3), own("steady", 2))),
		art("faultline", "Fault Line", "nature", "earth", 1400, 4, 45, 2, 1, 21, 26, "Draw a line. Tell them not to cross it. Then open it.", area, stops, marks(fx("root", 1), fx("expose", 2))),
		art("dunewave", "Dune Wave", "nature", "earth", 1550, 5, 45, 3, 1, 18, 23, "The desert goes for a walk.", area, sure, marks(fx("blind", 1, .6), fx("weak", 1))),
		art("sleepcaps", "Sleep Caps", "nature", "earth", 1850, 5, 40, 4, 1, 9, 12, "Purple means don't. White dots mean really don't.", marks(fx("poison", 3), fx("sleep", 1, .55))),
		art("crystalcave", "Crystal Teeth", "nature", "earth", 2300, 6, 55, 2, 4, 8, 9, "The cave closed its mouth a long time ago. You have found the way in.", hunts("expose"), marks(fx("bleed", 2))),
		art("ironroot", "Iron Root", "support", "earth", 1350, 5, 15, 4, 0, 0, 0, "Your feet grow into the stone. Let them try.", marks(own("warded", 3), own("thorns", 2))),

		// ---- bonds: two natures at once ----
		art("firekites", "Fire Kites", "nature", "fire", 2300, 6, 55, 3, 4, 6, 8, "The wind carries them, the fire steers.", bond("wind"), area, marks(fx("burn", 3))),
		art("suncannon", "Sun Cannon", "nature", "fire", 2900, 7, 70, 3, 3, 10, 12, "Hold the lightning in one hand and the fire in the other. Now clap.", bond("storm"), stops, marks(fx("burn", 2), fx("static", 2))),
		art("obsidianrain", "Obsidian Rain", "nature", "fire", 2500, 6, 60, 3, 4, 7, 8, "Lava that changed its mind on the way down.", bond("earth"), area, half, marks(fx("bleed", 3))),
		art("bronzekettle", "Bronze Kettle", "nature", "water", 2200, 5, 55, 3, 1, 25, 31, "It has been singing for a while now. Somebody ought to take it off the fire.", bond("fire"), marks(fx("burn", 2), fx("blind", 2, .6))),
		art("stormchariot", "Storm Chariot", "nature", "storm", 2700, 6, 60, 3, 2, 14, 17, "No horses, no driver, no brakes.", bond("wind"), area, marks(fx("static", 2), fx("expose", 2))),
		art("sandglass", "Glass Desert", "nature", "earth", 2400, 6, 55, 3, 3, 10, 11, "Sand, thrown so fast that it forgets how to be soft.", bond("wind"), half, marks(fx("bleed", 2), fx("blind", 1, .5))),
		art("icekirin", "Frost Stag", "nature", "water", 2800, 7, 60, 3, 1, 29, 35, "Snow falls upward where it has been.", bond("wind"), area, marks(fx("chill", 3), fx("freeze", 1, .2))),
		art("ironthunder", "Iron Thunder", "nature", "storm", 3000, 7, 65, 3, 1, 36, 41, "The anvil goes up first. That is the clever part.", bond("earth"), shatters, marks(fx("stun", 1, .3))),
		art("eelriver", "River of Eels", "nature", "storm", 2350, 6, 55, 3, 1, 23, 28, "You can cross it. Nobody has said how often.", bond("water"), area, drains(12), marks(fx("static", 2), fx("wet", 2))),
		art("mangrove", "Mangrove", "nature", "earth", 2250, 6, 55, 3, 3, 7, 9, "It drinks the river and then looks around for more.", bond("water"), leeches(.6), marks(fx("root", 2), fx("wither", 1))),

		// ---- body and steel ----
		art("butcherbird", "Butcher Bird", "body", "steel", 1500, 4, 50, 2, 1, 27, 33, "A cleaver for giants. You only have to point.", hunts("bleed"), marks(fx("bleed", 2))),
		art("hundredpalms", "Hundred Palms", "body", "steel", 1700, 5, 45, 1, 6, 4, 6, "Nobody has ever counted to the end.", melee, half, marks(fx("weak", 2))),
		art("fishhook", "Fish Hook", "body", "steel", 1100, 3, 30, 2, 2, 10, 12, "Come here. No, closer.", stops, sure, marks(fx("root", 1), fx("expose", 2))),
		art("arrowstorm", "Arrow Storm", "body", "steel", 1650, 5, 50, 2, 5, 5, 6, "Somewhere behind you a whole village has let go at the same time.", area, half, marks(fx("bleed", 2))),
		art("tailorscut", "Tailor's Cut", "body", "steel", 1400, 4, 40, 2, 2, 11, 14, "Measure once. Cut twice. He was never a good tailor.", tears, marks(fx("wound", 2))),
		art("twinaxes", "Twin Axes", "body", "steel", 1300, 4, 40, 1, 2, 13, 16, "One for the shield. One for whoever thought of the shield.", shatters, marks(fx("bleed", 2, .7))),
		art("risingheel", "Rising Heel", "body", "steel", 1200, 3, 40, 1, 3, 9, 11, "Up they go. You go with them, because somebody has to bring them down.", melee, marks(fx("expose", 2))),
		art("coffinnails", "Coffin Nails", "body", "steel", 1950, 5, 55, 3, 1, 32, 38, "Seven of them, and they all know where the wood is.", marks(fx("root", 1), fx("wound", 2))),
		art("behindyou", "Behind You", "body", "steel", 1550, 4, 40, 2, 2, 12, 15, "They turned around. That was the mistake.", melee, sure, full, marks(fx("fear", 1, .5))),
		art("ironstance", "Iron Stance", "support", "steel", 950, 3, 20, 4, 0, 0, 0, "Feet apart. Breathe out. Let them come.", marks(own("bulwark", 2), own("kindled", 2))),
		art("sevenveils", "Seven Cuts", "body", "steel", 2800, 7, 60, 3, 7, 5, 6, "Seven people draw seven swords. When they put them away again, there is only you.", marks(fx("bleed", 3))),
		art("luckycoin", "Heads or Tails", "body", "steel", 1000, 3, 30, 2, 1, 14, 24, "It lands on its edge more often than you would think.", marks(fx("stun", 1, .35), own("keen", 1))),
		art("oldgrudge", "Old Grudge", "body", "steel", 2500, 6, 45, 3, 1, 23, 28, "You remember every blow. Now they can, too.", melee, spiteful(.7), marks(fx("weak", 1))),
		art("temperedwheel", "Wheel of Knives", "body", "steel", 2100, 5, 55, 2, 4, 7, 9, "A cartwheel, some knives, a slope. Somebody was very bored in the mountains.", area, marks(fx("bleed", 2), fx("expose", 2))),

		// ---- spirit ----
		art("whitestag", "White Stag", "nature", "spirit", 1800, 5, 50, 2, 1, 24, 29, "It walks through walls, through winters, and straight through you.", area, leeches(.3), marks(fx("weak", 1))),
		art("lanternfeast", "Lantern Feast", "support", "spirit", 1650, 5, 50, 4, 0, 0, 0, "One light for everybody who is still standing.", forTeam, heals(24), marks(own("fury", 1))),
		art("towerseal", "Tower Seal", "nature", "spirit", 2600, 6, 60, 3, 1, 29, 34, "Four floors of prayers, and every one of them says no.", sure, marks(fx("seal", 2), fx("weak", 1))),
		art("jadestamp", "Jade Stamp", "nature", "spirit", 1500, 4, 45, 2, 1, 22, 27, "Approved. Denied. It depends on which side you are looking from.", stops, marks(fx("seal", 2))),
		art("starnails", "Star Nails", "nature", "spirit", 2000, 5, 55, 2, 5, 6, 8, "Seven stars are missing tonight. Five of them are on their way.", half, marks(fx("expose", 2))),
		art("prismward", "Prism Ward", "support", "spirit", 1750, 5, 25, 5, 0, 0, 0, "Light goes in white and comes out as an argument.", forTeam, cleans, marks(own("warded", 4))),
		art("twelfthhour", "Twelfth Hour", "nature", "spirit", 2700, 7, 55, 4, 1, 21, 26, "The hands meet at the top. Something is over.", delays(2), finishes(.6), marks(fx("chill", 1))),
		art("palmofheaven", "Palm of Heaven", "body", "spirit", 3400, 7, 70, 3, 1, 37, 42, "It isn't your hand. You only show it where.", full, stops, marks(fx("stun", 1, .35))),
		art("springprayer", "First Blossom", "support", "spirit", 1250, 4, 30, 4, 0, 0, 0, "Winter is over because you say so.", heals(12), marks(own("regen", 3), own("steady", 2))),
		art("ghostfleet", "Ghost Ferry", "nature", "spirit", 2250, 6, 55, 3, 1, 25, 30, "It takes one coin and one passenger. It has found the coin.", area, tears, marks(fx("fear", 1, .5))),
		art("wishingcoin", "Wishing Coin", "support", "spirit", 1450, 5, 15, 5, 0, 0, 0, "Throw it in, don't say it out loud.", gains(20), rewinds(1), marks(own("keen", 3))),

		// ---- void ----
		art("silentcoffin", "Silent Coffin", "nature", "void", 2900, 7, 60, 4, 1, 30, 36, "It opens by itself. It is your size.", sure, marks(fx("seal", 2), fx("wither", 2))),
		art("hungryshade", "Hungry Shade", "nature", "void", 1600, 5, 45, 2, 1, 24, 29, "Something with your shadow's shape and somebody else's teeth.", leeches(.5), marks(fx("weak", 1))),
		art("blackarms", "Black Arms", "nature", "void", 1950, 5, 50, 3, 3, 8, 9, "They reach out of a place where nobody ever let go.", sure, marks(fx("root", 2), fx("fear", 1, .5))),
		art("nightfall", "Nightfall", "nature", "void", 2400, 6, 55, 3, 1, 22, 27, "It gets dark one hour early, and only over there.", area, marks(fx("blind", 2), fx("wither", 1))),
		art("soulchain", "Soul Chain", "nature", "void", 2100, 6, 45, 3, 2, 9, 12, "It doesn't hold the body. The body just doesn't want to go without it.", steals, marks(fx("chill", 2))),
		art("widowsbell", "Rust Bloom", "nature", "void", 1350, 4, 35, 3, 1, 15, 19, "Flowers that only grow on armour.", tears, marks(fx("expose", 3), fx("wound", 1))),
		art("starvingstar", "Starving Star", "nature", "void", 3800, 8, 75, 4, 3, 13, 15, "It was a sun once. It would like to be one again.", full, drains(20), marks(fx("weak", 1))),
		art("bitterpact", "Bitter Pact", "support", "void", 1450, 4, 0, 5, 0, 0, 0, "Sign here, and here, and here. Don't mind the ink.", bleeds(14), gains(25), marks(own("echo", 2))),
		art("scavengers", "Scavengers", "nature", "void", 1850, 5, 45, 2, 5, 4, 6, "They have been circling for a while. They can wait. They would rather not.", finishes(.6), marks(fx("bleed", 2))),

		// ---- illusion ----
		art("allseeing", "Open Eye", "illusion", "illusion", 6500, 5, 45, 3, 1, 18, 21, "It opens in the ground, and it has already seen how this ends.", forGems(160), sure, marks(fx("fear", 2), fx("expose", 2))),
		art("endlessstairs", "Endless Stairs", "illusion", "illusion", 7500, 6, 45, 4, 1, 21, 25, "One more floor. Just one more floor.", forGems(190), delays(1), marks(fx("chill", 2), fx("wither", 2))),
		art("drowsyfield", "Drowsy Field", "illusion", "illusion", 8000, 6, 50, 4, 0, 0, 0, "Lie down. The flowers will keep watch.", forGems(200), area, sure, marks(fx("sleep", 1), fx("weak", 2))),
		art("moonjellies", "Moon Jellies", "illusion", "illusion", 5500, 5, 40, 3, 3, 5, 6, "You are floating. You have always been floating.", forGems(140), marks(fx("confuse", 2), fx("wet", 2))),
		art("emptycoffin", "Empty Coffin", "illusion", "illusion", 9500, 7, 55, 4, 1, 26, 30, "They look inside. It is them. They look again. It is empty, and the lid is closing.", forGems(230), hunts("fear"), marks(fx("fear", 2), fx("seal", 1))),
		art("threadsoffate", "Threads of Fate", "illusion", "illusion", 10500, 8, 55, 4, 1, 22, 27, "Everybody hangs on a thread. You have brought the scissors.", forGems(255), tears, finishes(.7), marks(fx("wound", 2))),
		art("lanternmaze", "Lantern Maze", "illusion", "illusion", 7000, 6, 30, 3, 0, 0, 0, "Every way out leads past the same red lantern.", forGems(175), sure, delays(1), marks(fx("confuse", 3), fx("blind", 2), fx("expose", 2))),
		art("whisperingcaps", "Whispering Wood", "illusion", "illusion", 8500, 7, 50, 4, 1, 14, 17, "The trees are talking about you again.", forGems(210), area, marks(fx("fear", 2), fx("poison", 2))),
		art("moonthief", "Moon Thief", "illusion", "illusion", 14000, 9, 60, 5, 1, 18, 22, "The moon is gone, and so is everything you were hiding behind.", forGems(330), steals, sure, marks(fx("blind", 2), fx("weak", 1))),
	} {
		Techniques[t.ID] = t
	}
}
