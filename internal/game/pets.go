package game

import "math"

// Pet is a companion that fights beside its owner. It acts by itself on every
// third turn, even when its owner can't. All of them are worth the same.
type Pet struct {
	Name    string   `json:"name"`
	Text    string   `json:"text"`
	Move    string   `json:"move"` // what it does, for the log
	Lo      int      `json:"-"`
	Hi      int      `json:"-"`
	Hits    int      `json:"-"`
	Effects []Effect `json:"effects,omitempty"`
	Heal    int      `json:"-"`
	Energy  int      `json:"-"`
	Cleanse bool     `json:"-"`
}

// PetEvery is how many turns lie between two actions of a pet.
const PetEvery = 3

// Pets by id.
var Pets = map[string]Pet{
	"cat":    {Name: "Ash Cat", Text: "Scratches three times for 3 to 5.", Move: "Three Claws", Lo: 3, Hi: 5, Hits: 3},
	"fox":    {Name: "Snow Fox", Text: "Dashes through the target for 8 to 10 and chills it.", Move: "White Dash", Lo: 8, Hi: 10, Hits: 1, Effects: []Effect{fx("chill", 1)}},
	"crow":   {Name: "Night Crow", Text: "Goes for the eyes: 6 to 8 damage, and the target is blind for a turn.", Move: "Eye Peck", Lo: 6, Hi: 8, Hits: 1, Effects: []Effect{fx("blind", 1)}},
	"wolf":   {Name: "Grey Wolf", Text: "Bites for 7 to 9 and the wound bleeds.", Move: "Hold and Shake", Lo: 7, Hi: 9, Hits: 1, Effects: []Effect{fx("bleed", 1)}},
	"toad":   {Name: "Marsh Toad", Text: "Its tongue does 4 to 6 damage. The poison does the rest.", Move: "Bitter Tongue", Lo: 4, Hi: 6, Hits: 1, Effects: []Effect{fx("poison", 2)}},
	"turtle": {Name: "River Turtle", Text: "Heals you for 11 and gives you 5 energy.", Move: "Old Water", Heal: 11, Energy: 5},
	"owl":    {Name: "Dawn Owl", Text: "Takes one condition off you, heals you for 5 and gives you 15 energy.", Move: "First Light", Heal: 5, Energy: 15, Cleanse: true},
	"dragon": {Name: "Cinder Whelp", Text: "Breathes on the target: 6 to 8 damage and a small fire.", Move: "Little Breath", Lo: 6, Hi: 8, Hits: 1, Effects: []Effect{fx("burn", 1)}},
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
	ev := Event{Kind: "pet", Actor: f.Side, Move: f.Look.Pet}
	if pet.Hits > 0 {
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
		for i := range pet.Hits {
			if d.HP <= 0 {
				break
			}
			h := Hit{Target: d.Side}
			v := float64(pet.Lo+c.rng.IntN(pet.Hi-pet.Lo+1)) * f.Power
			if d.Status["guard"] > 0 {
				h.Guarded = true
				v *= .3
			}
			h.Amount = d.hurt(max(1, int(math.Round(v))))
			if i == pet.Hits-1 && !h.Guarded && d.HP > 0 {
				for _, e := range pet.Effects {
					if c.put(d, f, e) {
						h.Effects = append(h.Effects, e)
					}
				}
			}
			ev.Hits = append(ev.Hits, h)
		}
	}
	if pet.Cleanse {
		if id := worst(f); id != "" {
			delete(f.Status, id)
			ev.Washed = id
		}
	}
	if pet.Heal > 0 {
		ev.Heals = append(ev.Heals, c.heal(f, pet.Heal))
	}
	if pet.Energy > 0 {
		before := f.Energy
		f.Energy = min(100, f.Energy+pet.Energy)
		ev.Gain = f.Energy - before
	}
	f.PetIn = PetEvery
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
