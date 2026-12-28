package game

import (
	"math/rand/v2"
	"slices"
	"testing"
	"time"
)

func TestAwakeningsAreGreaterNotDifferent(t *testing.T) {
	if len(Awakenings) != 8 {
		t.Fatalf("%d awakenings: they are meant to be few", len(Awakenings))
	}
	for _, a := range Awakenings {
		was, is := Techniques[a.Of], a.To
		if was.ID == "" || !was.Shop || is.ID != was.ID || is.Name == was.Name || a.Text == "" || is.Desc == was.Desc {
			t.Errorf("%s: %+v", a.Of, is)
		}
		if is.Hits != was.Hits+1 && !(a.Of == "windblade" && is.Hits == 3) {
			t.Errorf("%s: %d hits became %d, but the last scene needs a blow of its own", a.Of, was.Hits, is.Hits)
		}
		now, then := float64((is.Lo+is.Hi)*is.Hits), float64((was.Lo+was.Hi)*was.Hits)
		if now < then*1.05 || now > then*1.35 {
			t.Errorf("%s: damage %.0f became %.0f", a.Of, then, now)
		}
		if is.Cost != was.Cost || is.Cooldown != was.Cooldown || a.Tokens < 20 || a.ReqLevel < was.ReqLevel {
			t.Errorf("%s: cost, rest, tokens or level", a.Of)
		}
		for _, f := range FormsOf(a.Of) {
			if In(a.Of, f, true).Name != is.Name {
				t.Errorf("%s forgets its form %s", a.Of, f)
			}
		}
	}
	if In("strike", "", true).Name != Techniques["strike"].Name {
		t.Error("a technique that can't grow has to stay as it is")
	}
}

// An awakened technique should be felt, and still not decide a duel.
func TestAwakeningsAreFair(t *testing.T) {
	t.Parallel()
	for _, a := range Awakenings {
		first := func(awake bool) func(*DuelEntry) {
			return func(e *DuelEntry) {
				for i, m := range e.Moves {
					if m.ID == a.Of {
						e.Moves[i].Awake = awake
						return
					}
				}
				e.Moves[1] = MoveSlot{ID: a.Of, Rank: 1, Awake: awake}
			}
		}
		rate := contest(t, 5000, first(true), first(false))
		t.Logf("%-10s %d%%", a.Of, rate)
		if rate < 48 || rate > 60 {
			t.Errorf("an awakened %s wins %d%% of duels against the old one", a.Of, rate)
		}
	}
}

func TestAwaken(t *testing.T) {
	p := &Progress{}
	p.Roll(time.Now())
	if p.Awaken("strike", 3) != ErrAwaken || p.Awaken("fireball", 1) != ErrAwakenRank || p.Awaken("fireball", 2) != nil || p.Awaken("fireball", 2) != ErrAwakenDone {
		t.Fatal("awakening doesn't follow its rules")
	}
	kit := p.Kit([]MoveSlot{{ID: "fireball", Rank: 2}, {ID: "strike", Rank: 1}})
	f := Fighter{Moves: kit}
	if m, _, _ := f.move("fireball"); m.Name != "White Fireball" || kit[1].Awake {
		t.Fatalf("%+v %+v", m, kit)
	}
	p.Natures = []string{"fire", "wind"}
	a, err := p.Attune([]string{"wind", "water"}, map[string]int{"fireball": 2})
	if err != nil || a.Back.Tokens != 25 || p.Awake["fireball"] {
		t.Fatalf("giving fire up has to give the tokens back: %+v %v", a, err)
	}
}

func TestGenjutsuAreDear(t *testing.T) {
	n := 0
	for _, x := range ShopTechniques() {
		if x.School != "illusion" {
			if x.Or() != (Purse{}) {
				t.Errorf("%s has two prices", x.ID)
			}
			continue
		}
		n++
		for _, member := range []bool{false, true} {
			if ask := x.Ask(member); ask.Ryo < 4500 || ask.Tokens+ask.Gems != 0 {
				t.Errorf("%s costs %+v", x.ID, ask)
			}
		}
		if or := x.Or(); or.Gems < 100 || or.Ryo+or.Tokens != 0 {
			t.Errorf("%s or %+v", x.ID, or)
		}
	}
	if n < 15 {
		t.Errorf("only %d genjutsu", n)
	}
}

func TestStolenHour(t *testing.T) {
	c := &core{rng: rand.New(rand.NewPCG(1, 2))}
	a := &Fighter{Side: "p", HP: 100, MaxHP: 100, Power: 1}
	d := &Fighter{Side: "e", HP: 100, MaxHP: 100, Power: 1, Moves: slots(1, "strike", "blacksun", "phoenix", "emberheart")}
	a.ready()
	d.ready()
	d.Cooldowns["emberheart"] = 1
	hits, _ := c.strikeAt(a, d, nil, Techniques["stolenhour"], 1)
	if d.Cooldowns["emberheart"] != 3 || d.Cooldowns["phoenix"] != 3 || d.Cooldowns["blacksun"] != 0 || d.Cooldowns["strike"] != 0 || len(hits[0].Delayed) != 2 || !slices.Contains(hits[0].Delayed, "phoenix") {
		t.Fatalf("%v %+v", d.Cooldowns, hits)
	}
}
