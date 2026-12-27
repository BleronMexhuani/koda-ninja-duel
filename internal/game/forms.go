package game

import (
	"errors"
	"math"
	"slices"
)

// Form is another way to perform a technique: better at one thing, worse at
// another. It is described by numbers only, so the client can work out the same.
type Form struct {
	ID      string  `json:"id"`
	Name    string  `json:"name"`
	Text    string  `json:"text"`
	Might   float64 `json:"might,omitempty"`   // share of damage and healing added
	Cost    float64 `json:"cost,omitempty"`    // share of the energy added
	Rest    int     `json:"rest,omitempty"`    // turns of rest added
	Longer  int     `json:"longer,omitempty"`  // turns its conditions last longer
	Blood   int     `json:"blood,omitempty"`   // health it costs
	Drain   int     `json:"drain,omitempty"`   // energy it burns
	Leech   float64 `json:"leech,omitempty"`   // share of the damage that comes home
	Pierce  string  `json:"pierce,omitempty"`  // how it treats a guard
	Area    string  `json:"area,omitempty"`    // whom it reaches, "one" for a single target
	Sure    bool    `json:"sure,omitempty"`    // can't be dodged
	Cleanse bool    `json:"cleanse,omitempty"` // clears conditions

	fits func(Technique) bool
}

func (t Technique) strikes() bool { return t.Attack && t.Hits > 0 }

// lingers are conditions a form can stretch: not those that hold somebody, nor those of a single moment.
func lingers(e Effect) bool {
	return e.Turns >= 2 && !wards[e.ID] && e.ID != fuse && !slices.Contains(losesTurn, e.ID) && e.ID != "dream" && e.ID != "echo"
}

// Forms a technique can take, in the order they are shown.
var Forms = []Form{
	{ID: "heavy", Name: "Heavy", Text: "Hits 18% harder and costs a quarter more energy.", Might: .18, Cost: .25, fits: func(t Technique) bool { return t.strikes() && t.Cost > 0 }},
	{ID: "light", Name: "Light", Text: "Costs a quarter less energy and is 18% weaker.", Might: -.18, Cost: -.25, fits: func(t Technique) bool { return t.Cost >= 20 && (t.strikes() || t.Heal > 0) }},
	{ID: "swift", Name: "Swift", Text: "Ready a turn sooner, for a little more energy.", Cost: .05, Rest: -1, fits: func(t Technique) bool { return t.Cooldown >= 2 && t.Cost > 0 }},
	{ID: "patient", Name: "Patient", Text: "Costs a fifth less energy, rests two turns longer and is 12% weaker.", Might: -.12, Cost: -.20, Rest: 2, fits: func(t Technique) bool { return t.Cost >= 40 }},
	{ID: "lasting", Name: "Lasting", Text: "Its conditions last a turn longer, for 15% more energy.", Cost: .15, Longer: 1, fits: func(t Technique) bool { return t.Cost > 0 && slices.ContainsFunc(t.Effects, lingers) }},
	{ID: "unerring", Name: "Unerring", Text: "Can't be dodged and is 5% weaker.", Might: -.05, Sure: true, fits: func(t Technique) bool { return t.strikes() && !t.Sure }},
	{ID: "piercing", Name: "Piercing", Text: "Slips past most of a guard and is 4% weaker.", Might: -.04, Pierce: "half", fits: func(t Technique) bool { return t.strikes() && t.Pierce == "" && !t.Shatter }},
	{ID: "hungry", Name: "Hungry", Text: "A fifth of the damage heals you. 10% weaker.", Might: -.10, Leech: .2, fits: func(t Technique) bool { return t.strikes() && t.Leech == 0 }},
	{ID: "draining", Name: "Draining", Text: "Burns 8 of the target's energy and is 12% weaker.", Might: -.12, Drain: 8, fits: func(t Technique) bool { return t.strikes() }},
	{ID: "reckless", Name: "Reckless", Text: "Hits 22% harder and costs you 6 health.", Might: .22, Blood: 6, fits: func(t Technique) bool { return t.strikes() && t.Blood == 0 }},
	{ID: "wide", Name: "Wide", Text: "Reaches every opponent and is 25% weaker.", Might: -.25, Area: "enemies", fits: func(t Technique) bool { return t.strikes() && t.Area == "" && !t.Melee }},
	{ID: "narrow", Name: "Narrow", Text: "One target only, 18% harder, and rests a turn longer.", Might: .18, Rest: 1, Area: "one", fits: func(t Technique) bool { return t.strikes() && t.Area == "enemies" }},
	{ID: "shared", Name: "Shared", Text: "Helps your whole side, for a third more energy.", Cost: .34, Area: "team", fits: func(t Technique) bool { return !t.Attack && t.Area == "" && t.Cost > 0 && t.Rewind == 0 }},
	{ID: "cleansing", Name: "Cleansing", Text: "Also clears conditions, for a third more energy.", Cost: .34, Cleanse: true, fits: func(t Technique) bool { return !t.Attack && !t.Cleanse && t.Cost > 0 }},
	{ID: "deep", Name: "Deep", Text: "Heals a quarter more and rests a turn longer.", Might: .25, Rest: 1, fits: func(t Technique) bool { return !t.Attack && t.Heal > 0 }},
}

// shapes holds every technique in every form it can take.
var shapes = map[shapeKey]Technique{}

type shapeKey struct {
	id, form string
	awake    bool
}

func shapeAll() {
	awakenAll()
	for id, t := range Techniques {
		if !t.Shop {
			continue
		}
		for _, f := range Forms {
			if n := f.shape(t); f.fits(t) && n.Cost <= 100 {
				shapes[shapeKey{id, f.ID, false}] = n
				if a := awakened[id]; a != nil { // whatever form it knew, it still knows
					shapes[shapeKey{id, f.ID, true}] = f.shape(a.To)
				}
			}
		}
	}
}

func (f Form) shape(t Technique) Technique {
	t.Might += f.Might
	t.Cost = int(math.Round(float64(t.Cost) * (1 + f.Cost)))
	t.Cooldown += f.Rest
	t.Blood += f.Blood
	t.Drain += f.Drain
	t.Leech += f.Leech
	t.Sure = t.Sure || f.Sure
	t.Cleanse = t.Cleanse || f.Cleanse
	if f.Pierce != "" {
		t.Pierce = f.Pierce
	}
	switch f.Area {
	case "one":
		t.Area = ""
	case "enemies", "team":
		t.Area = f.Area
	}
	if f.Longer > 0 {
		t.Effects = slices.Clone(t.Effects)
		for i := range t.Effects {
			if lingers(t.Effects[i]) {
				t.Effects[i].Turns += f.Longer
			}
		}
	}
	return t
}

// FormsOf lists the forms a technique can take.
func FormsOf(id string) []string {
	out := []string{}
	for _, f := range Forms {
		if _, ok := shapes[shapeKey{id, f.ID, false}]; ok {
			out = append(out, f.ID)
		}
	}
	return out
}

// In returns a technique in one of its forms, awakened or not.
func In(id, form string, awake bool) Technique {
	if t, ok := shapes[shapeKey{id, form, awake && awakened[id] != nil}]; ok {
		return t
	}
	return Awake(id, awake)
}

// FormRank is the rank a technique needs before it can take other forms.
const FormRank = 2

// FormCost is the ryo a form costs to learn.
func FormCost(t Technique) int { return max(150, (t.base())*2/5) }

// Errors around forms.
var (
	ErrForm     = errors.New("that technique has no such form")
	ErrFormRank = errors.New("raise the technique to rank II first")
	ErrFormOwn  = errors.New("you already know that form")
)

// LearnForm adds a form and uses it from now on.
func (p *Progress) LearnForm(id, form string, rank int) error {
	switch {
	case !slices.Contains(FormsOf(id), form):
		return ErrForm
	case rank < FormRank:
		return ErrFormRank
	case slices.Contains(p.Forms[id], form):
		return ErrFormOwn
	}
	if p.Forms == nil {
		p.Forms = map[string][]string{}
	}
	p.Forms[id] = append(p.Forms[id], form)
	p.Count(Counters{"form": 1})
	return p.UseForm(id, form)
}

// UseForm chooses how a technique is performed. "" is the way it was taught.
func (p *Progress) UseForm(id, form string) error {
	if form == "" {
		delete(p.Form, id)
		return nil
	}
	if !slices.Contains(p.Forms[id], form) {
		return ErrForm
	}
	if p.Form == nil {
		p.Form = map[string]string{}
	}
	p.Form[id] = form
	return nil
}

// Kit is what a player takes into a fight: the techniques their natures allow, in the forms they chose.
func (p *Progress) Kit(moves []MoveSlot) []MoveSlot {
	var out []MoveSlot
	for _, m := range moves {
		if len(p.Natures) == 0 || p.NatureLock(Techniques[m.ID].Needs()) == "" {
			m.Form, m.Awake = p.Form[m.ID], p.Awake[m.ID]
			out = append(out, m)
		}
	}
	return out
}
