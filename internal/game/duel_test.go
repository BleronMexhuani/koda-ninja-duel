package game

import (
	"math/rand/v2"
	"testing"
)

func testEntries(n int, moves ...string) []DuelEntry {
	var slots []MoveSlot
	for _, m := range moves {
		slots = append(slots, MoveSlot{ID: m, Rank: 1})
	}
	out := make([]DuelEntry, n)
	for i := range out {
		out[i] = DuelEntry{Name: string(rune('A' + i)), Look: DefaultLook, Moves: slots}
	}
	return out
}

func newTestDuel(t *testing.T, mode string, moves ...string) *Duel {
	t.Helper()
	d, ev, err := NewDuel(mode, testEntries(len(DuelSides(mode)), moves...), rand.New(rand.NewPCG(1, 2)))
	if err != nil || len(ev) != 1 || ev[0].Kind != "turnStart" {
		t.Fatalf("NewDuel: %v %+v", err, ev)
	}
	return d
}

func TestDuelTurnOrder(t *testing.T) {
	d := newTestDuel(t, "2v2", "guard")
	for i, want := range []string{"a1", "b1", "a2", "b2", "a1"} {
		if d.Active != want {
			t.Fatalf("step %d: active %s, want %s", i, d.Active, want)
		}
		if _, err := d.Move("zz", "guard", ""); err != ErrNotYourTurn {
			t.Fatalf("wrong side got %v", err)
		}
		if _, err := d.Move(want, "guard", ""); err != nil {
			t.Fatal(err)
		}
	}
	if d.Turn != 2 {
		t.Fatalf("turn %d, want 2", d.Turn)
	}
}

func TestDuelRejectsBadInput(t *testing.T) {
	d := newTestDuel(t, "2v2", "strike", "voidlotus")
	if _, err := d.Move("a1", "phoenix", "b1"); err != ErrUnknownMove {
		t.Fatalf("unowned technique: %v", err)
	}
	if _, err := d.Move("a1", "voidlotus", "b1"); err != ErrCannotUse {
		t.Fatalf("unaffordable technique: %v", err)
	}
	for _, target := range []string{"a2", "a1", "nobody"} {
		if _, err := d.Move("a1", "strike", target); err != ErrBadTarget {
			t.Fatalf("target %s: %v", target, err)
		}
	}
	d.Fighter("b1").HP = 0
	if _, err := d.Move("a1", "strike", "b1"); err != ErrBadTarget {
		t.Fatalf("fallen target: %v", err)
	}
}

func TestDuelTargeting(t *testing.T) {
	d := newTestDuel(t, "2v2", "strike", "stonefang", "springrain")
	if _, err := d.Move("a1", "strike", "b2"); err != nil {
		t.Fatal(err)
	}
	if d.Fighter("b1").HP != DuelHP || d.Fighter("b2").HP == DuelHP {
		t.Fatal("strike should hit only its target")
	}
	d.Fighter("b1").Energy = 100
	d.Fighter("b1").HP = 50
	d.Fighter("b1").Status = Status{}
	if _, err := d.Move("b1", "springrain", ""); err != nil {
		t.Fatal(err)
	}
	if d.Fighter("b1").HP != 72 {
		t.Fatalf("team heal left b1 at %d", d.Fighter("b1").HP)
	}
	d.Fighter("a2").Energy = 100
	b1, b2 := d.Fighter("b1").HP, d.Fighter("b2").HP
	if _, err := d.Move("a2", "stonefang", "b1"); err != nil {
		t.Fatal(err)
	}
	if d.Fighter("b1").HP >= b1 || d.Fighter("b2").HP >= b2 || d.Fighter("a1").HP != DuelHP {
		t.Fatal("stone fang should hit both opponents and nobody else")
	}
}

func TestDuelConcede(t *testing.T) {
	d := newTestDuel(t, "2v2", "strike")
	d.Concede("a1")
	if d.Phase != "play" || d.Active != "b1" {
		t.Fatalf("after one leaves: phase %s active %s", d.Phase, d.Active)
	}
	ev := d.Concede("a2")
	if d.Phase != "over" || d.Winner != "b" || ev[len(ev)-1].Kind != "end" {
		t.Fatalf("after both leave: phase %s winner %q", d.Phase, d.Winner)
	}
}

// Bots play many full duels with every technique; the rules must hold throughout.
func TestDuelBotsAlwaysFinish(t *testing.T) {
	var all []string
	for _, tech := range ShopTechniques() {
		all = append(all, tech.ID)
	}
	wins, rounds := map[string]int{}, map[string]int{}
	for seed := uint64(0); seed < 1200; seed++ {
		mode := []string{"1v1", "2v2"}[seed%2]
		rng := rand.New(rand.NewPCG(seed, 9))
		entries := testEntries(len(DuelSides(mode)))
		for i := range entries {
			rng.Shuffle(len(all), func(x, y int) { all[x], all[y] = all[y], all[x] })
			for _, id := range all[:MaxSlots] {
				entries[i].Moves = append(entries[i].Moves, MoveSlot{ID: id, Rank: 1 + rng.IntN(3)})
			}
		}
		d, _, err := NewDuel(mode, entries, rng)
		if err != nil {
			t.Fatal(err)
		}
		for n := 0; d.Phase == "play"; n++ {
			if n > 600 {
				t.Fatalf("seed %d: no winner after %d moves", seed, n)
			}
			id, target := d.BotMove(d.Active)
			ev, err := d.Move(d.Active, id, target)
			if err != nil {
				t.Fatalf("seed %d: bot %s on %s: %v", seed, id, target, err)
			}
			for _, e := range ev {
				for side, s := range e.Snaps {
					inRange(t, side, s.HP, DuelHP, s.Energy, s.Status)
				}
			}
		}
		if len(d.team(d.Winner, true)) == 0 && len(d.team(otherTeam(d.Winner), true)) > 0 {
			t.Fatalf("seed %d: the fallen team won", seed)
		}
		wins[mode+d.Winner]++
		rounds[mode] += d.Turn
	}
	t.Logf("wins by side: %v, average rounds: %d alone, %d in teams", wins, rounds["1v1"]/600, rounds["2v2"]/600)
	for _, mode := range []string{"1v1", "2v2"} {
		if w := wins[mode+"a"]; w < 240 || w > 360 { // of 600
			t.Errorf("%s: first team won %d of 600, turn order is unfair", mode, w)
		}
	}
}

// Every technique should pull its weight: a duel between two equal random
// loadouts must not be decided by one of them alone.
func TestTechniqueBalance(t *testing.T) {
	var all []string
	for _, x := range ShopTechniques() {
		if x.ID != "strike" {
			all = append(all, x.ID)
		}
	}
	won, played := map[string]int{}, map[string]int{}
	for seed := uint64(0); seed < 6000; seed++ {
		r := rnd(seed)
		e := testEntries(2)
		for i := range e {
			r.Shuffle(len(all), func(x, y int) { all[x], all[y] = all[y], all[x] })
			e[i].Moves = slots(1, append([]string{"strike"}, all[:6]...)...)
		}
		d, _, err := NewDuel("1v1", e, r)
		if err != nil {
			t.Fatal(err)
		}
		for d.Phase == "play" {
			id, target := d.BotMove(d.Active)
			if _, err := d.Move(d.Active, id, target); err != nil {
				t.Fatal(err)
			}
		}
		for i, side := range []string{"a", "b"} {
			for _, m := range e[i].Moves {
				played[m.ID]++
				if d.Winner == side {
					won[m.ID]++
				}
			}
		}
	}
	for _, x := range ShopTechniques() {
		if x.ID == "strike" {
			continue
		}
		rate := 100 * won[x.ID] / played[x.ID]
		t.Logf("%-13s cost %3d  %2d%%", x.ID, x.Cost, rate)
		if rate < 36 || rate > 66 {
			t.Errorf("%s wins %d%% of duels", x.ID, rate)
		}
	}
}
