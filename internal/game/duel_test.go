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
		out[i] = DuelEntry{Name: string(rune('A' + i)), Skin: "koda", Moves: slots}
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
	if _, err := d.Move("b1", "springrain", ""); err != nil {
		t.Fatal(err)
	}
	if d.Fighter("b1").HP != 74 {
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
	wins := map[string]int{}
	for seed := uint64(0); seed < 400; seed++ {
		mode := []string{"1v1", "2v2"}[seed%2]
		rng := rand.New(rand.NewPCG(seed, 9))
		entries := testEntries(len(DuelSides(mode)))
		for i := range entries {
			rng.Shuffle(len(all), func(x, y int) { all[x], all[y] = all[y], all[x] })
			for _, id := range all[:6] {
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
					if s.HP < 0 || s.HP > DuelHP || s.Energy < 0 || s.Energy > 100 {
						t.Fatalf("seed %d: %s out of range: %+v", seed, side, s)
					}
				}
			}
		}
		if len(d.team(d.Winner, true)) == 0 && len(d.team(otherTeam(d.Winner), true)) > 0 {
			t.Fatalf("seed %d: the fallen team won", seed)
		}
		wins[mode+d.Winner]++
	}
	t.Logf("wins by side: %v", wins)
	for _, mode := range []string{"1v1", "2v2"} {
		if w := wins[mode+"a"]; w < 70 || w > 130 { // of 200
			t.Errorf("%s: first team won %d of 200, turn order is unfair", mode, w)
		}
	}
}
