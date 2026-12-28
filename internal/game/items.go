package game

import "slices"

// Everybody carries a pouch with two things of their own choice into a fight.
// The village fills it up again for free, so nobody can buy an advantage. Using
// something takes the turn, and there is one of each.

// PouchSize is how many things fit in.
const PouchSize = 2

// PouchList is what can be packed.
var PouchList = []string{"riceball", "embertea", "willowsalve", "stonebun", "swifttonic", "wardcharm"}

// DefaultPouch is what somebody carries who never packed.
var DefaultPouch = []string{"riceball", "embertea"}

func init() {
	for _, t := range []Technique{
		{ID: "riceball", Name: "Rice Ball", Element: "earth", Heal: 23, Desc: "Grandmother's recipe. Heals, but less if you were healed before in this fight."},
		{ID: "embertea", Name: "Ember Tea", Element: "fire", Gain: 60, Desc: "One hot mouthful, and your energy comes back."},
		{ID: "willowsalve", Name: "Willow Salve", Element: "water", Gain: 8, Heal: 8, Cleanse: true, Effects: []Effect{own("steady", 2)}, Desc: "Takes off what ails you and keeps your hands steady."},
		{ID: "stonebun", Name: "Stone Bun", Element: "earth", Gain: 8, Effects: []Effect{own("bulwark", 2)}, Desc: "Hard to chew. Hard to hurt, too, for a while."},
		{ID: "swifttonic", Name: "Swift Tonic", Element: "wind", Gain: 8, Effects: []Effect{own("swift", 3)}, Desc: "Bitter as bark. Your feet stop asking questions."},
		{ID: "wardcharm", Name: "Five-Colour Charm", Element: "spirit", Gain: 8, Effects: []Effect{own("warded", 3)}, Desc: "Five knotted threads, one for each nature."},
	} {
		t.School = "item"
		t.Quick = t.ID == "stonebun" || t.ID == "wardcharm"
		Techniques[t.ID] = t
	}
}

// Pack checks and stores what somebody carries.
func (p *Progress) Pack(ids []string) error {
	if len(ids) > PouchSize {
		return ErrPouch
	}
	for i, id := range ids {
		if !slices.Contains(PouchList, id) || slices.Contains(ids[:i], id) {
			return ErrPouch
		}
	}
	p.Pouch = append([]string{}, ids...)
	return nil
}

// Carried is what somebody takes into a fight.
func (p *Progress) Carried() []string {
	if p.Pouch == nil {
		return DefaultPouch
	}
	return p.Pouch
}

func pouch(ids []string) map[string]int {
	out := map[string]int{}
	for _, id := range ids {
		out[id] = 1
	}
	return out
}
