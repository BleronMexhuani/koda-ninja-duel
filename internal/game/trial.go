package game

import (
	"errors"
	"strconv"
	"strings"
	"time"
)

// Every week has one trial, the same for everybody: a fixed opponent, a rule that
// bends the fight, and a kit that is lent for it. Level, training, clothes and
// companion stay at home, so what counts is how it is fought. Anybody can try as
// often as they like; the best try stands.

const (
	TrialDoor  = 2  // the level the trials open at
	trialLevel = 12 // the level everybody has in them
	lentRank   = 2  // the form of the lent techniques
	trialWeek  = 7 * 24 * time.Hour
	TrialMost  = 1000 // the highest score there is
)

// ErrOldTrial says that the week has turned.
var ErrOldTrial = errors.New("that trial is over, a new one has begun")

// WeekTrial is one of them.
type WeekTrial struct {
	Name  string   `json:"name"`
	Brief string   `json:"brief"`
	Law   string   `json:"law"` // what is different here, in words
	Enemy string   `json:"enemy"`
	Kit   []string `json:"kit"`
	Pouch []string `json:"pouch"`
	Place string   `json:"place"`

	hp          int
	power       float64
	rule, twist string // a condition on both, and one on the opponent, all fight long
	start       int    // percent of health everybody begins with, 0: all
	weapon, pet string
}

// Trials follow one another week by week, then begin again.
var Trials = []WeekTrial{
	{Name: "The Burning Floor", Brief: "Somebody has lit the boards of the old dojo. Saya calls that a proper greeting.", Law: "Both of you burn for the whole fight.", Enemy: "saya", hp: 278, power: .92, rule: "burn", weapon: "katana", pet: "fox", Place: "dusk",
		Kit: []string{"guard", "frostlance", "tidewyrm", "springrain", "undertow", "moonslash", "echo"}, Pouch: []string{"riceball", "stonebun"}},
	{Name: "Two Tempers", Brief: "Onimaru drinks before he fights. Today he has poured you a cup as well.", Law: "Every blow is 25% stronger, his and yours.", Enemy: "onimaru", hp: 300, power: .84, rule: "fury", weapon: "odachi", pet: "wolf", Place: "dusk",
		Kit: []string{"guard", "windblade", "mountainfist", "smoke", "waitingblade", "purify", "phoenix"}, Pouch: []string{"embertea", "willowsalve"}},
	{Name: "Hedge of Needles", Brief: "Akane trimmed the hedge herself, and she is wearing what was left over.", Law: "Akane throws 30% of every blow back at you.", Enemy: "akane", hp: 235, power: 1.0, twist: "thorns", weapon: "fan", pet: "toad", Place: "day",
		Kit: []string{"guard", "viperkiss", "fireball", "blacksun", "springrain", "papercranes", "violetrain"}, Pouch: []string{"riceball", "embertea"}},
	{Name: "Thin Air", Brief: "Above the clouds even a whisper costs breath. Ikaru has lived up here for forty years.", Law: "Techniques cost both of you half as much energy again.", Enemy: "ikaru", hp: 300, power: 1.2, rule: "wither", weapon: "staff", pet: "owl", Place: "storm",
		Kit: []string{"guard", "meditate", "thunderstep", "windblade", "bolt", "hourglass", "purify"}, Pouch: []string{"embertea", "riceball"}},
	{Name: "The Well That Heals", Brief: "Nobu stands knee-deep in the old spring. The water is on his side.", Law: "Nobu heals at the start of each of his turns.", Enemy: "nobu", hp: 235, power: 1, twist: "regen", weapon: "katana", pet: "cat", Place: "day",
		Kit: []string{"guard", "ashcolossus", "fireball", "viperkiss", "emberheart", "bolt", "ownfuneral"}, Pouch: []string{"embertea", "stonebun"}},
	{Name: "Charm Against Everything", Brief: "Five knotted threads protect the general from fire, water, wind, storm and earth. Nobody told him about steel.", Law: "Tetsuo takes 45% less damage from the five natures.", Enemy: "tetsuo", hp: 274, power: .87, twist: "warded", weapon: "odachi", pet: "wolf", Place: "dusk",
		Kit: []string{"guard", "blades", "moonslash", "swallowcut", "shuriken", "purify", "fireball"}, Pouch: []string{"swifttonic", "riceball"}},
	{Name: "Rooted", Brief: "The bamboo grew through the arena overnight, and it is still growing.", Law: "Nobody can dodge, and nobody can run in with a melee technique.", Enemy: "kunoichi", hp: 295, power: 1.1, rule: "root", weapon: "fan", pet: "crow", Place: "night",
		Kit: []string{"guard", "fireball", "mountainfist", "frostlance", "springrain", "inkseal", "dawnbow"}, Pouch: []string{"embertea", "riceball"}},
	{Name: "One Foot in the Grave", Brief: "Brother Onen starts every lesson where others end theirs.", Law: "You begin with half of your health.", Enemy: "onen", hp: 208, power: .8, start: 50, weapon: "ringstaff", pet: "turtle", Place: "night",
		Kit: []string{"guard", "orbs", "moonslash", "golem", "waitingblade", "lastcandle", "voidlotus"}, Pouch: []string{"riceball", "stonebun"}},
	{Name: "Drums of War", Brief: "The drummers of the pass know only one speed.", Law: "Both of you get more energy, and your turns come sooner.", Enemy: "varga", hp: 335, power: 1.1, rule: "haste", weapon: "daggers", pet: "dragon", Place: "storm",
		Kit: []string{"guard", "thunderpalm", "phoenix", "voidlotus", "starfall", "purify", "thunderhawk"}, Pouch: []string{"willowsalve", "stonebun"}},
	{Name: "No Second Chances", Brief: "The apothecary has bought every bandage in the province. All of them.", Law: "Nobody can be healed by anything.", Enemy: "doku", hp: 275, power: .92, rule: "wound", weapon: "daggers", pet: "cat", Place: "night",
		Kit: []string{"guard", "smoke", "bolt", "stonefang", "waitingblade", "warlord", "sunspear"}, Pouch: []string{"embertea", "stonebun"}},
	{Name: "Hard to Hit", Brief: "Rina stands on the ferry rope and invites you to push her off it.", Law: "Rina slips past one in three attacks that can be dodged.", Enemy: "rina", hp: 225, power: .92, twist: "evasion", weapon: "katana", pet: "crow", Place: "dusk",
		Kit: []string{"guard", "thunderstep", "cyclone", "quagmire", "thorngarden", "purify", "blades"}, Pouch: []string{"riceball", "swifttonic"}},
	{Name: "Deep Breath", Brief: "The lake has frozen over the two of you. There is some air left, and it is shared.", Law: "Half of every blow is paid with energy instead of health.", Enemy: "yuki", hp: 145, power: 1.5, rule: "flow", weapon: "fan", pet: "fox", Place: "day",
		Kit: []string{"guard", "meditate", "bolt", "undertow", "inktorrent", "springrain", "phoenix"}, Pouch: []string{"embertea", "riceball"}},
	{Name: "Sharp Eyes", Brief: "The two of you have watched each other for three days. Now every opening is known.", Law: "Both of you land critical hits far more often.", Enemy: "jubei", hp: 310, power: .92, rule: "keen", weapon: "katana", pet: "wolf", Place: "dusk",
		Kit: []string{"guard", "blades", "mirage", "crowveil", "waitingblade", "springrain", "swallowcut"}, Pouch: []string{"riceball", "stonebun"}},
	{Name: "The Giant Behind Him", Brief: "Kuro is not alone this evening. The one behind him is forty feet tall.", Law: "A giant in spirit armour shields Kuro and strikes along with him.", Enemy: "kuro", hp: 172, power: .8, twist: "warlord", weapon: "scythe", pet: "dragon", Place: "night",
		Kit: []string{"guard", "phoenix", "mirroreye", "purify", "fireball", "dawnguardian", "voidlotus"}, Pouch: []string{"embertea", "willowsalve"}},
}

// TrialWeek counts the weeks since the first season began, from 1.
func TrialWeek(t time.Time) int {
	if t.Before(seasonOne) {
		return 1
	}
	return int(t.Sub(seasonOne)/trialWeek) + 1
}

// TrialEnd is when a week is over.
func TrialEnd(week int) time.Time { return seasonOne.Add(time.Duration(week) * trialWeek) }

// TrialOf is the trial of a week.
func TrialOf(week int) WeekTrial { return Trials[(max(1, week)-1)%len(Trials)] }

// TrialID names the fight of a week.
func TrialID(week int) string { return "trial:" + strconv.Itoa(week) }

// TrialNo reads such a name.
func TrialNo(id string) (week int, ok bool) {
	n, ok := strings.CutPrefix(id, "trial:")
	week, err := strconv.Atoi(n)
	return week, ok && err == nil && week > 0 && week < 1e6 && TrialID(week) == id
}

func trialFight(id string) (Mission, bool) {
	week, ok := TrialNo(id)
	if !ok {
		return Mission{}, false
	}
	t := TrialOf(week)
	e := Enemies[t.Enemy]
	e.MaxHP, e.Power, e.Rank, e.Energy = t.hp, t.power, lentRank, 40
	return Mission{ID: id, Rank: "A", Name: t.Name, Brief: t.Brief, Enemy: t.Enemy, foe: &e, Mode: "trial", ReqLevel: TrialDoor, Place: t.Place, Rule: t.rule, RuleTurns: 99, Twist: t.twist}, true
}

// Lend swaps what a fighter brought for what everybody gets in the trial of a week.
// The clothes stay, but they do nothing.
func (t WeekTrial) Lend(h Hero) Hero {
	h.Level, h.Paths, h.Body, h.HP, h.Moves, h.Lent = trialLevel, nil, nil, 0, nil, true
	h.Look.Weapon, h.Look.Pet, h.Pouch = t.weapon, t.pet, t.Pouch
	h.Look.Honed, h.Look.Bound = 0, 0
	for _, id := range t.Kit {
		h.Moves = append(h.Moves, MoveSlot{ID: id, Rank: lentRank})
	}
	if t.start > 0 {
		h.HP = MaxHPForLevel(trialLevel) * t.start / 100
	}
	return h
}

// TrialScore is what a try was worth, 1000 at most. Whoever loses still gets
// something for the health they took.
type TrialScore struct {
	Week   int `json:"week"`
	Score  int `json:"score"`
	Turns  int `json:"turns"`
	Health int `json:"health"` // percent left
	Energy int `json:"energy"`

	Best  bool  `json:"best"`  // the best one so far
	Steps int   `json:"steps"` // rewards it reached for the first time
	Paid  Purse `json:"paid"`
}

const (
	trialQuick = 6  // a win within so many turns gets all points for speed
	trialSlow  = 26 // and from here on none
)

// ScoreTrial counts a finished try.
func ScoreTrial(week int, s *State) *TrialScore {
	out := &TrialScore{Week: week, Turns: s.Turn, Health: 100 * max(0, s.P.HP) / max(1, s.P.MaxHP), Energy: 100 * max(0, s.P.Energy) / max(1, s.P.MaxEnergy)}
	if s.Winner != "p" {
		out.Score = 400 * (s.E.MaxHP - max(0, s.E.HP)) / max(1, s.E.MaxHP)
		return out
	}
	quick := min(trialSlow-trialQuick, max(0, trialSlow-s.Turn))
	out.Score = 500 + 250*quick/(trialSlow-trialQuick) + 200*out.Health/100 + 50*out.Energy/100
	return out
}

// TrialStep is a reward for reaching a score, once a week.
type TrialStep struct {
	Score int `json:"score"`
	Purse
}

// TrialSteps, the lowest first. The first is for taking part.
var TrialSteps = []TrialStep{
	{40, Purse{Ryo: 120}},
	{250, Purse{Ryo: 200, Tokens: 1}},
	{500, Purse{Ryo: 350, Tokens: 3}},
	{700, Purse{Ryo: 500, Tokens: 4}},
	{800, Purse{Ryo: 800, Tokens: 7}},
}

// TrialPay adds up the steps a score reaches beyond those already paid.
func TrialPay(score, paid int) (upTo int, sum Purse) {
	upTo = paid
	for upTo < len(TrialSteps) && score >= TrialSteps[upTo].Score {
		sum.Ryo += TrialSteps[upTo].Ryo
		sum.Tokens += TrialSteps[upTo].Tokens
		upTo++
	}
	return upTo, sum
}
