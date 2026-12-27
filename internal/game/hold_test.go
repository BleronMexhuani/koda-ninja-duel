package game

import "testing"

// Whatever is said to cost a turn has to cost a turn in a real fight, and a seal
// has to keep the big techniques away for as long as it says.
func TestHoldsReallyHold(t *testing.T) {
	for _, id := range []string{"bolt", "thunderpalm", "mountainfist", "shadowbind", "glaciertomb", "frostlance", "foxlantern", "redmoon"} {
		thrown, landed, skipped := 0, 0, 0
		for seed := range uint64(400) {
			b, err := NewBattle(Missions[4], Hero{Level: 20, Name: "x", Look: DefaultLook, Moves: slots(1, id, "strike")}, rnd(seed))
			if err != nil {
				t.Fatal(err)
			}
			p, e := &b.S.P, &b.S.E
			p.Energy, e.HP, e.MaxHP = 100, 900, 900
			delete(e.Status, "steady")
			b.Events = nil
			if err := b.PlayerMove(id); err != nil {
				t.Fatal(err)
			}
			thrown++
			hit, lost := false, false
			for _, ev := range b.Events {
				if ev.Kind == "move" && ev.Actor == "p" {
					for _, h := range ev.Hits {
						for _, x := range h.Effects {
							hit = hit || x.ID == "stun" || x.ID == "freeze" || x.ID == "sleep"
						}
					}
				}
				if ev.Actor == "e" && ev.Kind == "skip" && ev.Why != "fear" {
					lost = true
				}
				if hit && !lost && ev.Kind == "move" && ev.Actor == "e" {
					t.Fatalf("%s: held, and acted anyway", id)
				}
			}
			if hit {
				landed++
			}
			if hit && lost {
				skipped++
			}
		}
		t.Logf("%-12s holds in %3d%% of the throws, and %d of %d held lost the turn", id, landed*100/thrown, skipped, landed)
		if skipped != landed {
			t.Errorf("%s: %d were held, only %d lost the turn", id, landed, skipped)
		}
	}
}

func TestSealKeepsBigTechniquesAway(t *testing.T) {
	big, all := map[bool]int{}, map[bool]int{}
	for seed := range uint64(300) {
		for _, sealed := range []bool{false, true} {
			b := ring(t, seed, "strike")
			e := &b.S.E
			e.Moves, e.Energy = slots(1, "strike", "stonefang", "mountainfist", "phoenix", "fireball"), 100
			if sealed {
				e.Status["seal"] = 2
			}
			for range 2 {
				e.Energy = 100
				id, _ := b.think(e, []*Fighter{&b.S.P}, []*Fighter{e}, 4.5)
				if all[sealed]++; Techniques[id].Cost >= sealCost {
					big[sealed]++
				}
				b.finish(e)
			}
			if sealed && e.Status["seal"] != 0 {
				t.Fatal("a seal of two turns lasts two turns")
			}
		}
	}
	t.Logf("big techniques: free %d of %d, sealed %d of %d", big[false], all[false], big[true], all[true])
	if big[true] != 0 {
		t.Error("a sealed fighter used a big technique")
	}
}

// Somebody steady keeps the turn, but the technique isn't wasted: the turn comes later.
func TestSteadyStumbles(t *testing.T) {
	b := ring(t, 9, "glaciertomb")
	p, e := &b.S.P, &b.S.E
	e.Status["steady"], e.Gauge = 99, 500
	b.perform(p, e, "glaciertomb")
	h := b.last().Hits[0]
	if len(h.Resisted) != 1 || !h.Pushed || e.Status["freeze"] != 0 || e.Gauge != 250 {
		t.Fatalf("a steady fighter stumbles: %+v, gauge %v", h, e.Gauge)
	}
	if b.lost(e) {
		t.Fatal("and keeps its turn")
	}
}
