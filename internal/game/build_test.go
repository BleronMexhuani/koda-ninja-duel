package game

import (
	"fmt"
	"math/rand/v2"
	"testing"
)

func pair(seed uint64, moves ...string) (*Duel, *Fighter, *Fighter) {
	var ms []MoveSlot
	for _, id := range moves {
		ms = append(ms, MoveSlot{ID: id, Rank: 1})
	}
	d, _, err := NewDuel("1v1", []DuelEntry{{Name: "a", Look: DefaultLook, Moves: ms, Pouch: DefaultPouch}, {Name: "b", Look: DefaultLook, Moves: ms}}, rand.New(rand.NewPCG(seed, 1)))
	if err != nil {
		panic(err)
	}
	return d, d.Fighters[0], d.Fighters[1]
}

func TestShape(t *testing.T) {
	p := &Progress{}
	for _, bad := range []map[string]int{{"attack": 6}, {"attack": -1}, {"luck": 1}} {
		if p.Shape(5, bad) == nil {
			t.Errorf("%v is not allowed at level 5", bad)
		}
	}
	if p.Shape(20, map[string]int{"attack": AttrMost + 1}) == nil {
		t.Error("nobody can put everything into one attribute")
	}
	if err := p.Shape(5, map[string]int{"attack": 3, "agility": 2}); err != nil {
		t.Fatal(err)
	}
	b := Boons{"might": .1}.with(p.Body())
	if b["might"] < .129 || b["might"] > .131 || b["speed"] < .0099 || b["hp"] >= 0 {
		t.Errorf("a body adds to what is worn: %v", b)
	}
	sum := 0.0
	for _, n := range p.Body().ForDuel() {
		sum += n
	}
	if sum < DuelPoints-.01 || sum > DuelPoints+.01 {
		t.Errorf("a duel is fought with %d points, not %v", DuelPoints, sum)
	}
	for _, s := range Presets {
		n := 0
		for id, v := range s.Split {
			if n += v; attrOf(id) < 0 {
				t.Errorf("%s: no attribute %q", s.ID, id)
			}
		}
		if n != 10 {
			t.Errorf("%s spends %d of 10", s.ID, n)
		}
	}
}

func TestPouch(t *testing.T) {
	p := &Progress{}
	if p.Pack([]string{"riceball", "riceball"}) == nil || p.Pack([]string{"strike"}) == nil || p.Pack(PouchList) == nil {
		t.Error("a pouch holds two different things")
	}
	if err := p.Pack(nil); err != nil || len(p.Carried()) != 0 {
		t.Error("a pouch may stay empty")
	}
	d, a, b := pair(3, "strike", "guard")
	if CanUse(b, "riceball") || !CanUse(a, "riceball") {
		t.Fatal("only what was packed can be used")
	}
	a.HP = 50
	d.act(a, []*Fighter{b}, []*Fighter{b}, []*Fighter{a}, "riceball")
	if a.HP < 73 || a.HP > 75 || CanUse(a, "riceball") {
		t.Errorf("a rice ball heals once: %d health", a.HP)
	}
}

func TestHealingWearsOff(t *testing.T) {
	d, a, b := pair(4, "strike", "springrain")
	last := 1000
	for i := range 5 {
		a.HP, a.Energy, a.Cooldowns["springrain"] = 20, 100, 0
		d.act(a, []*Fighter{b}, []*Fighter{b}, []*Fighter{a}, "springrain")
		if got := a.HP - 20; got > last || i == 1 && got == last {
			t.Errorf("healing %d gave %d after %d", i, got, last)
		} else {
			last = got
		}
	}
	if last > 9 {
		t.Errorf("the fifth healing still gives %d", last)
	}
}

func TestSeenThrough(t *testing.T) {
	_, a, b := pair(5, "strike", "fireball", "windblade")
	f := Techniques["fireball"]
	fresh := power(a, b, f, 1)
	a.Last = "fireball"
	again := power(a, b, f, 1)
	a.Streak = 1
	third := power(a, b, f, 1)
	if !(fresh > again && again > third) {
		t.Errorf("%v %v %v: repeating must get weaker", fresh, again, third)
	}
	a.Last = "strike"
	if stale(a, Techniques["strike"]) != 1 {
		t.Error("what costs nothing can be repeated")
	}
}

func TestOpeningAndCrack(t *testing.T) {
	d, a, b := pair(6, "strike", "phoenix", "stonefang")
	a.Boons, b.Boons = Boons{"aim": 1}, Boons{}
	b.Status["guard"] = 1
	d.act(a, []*Fighter{b}, []*Fighter{b}, []*Fighter{a}, "strike")
	if b.Status["opening"] == 0 {
		t.Error("a block leaves an opening")
	}
	d.act(b, []*Fighter{a}, []*Fighter{a}, []*Fighter{b}, "strike")
	if b.Status["opening"] != 0 {
		t.Error("an attack uses the opening")
	}
}

// No build may decide a duel by itself: each of the five meets each other one.
func TestBuildsAreFair(t *testing.T) {
	kit := []MoveSlot{{ID: "strike"}, {ID: "guard"}, {ID: "meditate"}, {ID: "fireball"}, {ID: "windblade"}, {ID: "bolt"}, {ID: "stonefang"}, {ID: "springrain"}}
	const rounds = 1000
	for i, x := range Presets {
		won, all := 0, 0
		line := ""
		for j, y := range Presets {
			if i == j {
				continue
			}
			here := 0
			for n := range rounds {
				rng := rand.New(rand.NewPCG(uint64(n*31+i*7+j), 9))
				es := []DuelEntry{{Name: "x", Look: DefaultLook, Moves: kit, Body: body(x.Split), Pouch: DefaultPouch}, {Name: "y", Look: DefaultLook, Moves: kit, Body: body(y.Split), Pouch: DefaultPouch}}
				if n%2 == 1 {
					es[0], es[1] = es[1], es[0]
				}
				d, _, err := NewDuel("1v1", es, rng)
				if err != nil {
					t.Fatal(err)
				}
				for d.Phase != "over" {
					id, to := d.BotMove(d.Active)
					if _, err := d.Move(d.Active, id, to); err != nil {
						t.Fatal(err)
					}
				}
				if (d.Winner == "a") == (n%2 == 0) {
					here++
				}
			}
			won, all = won+here, all+rounds
			line += " " + y.ID + " " + fmt.Sprint(here*100/rounds)
			if p := here * 100 / rounds; p < 35 || p > 65 {
				t.Errorf("%s beats %s %d%% of the time", x.ID, y.ID, p)
			}
		}
		t.Logf("%-6s %d%% overall:%s", x.ID, won*100/all, line)
		if p := won * 100 / all; p < 42 || p > 60 {
			t.Errorf("%s wins %d%% with a kit made of natures", x.ID, p)
		}
	}
}

func body(s map[string]int) Body {
	return (&Progress{Attrs: s}).Body()
}
