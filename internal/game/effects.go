package game

import "encoding/json"

// Status holds the conditions on a fighter and how many of their turns are left.
type Status map[string]int

// UnmarshalJSON also reads battles stored before conditions became a list,
// when some of them were true/false.
func (s *Status) UnmarshalJSON(b []byte) error {
	raw := map[string]any{}
	if err := json.Unmarshal(b, &raw); err != nil {
		return err
	}
	*s = Status{}
	for k, v := range raw {
		switch x := v.(type) {
		case float64:
			if x > 0 {
				(*s)[k] = int(x)
			}
		case bool:
			if x {
				(*s)[k] = 1
			}
		}
	}
	return nil
}

func (s Status) copy() Status {
	out := Status{}
	for k, v := range s {
		if v > 0 {
			out[k] = v
		}
	}
	return out
}

// Condition describes a status for the client.
type Condition struct {
	Name string `json:"name"`
	Good bool   `json:"good"` // helps the one who has it
	Text string `json:"text"`
}

// Conditions is the full list, keyed by id.
var Conditions = map[string]Condition{
	"burn":      {"Burn", false, "Loses 5 health at the start of each turn. Wind spreads it, water puts it out in a cloud of steam."},
	"blackfire": {"Black Flame", false, "Loses 9 health at the start of each turn. Nothing can put it out."},
	"poison":    {"Poison", false, "Loses 4 health a turn and heals only half as much. Fire makes it explode."},
	"bleed":     {"Bleed", false, "Loses 7 health every time it attacks."},
	"stun":      {"Stun", false, "Loses its next turn."},
	"freeze":    {"Frozen", false, "Loses its next turn. Steel and earth shatter it for half as much damage again."},
	"sleep":     {"Asleep", false, "Loses turns until someone hits it. That hit is 30% stronger."},
	"fear":      {"Fear", false, "One chance in three to be too afraid to act."},
	"confuse":   {"Confused", false, "One chance in three to strike itself instead."},
	"blind":     {"Blind", false, "Half of its attacks miss, unless they can't be dodged."},
	"seal":      {"Sealed", false, "Can't use techniques that cost 40 energy or more."},
	"chill":     {"Chilled", false, "Recovers only half as much energy, and its turns come 12% later."},
	"weak":      {"Weakened", false, "Deals 25% less damage."},
	"expose":    {"Exposed", false, "Takes 25% more damage."},
	"wet":       {"Soaked", false, "The next storm technique hits 25% harder and may stun."},
	"wound":     {"Open Wound", false, "Can't be healed by anything."},
	"wither":    {"Withered", false, "Techniques cost half as much energy again."},
	"static":    {"Static", false, "Every attack it makes burns 10 of its energy and stings for 4."},
	"root":      {"Rooted", false, "Can't dodge and can't run in: no melee techniques."},
	"tag":       {"Paper Seal", false, "Explodes for 18 damage at the start of its second turn from now, unless something clears it first."},
	"dream":     {"Butterfly Dream", false, "Its next attack turns into butterflies and heals the one it was meant for."},
	"guard":     {"Guard", true, "Takes 70% less damage and shrugs off conditions until its next turn. A block leaves an opening to strike back. Guarding twice in a row stops only half of a blow, and so does any guard against techniques of 60 energy or more, which crack it."},
	"smoke":     {"Smoke", true, "70% chance that the next attack misses, unless it can't be dodged."},
	"veil":      {"Crow Veil", true, "The next attack hits nothing but crows and blinds the attacker. Attacks that can't be dodged see through it."},
	"mirror":    {"Mirror", true, "The next attack is thrown back: its conditions and 40% of its damage."},
	"regen":     {"Renewal", true, "Heals 7 at the start of each turn."},
	"haste":     {"Haste", true, "Recovers 10 more energy each turn, and its turns come 15% sooner."},
	"fury":      {"Fury", true, "Deals 25% more damage."},
	"flow":      {"Still Water", true, "Half of every blow is paid with energy instead of health."},
	"keen":      {"Keen", true, "25% more chance of a critical hit."},
	"evasion":   {"Evasion", true, "35% chance to slip past anything that can be dodged."},
	"thorns":    {"Thorns", true, "Throws 30% of every blow back at the attacker."},
	"kindled":   {"Kindled", true, "The next attack hits 30% harder."},
	"warlord":   {"Spirit Armour", true, "A giant in spirit armour stands around it: takes 30% less damage, and the giant strikes along with every attack."},
	"echo":      {"Echo", true, "Its next attack strikes a second time, half as hard."},
	"candle":    {"Last Candle", true, "Can't fall below 1 health until its next turn."},
	"poised":    {"Waiting Blade", true, "The first attack before its next turn is cut down to half, and the attacker is cut first."},
	"opening":   {"Opening", true, "The guard held. The next attack hits 25% harder."},
	"bulwark":   {"Bulwark", true, "Takes 30% less damage. Blows that tear good conditions off end it."},
	"swift":     {"Swift", true, "Turns come 15% sooner and 15% more attacks are dodged. Being rooted or chilled spoils it."},
	"warded":    {"Warded", true, "Takes 45% less damage from the five natures. Steel doesn't care."},
	"steady":    {"Steady", true, "Can't lose another turn for now. What would have cost it one makes its next turn come a quarter later instead."},
	"charging":  {"Gathering storm", true, "Thunderfall lands next turn, unless something breaks the storm."},
}

// Effect is a condition a technique can leave behind.
type Effect struct {
	ID     string  `json:"id"`
	Turns  int     `json:"turns"`
	Chance float64 `json:"chance,omitempty"` // 0 means always
	Self   bool    `json:"self,omitempty"`   // on the caster's side
}

// The five natures form a circle. Each beats the next.
var natures = []string{"fire", "wind", "storm", "earth", "water"}

func natureOf(e string) int {
	for i, n := range natures {
		if n == e {
			return i
		}
	}
	return -1
}

// natureEdge compares an attack with the nature its target used last:
// 1 when the attack is stronger, -1 when it is weaker.
func natureEdge(attack, stance string) int {
	a, d := natureOf(attack), natureOf(stance)
	switch {
	case a < 0 || d < 0:
		return 0
	case (a+1)%5 == d:
		return 1
	case (d+1)%5 == a:
		return -1
	}
	return 0
}

// losesTurn lists the conditions that cost a whole turn.
var losesTurn = []string{"stun", "freeze", "sleep"}

// Weapon changes what Strike does.
type Weapon struct {
	Text   string `json:"text"`
	Power  float64
	Effect Effect
	Leech  float64
	Drain  int
	Gain   int
}

// Weapons by id.
var Weapons = map[string]Weapon{
	"katana":    {Text: "Strike has a 35% chance to cause Bleed.", Effect: Effect{ID: "bleed", Turns: 2, Chance: .35}},
	"daggers":   {Text: "Strike is 10% weaker but has a 40% chance to poison. You are 3% faster.", Power: -.10, Effect: Effect{ID: "poison", Turns: 2, Chance: .40}},
	"odachi":    {Text: "Strike hits 60% harder, but you are 5% slower.", Power: .6},
	"scythe":    {Text: "Strike heals you for 30% of its damage.", Leech: .30},
	"fan":       {Text: "Strike has a 35% chance to weaken. You are 2% faster.", Effect: Effect{ID: "weak", Turns: 2, Chance: .35}},
	"staff":     {Text: "Strike drains 6 energy. You are 1% faster.", Drain: 6},
	"ringstaff": {Text: "Strike gives 5 more energy. You are 2% faster.", Gain: 5},
}
