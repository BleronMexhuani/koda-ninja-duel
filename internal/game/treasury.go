package game

import (
	"errors"
	"fmt"
	"slices"
)

// Purse is an amount of everything a player can spend. Ryo and tokens are
// earned by fighting, gems are bought or won with the hardest achievements.
type Purse struct {
	Ryo    int `json:"ryo,omitempty"`
	Tokens int `json:"tokens,omitempty"`
	Gems   int `json:"gems,omitempty"`
}

// Minus turns a price into the change it makes to a purse.
func (p Purse) Minus() Purse { return Purse{-p.Ryo, -p.Tokens, -p.Gems} }

// Pack is an amount of gems for real money.
type Pack struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	Gems  int    `json:"gems"`
	More  int    `json:"more,omitempty"` // percent more gems for the money than in the smallest pack
	Cents int    `json:"cents"`
	Best  bool   `json:"best,omitempty"`
}

// Currency is what packs are priced in.
const Currency = "EUR"

// Packs on sale, smallest first.
var Packs = []Pack{
	{ID: "handful", Name: "A handful", Gems: 100, Cents: 199},
	{ID: "pouch", Name: "Pouch", Gems: 270, Cents: 499},
	{ID: "casket", Name: "Casket", Gems: 580, Cents: 999, Best: true},
	{ID: "chest", Name: "Chest", Gems: 1250, Cents: 1999},
	{ID: "vault", Name: "Dragon's hoard", Gems: 3400, Cents: 4999},
}

func init() {
	for i := range Packs { // worked out, never typed in, so the shop can't promise too much
		Packs[i].More = Packs[i].Gems*Packs[0].Cents*100/(Packs[i].Cents*Packs[0].Gems) - 100
	}
}

// Swap turns gems into what is earned by fighting.
type Swap struct {
	ID   string `json:"id"`
	Gems int    `json:"gems"`
	Gets Purse  `json:"gets"`
}

// Swaps the treasury offers.
var Swaps = []Swap{
	{"tokens-s", 40, Purse{Tokens: 15}},
	{"tokens-m", 120, Purse{Tokens: 50}},
	{"tokens-l", 280, Purse{Tokens: 125}},
	{"ryo-s", 40, Purse{Ryo: 1200}},
	{"ryo-m", 120, Purse{Ryo: 4000}},
	{"ryo-l", 280, Purse{Ryo: 10000}},
}

// Plan is a length of membership in the Storm Circle. It ends by itself.
type Plan struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	Days int    `json:"days"`
	Gems int    `json:"gems"`
}

// Plans on offer.
var Plans = []Plan{
	{"month", "30 days", 30, 250},
	{"season", "90 days", 90, 650},
}

// What membership changes. Nothing of it counts in a duel.
const (
	MemberBonus  = 25 // percent more ryo and experience from missions, the tower and hunts
	MemberHunts  = 5
	SetsFree     = 1
	SetsMember   = 4
	WelcomeGems  = 25 // for giving a fighter a name and a password
	stipendGems  = 5
	stipendRyo   = 100
	stipendToken = 1
)

// Stipend is what a member can collect every day.
var Stipend = Purse{Ryo: stipendRyo, Tokens: stipendToken, Gems: stipendGems}

// Perk is one line of what membership brings.
type Perk struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	Text string `json:"text"`
}

// Perks of the Storm Circle, the most useful first.
var Perks = []Perk{
	{"gift", "A gift every day", fmt.Sprintf("%d gems, %d token and %d ryo, on top of the normal one.", stipendGems, stipendToken, stipendRyo)},
	{"bonus", fmt.Sprintf("%d%% more ryo and experience", MemberBonus), "From missions, the tower and hunts."},
	{"hunts", fmt.Sprintf("%d hunts a day", MemberHunts), fmt.Sprintf("Everybody else has %d.", HuntsPerDay)},
	{"sets", fmt.Sprintf("%d saved loadouts", SetsMember), "Change your whole set of techniques with one tap."},
	{"secret", "Circle techniques for ryo", "Last Bell and Dawn Bow cost members ryo instead of gems. They stay yours."},
	{"crest", "The golden crest", "Beside your name in fights, rooms and the ranking, and golden sparks at your feet."},
}

// PackByID, SwapByID and PlanByID look an offer up.
func PackByID(id string) (Pack, bool) {
	i := slices.IndexFunc(Packs, func(p Pack) bool { return p.ID == id })
	if i < 0 {
		return Pack{}, false
	}
	return Packs[i], true
}

func SwapByID(id string) (Swap, bool) {
	i := slices.IndexFunc(Swaps, func(s Swap) bool { return s.ID == id })
	if i < 0 {
		return Swap{}, false
	}
	return Swaps[i], true
}

func PlanByID(id string) (Plan, bool) {
	i := slices.IndexFunc(Plans, func(p Plan) bool { return p.ID == id })
	if i < 0 {
		return Plan{}, false
	}
	return Plans[i], true
}

// Ask is what a technique costs to learn. Circle techniques have a price in
// gems for everybody and one in ryo for members. Genjutsu cost a lot of ryo, or
// what Or says.
func (t Technique) Ask(member bool) Purse {
	if t.Gems > 0 && !member && t.School != "illusion" {
		return Purse{Gems: t.Gems}
	}
	return Purse{Ryo: t.Price, Tokens: t.Tokens}
}

// Or is the other price of a genjutsu, in gems. Everything else has only one.
func (t Technique) Or() Purse {
	if t.School != "illusion" {
		return Purse{}
	}
	return Purse{Gems: t.Gems}
}

// Boost adds the members' bonus to a payout.
func (r *Reward) Boost(xpBefore int) {
	r.Extra = r.Ryo * MemberBonus / 100
	r.Ryo += r.Extra
	r.XP += r.XP * MemberBonus / 100
	r.LevelTo, _, _ = LevelFromXP(xpBefore + r.XP)
}

// HuntLimit is how many hunts a day allows.
func HuntLimit(member bool) int {
	if member {
		return MemberHunts
	}
	return HuntsPerDay
}

// SetLimit is how many loadouts a player can keep.
func SetLimit(member bool) int {
	if member {
		return SetsMember
	}
	return SetsFree
}

// ErrSets is returned for a loadout beyond the limit.
var ErrSets = errors.New("members of the Storm Circle can keep more loadouts")

// Keep stores a set of techniques under a number, counted from 0.
func (p *Progress) Keep(n int, ids []string, member bool) error {
	if n < 0 || n >= SetLimit(member) {
		return ErrSets
	}
	for len(p.Sets) <= n {
		p.Sets = append(p.Sets, nil)
	}
	p.Sets[n] = slices.Clone(ids)
	return nil
}

// TakeStipend pays a member's daily gift, once a day.
func (p *Progress) TakeStipend() (Purse, error) {
	if p.Paidout {
		return Purse{}, ErrNothing
	}
	p.Paidout = true
	return Stipend, nil
}
