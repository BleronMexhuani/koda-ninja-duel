package game

import (
	"errors"
	"hash/fnv"
	"math/rand/v2"
	"slices"
	"strconv"
	"strings"
)

// The Workshop turns what opponents leave behind into stronger weapons and into
// pieces nobody sells. Materials never turn back into ryo, tokens or gems.

// Material is something a won fight can leave behind.
type Material struct {
	ID     string `json:"id"`
	Name   string `json:"name"`
	Text   string `json:"text"`             // where it comes from
	Nature string `json:"nature,omitempty"` // left behind by opponents of this nature
	Rare   bool   `json:"rare,omitempty"`
}

// Materials, from common to rare.
var Materials = []Material{
	{ID: "iron", Name: "Old iron", Text: "Every opponent leaves some."},
	{ID: "silk", Name: "Night silk", Text: "Most opponents leave some."},
	{ID: "cinder", Name: "Warm cinder", Text: "From opponents who fight with fire.", Nature: "fire"},
	{ID: "quill", Name: "Gale quill", Text: "From opponents who fight with wind.", Nature: "wind"},
	{ID: "stormglass", Name: "Storm glass", Text: "From opponents who fight with storm.", Nature: "storm"},
	{ID: "redclay", Name: "Red clay", Text: "From opponents who fight with earth.", Nature: "earth"},
	{ID: "tidepearl", Name: "Tide pearl", Text: "From opponents who fight with water.", Nature: "water"},
	{ID: "heartwood", Name: "Heartwood", Text: "Missions of rank B and above in chapters 2, 4 and 6, contracts and hunts.", Rare: true},
	{ID: "moonsteel", Name: "Moon steel", Text: "Missions of rank B and above in chapters 3, 5 and 7, the tower and hunts.", Rare: true},
	{ID: "fallenstar", Name: "Fallen star", Text: "Hunts, missions of rank S, and the tower's keepers from floor 15 on.", Rare: true},
}

// Bag is a number of each material.
type Bag map[string]int

// Drop is what an opponent can leave behind: how many, how likely in percent, and
// after how many wins without it at the latest.
type Drop struct {
	ID     string `json:"id"`
	N      int    `json:"n"`
	Chance int    `json:"chance"`
	Within int    `json:"within"`
}

// element is the nature an opponent fights with most, "" for one who has none.
func (e Enemy) element() string {
	n := map[string]int{}
	for _, id := range e.Moves {
		for _, k := range Techniques[id].Needs() {
			n[k]++
		}
	}
	best := ""
	for _, k := range natures {
		if n[k] > n[best] {
			best = k
		}
	}
	return best
}

func ofNature(nature string) string {
	for _, m := range Materials {
		if m.Nature != "" && m.Nature == nature {
			return m.ID
		}
	}
	return ""
}

// Drops lists what a won fight can leave behind.
func (m Mission) Drops() []Drop {
	foe, ok := m.Foe()
	if !ok || m.Mode == "exam" || m.Mode == "trial" || m.Mode == "clan" {
		return nil
	}
	rank := max(0, strings.Index("DCBAS", m.Rank))
	out := []Drop{{"iron", 1 + rank/2, 100, 1}, {"silk", 1 + rank/2, 60, 2}}
	if id := ofNature(foe.element()); id != "" {
		out = append(out, Drop{id, 1 + rank/4, 30 + 5*rank, 4})
	}
	wood := m.Mode == "contract" || m.Mode == "hunt" || m.Mode == "" && m.Chapter > 0 && m.Chapter%2 == 0
	steel := m.Mode == "tower" || m.Mode == "hunt" || m.Mode == "" && m.Chapter > 1 && m.Chapter%2 == 1
	if rank >= 2 {
		if wood {
			out = append(out, Drop{"heartwood", 1, 5 + 5*rank, 12 - 2*rank})
		}
		if steel {
			out = append(out, Drop{"moonsteel", 1, 5 + 5*rank, 12 - 2*rank})
		}
	}
	switch floor, _ := strconv.Atoi(strings.TrimPrefix(m.ID, "tower:")); {
	case m.Mode == "hunt":
		out = append(out, Drop{"fallenstar", 1, 30, 5})
	case m.Mode == "tower" && floor >= 15 && floor%5 == 0:
		out = append(out, Drop{"fallenstar", 1, 15, 8})
	case m.Mode == "" && m.Rank == "S":
		out = append(out, Drop{"fallenstar", 1, 5, 20})
	}
	return out
}

// Found is one material a fight left behind.
type Found struct {
	ID   string `json:"id"`
	N    int    `json:"n"`
	Sure bool   `json:"sure,omitempty"` // it was due
}

// Loot puts what a beaten opponent leaves behind into the bag. Whoever has waited
// long enough for a material gets it for certain.
func (p *Progress) Loot(m Mission, rng *rand.Rand) []Found {
	out := []Found{}
	for _, d := range m.Drops() {
		due := p.Waits[d.ID]+1 >= d.Within
		if hit := rng.IntN(100) < d.Chance; !hit && !due {
			if p.Waits == nil {
				p.Waits = Bag{}
			}
			p.Waits[d.ID]++
			continue
		} else {
			out = append(out, Found{d.ID, d.N, !hit})
		}
		delete(p.Waits, d.ID)
		p.stow(Bag{d.ID: d.N})
	}
	return out
}

func (p *Progress) stow(b Bag) {
	if p.Mats == nil {
		p.Mats = Bag{}
	}
	for id, n := range b {
		p.Mats[id] += n
	}
}

// take pays with materials, all of them or none.
func (p *Progress) take(b Bag) error {
	for id, n := range b {
		if n < 0 || p.Mats[id] < n {
			return ErrMats
		}
	}
	for id, n := range b {
		if p.Mats[id] -= n; p.Mats[id] == 0 {
			delete(p.Mats, id)
		}
	}
	return nil
}

// ---- forging ----

// ForgeMost is how often a piece can be forged, and ForgeStep what each time adds
// to the damage of a weapon or takes off what comes through a back item.
const (
	ForgeMost = 5
	ForgeStep = .005
)

var forgeRyo = [ForgeMost]int{400, 1500, 5000, 12000, 25000}

// Errors of the Workshop.
var (
	ErrMats   = errors.New("you don't have the materials for that")
	ErrForge  = errors.New("only a weapon or a back item you own can be forged")
	ErrForged = errors.New("that step is already done")
	ErrRecipe = errors.New("the Workshop has no such recipe")
	ErrMade   = errors.New("you already have one")
	ErrWorn   = errors.New("you are wearing it, take it off first")
	ErrKeep   = errors.New("that can't be taken apart")
)

// Soul is the nature whose material a piece is forged with: the one it helps, or
// one that never changes for a piece that helps none.
func (i Item) Soul() string {
	for _, b := range i.Boons {
		if slices.Contains(natures, b.ID) {
			return b.ID
		}
	}
	h := fnv.New32a()
	_, _ = h.Write([]byte(i.ID))
	return natures[h.Sum32()%uint32(len(natures))]
}

// ForgeCost is what it takes to bring a piece to a step, from 1 to ForgeMost.
func (i Item) ForgeCost(step int) (int, Bag) {
	base, fine := "iron", "moonsteel"
	if i.Kind == "back" {
		base, fine = "silk", "heartwood"
	}
	b := Bag{base: []int{6, 12, 20, 30, 40}[step-1]}
	for id, n := range map[string]int{ofNature(i.Soul()): []int{0, 3, 6, 10, 15}[step-1], fine: []int{0, 0, 2, 5, 10}[step-1], "fallenstar": []int{0, 0, 0, 1, 3}[step-1]} {
		if n > 0 {
			b[id] = n
		}
	}
	return forgeRyo[step-1], b
}

// Forge brings a piece one step further and returns the price. to is the step the
// player saw, so that pressing twice never pays twice.
func (p *Progress) Forge(i Item, owned map[string]bool, to int) (int, error) {
	if i.Kind != "weapon" && i.Kind != "back" || !i.Free() && !owned[i.ID] {
		return 0, ErrForge
	}
	if to != p.Forged[i.ID]+1 || to > ForgeMost {
		return 0, ErrForged
	}
	ryo, mats := i.ForgeCost(to)
	if err := p.take(mats); err != nil {
		return 0, err
	}
	if p.Forged == nil {
		p.Forged = map[string]int{}
	}
	p.Forged[i.ID] = to
	return ryo, nil
}

// Dress marks how far the weapon and the back item of a look are forged.
func (p *Progress) Dress(l Look) Look {
	l.Honed, l.Bound = p.Forged["weapon:"+l.Weapon], 0
	if l.Back != "" {
		l.Bound = p.Forged["back:"+l.Back]
	}
	return l
}

// forged adds what forging gives. Only missions ask for it: in a duel both sides
// fight with the pieces as they were made.
func (l Look) forged(b Boons) Boons {
	if n := min(l.Honed, ForgeMost); n > 0 {
		b["might"] += float64(n) * ForgeStep
	}
	if n := min(l.Bound, ForgeMost); n > 0 {
		b["tough"] += float64(n) * ForgeStep
	}
	return b
}

// ---- recipes ----

// Recipe is a piece that is only made here.
type Recipe struct {
	Item string `json:"item"`
	Ryo  int    `json:"ryo"`
	Mats Bag    `json:"mats"`
}

// made is a piece nobody sells.
func made(kind, part, name string, level int) Item {
	i := item(kind, part, name, 0).at(level, "")
	i.Craft = true
	return i
}

var crafted = []Item{
	made("weapon", "twoshortstorms", "Two Short Storms", 4).give("storm", .025, "crit", .015).as("daggers"),
	made("weapon", "lanterneel", "Lantern Eel", 5).give("water", .025, "wash", .045).as("katana"),
	made("weapon", "kilnbreath", "Kiln Breath", 6).give("fire", .025, "luck", .035).as("fan"),
	made("weapon", "gullharvest", "Gull's Harvest", 8).give("wind", .025, "dodge", .01).as("scythe"),
	made("weapon", "coalgarden", "Coal Garden", 10).give("fire", .025, "heal", .045).as("staff"),
	made("weapon", "thundermill", "Thunder Mill", 12).give("storm", .025, "start", 4).as("ringstaff"),
	made("weapon", "rimequill", "Rime Quill", 15).give("water", .025, "aim", .035).as("katana"),
	made("weapon", "walkinghill", "The Walking Hill", 18).give("earth", .025, "tough", .01).as("odachi"),
	made("back", "oldriverbed", "Old Riverbed", 4).give("earth", .025, "tough", .01).as("shield"),
	made("back", "embermoth", "Ember Moth", 6).give("fire", .025, "dodge", .01).as("wings"),
	made("back", "kiteweather", "Kite Weather", 9).give("wind", .025, "speed", .005).as("cloth"),
	made("back", "fiverivers", "Five Rivers", 13).give("water", .025, "luck", .035).as("wild"),
	made("back", "stormcrown", "Storm Crown", 17).give("storm", .025, "crit", .015).as("halo"),
	made("outfit", "bellowscoat", "Bellows coat", 5).give("fire", .025, "tough", .01).sewn("#6b3a24", "#23201e", "#ffb05a").as("light"),
	made("outfit", "loomofnight", "Loom of night", 11).give("will", .08, "dodge", .015).sewn("#1a1f3f", "#5a4a86", "#d8dcf4").as("robe"),
	made("outfit", "starplate", "Fallen star plate", 20).give("steel", .03, "tough", .01).sewn("#2c3350", "#14141c", "#a9d4ff").as("armour"),
}

// Recipes in the order of the Workshop.
var Recipes = []Recipe{
	{"weapon:twoshortstorms", 2500, Bag{"iron": 14, "stormglass": 5}},
	{"back:oldriverbed", 2500, Bag{"silk": 10, "redclay": 5, "heartwood": 1}},
	{"weapon:lanterneel", 3500, Bag{"iron": 18, "tidepearl": 6, "heartwood": 1}},
	{"outfit:bellowscoat", 4000, Bag{"silk": 18, "cinder": 7, "heartwood": 2}},
	{"weapon:kilnbreath", 5000, Bag{"iron": 12, "silk": 12, "cinder": 9, "heartwood": 2}},
	{"back:embermoth", 5500, Bag{"silk": 20, "cinder": 9, "heartwood": 2}},
	{"weapon:gullharvest", 7000, Bag{"iron": 24, "quill": 10, "moonsteel": 2}},
	{"back:kiteweather", 8000, Bag{"silk": 26, "quill": 11, "heartwood": 3}},
	{"weapon:coalgarden", 9000, Bag{"iron": 28, "cinder": 12, "heartwood": 4}},
	{"outfit:loomofnight", 11000, Bag{"silk": 40, "quill": 8, "tidepearl": 8, "moonsteel": 3}},
	{"weapon:thundermill", 12000, Bag{"iron": 32, "stormglass": 14, "moonsteel": 5}},
	{"back:fiverivers", 14000, Bag{"silk": 36, "tidepearl": 16, "heartwood": 6, "fallenstar": 1}},
	{"weapon:rimequill", 16000, Bag{"iron": 36, "tidepearl": 16, "moonsteel": 7, "fallenstar": 1}},
	{"back:stormcrown", 19000, Bag{"silk": 40, "stormglass": 18, "heartwood": 8, "fallenstar": 2}},
	{"weapon:walkinghill", 22000, Bag{"iron": 50, "redclay": 20, "moonsteel": 10, "fallenstar": 2}},
	{"outfit:starplate", 30000, Bag{"iron": 40, "silk": 40, "moonsteel": 12, "heartwood": 6, "fallenstar": 5}},
}

// RecipeFor finds the recipe of a piece.
func RecipeFor(id string) (Recipe, bool) {
	i := slices.IndexFunc(Recipes, func(r Recipe) bool { return r.Item == id })
	if i < 0 {
		return Recipe{}, false
	}
	return Recipes[i], true
}

// Craft makes a piece and returns its price in ryo.
func (p *Progress) Craft(i Item, owned map[string]bool, level int) (int, error) {
	r, ok := RecipeFor(i.ID)
	if !ok || !i.Craft {
		return 0, ErrRecipe
	}
	if owned[i.ID] {
		return 0, ErrMade
	}
	if level < i.ReqLevel {
		return 0, errors.New("locked: reach level " + strconv.Itoa(i.ReqLevel))
	}
	return r.Ryo, p.take(r.Mats)
}

// ---- taking apart ----

// Salvage is what a piece leaves when it is taken apart, nil for one that stays:
// what is free, what an achievement gives (it could be taken again and again), and
// anything that is not made of iron or cloth. A piece made here gives back a third
// of its materials, and so does each step of forging, but never a fallen star.
func (i Item) Salvage(step int) Bag {
	if i.Free() || !slices.Contains([]string{"weapon", "back", "outfit", "gear"}, i.Kind) || i.Price == 0 && i.Tokens == 0 && !i.Craft {
		return nil
	}
	out := Bag{}
	third := func(b Bag) {
		for id, n := range b {
			if id != "fallenstar" && n/3 > 0 {
				out[id] += n / 3
			}
		}
	}
	if r, ok := RecipeFor(i.ID); ok {
		third(r.Mats)
	} else {
		base, worth := "silk", i.Price+60*i.Tokens
		if i.Kind == "weapon" {
			base = "iron"
		}
		out[base] = min(10, 1+worth/500)
		if worth >= 1000 {
			out[ofNature(i.Soul())] = min(3, worth/1500+1)
		}
	}
	for s := 1; s <= step; s++ {
		_, b := i.ForgeCost(s)
		third(b)
	}
	return out
}

// Dismantle takes a piece apart. What the player wears is safe.
func (p *Progress) Dismantle(i Item, owned map[string]bool, worn Look) (Bag, error) {
	got := i.Salvage(p.Forged[i.ID])
	if got == nil || !owned[i.ID] {
		return nil, ErrKeep
	}
	if slices.Contains(worn.pieces(), i.ID) {
		return nil, ErrWorn
	}
	delete(p.Forged, i.ID)
	p.stow(got)
	return got, nil
}
