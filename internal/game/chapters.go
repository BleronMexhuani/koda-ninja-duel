package game

import (
	"errors"
	"fmt"
	"hash/fnv"
	"math/rand/v2"
	"strconv"
	"strings"
)

// Chapter groups story missions. Its first mission opens once the one before is done.
type Chapter struct {
	Name string `json:"name"`
	Text string `json:"text"`
}

// Chapters in story order; Mission.Chapter counts from 1.
var Chapters = []Chapter{
	{"The Road North", "From Hana's yard to the red gate, and to the man with too many crows."},
	{"The Hollow Lanterns", "Kuro's crows saw it first: at night somebody goes from house to house and buys people's faces."},
	{"The Bell under the Lake", "A village drowned a hundred years ago. This winter its bell has begun to ring."},
}

// The people of the second and third chapter.
func init() {
	for _, e := range []Enemy{
		{ID: "rina", Name: "Rina", Title: "Toll-taker of the reed ferry", MaxHP: 245, Power: 1.11, Swift: .04, Moves: []string{"strike", "shuriken", "windblade", "cyclone", "swallowcut", "leafdance"}, Energy: 40, Rank: 2,
			Look: Look{Face: "bold", Hair: "halfcut", Outfit: "rogue", Gear: "bandana", Back: "treasuresack", Weapon: "banditteeth", Pet: "cat", Mark: "freckles", Skin: "bronze", HairC: "#c4574a", Eyes: "#5fb88a", A: "#4a5a3c", B: "#2b2a24", T: "#c9b27a"}},
		{ID: "tetsuo", Name: "Tetsuo", Title: "Cook of the iron kitchen", MaxHP: 290, Power: 1.10, Swift: -.05, Moves: []string{"strike", "mountainfist", "stonefang", "golem", "magmajaws", "guard"}, Energy: 40, Rank: 2,
			Look: Look{Face: "worn", Hair: "shaved", Outfit: "vanguard", Gear: "chef", Back: "campfire", Weapon: "butcherofino", Pet: "toad", Mark: "stubble", Skin: "umber", HairC: "#1c1a1a", Eyes: "#c98a2c", A: "#d9d2bf", B: "#5a2a1c", T: "#c46a1c"}},
		{ID: "shun", Name: "Shun", Title: "The lamplighter", MaxHP: 255, Power: 1.08, Moves: []string{"strike", "foxlantern", "fireball", "emberheart", "smoke", "phoenix"}, Energy: 45, Rank: 2,
			Look: Look{Face: "gentle", Hair: "bowl", Outfit: "wanderer", Gear: "bowler", Back: "bookseller", Weapon: "flameglaive", Pet: "fox", Skin: "sand", HairC: "#2a1c16", Eyes: "#e0521c", A: "#2b323c", B: "#8f3526", T: "#ffd25e"}},
		{ID: "osen", Name: "Osen", Title: "Weaver of the silk house", MaxHP: 285, Power: 1.23, Moves: []string{"strike", "silkparlour", "puppetstrings", "papercranes", "viperkiss", "springrain"}, Energy: 45, Rank: 2,
			Look: Look{Face: "fair", Hair: "hime", Outfit: "kimono", Gear: "blossom", Back: "moonlightlute", Weapon: "dancerofise", Pet: "crow", Mark: "mole", Skin: "ivory", HairC: "#3a2a4a", Eyes: "#b04a7a", A: "#5a2a4a", B: "#d9c9d2", T: "#c9963c"}},
		{ID: "raizo", Name: "Raizo", Title: "Courier who outran his message", MaxHP: 265, Power: 1.04, Swift: .08, Moves: []string{"strike", "thunderstep", "bolt", "stormvein", "thunderpalm", "waitingblade"}, Energy: 45, Rank: 3,
			Look: Look{Face: "steady", Hair: "quiff", Outfit: "duelist", Gear: "goggles", Back: "scarf", Weapon: "thundersplinter", Pet: "wolf", Mark: "scar", Skin: "honey", HairC: "#d9b56a", Eyes: "#7a86e8", A: "#23424a", B: "#1b1c24", T: "#e6dcc4"}},
		{ID: "kiku", Name: "Madam Kiku", Title: "Keeper of the hollow lantern", MaxHP: 280, Power: 1.13, Moves: []string{"strike", "maskchoir", "borrowedface", "foxlantern", "lastcandle", "blacksun", "purify"}, Energy: 50, Rank: 3,
			Look: Look{Face: "wise", Hair: "platform", Outfit: "regent", Gear: "oni", Back: "cape", Weapon: "nineknivessmiling", Pet: "owl", Mark: "kabuki", Skin: "ivory", HairC: "#b9b4aa", Eyes: "#c98a2c", A: "#3a1f3f", B: "#17161b", T: "#ffb648"}},

		{ID: "nobu", Name: "Nobu", Title: "Diver of the drowned village", MaxHP: 320, Power: 1.15, Moves: []string{"strike", "undertow", "frostlance", "stillwater", "tidewyrm", "scaldfog"}, Energy: 45, Rank: 3,
			Look: Look{Face: "young", Hair: "crop", Outfit: "shinobi", Gear: "goggles", Back: "turtleshell", Weapon: "riverglass", Pet: "turtle", Skin: "umber", HairC: "#1d2b33", Eyes: "#3f9fd0", A: "#1f3f5a", B: "#14202a", T: "#7ac9c4"}},
		{ID: "akane", Name: "Akane", Title: "Gardener of the thorn terrace", MaxHP: 325, Power: 1.22, Moves: []string{"strike", "thorngarden", "bamboosea", "quagmire", "springrain", "viperkiss"}, Energy: 45, Rank: 3,
			Look: Look{Face: "soft", Hair: "braid", Outfit: "monk", Gear: "straw", Back: "riceshovel", Weapon: "ricesickle", Pet: "toad", Mark: "freckles", Skin: "sand", HairC: "#6a3a1c", Eyes: "#6d8a3a", A: "#3f5a2c", B: "#e6dcc4", T: "#c4574a"}},
		{ID: "jubei", Name: "Jubei", Title: "The blade that waits", MaxHP: 335, Power: 1.26, Moves: []string{"strike", "waitingblade", "moonslash", "swallowcut", "mirage", "guard"}, Energy: 45, Rank: 3,
			Look: Look{Face: "elder", Hair: "topknot", Outfit: "samurai", Back: "forkedcape", Weapon: "rustedoath", Mark: "plaster", Skin: "honey", HairC: "#d8dde6", Eyes: "#8f8a80", A: "#2b323c", B: "#8f8a80", T: "#8c1f1c"}},
		{ID: "saya", Name: "Saya", Title: "Daughter of the ash", MaxHP: 345, Power: 1.19, Moves: []string{"strike", "sunspear", "magmajaws", "phoenix", "emberheart", "starfall"}, Energy: 50, Rank: 3,
			Look: Look{Face: "fiery", Hair: "gust", Outfit: "rogue", Gear: "horns", Back: "firebirdcloak", Weapon: "sundisc", Pet: "dragon", Mark: "flame", Skin: "bronze", HairC: "#e8e6df", Eyes: "#ff8a3a", A: "#5a1a14", B: "#2a2422", T: "#d8782a"}},
		{ID: "onen", Name: "Brother Onen", Title: "The monk without a shadow", MaxHP: 355, Power: 1.22, Moves: []string{"staff", "shadowbind", "voidlotus", "burden", "inktorrent", "orbs", "lastbell"}, Energy: 50, Rank: 3,
			Look: Look{Face: "stern", Hair: "shaved", Outfit: "monk", Gear: "hood", Back: "nightravencloak", Weapon: "blackcrane", Pet: "crow", Mark: "runes", Skin: "ash", HairC: "#1c1a1a", Eyes: "#8a5fd0", A: "#1f1a30", B: "#0f0f14", T: "#b9b4aa"}},
		{ID: "zenko", Name: "Zenko", Title: "The one who rang the bell", MaxHP: 385, Power: 1.18, Moves: []string{"strike", "drownedroom", "ownfuneral", "tidewyrm", "glaciertomb", "stolenhour", "dawnbow", "koiascent"}, Energy: 50, Rank: 3,
			Look: Look{Face: "refined", Hair: "cascade", Outfit: "regent", Gear: "kabuto", Back: "drums", Weapon: "boltofthefifthdrum", Pet: "dragon", Mark: "tears", Skin: "ivory", HairC: "#d8dde6", Eyes: "#6fb7dd", A: "#1c3f5a", B: "#c9d3da", T: "#d6a53e"}},
	} {
		Enemies[e.ID] = e
	}
	for i := range Missions {
		Missions[i].Chapter = 1
	}
	Missions = append(Missions,
		Mission{Chapter: 2, ID: "rina", Rank: "B", Name: "The Ferry Toll", Brief: "Nobody crosses the reeds without paying Rina, and lately she only takes names. She is quick: slow her down or end it early.", Enemy: "rina", Ryo: 820, XP: 620, Tokens: 1, FirstBonus: 1200, ReqLevel: 9, ReqMission: "kuro", Place: "day"},
		Mission{Chapter: 2, ID: "tetsuo", Rank: "A", Name: "The Iron Kitchen", Brief: "He feeds the Hollow Lanterns and has never burned a dish. Don't trade blows with him, let him grow tired.", Enemy: "tetsuo", Ryo: 880, XP: 680, Tokens: 1, FirstBonus: 1300, ReqLevel: 10, ReqMission: "rina", Place: "dusk"},
		Mission{Chapter: 2, ID: "shun", Rank: "A", Name: "Every Third Lamp", Brief: "Every third lamp in town is a lie. Until your eyes get used to the smoke, half of all attacks find nothing.", Enemy: "shun", Ryo: 940, XP: 740, Tokens: 2, FirstBonus: 1400, ReqLevel: 11, ReqMission: "tetsuo", Rule: "blind", RuleTurns: 3, Place: "night"},
		Mission{Chapter: 2, ID: "osen", Rank: "A", Name: "The Silk House", Brief: "Threads across every room: nobody dodges, nobody runs in. Bring something that reaches across.", Enemy: "osen", Ryo: 1000, XP: 800, Tokens: 2, FirstBonus: 1500, ReqLevel: 12, ReqMission: "shun", Rule: "root", RuleTurns: 4, Place: "dusk"},
		Mission{Chapter: 2, ID: "raizo", Rank: "S", Name: "The Undelivered Letter", Brief: "He was told to bring the warning to the red gate and arrived before it was written. He is quicker than anybody you have met, and now and then he acts twice in a row.", Enemy: "raizo", Ryo: 1080, XP: 860, Tokens: 2, FirstBonus: 1700, ReqLevel: 13, ReqMission: "osen", Place: "storm"},
		Mission{Chapter: 2, ID: "kiku", Rank: "S", Name: "The Hollow Lantern", Brief: "She has worn so many faces that nobody remembers hers. The first blow will find only lamplight.", Enemy: "kiku", Ryo: 1250, XP: 950, Tokens: 3, FirstBonus: 2500, ReqLevel: 14, ReqMission: "raizo", Twist: "veil", TwistTurns: 2, Place: "night"},

		Mission{Chapter: 3, ID: "nobu", Rank: "A", Name: "Cold Water", Brief: "He dives for a village that isn't there any more. The cold of the lake gets into you: energy returns half as fast until something clears it.", Enemy: "nobu", Ryo: 1150, XP: 950, Tokens: 2, FirstBonus: 1800, ReqLevel: 15, ReqMission: "kiku", Rule: "chill", RuleTurns: 5, Place: "storm"},
		Mission{Chapter: 3, ID: "akane", Rank: "A", Name: "The Thorn Terrace", Brief: "Everything she plants bites, and everything she cuts grows back. So does she.", Enemy: "akane", Ryo: 1200, XP: 1000, Tokens: 2, FirstBonus: 1900, ReqLevel: 16, ReqMission: "nobu", Twist: "regen", TwistTurns: 5, Place: "day"},
		Mission{Chapter: 3, ID: "jubei", Rank: "S", Name: "The Blade That Waits", Brief: "He has stood at this bridge for eleven years, waiting for somebody who strikes first. He can't be stunned, frozen or put to sleep.", Enemy: "jubei", Ryo: 1280, XP: 1050, Tokens: 3, FirstBonus: 2000, ReqLevel: 17, ReqMission: "akane", Twist: "steady", TwistTurns: 99, Place: "dusk"},
		Mission{Chapter: 3, ID: "saya", Rank: "S", Name: "What the Fire Left", Brief: "The mountain took her house and gave her the fire. She begins angry.", Enemy: "saya", Ryo: 1350, XP: 1100, Tokens: 3, FirstBonus: 2200, ReqLevel: 18, ReqMission: "jubei", Twist: "fury", TwistTurns: 4, Place: "dusk"},
		Mission{Chapter: 3, ID: "onen", Rank: "S", Name: "No Shadow, No Echo", Brief: "In his temple great words go unheard: techniques of 40 energy or more won't answer at first.", Enemy: "onen", Ryo: 1450, XP: 1200, Tokens: 3, FirstBonus: 2500, ReqLevel: 19, ReqMission: "saya", Rule: "seal", RuleTurns: 3, Place: "night"},
		Mission{Chapter: 3, ID: "zenko", Rank: "S", Name: "The Bell under the Lake", Brief: "Somebody has to ring it, or the lake forgets who drowned. Take it from him before he makes you part of the list.", Enemy: "zenko", Ryo: 1800, XP: 1500, Tokens: 5, FirstBonus: 5000, ReqLevel: 20, ReqMission: "onen", Place: "storm"},
	)
	par := map[string]int{"lesson": 4, "bandit": 5, "acolyte": 8, "kunoichi": 7}
	for i, m := range Missions {
		if Missions[i].Par = par[m.ID]; Missions[i].Par == 0 {
			Missions[i].Par = 8
		}
	}
}

// ---- vows ----

// Vow is something extra to prove in a story mission. Each pays once per mission.
type Vow struct {
	ID   string `json:"id"`
	Name string `json:"name"`
}

// VowRyo and VowTokens are what one kept vow pays.
const (
	VowRyo    = 100
	VowTokens = 1
)

// Vows of a mission, in the order of their bits in Progress.Vows.
func (m Mission) Vows() []Vow {
	if m.Mode != "" {
		return nil
	}
	return []Vow{{"swift", fmt.Sprintf("Win within %d turns", m.Par)}, {"whole", "End with half your health or more"}}
}

// keepVows records which vows this victory kept for the first time.
func (p *Progress) keepVows(m Mission, s *State) (kept []string) {
	good := map[string]bool{"swift": s.Turn <= m.Par, "whole": s.P.HP*2 >= s.P.MaxHP}
	for i, v := range m.Vows() {
		if good[v.ID] && p.Vows[m.ID]&(1<<i) == 0 {
			if p.Vows == nil {
				p.Vows = map[string]int{}
			}
			p.Vows[m.ID] |= 1 << i
			kept = append(kept, v.Name)
		}
	}
	return kept
}

// ---- the contract of the day ----

// ErrOldContract is the answer to a contract from a day that has passed.
var ErrOldContract = errors.New("that contract has run out, there is a new one today")

// ErrContract is the answer to a second contract on one day.
var ErrContract = errors.New("today's contract is done, the next one comes tomorrow")

// Who may turn up, by how far a player has come.
var contractTiers = []struct {
	Level int
	Foes  []string
}{
	{1, []string{"bandit", "acolyte"}},
	{4, []string{"kunoichi", "yuki", "varga", "mameko", "kamaji"}},
	{7, []string{"doku", "ikaru", "varga", "hotaru", "gonta", "shino"}},
	{10, []string{"onimaru", "kuro", "rina", "tetsuo", "daigo", "banri"}},
	{13, []string{"shun", "osen", "raizo", "rina", "oyuki", "ushio", "sumire"}},
	{16, []string{"kiku", "nobu", "akane", "jubei", "genba", "lady_ito", "fubuki"}},
	{20, []string{"saya", "onen", "jubei", "kiku", "zenko", "morimasa", "benkei", "nadeshiko", "reiga", "fuyuo"}},
}

var contractRules = []struct {
	Rule, Twist, Text string
	Turns             int
}{
	{"blind", "", "Fog lies on the road: half of all attacks miss at first.", 3},
	{"root", "", "The ground holds on to you both: nobody dodges, nobody runs in.", 3},
	{"chill", "", "Frost: energy comes back half as fast, until something clears it.", 4},
	{"wound", "", "Old cuts stay open: nothing heals, until something clears the wound.", 5},
	{"seal", "", "Somebody has sealed the place: no techniques of 40 energy or more at first.", 3},
	{"", "steady", "This one can't be stunned, frozen or put to sleep.", 99},
	{"", "fury", "They were paid to be angry. It wears off.", 3},
	{"", "haste", "They have been waiting for you, and they begin fast.", 4},
}

// ContractFor is the id of a player's contract on a day.
func ContractFor(day string, level int) string {
	tier := 0
	for i, t := range contractTiers {
		if level >= t.Level {
			tier = i
		}
	}
	return "contract:" + day + ":" + strconv.Itoa(tier)
}

func contract(ref string) (Mission, bool) {
	day, no, _ := strings.Cut(ref, ":")
	n, err := strconv.Atoi(no)
	if err != nil || n < 0 || n >= len(contractTiers) || len(day) != 10 {
		return Mission{}, false
	}
	h := fnv.New64a()
	h.Write([]byte(ref))
	r := rand.New(rand.NewPCG(h.Sum64(), 7))
	t := contractTiers[n]
	e := Enemies[t.Foes[r.IntN(len(t.Foes))]]
	rule := contractRules[r.IntN(len(contractRules))]
	e.MaxHP = e.MaxHP * 95 / 100
	return Mission{ID: "contract:" + ref, Mode: "contract", Rank: []string{"D", "C", "B", "A", "A", "S", "S"}[n], Name: "Contract: " + e.Name, Brief: rule.Text, Enemy: e.ID, foe: &e,
		Ryo: 200 + 150*n, XP: 80 + 130*n, Tokens: 2 + n/2, Gems: 2 + n/2, ReqLevel: t.Level, Rule: rule.Rule, Twist: rule.Twist, RuleTurns: rule.Turns, TwistTurns: rule.Turns}, true
}
