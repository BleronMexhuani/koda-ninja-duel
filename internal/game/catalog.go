// Package game holds the rules of Koda's world: techniques, enemies,
// missions, progression and the server-side battle engine.
package game

import "sort"

// Technique is a move a fighter can use in battle.
type Technique struct {
	ID       string `json:"id"`
	Name     string `json:"name"`
	Short    string `json:"short"`
	Desc     string `json:"desc"`
	Style    string `json:"style"` // "ninja" or "monk": which rig can animate it
	Cost     int    `json:"cost"`
	Gain     int    `json:"gain"`
	Cooldown int    `json:"cooldown"`
	Attack   bool   `json:"attack"`
	Melee    bool   `json:"melee"`
	Area     string `json:"area,omitempty"`    // "enemies" or "team" when it reaches more than one fighter
	Element  string `json:"element,omitempty"` // colours the shop card

	// Shop data. Only techniques with Shop=true can be owned by players.
	Shop       bool   `json:"shop"`
	Starter    bool   `json:"starter"`
	Price      int    `json:"price"`
	ReqLevel   int    `json:"reqLevel"`
	ReqMission string `json:"reqMission,omitempty"`
}

// Focus is the breather every fighter can take, so nobody is ever stuck
// without a legal move.
const Focus = "focus"

// MaxRank is the highest upgrade rank of a technique.
const MaxRank = 3

// UpgradeCost is the ryo needed to raise a technique from rank to rank+1.
func UpgradeCost(t Technique, rank int) int {
	base := t.Price
	if base == 0 {
		base = 150
	}
	return base * rank * 3 / 4
}

// RankMultiplier scales damage and healing with technique rank.
func RankMultiplier(rank int) float64 { return 1 + 0.15*float64(rank-1) }

var Techniques = map[string]Technique{
	// Koda's school (ninja rig)
	"strike": {ID: "strike", Name: "Strike", Short: "Two-hit combo, 10–13", Desc: "Dash in, punch and kick. Builds 10 energy. Punished by Guard and by a charging storm.",
		Style: "ninja", Gain: 10, Attack: true, Melee: true, Shop: true, Starter: true},
	"shuriken": {ID: "shuriken", Name: "Shuriken Volley", Short: "3 × 5–6, breaks storms", Desc: "Three stars. They slip past most of a guard and break a storm charge.",
		Style: "ninja", Cost: 15, Attack: true, Shop: true, Starter: true},
	"guard": {ID: "guard", Name: "Guard", Short: "−70% damage, +15", Desc: "Brace until your next turn. Blocks Burn and Stun, and counters melee for 4 per hit.",
		Style: "ninja", Gain: 15, Shop: true, Starter: true},
	"meditate": {ID: "meditate", Name: "Meditate", Short: "Heal 18, +25, cleanse", Desc: "Sit and breathe. Heals 18 and clears Burn. Two turns to recover after use.",
		Style: "ninja", Gain: 25, Cooldown: 2, Shop: true, Starter: true},
	"fireball": {ID: "fireball", Name: "Fireball", Short: "22–27 + Burn 2", Desc: "Gather fire in a hand seal and hurl it. Sets Burn for 2 turns unless blocked.",
		Style: "ninja", Cost: 35, Attack: true, Shop: true, Price: 250, ReqLevel: 1},
	"smoke": {ID: "smoke", Name: "Smoke Bomb", Short: "70% dodge next attack", Desc: "Vanish in smoke. The next attack against you this round has a 70% chance to miss completely.",
		Style: "ninja", Cost: 20, Shop: true, Price: 350, ReqLevel: 2},
	"windblade": {ID: "windblade", Name: "Wind Blade", Short: "16–20, shatters guard", Desc: "A crescent of cutting wind. Shatters Guard or Barrier and hits at full strength.",
		Style: "ninja", Cost: 25, Attack: true, Shop: true, Price: 500, ReqLevel: 2, ReqMission: "acolyte"},
	"phoenix": {ID: "phoenix", Name: "Phoenix Dive", Short: "42–50, pierces, Burn 3", Desc: "Leap into the sky and dive wreathed in fire. Ignores guard and burns for 3 turns.",
		Style: "ninja", Cost: 80, Attack: true, Shop: true, Price: 1200, ReqLevel: 4},
	"thunderpalm": {ID: "thunderpalm", Name: "Thunder Palm", Short: "28–34 melee, stun 30%", Desc: "Strike with a lightning-charged palm. Breaks storm charges and may stun.",
		Style: "ninja", Cost: 40, Attack: true, Melee: true, Shop: true, Price: 1800, ReqLevel: 5, ReqMission: "varga"},

	"frostlance": {ID: "frostlance", Name: "Frost Lance", Short: "3 × 7–9, may freeze", Desc: "Three spears of ice slip past most of a guard. The last has a 25% chance to freeze the target for a turn.",
		Style: "ninja", Cost: 30, Attack: true, Shop: true, Price: 700, ReqLevel: 2},
	"springrain": {ID: "springrain", Name: "Spring Rain", Short: "Team heals 24, cleanse", Desc: "Warm rain falls on your side of the arena. Heals you and your partner and washes Burn away.",
		Style: "ninja", Cost: 40, Cooldown: 3, Area: "team", Shop: true, Price: 900, ReqLevel: 3},
	"stonefang": {ID: "stonefang", Name: "Stone Fang", Short: "20–25 to all foes", Desc: "Slam the ground and send fangs of rock through every opponent. Shatters Guard and breaks storms.",
		Style: "ninja", Cost: 45, Attack: true, Area: "enemies", Shop: true, Price: 1000, ReqLevel: 3},
	"mirage": {ID: "mirage", Name: "Mirage Rush", Short: "5 × 7–8 from all sides", Desc: "Split into afterimages and cut through the target five times before any of them fade.",
		Style: "ninja", Cost: 50, Attack: true, Shop: true, Price: 1500, ReqLevel: 4},
	"tidewyrm": {ID: "tidewyrm", Name: "Tide Wyrm", Short: "32–38 to all foes, −10 energy", Desc: "Call a wyrm of living water. It crashes through every opponent and drags 10 energy out of each.",
		Style: "ninja", Cost: 70, Cooldown: 2, Attack: true, Area: "enemies", Shop: true, Price: 2200, ReqLevel: 5},
	"voidlotus": {ID: "voidlotus", Name: "Void Lotus", Short: "58–66, pierces all", Desc: "A black lotus opens around the target and closes on nothing. Ignores guard. The strongest technique money can buy.",
		Style: "ninja", Cost: 100, Cooldown: 3, Attack: true, Shop: true, Price: 4000, ReqLevel: 7},
	Focus: {ID: Focus, Name: "Focus", Short: "+20 energy", Desc: "Steady your breath and gather energy. Always available.", Style: "ninja", Gain: 20},

	// Storm-monk school. Bolt and Orbs are taught to players; the rest is enemies only.
	"staff": {ID: "staff", Name: "Staff Strike", Short: "9–12 melee", Desc: "Glides in and cracks the staff down. Builds 10 energy.",
		Style: "monk", Gain: 10, Attack: true, Melee: true},
	"bolt": {ID: "bolt", Name: "Lightning Strike", Short: "18–24, −20 energy, may stun", Desc: "Calls a bolt down. Drains 20 energy and has a 25% chance to stun.",
		Style: "monk", Cost: 35, Attack: true, Shop: true, Price: 950, ReqLevel: 3, ReqMission: "varga"},
	"orbs": {ID: "orbs", Name: "Void Orbs", Short: "3 × 5–7, heals half", Desc: "Three orbs curve in from different angles. Heals the caster for half the damage.",
		Style: "monk", Cost: 20, Attack: true, Shop: true, Price: 650, ReqLevel: 2, ReqMission: "acolyte"},
	"barrier": {ID: "barrier", Name: "Barrier", Short: "−70% damage, +15", Desc: "Raises a ward until the caster's next turn.",
		Style: "monk", Gain: 15},
	"storm": {ID: "storm", Name: "Gather Storm", Short: "Next turn: Thunderfall", Desc: "Spends the turn charging. Next turn five bolts fall. Shuriken or Thunder Palm breaks it; other melee gets shocked.",
		Style: "monk", Cost: 30},
	"thunderfall": {ID: "thunderfall", Name: "Thunderfall", Short: "40–48 over five bolts", Desc: "The storm lands.", Style: "monk", Attack: true},
	"mend":        {ID: "mend", Name: "Dark Mend", Short: "Heal 22", Desc: "Draws the night into the caster's wounds.", Style: "monk", Cost: 25, Cooldown: 3},
}

func init() {
	elements := map[string]string{
		"strike": "steel", "shuriken": "steel", "guard": "steel", "mirage": "steel", "staff": "steel",
		"fireball": "fire", "phoenix": "fire", "windblade": "wind", "smoke": "wind",
		"thunderpalm": "storm", "bolt": "storm", "storm": "storm", "thunderfall": "storm",
		"frostlance": "water", "tidewyrm": "water", "stonefang": "earth",
		"meditate": "spirit", "springrain": "spirit", "mend": "spirit", "barrier": "spirit", Focus: "spirit",
		"orbs": "void", "voidlotus": "void",
	}
	for id, t := range Techniques {
		t.Element = elements[id]
		Techniques[id] = t
	}
}

// Skin is a character a player can fight as. Skins change looks, not strength.
type Skin struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	Title string `json:"title"`
	Style string `json:"style"`
	Price int    `json:"price"`
}

// DefaultSkin is owned by every player.
const DefaultSkin = "koda"

// Skins in shop order.
var Skins = []Skin{
	{ID: "koda", Name: "Koda", Title: "Wanderer of the storm road", Style: "ninja"},
	{ID: "bandit", Name: "Gorou", Title: "Road bandit", Style: "ninja", Price: 400},
	{ID: "acolyte", Name: "Sen", Title: "Ash acolyte", Style: "monk", Price: 600},
	{ID: "kunoichi", Name: "Mirei", Title: "Reed-marsh kunoichi", Style: "ninja", Price: 900},
	{ID: "varga", Name: "Varga", Title: "Storm-monk of the pass", Style: "monk", Price: 1800},
	{ID: "ikaru", Name: "Ikaru", Title: "The Thunder Sage", Style: "monk", Price: 3500},
}

// SkinByID looks a skin up.
func SkinByID(id string) (Skin, bool) {
	for _, k := range Skins {
		if k.ID == id {
			return k, true
		}
	}
	return Skin{}, false
}

// ShopTechniques returns the techniques players can own, cheapest first.
func ShopTechniques() []Technique {
	out := []Technique{}
	for _, t := range Techniques {
		if t.Shop {
			out = append(out, t)
		}
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Price != out[j].Price {
			return out[i].Price < out[j].Price
		}
		return out[i].ID < out[j].ID
	})
	return out
}

// Enemy describes an opponent and how the client should draw it.
type Enemy struct {
	ID      string   `json:"id"`
	Name    string   `json:"name"`
	Title   string   `json:"title"`
	Style   string   `json:"style"` // "ninja" or "monk"
	Palette string   `json:"palette"`
	MaxHP   int      `json:"maxHp"`
	Power   float64  `json:"power"`
	Moves   []string `json:"moves"`
	Energy  int      `json:"energy"`
}

var Enemies = map[string]Enemy{
	"bandit":   {ID: "bandit", Name: "Gorou", Title: "Road bandit", Style: "ninja", Palette: "bandit", MaxHP: 90, Power: .8, Moves: []string{"strike", "shuriken", "guard"}, Energy: 20},
	"acolyte":  {ID: "acolyte", Name: "Sen", Title: "Ash acolyte", Style: "monk", Palette: "acolyte", MaxHP: 110, Power: .85, Moves: []string{"staff", "orbs", "barrier"}, Energy: 25},
	"kunoichi": {ID: "kunoichi", Name: "Mirei", Title: "Reed-marsh kunoichi", Style: "ninja", Palette: "kunoichi", MaxHP: 125, Power: .95, Moves: []string{"strike", "shuriken", "smoke", "windblade", "guard"}, Energy: 30},
	"varga":    {ID: "varga", Name: "Varga", Title: "Storm-monk of the pass", Style: "monk", Palette: "varga", MaxHP: 160, Power: 1, Moves: []string{"staff", "bolt", "orbs", "barrier", "storm", "mend"}, Energy: 30},
	"ikaru":    {ID: "ikaru", Name: "Ikaru", Title: "The Thunder Sage", Style: "monk", Palette: "ikaru", MaxHP: 230, Power: 1.18, Moves: []string{"staff", "bolt", "orbs", "barrier", "storm", "mend"}, Energy: 40},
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
	FirstBonus int    `json:"firstBonus"`
	ReqLevel   int    `json:"reqLevel"`
	ReqMission string `json:"reqMission,omitempty"`
}

// Missions in story order.
var Missions = []Mission{
	{ID: "bandit", Rank: "D", Name: "Trouble on the Old Road", Brief: "A bandit is robbing merchants at the river crossing. Chase him off.", Enemy: "bandit", Ryo: 120, XP: 60, FirstBonus: 100, ReqLevel: 1},
	{ID: "acolyte", Rank: "C", Name: "The Ash Acolyte", Brief: "An apprentice of the storm school guards the shrine stairs. He heals by draining you.", Enemy: "acolyte", Ryo: 170, XP: 90, FirstBonus: 150, ReqLevel: 1, ReqMission: "bandit"},
	{ID: "kunoichi", Rank: "C", Name: "Reeds at Dusk", Brief: "A rival kunoichi hides in smoke and cuts through guards with wind. Pressure her.", Enemy: "kunoichi", Ryo: 240, XP: 130, FirstBonus: 220, ReqLevel: 2, ReqMission: "acolyte"},
	{ID: "varga", Rank: "B", Name: "Storm over the Pass", Brief: "Varga holds the mountain pass. Break his storm before Thunderfall lands.", Enemy: "varga", Ryo: 420, XP: 220, FirstBonus: 400, ReqLevel: 3, ReqMission: "kunoichi"},
	{ID: "ikaru", Rank: "A", Name: "The Thunder Sage", Brief: "Varga's master waits at the summit. Every mistake is punished.", Enemy: "ikaru", Ryo: 750, XP: 400, FirstBonus: 800, ReqLevel: 5, ReqMission: "varga"},
}

// MissionByID looks a mission up.
func MissionByID(id string) (Mission, bool) {
	for _, m := range Missions {
		if m.ID == id {
			return m, true
		}
	}
	return Mission{}, false
}

// ---- progression ----

// StartingRyo is what a new account begins with.
const StartingRyo = 150

// StarterLoadout is what a new account owns, in slot order.
var StarterLoadout = []string{"strike", "shuriken", "guard", "meditate"}

// MaxSlots is the number of techniques a player can bring into battle.
const MaxSlots = 6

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
