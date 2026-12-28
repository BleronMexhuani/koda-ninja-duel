package game

import (
	"errors"
	"maps"
	"slices"
	"testing"
)

func TestWhatOpponentsLeaveBehind(t *testing.T) {
	all := slices.Clone(Missions)
	for _, h := range Hunts {
		m, _ := HuntFor(h.Enemy)
		all = append(all, m)
	}
	for n := 1; n <= 40; n++ {
		all = append(all, TowerFloor(n))
	}
	from := map[string]int{}
	for _, m := range all {
		d := m.Drops()
		if len(d) < 2 || d[0].Chance != 100 {
			t.Errorf("%s leaves %+v", m.ID, d)
		}
		for _, x := range d {
			from[x.ID]++
			if !slices.ContainsFunc(Materials, func(k Material) bool { return k.ID == x.ID }) || x.N < 1 || x.Chance < 1 || x.Chance > 100 || x.Within < 1 {
				t.Errorf("%s: %+v", m.ID, x)
			}
			if sure := 100 / x.Chance * 5; x.Within > sure {
				t.Errorf("%s: %s is only sure after %d wins", m.ID, x.ID, x.Within)
			}
		}
	}
	for _, m := range Materials {
		if from[m.ID] == 0 {
			t.Errorf("nobody leaves %s", m.Name)
		}
	}
	if m, _ := MissionByID("exam:chunin:0"); m.Drops() != nil {
		t.Error("an exam is no place to collect")
	}
	t.Log(from)
}

// Nobody is unlucky forever, and the numbers on the screen are the numbers used.
func TestLootIsFairAndSure(t *testing.T) {
	m, _ := HuntFor("kuro")
	p, rng := &Progress{}, rnd(5)
	const n = 20000
	hits, dry, worst := map[string]int{}, map[string]int{}, map[string]int{}
	for range n {
		got := map[string]bool{}
		for _, f := range p.Loot(m, rng) {
			got[f.ID] = true
			if !f.Sure {
				hits[f.ID]++
			}
		}
		for _, d := range m.Drops() {
			if dry[d.ID]++; got[d.ID] {
				worst[d.ID], dry[d.ID] = max(worst[d.ID], dry[d.ID]), 0
			}
		}
	}
	for _, d := range m.Drops() {
		if worst[d.ID] > d.Within {
			t.Errorf("%s took %d wins, promised within %d", d.ID, worst[d.ID], d.Within)
		}
		if rate := float64(hits[d.ID]) * 100 / n; rate < float64(d.Chance)-2 || rate > float64(d.Chance)+2 {
			t.Errorf("%s comes %.1f%% of the time, the player is told %d%%", d.ID, rate, d.Chance)
		}
	}
}

func rich() Bag {
	b := Bag{}
	for _, m := range Materials {
		b[m.ID] = 10000
	}
	return b
}

func TestForging(t *testing.T) {
	it, _ := ItemByID("weapon:katana")
	p := &Progress{}
	if _, err := p.Forge(it, nil, 1); !errors.Is(err, ErrMats) || p.Forged[it.ID] != 0 {
		t.Error("forged from nothing", err)
	}
	p.Mats = rich()
	for _, to := range []int{0, -1, 2, 6} {
		if _, err := p.Forge(it, nil, to); !errors.Is(err, ErrForged) {
			t.Errorf("step %d: %v", to, err)
		}
	}
	paid := 0
	for to := 1; to <= ForgeMost; to++ {
		ryo, err := p.Forge(it, nil, to)
		if err != nil || ryo <= 0 {
			t.Fatal(to, ryo, err)
		}
		if _, err := p.Forge(it, nil, to); !errors.Is(err, ErrForged) {
			t.Errorf("paid for step %d twice", to)
		}
		paid += ryo
	}
	if _, err := p.Forge(it, nil, ForgeMost+1); !errors.Is(err, ErrForged) {
		t.Error("forged too far")
	}
	t.Logf("a piece costs %d ryo from start to end", paid)
	for _, id := range []string{"weapon:lanterneel", "outfit:wanderer", "dye:rust"} {
		x, _ := ItemByID(id)
		if _, err := p.Forge(x, nil, 1); !errors.Is(err, ErrForge) {
			t.Errorf("forged %s: %v", id, err)
		}
	}
}

// A forged piece gives at most a few percent in missions, and nothing in a duel.
func TestForgedPiecesAndDuels(t *testing.T) {
	p := &Progress{Forged: map[string]int{"weapon:katana": 5, "back:scarf": 5}}
	look := p.Dress(DefaultLook)
	if look.Honed != 5 || look.Bound != 5 {
		t.Fatalf("%+v", look)
	}
	b, err := NewBattle(Missions[0], Hero{Name: "x", Level: 1, Look: look, Moves: slots(1, "strike")}, rnd(1))
	if err != nil {
		t.Fatal(err)
	}
	plain, _ := NewBattle(Missions[0], Hero{Name: "x", Level: 1, Look: DefaultLook, Moves: slots(1, "strike")}, rnd(1))
	for _, id := range []string{"might", "tough"} {
		if d := b.S.P.Boons[id] - plain.S.P.Boons[id]; d < .02 || d > .0251 {
			t.Errorf("%s gives %.3f", id, d)
		}
	}
	look.Honed, look.Bound = 99, 99
	if x := look.forged(Boons{}); x["might"] > .0251 || x["tough"] > .0251 {
		t.Errorf("no cap: %+v", x)
	}
	e := testEntries(2)
	e[0].Moves, e[1].Moves = slots(1, "strike", "fireball"), slots(1, "strike", "fireball")
	e[0].Look.Honed, e[0].Look.Bound = 5, 5
	d, _, err := NewDuel("1v1", e, rnd(1))
	if err != nil {
		t.Fatal(err)
	}
	e[0].Look.Honed, e[0].Look.Bound = 0, 0
	d2, _, _ := NewDuel("1v1", e, rnd(1))
	if !maps.Equal(d.Fighters[0].Boons, d2.Fighters[0].Boons) {
		t.Errorf("forging counts in a duel: %v %v", d.Fighters[0].Boons, d2.Fighters[0].Boons)
	}
	if l := (&Progress{}).Dress(look); l.Honed != 0 || l.Bound != 0 {
		t.Error("a player can claim forged steps")
	}
}

func TestRecipes(t *testing.T) {
	seen := map[string]bool{}
	for _, r := range Recipes {
		it, ok := ItemByID(r.Item)
		if !ok || !it.Craft || it.Free() || r.Ryo <= 0 || len(r.Mats) == 0 || seen[r.Item] {
			t.Errorf("%s: %+v", r.Item, it)
		}
		seen[r.Item] = true
		for id, n := range r.Mats {
			if n <= 0 || !slices.ContainsFunc(Materials, func(m Material) bool { return m.ID == id }) {
				t.Errorf("%s needs %d %s", r.Item, n, id)
			}
		}
		p := &Progress{Mats: maps.Clone(r.Mats)}
		if _, err := p.Craft(it, nil, it.ReqLevel-1); err == nil {
			t.Errorf("%s made too early", r.Item)
		}
		if _, err := p.Craft(it, map[string]bool{it.ID: true}, 99); !errors.Is(err, ErrMade) {
			t.Error(err)
		}
		if _, err := p.Craft(it, nil, it.ReqLevel); err != nil || len(p.Mats) != 0 {
			t.Errorf("%s: %v, %v left", r.Item, err, p.Mats)
		}
	}
	for _, it := range Wardrobe {
		if it.Craft != seen[it.ID] {
			t.Errorf("%s has no recipe", it.ID)
		}
	}
	katana, _ := ItemByID("weapon:katana")
	if _, err := (&Progress{Mats: rich()}).Craft(katana, nil, 99); !errors.Is(err, ErrRecipe) {
		t.Error("made something that has no recipe", err)
	}
}

func TestTakingApart(t *testing.T) {
	for _, it := range Wardrobe {
		got := it.Salvage(0)
		if (it.Free() || it.Price == 0 && it.Tokens == 0 && !it.Craft) && got != nil {
			t.Errorf("%s costs nothing and leaves %v", it.ID, got)
		}
		if got["fallenstar"] > 0 {
			t.Errorf("%s leaves a star", it.ID)
		}
	}
	it, _ := ItemByID("weapon:lanterneel")
	look, owned := DefaultLook, map[string]bool{it.ID: true}
	p := &Progress{Forged: map[string]int{it.ID: 3}}
	look.Weapon = it.Part
	if _, err := p.Dismantle(it, owned, look); !errors.Is(err, ErrWorn) {
		t.Error("took apart what is worn", err)
	}
	if _, err := p.Dismantle(it, nil, DefaultLook); !errors.Is(err, ErrKeep) {
		t.Error("took apart what nobody owns", err)
	}
	if got, err := p.Dismantle(it, owned, DefaultLook); err != nil || len(got) == 0 || !maps.Equal(got, p.Mats) || p.Forged[it.ID] != 0 {
		t.Error(got, err, p.Mats, p.Forged)
	}
	mask, _ := ItemByID("gear:fox")
	look = DefaultLook
	look.Gear = "fox_side"
	if _, err := p.Dismantle(mask, map[string]bool{mask.ID: true}, look); !errors.Is(err, ErrWorn) {
		t.Error("a mask on the side of the head is worn as well", err)
	}
}

// No way around the Workshop pays: whatever is made, forged or taken apart costs
// materials, and what a bought piece leaves never turns back into money.
func TestNoLoopPays(t *testing.T) {
	sum := func(bags ...Bag) Bag {
		out := Bag{}
		for _, b := range bags {
			for id, n := range b {
				out[id] += n
			}
		}
		return out
	}
	for _, it := range Wardrobe {
		if it.Kind != "weapon" && it.Kind != "back" && !it.Craft || it.Salvage(0) == nil {
			continue
		}
		in := Bag{}
		if r, ok := RecipeFor(it.ID); ok {
			in = r.Mats
		}
		most := ForgeMost
		if it.Kind == "outfit" {
			most = 0
		}
		for step := 0; step <= most; step++ {
			if step > 0 {
				_, b := it.ForgeCost(step)
				in = sum(in, b)
			}
			out := it.Salvage(step)
			if !it.Craft { // what the bought piece itself leaves was paid for with ryo or tokens
				for id, n := range it.Salvage(0) {
					out[id] -= n
				}
			}
			for id, n := range out {
				if n > 0 && n*3 > in[id] {
					t.Errorf("%s at step %d gives back %d of %d %s", it.ID, step, n, in[id], id)
				}
			}
		}
	}
	// And a player who presses everything in any order never has more money than before.
	r := rnd(11)
	p, owned, ryo, tokens := &Progress{Mats: Bag{"iron": 400, "silk": 400, "moonsteel": 60, "heartwood": 60, "cinder": 80, "quill": 80, "stormglass": 80, "redclay": 80, "tidepearl": 80, "fallenstar": 12}}, map[string]bool{}, 400000, 1000
	did := map[string]int{}
	for range 60000 {
		it, was, coins := Wardrobe[r.IntN(len(Wardrobe))], ryo, tokens
		if r.IntN(3) == 0 {
			it, _ = ItemByID(Recipes[r.IntN(len(Recipes))].Item)
		}
		switch r.IntN(4) {
		case 0:
			if !it.Free() && !it.Craft && !owned[it.ID] && ryo >= it.Price && tokens >= it.Tokens {
				ryo, tokens, owned[it.ID] = ryo-it.Price, tokens-it.Tokens, true
				did["buy"]++
			}
		case 1:
			if x, ok := RecipeFor(it.ID); ok && ryo >= x.Ryo {
				if cost, err := p.Craft(it, owned, 99); err == nil {
					ryo -= cost
					owned[it.ID] = true
					did["craft"]++
				}
			}
		case 2:
			if ryo >= 25000 {
				if cost, err := p.Forge(it, owned, p.Forged[it.ID]+1); err == nil {
					ryo -= cost
					did["forge"]++
				}
			}
		default:
			if _, err := p.Dismantle(it, owned, DefaultLook); err == nil {
				delete(owned, it.ID)
				did["dismantle"]++
			}
		}
		if ryo > was || tokens > coins || ryo < 0 || tokens < 0 {
			t.Fatalf("%s made money", it.ID)
		}
		for id, n := range p.Mats {
			if n < 0 {
				t.Fatalf("%d %s", n, id)
			}
		}
	}
	for _, k := range []string{"buy", "craft", "forge", "dismantle"} {
		if did[k] == 0 {
			t.Errorf("nobody tried to %s", k)
		}
	}
	t.Log(did, "ryo left", ryo)
}

// A late player has a goal for weeks, and a new one can take the first step soon.
func TestWorkshopPace(t *testing.T) {
	it, _ := ItemByID("weapon:katana")
	wins := func(level, steps int, more Bag) int {
		list := []Mission{}
		for _, m := range Missions {
			if m.ReqLevel <= level && m.Chapter > 0 {
				list = append(list, m)
			}
		}
		list = list[max(0, len(list)-8):]
		need := maps.Clone(more)
		if need == nil {
			need = Bag{}
		}
		for s := 1; s <= steps; s++ {
			_, b := it.ForgeCost(s)
			for id, n := range b {
				need[id] += n
			}
		}
		total := 0
		for seed := range uint64(20) {
			p, r := &Progress{}, rnd(seed)
			for n := 1; ; n++ {
				m := list[n%len(list)]
				if level >= 9 && n%10 < 3 { // three hunts among ten fights
					m, _ = HuntFor(Hunts[r.IntN(len(Hunts))].Enemy)
				}
				p.Loot(m, r)
				if done := func() bool {
					for id, k := range need {
						if p.Mats[id] < k {
							return false
						}
					}
					return true
				}(); done || n > 5000 {
					total += n
					break
				}
			}
		}
		return total / 20
	}
	first, whole := wins(2, 1, nil), wins(26, ForgeMost, nil)
	every, ryo := Bag{}, 0
	for _, r := range Recipes {
		ryo += r.Ryo
		for id, n := range r.Mats {
			every[id] += n
		}
	}
	all := wins(26, 0, every)
	t.Logf("first step after %d wins, a weapon to the end after %d, every recipe after %d wins and %d ryo", first, whole, all, ryo)
	if first > 8 {
		t.Errorf("a new player waits %d wins for the first step", first)
	}
	if whole < 30 || whole > 150 {
		t.Errorf("a weapon takes %d wins", whole)
	}
}
