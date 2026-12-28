// Package game holds the rules of Koda's world: techniques, conditions,
// enemies, missions, goals, the wardrobe and the server-side battle engine.
package game

import (
	"slices"
	"sort"
)

// Technique is a move a fighter can use in battle. The battle engine reads
// everything it does from here.
type Technique struct {
	ID       string `json:"id"`
	Name     string `json:"name"`
	Desc     string `json:"desc"`
	School   string `json:"school"`  // "body", "nature", "illusion" or "support"
	Element  string `json:"element"` // colours the card; the five natures also beat one another
	With     string `json:"with,omitempty"` // the second nature of a bond, for masters of both
	Cost     int    `json:"cost"`
	Gain     int    `json:"gain,omitempty"`
	Cooldown int    `json:"cooldown,omitempty"`
	Attack   bool   `json:"attack"`
	Melee    bool   `json:"melee,omitempty"`
	Area     string `json:"area,omitempty"` // "enemies" or "team" when it reaches more than one fighter

	Lo        int      `json:"lo,omitempty"` // damage of each hit
	Hi        int      `json:"hi,omitempty"`
	Hits      int      `json:"hits,omitempty"`
	Pierce    string   `json:"pierce,omitempty"`    // "half" slips past most of a guard, "full" ignores it
	Shatter   bool     `json:"shatter,omitempty"`   // breaks a guard first
	Interrupt bool     `json:"interrupt,omitempty"` // breaks a gathering storm
	Sure      bool     `json:"sure,omitempty"`      // can't be dodged
	Drain     int      `json:"drain,omitempty"`
	Leech     float64  `json:"leech,omitempty"`
	Heal      int      `json:"heal,omitempty"`
	Cleanse   bool     `json:"cleanse,omitempty"`
	Blood     int      `json:"blood,omitempty"`    // health it costs the caster
	Disperse  bool     `json:"disperse,omitempty"` // tears off every good condition first
	Rewind    int      `json:"rewind,omitempty"`   // turns taken off the caster's other cooldowns
	Finish    float64  `json:"finish,omitempty"`   // how much harder it hits the less health the target has left
	Spite     float64  `json:"spite,omitempty"`    // how much harder it hits the less health its owner has left
	Prey      string   `json:"prey,omitempty"`     // a condition of the target that makes it hit much harder
	Might     float64  `json:"might,omitempty"`    // share of damage and healing a form adds
	Adapt     bool     `json:"adapt,omitempty"`    // takes the nature that beats what the target did last
	Pass      bool     `json:"pass,omitempty"`     // hands every condition of the caster to the target
	Delay     int      `json:"delay,omitempty"`    // turns of rest added to everything the target knows
	Steal     bool     `json:"steal,omitempty"`    // takes the target's good conditions for the caster
	Quick     bool     `json:"quick,omitempty"`    // the next turn comes in half the time
	Effects   []Effect `json:"effects,omitempty"`

	// Shop data. Only techniques with Shop=true can be owned by players.
	Shop       bool   `json:"shop"`
	Starter    bool   `json:"starter"`
	Price      int    `json:"price"`
	Tokens     int    `json:"tokens,omitempty"`
	Gems       int    `json:"gems,omitempty"` // a Circle technique: gems for everybody, Price for members; a genjutsu: gems or Price
	ReqLevel   int    `json:"reqLevel"`
	ReqMission string `json:"reqMission,omitempty"`
	ReqGoal    string `json:"reqGoal,omitempty"` // an achievement
}

// Focus is the breather every fighter can take, so nobody is ever stuck
// without a legal move.
const Focus = "focus"

// Strike is the plain attack with the weapon in the hand. It never takes a place in the loadout.
const Strike = "strike"

// MaxRank is the highest upgrade rank of a technique.
const MaxRank = 3

// base is what ranks and forms are worked out from. Genjutsu are dear to learn,
// not to practise.
func (t Technique) base() int {
	if t.School == "illusion" {
		return t.Price / 3
	}
	return t.Price + t.Tokens*60
}

// UpgradeCost is the ryo needed to raise a technique from rank to rank+1.
func UpgradeCost(t Technique, rank int) int {
	base := t.base()
	if base == 0 {
		base = 150
	}
	return base * rank * 3 / 4
}

// RankMultiplier scales damage and healing with technique rank.
func RankMultiplier(rank int) float64 { return 1 + 0.12*float64(rank-1) }

func fx(id string, turns int, chance ...float64) Effect {
	e := Effect{ID: id, Turns: turns}
	if len(chance) > 0 {
		e.Chance = chance[0]
	}
	return e
}

func own(id string, turns int) Effect { return Effect{ID: id, Turns: turns, Self: true} }

// Techniques by id.
var Techniques = map[string]Technique{}

func init() {
	for _, t := range []Technique{
		// ---- body: steel and speed ----
		{ID: "strike", Name: "Strike", School: "body", Element: "steel", Gain: 10, Attack: true, Melee: true, Lo: 6, Hi: 8, Hits: 2, Shop: true, Starter: true,
			Desc: "Dash in and hit twice with whatever weapon you carry. Every weapon adds something of its own."},
		{ID: "shuriken", Name: "Shuriken Volley", School: "body", Element: "steel", Cost: 15, Attack: true, Lo: 5, Hi: 6, Hits: 3, Pierce: "half", Interrupt: true, Effects: []Effect{fx("bleed", 2, .3)}, Shop: true, Starter: true,
			Desc: "Three stars. They slip past most of a guard and break a gathering storm."},
		{ID: "guard", Name: "Guard", School: "support", Element: "steel", Gain: 15, Effects: []Effect{own("guard", 1)}, Shop: true, Starter: true,
			Desc: "Brace until your next turn. Conditions slide off, and melee attackers take 4 damage a hit."},
		{ID: "mirage", Name: "Mirage Rush", School: "body", Element: "steel", Cost: 55, Attack: true, Lo: 7, Hi: 8, Hits: 5, Interrupt: true, Effects: []Effect{fx("blind", 1, .5)}, Shop: true, Price: 1500, ReqLevel: 4,
			Desc: "Split into afterimages and cut the target from five sides. Its eyes can't keep up."},
		{ID: "blades", Name: "Thousand Blades", School: "body", Element: "steel", Cost: 55, Cooldown: 2, Attack: true, Lo: 5, Hi: 7, Hits: 6, Pierce: "half", Effects: []Effect{fx("bleed", 3)}, Shop: true, Price: 1600, ReqLevel: 4,
			Desc: "A halo of swords opens behind you and flies. The wounds keep bleeding."},
		{ID: "moonslash", Name: "Moonlit Cut", School: "body", Element: "spirit", Cost: 70, Cooldown: 3, Attack: true, Lo: 36, Hi: 40, Hits: 1, Pierce: "full", Leech: .25, Effects: []Effect{fx("expose", 2)}, Shop: true, Price: 3400, ReqLevel: 7,
			Desc: "One step, one cut, under a full moon. The opening it leaves is as dangerous as the wound."},

		{ID: "umbrella", Name: "Needle Umbrella", School: "body", Element: "steel", Cost: 45, Cooldown: 2, Attack: true, Lo: 4, Hi: 5, Hits: 4, Pierce: "half", Effects: []Effect{own("guard", 1)}, Shop: true, Price: 1250, ReqLevel: 3,
			Desc: "An oil-paper umbrella, a quick turn of the wrist, and a rain that falls sideways. Afterwards you are standing behind it."},
		{ID: "swallowcut", Name: "Returning Swallow", School: "body", Element: "wind", Cost: 40, Cooldown: 1, Attack: true, Melee: true, Lo: 11, Hi: 14, Hits: 2, Sure: true, Effects: []Effect{own("keen", 2)}, Shop: true, Price: 1550, ReqLevel: 4,
			Desc: "The first cut comes down. They step out of its way, and that is where the second one is already going."},
		{ID: "waitingblade", Name: "Waiting Blade", School: "body", Element: "steel", Cost: 20, Cooldown: 2, Effects: []Effect{own("poised", 1)}, Shop: true, Price: 1350, ReqLevel: 5,
			Desc: "Hand on the hilt, eyes closed. Whoever moves first has already lost."},

		// ---- wind ----
		{ID: "windblade", Name: "Wind Blade", School: "nature", Element: "wind", Cost: 25, Attack: true, Lo: 15, Hi: 19, Hits: 1, Shatter: true, Effects: []Effect{fx("bleed", 2)}, Shop: true, Price: 450, ReqLevel: 2,
			Desc: "A crescent of cutting air. It breaks a guard and hits at full strength."},
		{ID: "smoke", Name: "Smoke Bomb", School: "support", Element: "wind", Cost: 20, Gain: 0, Effects: []Effect{own("smoke", 1)}, Shop: true, Price: 300, ReqLevel: 1,
			Desc: "Vanish. The next attack against you will probably miss."},
		{ID: "cyclone", Name: "Cyclone", School: "nature", Element: "wind", Cost: 40, Attack: true, Area: "enemies", Lo: 15, Hi: 19, Hits: 1, Shatter: true, Sure: true, Effects: []Effect{fx("weak", 2)}, Shop: true, Price: 1100, ReqLevel: 3,
			Desc: "A whirlwind under every opponent. It tears guards and smoke apart, so nobody can dodge it."},

		{ID: "leafdance", Name: "Dance of Leaves", School: "support", Element: "wind", Cost: 25, Cooldown: 4, Effects: []Effect{own("evasion", 3)}, Shop: true, Price: 1000, ReqLevel: 3,
			Desc: "Let go of your weight and move like something that has already fallen. For three turns you slip past a third of everything."},
		{ID: "fallingleaf", Name: "Falling Leaf", School: "nature", Element: "wind", Cost: 40, Cooldown: 1, Attack: true, Melee: true, Lo: 20, Hi: 24, Hits: 1, Disperse: true, Sure: true, Effects: []Effect{fx("weak", 1)}, Shop: true, Price: 1600, ReqLevel: 5,
			Desc: "One palm, no sound. Whatever was helping them is blown away before the blow lands."},

		{ID: "papercranes", Name: "Paper Cranes", School: "nature", Element: "wind", Cost: 35, Cooldown: 3, Attack: true, Lo: 4, Hi: 5, Hits: 4, Effects: []Effect{fx("tag", 2)}, Shop: true, Price: 1150, ReqLevel: 3,
			Desc: "They fold themselves out of a scroll and land all over the target. Every one of them carries a message, and it is always the same one."},

		// ---- fire ----
		{ID: "fireball", Name: "Fireball", School: "nature", Element: "fire", Cost: 35, Attack: true, Lo: 21, Hi: 26, Hits: 1, Effects: []Effect{fx("burn", 2)}, Shop: true, Price: 250, ReqLevel: 1,
			Desc: "Weave the seals, breathe in, and blow out a rolling ball of fire."},
		{ID: "emberheart", Name: "Ember Heart", School: "support", Element: "fire", Cost: 25, Cooldown: 3, Effects: []Effect{own("fury", 3)}, Cleanse: true, Shop: true, Price: 800, ReqLevel: 3,
			Desc: "Light a fire inside your own chest. It burns away what ails you and drives every blow."},
		{ID: "phoenix", Name: "Phoenix Dive", School: "nature", Element: "fire", With: "wind", Cost: 70, Cooldown: 2, Attack: true, Lo: 32, Hi: 38, Hits: 1, Pierce: "full", Effects: []Effect{fx("burn", 3)}, Shop: true, Price: 1800, ReqLevel: 5,
			Desc: "Leap into the sky and come down wreathed in fire. No guard holds."},
		{ID: "starfall", Name: "Starfall", School: "nature", Element: "fire", Cost: 70, Cooldown: 3, Attack: true, Area: "enemies", Lo: 8, Hi: 10, Hits: 4, Effects: []Effect{fx("burn", 2)}, Shop: true, Price: 3000, ReqLevel: 6,
			Desc: "Pull burning stars out of the sky onto the whole enemy side."},
		{ID: "blacksun", Name: "Black Sun", School: "nature", Element: "fire", Cost: 65, Cooldown: 4, Attack: true, Lo: 20, Hi: 25, Hits: 1, Pierce: "full", Sure: true, Effects: []Effect{fx("blackfire", 3)}, Shop: true, Tokens: 60, ReqLevel: 8, ReqGoal: "tower15",
			Desc: "Open one eye and the target burns black. The flame doesn't go out, whatever they do."},

		{ID: "ashcolossus", Name: "Ash Colossus", School: "nature", Element: "fire", Cost: 75, Cooldown: 4, Attack: true, Area: "enemies", Lo: 37, Hi: 42, Hits: 1, Shatter: true, Effects: []Effect{fx("burn", 3), fx("wound", 2)}, Shop: true, Price: 4200, ReqLevel: 8, ReqGoal: "chunin",
			Desc: "A giant of ash and embers stands up behind you and brings its sword down. Nothing it touches heals."},
		{ID: "sunspear", Name: "Sun Spear", School: "nature", Element: "fire", With: "storm", Cost: 60, Cooldown: 3, Attack: true, Lo: 29, Hi: 35, Hits: 1, Pierce: "half", Interrupt: true, Effects: []Effect{fx("burn", 2), fx("stun", 1, .35)}, Shop: true, Price: 2700, ReqLevel: 6,
			Desc: "Fire folded into lightning until it is one white line. For a moment every shadow in the arena points away from it."},

		{ID: "magmajaws", Name: "Magma Jaws", School: "nature", Element: "fire", With: "earth", Cost: 60, Cooldown: 2, Attack: true, Lo: 26, Hi: 31, Hits: 1, Shatter: true, Interrupt: true, Effects: []Effect{fx("burn", 2), fx("expose", 2)}, Shop: true, Price: 2100, ReqLevel: 5,
			Desc: "Something very old lives under the arena. It has been hungry for a long time, and you are standing next to its dinner."},

		// ---- storm ----
		{ID: "thunderstep", Name: "Thunder Step", School: "nature", Element: "storm", Cost: 30, Attack: true, Melee: true, Lo: 15, Hi: 19, Hits: 1, Interrupt: true, Sure: true, Effects: []Effect{own("haste", 2)}, Shop: true, Price: 750, ReqLevel: 3,
			Desc: "Be on the other side of the arena before the sound arrives. Leaves lightning in your legs."},
		{ID: "bolt", Name: "Lightning Strike", School: "nature", Element: "storm", Cost: 35, Attack: true, Lo: 18, Hi: 23, Hits: 1, Drain: 15, Effects: []Effect{fx("stun", 1, .25)}, Shop: true, Price: 950, ReqLevel: 3,
			Desc: "Call a bolt down. It burns through the target's energy."},
		{ID: "thunderpalm", Name: "Thunder Palm", School: "nature", Element: "storm", Cost: 40, Attack: true, Melee: true, Lo: 26, Hi: 32, Hits: 1, Interrupt: true, Effects: []Effect{fx("stun", 1, .35)}, Shop: true, Price: 1700, ReqLevel: 5,
			Desc: "A palm full of lightning, straight through the chest."},
		{ID: "thunderhawk", Name: "Thunder Hawk", School: "nature", Element: "storm", With: "wind", Cost: 65, Cooldown: 2, Attack: true, Lo: 34, Hi: 40, Hits: 1, Drain: 20, Effects: []Effect{fx("expose", 2)}, Shop: true, Price: 2600, ReqLevel: 6,
			Desc: "Call a hawk made of lightning out of the clouds."},

		{ID: "stormvein", Name: "Storm Vein", School: "support", Element: "storm", Cost: 30, Cooldown: 4, Effects: []Effect{own("keen", 3), own("haste", 1)}, Shop: true, Price: 1100, ReqLevel: 4,
			Desc: "Lightning runs through your arms instead of the sky. For three turns your blows find the weak spot."},
		{ID: "staticfield", Name: "Static Field", School: "nature", Element: "storm", Cost: 40, Cooldown: 2, Attack: true, Area: "enemies", Lo: 19, Hi: 23, Hits: 1, Sure: true, Effects: []Effect{fx("static", 3)}, Shop: true, Price: 1300, ReqLevel: 4,
			Desc: "The air itself turns against them. Every blow they strike costs them energy and stings."},

		{ID: "skydrums", Name: "Drums of Heaven", School: "nature", Element: "storm", With: "water", Cost: 55, Cooldown: 3, Attack: true, Area: "enemies", Lo: 7, Hi: 8, Hits: 4, Drain: 10, Effects: []Effect{fx("static", 2)}, Shop: true, Price: 1900, ReqLevel: 5,
			Desc: "Eight drums hang in the sky behind you. Each beat is answered from above."},

		// ---- water and ice ----
		{ID: "frostlance", Name: "Frost Lance", School: "nature", Element: "water", Cost: 33, Attack: true, Lo: 6, Hi: 8, Hits: 3, Pierce: "half", Effects: []Effect{fx("chill", 2), fx("freeze", 1, .2)}, Shop: true, Price: 700, ReqLevel: 2,
			Desc: "Three spears of ice. The cold stays, and sometimes it wins."},
		{ID: "tidewyrm", Name: "Tide Wyrm", School: "nature", Element: "water", Cost: 60, Cooldown: 2, Attack: true, Area: "enemies", Lo: 30, Hi: 36, Hits: 1, Drain: 10, Effects: []Effect{fx("wet", 3)}, Shop: true, Price: 2200, ReqLevel: 5,
			Desc: "A wyrm of living water crashes through every opponent and leaves them soaked. Follow it with a storm."},
		{ID: "undertow", Name: "Undertow", School: "nature", Element: "water", Cost: 35, Cooldown: 1, Attack: true, Lo: 17, Hi: 21, Hits: 1, Drain: 15, Effects: []Effect{fx("root", 1), fx("wet", 2)}, Shop: true, Price: 850, ReqLevel: 3,
			Desc: "The floor is dry. Something takes hold of their ankles anyway, and it pulls like the open sea."},
		{ID: "scaldfog", Name: "Scalding Fog", School: "nature", Element: "water", With: "fire", Cost: 55, Cooldown: 3, Attack: true, Area: "enemies", Lo: 6, Hi: 7, Hits: 3, Sure: true, Effects: []Effect{fx("blind", 2), fx("expose", 2)}, Shop: true, Price: 1950, ReqLevel: 5,
			Desc: "Boil a river and let it breathe out. They can't see you, and they would rather not feel you either."},
		{ID: "glaciertomb", Name: "Glacier Tomb", School: "nature", Element: "water", With: "wind", Cost: 60, Cooldown: 4, Attack: true, Lo: 20, Hi: 25, Hits: 1, Effects: []Effect{fx("freeze", 1)}, Shop: true, Price: 2400, ReqLevel: 6,
			Desc: "Ice climbs out of the ground and closes over the target. Then break it."},

		{ID: "stillwater", Name: "Still Water", School: "support", Element: "water", Cost: 25, Cooldown: 4, Heal: 11, Cleanse: true, Effects: []Effect{own("flow", 3)}, Shop: true, Price: 1200, ReqLevel: 4,
			Desc: "A pane of water stands up in front of you. For three turns half of every blow is paid with energy instead of health."},

		{ID: "koiascent", Name: "Koi Ascent", School: "support", Element: "water", Cost: 45, Cooldown: 4, Area: "team", Heal: 20, Effects: []Effect{own("haste", 3), own("keen", 2)}, Shop: true, Price: 1750, ReqLevel: 5,
			Desc: "Two carp climb a waterfall that isn't there. They say the one that reaches the top becomes a dragon."},

		// ---- earth ----
		{ID: "quagmire", Name: "Quagmire", School: "nature", Element: "earth", Cost: 35, Cooldown: 2, Attack: true, Area: "enemies", Lo: 13, Hi: 16, Hits: 1, Sure: true, Effects: []Effect{fx("chill", 3), fx("expose", 2)}, Shop: true, Price: 850, ReqLevel: 3,
			Desc: "The floor turns to mud. Slow feet, slow breath, no way to turn aside."},
		{ID: "stonefang", Name: "Stone Fang", School: "nature", Element: "earth", Cost: 45, Attack: true, Area: "enemies", Lo: 19, Hi: 24, Hits: 1, Shatter: true, Interrupt: true, Effects: []Effect{fx("bleed", 2)}, Shop: true, Price: 1000, ReqLevel: 3,
			Desc: "Slam the ground and send fangs of rock through every opponent."},
		{ID: "mountainfist", Name: "Mountain Fist", School: "nature", Element: "earth", Cost: 55, Cooldown: 1, Attack: true, Lo: 31, Hi: 37, Hits: 1, Interrupt: true, Effects: []Effect{fx("stun", 1, .35)}, Shop: true, Price: 2000, ReqLevel: 5,
			Desc: "The mountain itself makes a fist and brings it down."},
		{ID: "dunegrave", Name: "Dune Grave", School: "nature", Element: "earth", With: "wind", Cost: 55, Cooldown: 3, Attack: true, Lo: 26, Hi: 32, Hits: 1, Shatter: true, Effects: []Effect{fx("seal", 2)}, Shop: true, Price: 2300, ReqLevel: 6,
			Desc: "Sand takes the target by the ankles, climbs, and closes like a hand."},
		{ID: "lodestone", Name: "Lodestone", School: "nature", Element: "earth", With: "storm", Cost: 55, Cooldown: 3, Attack: true, Lo: 5, Hi: 6, Hits: 5, Shatter: true, Effects: []Effect{fx("root", 2), fx("static", 2)}, Shop: true, Price: 2050, ReqLevel: 5,
			Desc: "A black stone hums over their head, and every blade, nail and arrowhead in the arena remembers that it is iron."},

		{ID: "thorngarden", Name: "Thorn Garden", School: "nature", Element: "earth", Cost: 40, Cooldown: 3, Attack: true, Area: "enemies", Lo: 17, Hi: 21, Hits: 1, Sure: true, Effects: []Effect{fx("root", 2), fx("bleed", 2)}, Shop: true, Price: 1500, ReqLevel: 5,
			Desc: "Briars close around their legs. Nobody dodges in there, and nobody runs at you either."},
		{ID: "golem", Name: "Golem's Embrace", School: "support", Element: "earth", Cost: 45, Cooldown: 4, Heal: 18, Cleanse: true, Effects: []Effect{own("thorns", 3)}, Shop: true, Price: 1900, ReqLevel: 5,
			Desc: "A golem of river stone folds its arms around you. It mends you, cleans your wounds, and whoever strikes you strikes rock."},

		{ID: "bamboosea", Name: "Bamboo Sea", School: "nature", Element: "earth", With: "water", Cost: 45, Cooldown: 3, Attack: true, Area: "enemies", Lo: 6, Hi: 8, Hits: 3, Effects: []Effect{own("evasion", 2)}, Shop: true, Price: 1650, ReqLevel: 4,
			Desc: "A whole grove in one breath. The spears go through them, and you go somewhere between the stems."},

		// ---- spirit ----
		{ID: "meditate", Name: "Meditate", School: "support", Element: "spirit", Gain: 14, Cooldown: 3, Heal: 14, Cleanse: true, Shop: true, Starter: true,
			Desc: "Sit and breathe. Clears conditions, though not the black flame."},
		{ID: "purify", Name: "Purify", School: "support", Element: "spirit", Cost: 25, Cooldown: 2, Area: "team", Heal: 16, Cleanse: true, Effects: []Effect{own("steady", 2)}, Shop: true, Price: 600, ReqLevel: 2,
			Desc: "A bell nobody else can hear. Clears your side and steadies it against stuns, ice and sleep."},
		{ID: "springrain", Name: "Spring Rain", School: "support", Element: "spirit", Cost: 40, Cooldown: 3, Area: "team", Heal: 22, Effects: []Effect{own("regen", 3)}, Shop: true, Price: 900, ReqLevel: 3,
			Desc: "Warm rain falls on your side of the arena and goes on healing."},

		{ID: "hourglass", Name: "Borrowed Hour", School: "support", Element: "spirit", Cost: 15, Cooldown: 5, Rewind: 2, Heal: 12, Effects: []Effect{own("haste", 3)}, Shop: true, Price: 2000, ReqLevel: 5,
			Desc: "Turn the glass over. Your other techniques are ready two turns sooner, and your breath comes back faster."},
		{ID: "dawnguardian", Name: "Dawn Guardian", School: "support", Element: "spirit", Cost: 55, Cooldown: 5, Area: "team", Heal: 28, Cleanse: true, Effects: []Effect{own("fury", 2), own("steady", 2)}, Shop: true, Price: 3200, ReqLevel: 7,
			Desc: "The clouds part and somebody old and golden looks down. Your side is healed, cleared, and very sure of itself."},
		{ID: "echo", Name: "Second Echo", School: "support", Element: "spirit", Cost: 30, Cooldown: 4, Effects: []Effect{own("echo", 3)}, Shop: true, Price: 800, ReqGoal: "chunin",
			Desc: "What you do next, you do twice. Taught to every Chunin on the evening of the exam, and never written down."},
		{ID: "lastcandle", Name: "Last Candle", School: "support", Element: "spirit", Cost: 30, Cooldown: 6, Effects: []Effect{own("candle", 1)}, Shop: true, Tokens: 45, ReqGoal: "tower15",
			Desc: "Light it, and until your next turn nothing in the world can put you out. It is a small candle."},
		{ID: "wheel", Name: "Wheel of Five", School: "nature", Element: "spirit", Cost: 55, Cooldown: 2, Attack: true, Lo: 27, Hi: 32, Hits: 1, Adapt: true, Effects: []Effect{fx("weak", 1)}, Shop: true, Price: 2500, ReqGoal: "jonin",
			Desc: "All five natures turn behind you. Whatever they did last, the wheel stops on what beats it. Only a Jonin can hold it."},

		{ID: "warlord", Name: "Violet Warlord", School: "support", Element: "spirit", Cost: 50, Cooldown: 6, Effects: []Effect{own("warlord", 3)}, Shop: true, Tokens: 75, ReqLevel: 8, ReqGoal: "tower15",
			Desc: "Bones of light, then muscle, then armour. A giant closes around you: it takes the blows, and whatever you strike, it strikes too."},

		{ID: "lastbell", Name: "Last Bell", School: "nature", Element: "spirit", Cost: 60, Cooldown: 3, Attack: true, Lo: 24, Hi: 29, Hits: 1, Pierce: "half", Interrupt: true, Finish: .9, Effects: []Effect{fx("seal", 1)}, Shop: true, Price: 3600, Gems: 180, ReqLevel: 7,
			Desc: "A temple bell comes down over the target, and you ring it. The less health they have left, the longer they hear it."},
		{ID: "dawnbow", Name: "Dawn Bow", School: "nature", Element: "spirit", Cost: 75, Cooldown: 4, Attack: true, Lo: 38, Hi: 43, Hits: 1, Pierce: "full", Disperse: true, Effects: []Effect{fx("blind", 1)}, Shop: true, Price: 4000, Gems: 220, ReqLevel: 8,
			Desc: "A bow as tall as the gate, strung with first light. Whatever protected them is gone before the arrow is."},

		// ---- void ----
		{ID: "orbs", Name: "Void Orbs", School: "nature", Element: "void", Cost: 25, Attack: true, Lo: 5, Hi: 7, Hits: 3, Leech: .5, Effects: []Effect{fx("weak", 1, .4)}, Shop: true, Price: 650, ReqLevel: 2,
			Desc: "Three orbs curve in from different angles and bring half of it home."},
		{ID: "viperkiss", Name: "Viper Kiss", School: "body", Element: "void", Cost: 30, Attack: true, Lo: 5, Hi: 6, Hits: 3, Effects: []Effect{fx("poison", 4)}, Shop: true, Price: 550, ReqLevel: 2,
			Desc: "A snake made of shadow. The bites are small. The poison is not."},
		{ID: "bloodoath", Name: "Blood Oath", School: "support", Element: "void", Cooldown: 4, Gain: 45, Blood: 12, Effects: []Effect{own("fury", 2)}, Shop: true, Price: 1300, ReqLevel: 4,
			Desc: "Pay 12 health. Get 45 energy, and a very bad temper."},
		{ID: "inkseal", Name: "Ink Seal", School: "nature", Element: "void", Cost: 30, Cooldown: 2, Attack: true, Lo: 14, Hi: 17, Hits: 1, Effects: []Effect{fx("seal", 2)}, Shop: true, Price: 1200, ReqLevel: 4,
			Desc: "Write one word on the target. While the ink is wet, its great techniques won't answer."},
		{ID: "shadowbind", Name: "Shadow Bind", School: "nature", Element: "void", Cost: 50, Cooldown: 3, Attack: true, Lo: 12, Hi: 16, Hits: 1, Sure: true, Effects: []Effect{fx("stun", 1, .7), fx("weak", 2)}, Shop: true, Price: 1900, ReqLevel: 5,
			Desc: "Your shadow crosses the floor and takes hold of theirs."},
		{ID: "voidlotus", Name: "Void Lotus", School: "nature", Element: "void", Cost: 80, Cooldown: 4, Attack: true, Lo: 44, Hi: 50, Hits: 1, Pierce: "full", Interrupt: true, Effects: []Effect{fx("weak", 2)}, Shop: true, Price: 4500, ReqLevel: 8, ReqGoal: "chunin",
			Desc: "A black lotus opens around the target and closes on nothing."},

		{ID: "violetrain", Name: "Violet Rain", School: "nature", Element: "void", Cost: 45, Cooldown: 3, Attack: true, Area: "enemies", Lo: 5, Hi: 6, Hits: 4, Sure: true, Effects: []Effect{fx("poison", 3), fx("wound", 1)}, Shop: true, Price: 1450, ReqLevel: 4,
			Desc: "It smells sweet, and it falls on everyone. What it touches won't close."},
		{ID: "inktorrent", Name: "Ink Torrent", School: "nature", Element: "void", Cost: 50, Cooldown: 3, Attack: true, Area: "enemies", Lo: 24, Hi: 29, Hits: 1, Drain: 8, Effects: []Effect{fx("wither", 2)}, Shop: true, Price: 2350, ReqLevel: 6,
			Desc: "A river of black ink with something swimming in it. Afterwards every technique costs them half as much again."},
		{ID: "burden", Name: "Passed Burden", School: "nature", Element: "void", Cost: 30, Cooldown: 3, Attack: true, Lo: 10, Hi: 13, Hits: 1, Sure: true, Pass: true, Shop: true, Tokens: 30, ReqLevel: 5, ReqGoal: "hunter",
			Desc: "You carry it, you carry it, and then you hand it over: the fire, the poison, the fear, all of it."},

		// ---- illusion ----
		{ID: "crowveil", Name: "Crow Veil", School: "illusion", Element: "illusion", Cost: 25, Cooldown: 3, Effects: []Effect{own("veil", 2)}, Shop: true, Price: 4500, Gems: 110, ReqLevel: 4,
			Desc: "You were never standing there. The next attack scatters a flock of crows, and the attacker loses sight of you."},
		{ID: "foxlantern", Name: "Fox Lantern", School: "illusion", Element: "illusion", Cost: 40, Cooldown: 4, Attack: true, Sure: true, Effects: []Effect{fx("sleep", 2), fx("expose", 2)}, Shop: true, Price: 5000, Gems: 125, ReqLevel: 4,
			Desc: "Follow the little blue lights. Nobody remembers falling asleep."},
		{ID: "puppetstrings", Name: "Puppet Strings", School: "illusion", Element: "illusion", Cost: 45, Cooldown: 3, Attack: true, Lo: 17, Hi: 21, Hits: 1, Effects: []Effect{fx("confuse", 3)}, Shop: true, Price: 5500, Gems: 140, ReqLevel: 5,
			Desc: "Threads from your fingers to their wrists. Now they fight for you, now and then."},
		{ID: "crowstorm", Name: "Crow Storm", School: "illusion", Element: "illusion", Cost: 50, Cooldown: 2, Attack: true, Lo: 6, Hi: 7, Hits: 5, Effects: []Effect{fx("blind", 2)}, Shop: true, Price: 7000, Gems: 175, ReqLevel: 5, ReqMission: "kuro",
			Desc: "The sky goes dark with wings."},
		{ID: "butterflydream", Name: "Butterfly Dream", School: "illusion", Element: "illusion", Cost: 35, Cooldown: 4, Attack: true, Sure: true, Effects: []Effect{fx("dream", 2)}, Shop: true, Price: 6000, Gems: 150, ReqLevel: 5,
			Desc: "Did they dream of the butterfly, or does the butterfly dream of them? Their next blow won't know either."},
		{ID: "mirroreye", Name: "Mirror Eye", School: "illusion", Element: "illusion", Cost: 25, Cooldown: 3, Effects: []Effect{own("mirror", 1)}, Shop: true, Price: 8000, Gems: 200, ReqLevel: 6,
			Desc: "Look at them the way they look at you. The next attack goes back where it came from."},
		{ID: "borrowedface", Name: "Borrowed Face", School: "illusion", Element: "illusion", Cost: 35, Cooldown: 3, Attack: true, Lo: 9, Hi: 12, Hits: 1, Steal: true, Effects: []Effect{fx("confuse", 1)}, Shop: true, Price: 9000, Gems: 225, ReqLevel: 6, ReqGoal: "tower5",
			Desc: "For a moment they look at themselves. Whatever was protecting them goes to the one who looks like them."},
		{ID: "nightmaregate", Name: "Nightmare Gate", School: "illusion", Element: "illusion", Cost: 55, Cooldown: 3, Attack: true, Area: "enemies", Lo: 26, Hi: 31, Hits: 1, Effects: []Effect{fx("fear", 3)}, Shop: true, Price: 10000, Gems: 250, ReqLevel: 7,
			Desc: "A gate opens behind you. Whatever they see inside, they won't talk about it."},
		{ID: "drownedroom", Name: "Drowned Room", School: "illusion", Element: "illusion", Cost: 45, Cooldown: 3, Attack: true, Lo: 20, Hi: 25, Hits: 1, Sure: true, Drain: 18, Effects: []Effect{fx("wet", 2), fx("chill", 2)}, Shop: true, Price: 6500, Gems: 160, ReqLevel: 5,
			Desc: "The door is shut and the water is rising. There is no door, and there is no water. They hold their breath all the same."},
		{ID: "stolenhour", Name: "Stolen Hour", School: "illusion", Element: "illusion", Cost: 30, Cooldown: 3, Attack: true, Lo: 17, Hi: 21, Hits: 1, Sure: true, Delay: 2, Effects: []Effect{fx("wither", 2)}, Shop: true, Price: 7500, Gems: 190, ReqLevel: 6,
			Desc: "An hour is missing. Everything they were getting ready for has to wait that much longer."},
		{ID: "paperworld", Name: "Paper World", School: "illusion", Element: "illusion", Cost: 55, Cooldown: 3, Attack: true, Lo: 13, Hi: 16, Hits: 2, Pierce: "half", Effects: []Effect{fx("expose", 2), fx("weak", 1)}, Shop: true, Price: 8500, Gems: 210, ReqLevel: 6,
			Desc: "They are only a drawing, and you are holding the paper. Fold it. Then tear it."},
		{ID: "silkparlour", Name: "Silk Parlour", School: "illusion", Element: "illusion", Cost: 50, Cooldown: 4, Attack: true, Lo: 19, Hi: 23, Hits: 1, Effects: []Effect{fx("root", 2), fx("poison", 4)}, Shop: true, Price: 9000, Gems: 220, ReqLevel: 7,
			Desc: "Do come in. She has been so hungry, and you are so tired of standing."},
		{ID: "maskchoir", Name: "Choir of Masks", School: "illusion", Element: "illusion", Cost: 55, Cooldown: 4, Attack: true, Area: "enemies", Lo: 6, Hi: 8, Hits: 3, Effects: []Effect{fx("confuse", 2), fx("weak", 2)}, Shop: true, Price: 12000, Gems: 290, ReqLevel: 8,
			Desc: "They hang in the dark and sing. One by one they turn around, and every one of them wears a face you know."},
		{ID: "ownfuneral", Name: "Your Own Funeral", School: "illusion", Element: "illusion", Cost: 70, Cooldown: 5, Attack: true, Lo: 27, Hi: 32, Hits: 1, Pierce: "full", Finish: .9, Effects: []Effect{fx("fear", 2), fx("wound", 2)}, Shop: true, Price: 18000, Gems: 420, ReqLevel: 10,
			Desc: "Lanterns on black water, and people in white who won't look up. Then they see whose name is on the stone."},
		{ID: "redmoon", Name: "Thousand Nights", School: "illusion", Element: "illusion", Cost: 75, Cooldown: 5, Attack: true, Lo: 6, Hi: 8, Hits: 4, Pierce: "full", Sure: true, Effects: []Effect{fx("fear", 2), fx("weak", 2), fx("sleep", 1)}, Shop: true, Price: 20000, Gems: 450, ReqLevel: 9, ReqGoal: "crowhunter",
			Desc: "Under the red moon a second lasts a thousand nights. They live through every one of them."},

		{ID: Focus, Name: "Charge", School: "support", Element: "spirit", Gain: 55, Desc: "Gather your energy in one deep breath. Enough for most techniques. Always available."},
		{ID: Wait, Name: "Wait", School: "support", Element: "spirit", Desc: "Do nothing and stay on your toes: your next turn comes a third sooner."},

		// ---- only used by opponents ----
		{ID: "staff", Name: "Staff Strike", School: "body", Element: "steel", Gain: 10, Attack: true, Melee: true, Lo: 9, Hi: 12, Hits: 1, Desc: "Glides in and cracks the staff down."},
		{ID: "barrier", Name: "Barrier", School: "support", Element: "spirit", Gain: 15, Effects: []Effect{own("guard", 1)}, Desc: "Raises a ward until the caster's next turn."},
		{ID: "storm", Name: "Gather Storm", School: "nature", Element: "storm", Cost: 30, Effects: []Effect{own("charging", 1)}, Desc: "Next turn five bolts fall. Techniques that break storms stop it; other melee gets shocked."},
		{ID: "thunderfall", Name: "Thunderfall", School: "nature", Element: "storm", Attack: true, Lo: 8, Hi: 10, Hits: 5, Drain: 10, Desc: "The storm lands."},
		{ID: "mend", Name: "Dark Mend", School: "support", Element: "spirit", Cost: 25, Cooldown: 3, Heal: 22, Desc: "Draws the night into the caster's wounds."},
	} {
		Techniques[t.ID] = t
	}
	for id, t := range Techniques { // whoever only prepares is ready again sooner; a ward has to stand until the opponent has acted
		if t.Shop && !t.Attack && t.Heal == 0 && t.Cooldown > 0 && !slices.ContainsFunc(t.Effects, func(e Effect) bool { return wards[e.ID] }) {
			t.Quick = true
			Techniques[id] = t
		}
	}
	shapeAll()
}

// ShopTechniques returns the techniques players can own, easiest to get first.
func ShopTechniques() []Technique {
	out := []Technique{}
	for _, t := range Techniques {
		if t.Shop {
			out = append(out, t)
		}
	}
	worth := func(t Technique) int { return t.Price + t.Tokens*100 }
	sort.Slice(out, func(i, j int) bool {
		if a, b := worth(out[i]), worth(out[j]); a != b {
			return a < b
		}
		return out[i].ID < out[j].ID
	})
	return out
}

// Enemy describes an opponent and how the client should draw it.
type Enemy struct {
	ID     string   `json:"id"`
	Name   string   `json:"name"`
	Title  string   `json:"title"`
	Look   Look     `json:"look"`
	MaxHP  int      `json:"maxHp"`
	Power  float64  `json:"power"`
	Moves  []string `json:"moves"`
	Energy int      `json:"energy"`
	Rank   int      `json:"-"` // rank of its techniques
	Swift  float64  `json:"-"` // faster or slower than others
}

// Enemies by id.
var Enemies = map[string]Enemy{
	"hana": {ID: "hana", Name: "Hana", Title: "Your teacher", MaxHP: 62, Power: .5, Moves: []string{"staff", "barrier", "orbs"}, Energy: 20,
		Look: Look{Face: "wise", Hair: "topknot", Outfit: "kimono", Back: "berrybasket", Weapon: "staff", Skin: "honey", HairC: "#b9b4aa", Eyes: "#5d7a4a", A: "#6f8a5a", B: "#e6dcc4", T: "#b07a3c"}},
	"bandit": {ID: "bandit", Name: "Gorou", Title: "Road bandit", MaxHP: 90, Power: .8, Moves: []string{"strike", "shuriken", "guard"}, Energy: 20,
		Look: Look{Face: "worn", Hair: "dreads", Outfit: "rogue", Back: "banditsloot", Weapon: "gatebar", Pet: "wolf", Skin: "bronze", HairC: "#2b1d14", Eyes: "#5a3c1c", A: "#7a3b22", B: "#3a3f34", T: "#8d7a58"}},
	"acolyte": {ID: "acolyte", Name: "Sen", Title: "Ash acolyte", MaxHP: 82, Power: .78, Moves: []string{"staff", "orbs", "barrier", "purify"}, Energy: 25,
		Look: Look{Face: "young", Hair: "shaved", Outfit: "monk", Back: "bedroll", Weapon: "moonspade", Pet: "turtle", Skin: "sand", HairC: "#1c1a1a", Eyes: "#4d6b8c", A: "#55606e", B: "#2b323c", T: "#a9b6c4"}},
	"kunoichi": {ID: "kunoichi", Name: "Mirei", Title: "Reed-marsh kunoichi", MaxHP: 140, Power: 0.95, Swift: .05, Moves: []string{"strike", "shuriken", "smoke", "windblade", "viperkiss", "guard"}, Energy: 30,
		Look: Look{Face: "sharp", Hair: "twintails", Outfit: "shinobi", Gear: "halfmask", Weapon: "quartermoons", Pet: "cat", Skin: "ivory", HairC: "#1d2b33", Eyes: "#3f8f88", A: "#1f4a4a", B: "#2f6a62", T: "#cfd8c8"}},
	"yuki": {ID: "yuki", Name: "Yuki", Title: "Widow of the white pass", MaxHP: 145, Power: 0.93, Moves: []string{"strike", "frostlance", "glaciertomb", "mirage", "purify", "guard"}, Energy: 30,
		Look: Look{Face: "fair", Hair: "princess", Outfit: "kimono", Back: "snowcrystal", Weapon: "goosefan", Pet: "fox", Skin: "ivory", HairC: "#d8dde6", Eyes: "#6fb7dd", A: "#b9c9da", B: "#3c5878", T: "#eef3f8"}},
	"varga": {ID: "varga", Name: "Varga", Title: "Storm-monk of the pass", MaxHP: 190, Power: 1.00, Moves: []string{"staff", "bolt", "orbs", "barrier", "storm", "mend"}, Energy: 30,
		Look: Look{Face: "elder", Hair: "long", Outfit: "monk", Gear: "straw", Back: "beadring", Weapon: "nightlotus", Pet: "owl", Skin: "honey", HairC: "#3a3340", Eyes: "#8a5fd0", A: "#3b2c5c", B: "#1f1a30", T: "#b89c5a"}},
	"doku": {ID: "doku", Name: "Doku", Title: "Apothecary of the black marsh", MaxHP: 195, Power: 1.04, Moves: []string{"strike", "viperkiss", "fireball", "quagmire", "smoke", "shadowbind"}, Energy: 30,
		Look: Look{Face: "steady", Hair: "swept", Outfit: "wanderer", Gear: "hood", Back: "mushroomgarden", Weapon: "lizardtails", Pet: "toad", Skin: "ash", HairC: "#23301f", Eyes: "#9ab83a", A: "#2f3a26", B: "#4a4030", T: "#7d8a3c"}},
	"ikaru": {ID: "ikaru", Name: "Ikaru", Title: "The Thunder Sage", MaxHP: 205, Power: 0.95, Swift: -.03, Moves: []string{"staff", "bolt", "thunderhawk", "barrier", "storm", "mend", "thunderstep"}, Energy: 40, Rank: 2,
		Look: Look{Face: "stern", Hair: "mane", Outfit: "monk", Back: "drums", Weapon: "thunderdrumstaff", Pet: "dragon", Skin: "honey", HairC: "#e8e6df", Eyes: "#ffd25e", A: "#d9d2bf", B: "#2c4a78", T: "#d6a53e"}},
	"onimaru": {ID: "onimaru", Name: "Onimaru", Title: "General of the red gate", MaxHP: 245, Power: 0.90, Moves: []string{"strike", "stonefang", "mountainfist", "emberheart", "phoenix", "guard"}, Energy: 40, Rank: 2,
		Look: Look{Face: "fierce", Hair: "spikytail", Outfit: "samurai", Gear: "oni", Back: "cape", Weapon: "reddemonclub", Skin: "bronze", HairC: "#17120f", Eyes: "#d8782a", A: "#7d1c18", B: "#1b1c24", T: "#c9963c"}},
	"kuro": {ID: "kuro", Name: "Kuro", Title: "The Crow Sage", MaxHP: 215, Power: 1.13, Moves: []string{"strike", "crowstorm", "crowveil", "foxlantern", "nightmaregate", "fireball", "blacksun"}, Energy: 45, Rank: 2,
		Look: Look{Face: "refined", Hair: "long", Outfit: "crow", Back: "wings", Weapon: "crowswing", Pet: "crow", Skin: "ivory", HairC: "#121116", Eyes: "#c0161a", A: "#17161b", B: "#6e1214", T: "#8f8a80"}},
}

// Mission is a fight a player can take for ryo and experience.
type Mission struct {
	ID         string `json:"id"`
	Rank       string `json:"rank"`
	Name       string `json:"name"`
	Brief      string `json:"brief"`
	Enemy      string `json:"enemy"`
	Ryo        int    `json:"ryo"`
	XP         int    `json:"xp"`
	Tokens     int    `json:"tokens,omitempty"`
	FirstBonus int    `json:"firstBonus"`
	ReqLevel   int    `json:"reqLevel"`
	ReqMission string `json:"reqMission,omitempty"`

	foe  *Enemy // set for tower floors, hunts and exams
	left int    // health the opponent has left, 0: all of it
	Mode string `json:"mode,omitempty"` // "", "tower", "hunt", "exam" or "contract"

	Rule      string `json:"rule,omitempty"` // a condition the place puts on both fighters
	RuleTurns int    `json:"ruleTurns,omitempty"`
	Twist     string `json:"twist,omitempty"` // and one that only the opponent has

	TwistTurns int    `json:"twistTurns,omitempty"` // 0: for the whole fight
	Chapter    int    `json:"chapter,omitempty"`
	Place      string `json:"place,omitempty"` // where it is fought
	Par        int    `json:"par,omitempty"`   // turns for the vow of speed
	Gems       int    `json:"gems,omitempty"`
}

// Foe is the opponent of a mission.
func (m Mission) Foe() (Enemy, bool) {
	if m.foe != nil {
		return *m.foe, true
	}
	e, ok := Enemies[m.Enemy]
	return e, ok
}

// Missions in story order.
var Missions = []Mission{
	{ID: "lesson", Rank: "D", Name: "The First Lesson", Brief: "Hana taught half the province to fight. Today she has time for you, and she explains as she goes.", Enemy: "hana", Ryo: 60, XP: 40, FirstBonus: 140, ReqLevel: 1},
	{ID: "bandit", Rank: "D", Name: "Trouble on the Old Road", Brief: "A bandit is robbing merchants at the river crossing. Chase him off.", Enemy: "bandit", Ryo: 110, XP: 60, FirstBonus: 100, ReqLevel: 1},
	{ID: "acolyte", Rank: "C", Name: "The Ash Acolyte", Brief: "An apprentice of the storm school guards the shrine stairs. He heals by draining you.", Enemy: "acolyte", Ryo: 150, XP: 90, FirstBonus: 150, ReqLevel: 1, ReqMission: "bandit"},
	{ID: "kunoichi", Rank: "C", Name: "Reeds at Dusk", Brief: "A rival hides in smoke, cuts through guards and poisons her knives. Pressure her.", Enemy: "kunoichi", Ryo: 210, XP: 130, FirstBonus: 220, ReqLevel: 2, ReqMission: "acolyte"},
	{ID: "yuki", Rank: "B", Name: "The White Pass", Brief: "Travellers are found standing upright, frozen through. Bring fire, or something that breaks ice.", Enemy: "yuki", Ryo: 290, XP: 180, FirstBonus: 300, ReqLevel: 3, ReqMission: "kunoichi"},
	{ID: "varga", Rank: "B", Name: "Storm over the Pass", Brief: "Varga holds the mountain pass. Break his storm before Thunderfall lands.", Enemy: "varga", Ryo: 360, XP: 220, FirstBonus: 400, ReqLevel: 4, ReqMission: "yuki"},
	{ID: "doku", Rank: "A", Name: "Medicine", Brief: "The apothecary will sell you a cure for what he gave you. Bring something that cleanses.", Enemy: "doku", Ryo: 440, XP: 290, FirstBonus: 550, ReqLevel: 5, ReqMission: "varga"},
	{ID: "ikaru", Rank: "A", Name: "The Thunder Sage", Brief: "Varga's master waits at the summit. Every mistake is punished.", Enemy: "ikaru", Ryo: 620, XP: 400, Tokens: 1, FirstBonus: 800, ReqLevel: 6, ReqMission: "doku"},
	{ID: "onimaru", Rank: "S", Name: "The Red Gate", Brief: "One man holds the gate. He has never needed a second.", Enemy: "onimaru", Ryo: 780, XP: 520, Tokens: 2, FirstBonus: 1000, ReqLevel: 7, ReqMission: "ikaru"},
	{ID: "kuro", Rank: "S", Name: "What the Crows Saw", Brief: "Don't look him in the eye. Don't trust what you hit. Don't fall asleep.", Enemy: "kuro", Ryo: 900, XP: 650, Tokens: 2, FirstBonus: 1500, ReqLevel: 8, ReqMission: "onimaru"},
}

// ---- progression ----

// StartingRyo is what a new account begins with.
const StartingRyo = 150

// StarterLoadout is what a new account owns, in slot order.
// The plain attack is always at hand and needs no place.
var StarterLoadout = []string{Strike, "shuriken", "guard", "meditate"}

// MaxSlots is the number of techniques a player can bring into battle.
const MaxSlots = 8

// XPToNext is the experience needed to go from level to level+1.
func XPToNext(level int) int { return 100 * level }

// LevelFromXP converts total experience into a level and the progress within it.
func LevelFromXP(total int) (level, into, need int) {
	level = 1
	for total >= XPToNext(level) {
		total -= XPToNext(level)
		level++
	}
	return level, total, XPToNext(level)
}

// MaxHPForLevel is Koda's health at a given level.
func MaxHPForLevel(level int) int { return 100 + 10*level }
