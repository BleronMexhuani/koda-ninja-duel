package game

import (
	"testing"
)

// Whoever does what Hana says learns every rule before the fight is over, and wins.
func TestFirstLessonTeachesByDoing(t *testing.T) {
	m, _ := MissionByID("lesson")
	charged, guarded, won, turns := 0, 0, 0, 0
	const n = 400
	for seed := range uint64(n) {
		h := Hero{Name: "New", Level: 1, Look: DefaultLook, Pouch: DefaultPouch, Pupil: true}
		for _, id := range StarterLoadout {
			h.Moves = append(h.Moves, MoveSlot{ID: id, Rank: 1})
		}
		b, err := NewBattle(m, h, rnd(seed))
		if err != nil {
			t.Fatal(err)
		}
		did := map[string]bool{}
		for b.S.Phase != "over" && b.S.Moves < 40 {
			move := Strike
			switch {
			case b.S.Moves == 0:
			case b.S.E.Status["charging"] > 0:
				move = "guard"
				guarded++
			case CanUse(&b.S.P, lessonLent):
				move = lessonLent
			case !did[Focus]:
				move = Focus
				charged++
			}
			if b.S.Moves == 1 && move != lessonLent {
				t.Fatalf("seed %d: the borrowed technique can't be paid with %d energy", seed, b.S.P.Energy)
			}
			did[move] = true
			if err := b.PlayerMove(move); err != nil {
				t.Fatal(err)
			}
		}
		if b.S.Winner == "p" {
			won++
		}
		turns += b.S.Moves
	}
	t.Logf("charged %d, guarded %d, won %d of %d, %.1f moves", charged, guarded, won, n, float64(turns)/n)
	if charged < n*95/100 || guarded < n*95/100 || won < n*99/100 {
		t.Errorf("the lesson ends too early or is too hard: charged %d, guarded %d, won %d of %d", charged, guarded, won, n)
	}
	h := Hero{Name: "Old", Level: 1, Look: DefaultLook, Moves: []MoveSlot{{ID: Strike, Rank: 1}}}
	b, _ := NewBattle(m, h, rnd(1))
	if b.S.Lesson != 0 || len(b.S.P.Moves) != 1 || b.S.P.Energy < b.S.P.MaxEnergy {
		t.Error("the lesson of somebody who knows how to fight is an ordinary fight")
	}
}
