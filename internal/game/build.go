package game

import (
	"math"
	"slices"
)

// A build is how a fighter's body is trained: one point a level on seven
// attributes. Every point gives something and takes a little of something
// else, so there is no best split, only one that fits how somebody fights.

// AttrInfo describes one attribute for the training screen.
type AttrInfo struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	Text  string `json:"text"`
	Gives []Boon `json:"gives"` // for each point
	Takes []Boon `json:"takes,omitempty"`

	Per  []string `json:"per"` // the same in words
	Cost []string `json:"cost,omitempty"`
}

// AttrList in the order they are shown.
var AttrList = []AttrInfo{
	{ID: "health", Name: "Health", Text: "Stay standing longer.", Gives: []Boon{{"hp", .011}}, Takes: []Boon{{"speed", -.002}}},
	{ID: "chakra", Name: "Energy", Text: "Begin with more and reach the big techniques sooner.", Gives: []Boon{{"start", 2}, {"energy", .2}}, Takes: []Boon{{"crit", -.002}}},
	{ID: "attack", Name: "Attack", Text: "Everything you do hits harder.", Gives: []Boon{{"might", .010}}, Takes: []Boon{{"tough", -.003}}},
	{ID: "defense", Name: "Defense", Text: "Blows cost you less.", Gives: []Boon{{"tough", .009}}, Takes: []Boon{{"might", -.003}}},
	{ID: "agility", Name: "Agility", Text: "Act sooner and slip away. Techniques that can't be dodged don't care.", Gives: []Boon{{"speed", .005}, {"dodge", .006}}, Takes: []Boon{{"hp", -.004}}},
	{ID: "critical", Name: "Precision", Text: "Critical hits come more often and hurt more.", Gives: []Boon{{"crit", .010}, {"edge", .015}, {"aim", .004}}, Takes: []Boon{{"tough", -.002}}},
	{ID: "mastery", Name: "Elemental mastery", Text: "All five natures obey you better, but steel feels heavy.", Gives: []Boon{{"natures", .013}, {"luck", .006}}, Takes: []Boon{{"steel", -.006}}},
}

// Preset is a split to begin with, in shares of all points.
type Preset struct {
	ID    string         `json:"id"`
	Name  string         `json:"name"`
	Text  string         `json:"text"`
	Split map[string]int `json:"split"`
}

// Presets are the five usual ways to fight.
var Presets = []Preset{
	{"gale", "Gale", "Acts first, is hard to hit, falls quickly when hit.", map[string]int{"agility": 7, "critical": 2, "chakra": 1}},
	{"blade", "Blade", "Hits hard and often critically. Has little to hide behind.", map[string]int{"attack": 5, "critical": 5}},
	{"rock", "Rock", "Outlasts everybody. Wins late or not at all.", map[string]int{"health": 5, "defense": 5}},
	{"sage", "Sage", "Lives from the elements and starts with more energy.", map[string]int{"mastery": 6, "chakra": 4}},
	{"path", "Middle path", "A little of everything.", map[string]int{"health": 2, "chakra": 1, "attack": 2, "defense": 2, "agility": 1, "critical": 1, "mastery": 1}},
}

func init() {
	for i := range AttrList {
		a := &AttrList[i]
		for _, b := range a.Gives {
			a.Per = append(a.Per, b.Text())
		}
		for _, b := range a.Takes {
			a.Cost = append(a.Cost, b.Text())
		}
	}
}

func attrOf(id string) int {
	return slices.IndexFunc(AttrList, func(a AttrInfo) bool { return a.ID == id })
}

// AttrMost is the most one attribute can take: a body has its limits, too.
const AttrMost = 15

// Body is a split of points over the attributes.
type Body map[string]float64

// Shape checks and stores a new split. Points can be moved freely between fights.
func (p *Progress) Shape(level int, split map[string]int) error {
	sum, out := 0, map[string]int{}
	for id, n := range split {
		if attrOf(id) < 0 || n < 0 || n > AttrMost {
			return ErrPoints
		}
		if sum += n; n > 0 {
			out[id] = n
		}
	}
	if sum > PointsFor(level) {
		return ErrPoints
	}
	p.Attrs = out
	return nil
}

// Body is the split a player takes into missions.
func (p *Progress) Body() Body {
	out := Body{}
	for id, n := range p.Attrs {
		out[id] = float64(n)
	}
	return out
}

// rest adds the points nobody has given out yet: until then the body trains itself, along the middle path.
func (b Body) rest(level int) Body {
	left, whole, out := float64(PointsFor(level)), 0, Body{}
	for id, n := range b {
		out[id] = n
		left -= n
	}
	middle := Presets[len(Presets)-1].Split
	for _, n := range middle {
		whole += n
	}
	for id, n := range middle {
		if left > 0 && out[id] < AttrMost {
			out[id] = min(AttrMost, out[id]+left*float64(n)/float64(whole))
		}
	}
	return out
}

// ForDuel scales a split to the same total for everyone. Whoever has not
// chosen yet fights with the middle path.
func (b Body) ForDuel() Body {
	sum, out := 0.0, Body{}
	for _, n := range b {
		sum += n
	}
	if sum == 0 {
		for id, n := range Presets[len(Presets)-1].Split {
			out[id] = float64(n)
		}
		return out
	}
	for id, n := range b {
		out[id] = n * DuelPoints / sum
	}
	return out
}

// with adds what a body gives and takes to what somebody wears.
func (l Boons) with(b Body) Boons {
	out := Boons{}
	for id, v := range l {
		out[id] = v
	}
	for _, a := range AttrList {
		n := b[a.ID]
		if n == 0 {
			continue
		}
		for _, x := range append(slices.Clone(a.Gives), a.Takes...) {
			out[x.ID] = math.Round((out[x.ID]+x.By*n)*1e5) / 1e5
		}
	}
	return out
}
