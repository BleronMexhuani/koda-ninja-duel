package game

import "math"

// Skill is one thing a pet can do.
type Skill struct {
	Move    string   `json:"move"` // its name
	Text    string   `json:"text"`
	Lo      int      `json:"-"`
	Hi      int      `json:"-"`
	Hits    int      `json:"-"`
	Effects []Effect `json:"effects,omitempty"`
	Heal    int      `json:"-"`
	Energy  int      `json:"-"`
	Cleanse bool     `json:"-"`
}

// Pet is a companion that fights beside its owner. It acts by itself on every
// third turn, even when its owner can't. Every second time it does something
// bigger. All of them are worth the same.
type Pet struct {
	Name string `json:"name"`
	Skill
	Big Skill `json:"big"`
}

// PetEvery is how many turns lie between two actions of a pet.
const PetEvery = 3

// Pets by id.
var Pets = map[string]Pet{
	"cat": {Name: "Ash Cat",
		Skill: Skill{Move: "Three Claws", Text: "Scratches three times for 3 to 5.", Lo: 3, Hi: 5, Hits: 3},
		Big:   Skill{Move: "Nine Lives", Text: "All nine of its lives leap at the target: five hits for 3 to 4.", Lo: 3, Hi: 4, Hits: 5}},
	"fox": {Name: "Snow Fox",
		Skill: Skill{Move: "White Dash", Text: "Dashes through the target for 7 to 9 and chills it.", Lo: 7, Hi: 9, Hits: 1, Effects: []Effect{fx("chill", 1)}},
		Big:   Skill{Move: "Winter Circle", Text: "Runs a ring of frost that closes into a flower of ice: 9 to 11, two turns of chill and a small chance to freeze.", Lo: 9, Hi: 11, Hits: 1, Effects: []Effect{fx("chill", 2), fx("freeze", 1, .15)}}},
	"crow": {Name: "Night Crow",
		Skill: Skill{Move: "Eye Peck", Text: "Goes for the eyes: 8 to 10 damage, and the target is blind for a turn.", Lo: 8, Hi: 10, Hits: 1, Effects: []Effect{fx("blind", 1)}},
		Big:   Skill{Move: "Feather Storm", Text: "Its feathers turn into knives: four hits for 3, and the target is blind for a turn.", Lo: 3, Hi: 3, Hits: 4, Effects: []Effect{fx("blind", 1)}}},
	"wolf": {Name: "Grey Wolf",
		Skill: Skill{Move: "Hold and Shake", Text: "Bites for 7 to 9 and the wound bleeds.", Lo: 7, Hi: 9, Hits: 1, Effects: []Effect{fx("bleed", 1)}},
		Big:   Skill{Move: "Call of the Pack", Text: "Howls, and a pack of spirits runs the target down: three hits for 5 to 6. The howl gives you Fury for your next turn.", Lo: 5, Hi: 6, Hits: 3, Effects: []Effect{own("fury", 1)}}},
	"toad": {Name: "Marsh Toad",
		Skill: Skill{Move: "Bitter Tongue", Text: "Its tongue does 2 to 4 damage. The poison does the rest.", Lo: 2, Hi: 4, Hits: 1, Effects: []Effect{fx("poison", 2)}},
		Big:   Skill{Move: "Mountain Drop", Text: "Grows as big as a cart and falls out of the sky: 9 to 11 damage, poison and a soaking.", Lo: 9, Hi: 11, Hits: 1, Effects: []Effect{fx("poison", 2), fx("wet", 2)}}},
	"turtle": {Name: "River Turtle",
		Skill: Skill{Move: "Old Water", Text: "Heals you for 11 and gives you 5 energy.", Heal: 11, Energy: 5},
		Big:   Skill{Move: "Shell of the River", Text: "Puts a shell of water around you: Guard until your next turn, and 6 health.", Heal: 6, Effects: []Effect{own("guard", 1)}}},
	"owl": {Name: "Dawn Owl",
		Skill: Skill{Move: "First Light", Text: "Takes one condition off you, heals you for 5 and gives you 15 energy.", Heal: 5, Energy: 15, Cleanse: true},
		Big:   Skill{Move: "Night Watch", Text: "A great owl of light folds its wings around you: 11 health, and two turns of Evasion.", Heal: 11, Effects: []Effect{own("evasion", 2)}}},
	"dragon": {Name: "Cinder Whelp",
		Skill: Skill{Move: "Little Breath", Text: "Breathes on the target: 5 to 7 damage and a small fire.", Lo: 5, Hi: 7, Hits: 1, Effects: []Effect{fx("burn", 1)}},
		Big:   Skill{Move: "Cinder Comet", Text: "Rolls itself into a ball of fire and falls on the target: 9 to 11 damage and two turns of burning.", Lo: 9, Hi: 11, Hits: 1, Effects: []Effect{fx("burn", 2)}}},
}

// companion counts a pet's turns and lets it act when it is ready.
func (c *core) companion(f *Fighter, foes []*Fighter) {
	pet, ok := Pets[f.Look.Pet]
	if !ok || f.HP <= 0 {
		return
	}
	if f.PetIn == 0 { // battles stored before pets existed
		f.PetIn = PetEvery
	}
	if f.PetIn > 1 {
		f.PetIn--
		return
	}
	do := pet.Skill
	if f.PetBig {
		do = pet.Big
	}
	ev := Event{Kind: "pet", Actor: f.Side, Move: f.Look.Pet, Big: f.PetBig}
	if do.Hits > 0 {
		var d *Fighter
		for _, x := range foes { // the weakest, but it lets sleepers lie
			if x.HP > 0 && x.Status["sleep"] == 0 && (d == nil || x.HP < d.HP) {
				d = x
			}
		}
		if d == nil {
			return
		}
		ev.Target = d.Side
		for i := range do.Hits {
			if d.HP <= 0 {
				break
			}
			h := Hit{Target: d.Side}
			v := float64(do.Lo+c.rng.IntN(do.Hi-do.Lo+1)) * f.Power
			if d.Status["guard"] > 0 {
				h.Guarded = true
				v *= .3
			}
			h.Amount = d.hurt(max(1, int(math.Round(v))))
			if i == do.Hits-1 && !h.Guarded && d.HP > 0 {
				for _, e := range do.Effects {
					if !e.Self && (e.Chance == 0 || c.rng.Float64() < e.Chance) && c.put(d, f, e) {
						h.Effects = append(h.Effects, e)
					}
				}
			}
			ev.Hits = append(ev.Hits, h)
		}
	}
	if do.Cleanse {
		if id := worst(f); id != "" {
			delete(f.Status, id)
			ev.Washed = id
		}
	}
	if do.Heal > 0 {
		ev.Heals = append(ev.Heals, c.heal(f, do.Heal))
	}
	if do.Energy > 0 {
		before := f.Energy
		f.Energy = min(f.MaxEnergy, f.Energy+do.Energy)
		ev.Gain = f.Energy - before
	}
	for _, e := range do.Effects {
		if e.Self && c.put(f, nil, e) { // the owner's turn has been counted already
			ev.Buffs = append(ev.Buffs, Buff{f.Side, e.ID, e.Turns})
		}
	}
	f.PetIn, f.PetBig = PetEvery, !f.PetBig
	c.push(ev)
}

// worst is the condition a fighter would most like to be rid of, if any can be removed.
func worst(f *Fighter) string {
	best, id := 0.0, ""
	for k, n := range f.Status {
		if Conditions[k].Good || k == "blackfire" {
			continue
		}
		if v := worth[k]*float64(min(n, 3)) + .001*float64(len(k)); v > best || v == best && k < id {
			best, id = v, k
		}
	}
	return id
}
