package game

import (
	"math/rand/v2"
	"testing"
)

func TestTheFasterFighterActsMoreOften(t *testing.T) {
	entry := func(weapon string, p Paths) DuelEntry {
		l := DefaultLook
		l.Weapon = weapon
		return DuelEntry{Name: weapon, Look: l, Moves: []MoveSlot{{ID: "guard", Rank: 1}}, Paths: p}
	}
	d, _, err := NewDuel("1v1", []DuelEntry{entry("odachi", Paths{"earth": 10}), entry("daggers", Paths{"wind": 10})}, rand.New(rand.NewPCG(1, 2)))
	if err != nil {
		t.Fatal(err)
	}
	if d.Active != "b1" {
		t.Fatalf("%s begins, want the faster b1", d.Active)
	}
	turns, twice, last := map[string]int{}, 0, ""
	for range 60 {
		if d.Active == last {
			twice++
		}
		last = d.Active
		turns[last]++
		for _, f := range d.Fighters {
			f.HP = f.MaxHP
		}
		if _, err := d.Move(d.Active, Focus, ""); err != nil {
			t.Fatal(err)
		}
	}
	t.Logf("speeds %v and %v: %v, twice in a row %d", d.Fighters[0].Speed(), d.Fighters[1].Speed(), turns, twice)
	if turns["b1"] <= turns["a1"] || twice == 0 || turns["b1"] > 2*turns["a1"] {
		t.Fatalf("turns %v", turns)
	}
}

func TestWaitingBringsTheNextTurnSooner(t *testing.T) {
	d := newTestDuel(t, "1v1", "guard")
	before := d.Fighter("a1").Energy
	if _, err := d.Move("a1", Wait, ""); err != nil {
		t.Fatal(err)
	}
	if g := d.Fighter("a1").Gauge; g < waitKeeps+400 {
		t.Fatalf("gauge %v", g)
	}
	if d.Active != "b1" || d.Fighter("a1").Energy != before {
		t.Fatalf("active %s", d.Active)
	}
}

func TestWeaponsAreFair(t *testing.T) {
	t.Parallel()
	for w := range weaponTempo {
		rate := contest(t, 2000, func(e *DuelEntry) { e.Look.Weapon = w }, func(e *DuelEntry) { e.Look.Weapon = "katana" })
		t.Logf("%-9s against the katana: %d%%", w, rate)
		if rate < 44 || rate > 57 {
			t.Errorf("%s wins %d%% of duels", w, rate)
		}
	}
}
