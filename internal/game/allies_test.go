package game

import (
	"math/rand/v2"
	"testing"
	"time"
)

func TestAllyHelpsOnce(t *testing.T) {
	m, _ := MissionByID("bandit")
	b, err := NewBattle(m, Hero{Name: "k", Level: 1, Look: DefaultLook, Moves: []MoveSlot{{ID: "strike", Rank: 1}}}, rand.New(rand.NewPCG(1, 2)))
	if err != nil {
		t.Fatal(err)
	}
	if err := b.CallAlly(); err != ErrNoAlly {
		t.Fatalf("got %v", err)
	}
	for _, a := range StoryAllies(func(string) bool { return true }) {
		t.Logf("%s comes with %s (%d energy)", a.Name, a.Move, Techniques[a.Move].Cost)
		if a.Need != "" || !callable(Techniques[a.Move]) {
			t.Errorf("%s: %+v", a.ID, a)
		}
	}
	ally := StoryAllies(func(string) bool { return false })[0]
	b.S.Ally = &ally
	before, turn := b.S.E.HP, b.S.Turn
	b.Events = nil
	if err := b.CallAlly(); err != nil {
		t.Fatal(err)
	}
	if len(b.Events) != 1 || b.Events[0].Kind != "ally" || b.S.Phase != "player" || b.S.Turn != turn || b.S.E.HP > before {
		t.Fatalf("%+v", b.Events)
	}
	if err := b.CallAlly(); err != ErrCalled {
		t.Fatalf("got %v", err)
	}
	if b.Events = nil; b.PlayerMove("strike") != nil || b.Events[0].Kind != "move" {
		t.Fatal("the player's own turn is gone")
	}
}

func TestAllyCanFinish(t *testing.T) {
	m, _ := MissionByID("bandit")
	for seed := range uint64(40) {
		b, _ := NewBattle(m, Hero{Name: "k", Level: 1, Look: DefaultLook, Moves: []MoveSlot{{ID: "strike", Rank: 1}}}, rand.New(rand.NewPCG(seed, 2)))
		b.S.Ally, b.S.E.HP = &Ally{ID: "kuro", Name: "Kuro", Look: DefaultLook, Move: "fireball"}, 1
		if b.CallAlly() != nil {
			t.Fatal("no call")
		}
		if b.S.E.HP == 0 && (b.S.Phase != "over" || b.S.Winner != "p") {
			t.Fatalf("%+v", b.S)
		}
	}
}

func TestCallsPerDay(t *testing.T) {
	p, now := &Progress{}, time.Now()
	p.Roll(now)
	for range CallsPerDay {
		if p.Call() != nil {
			t.Fatal("too few")
		}
	}
	if p.Call() != ErrNoCalls {
		t.Fatal("too many")
	}
	got := 0
	for range 30 {
		got += p.Lend()
	}
	if got != CallPayMost {
		t.Fatalf("paid %d", got)
	}
	if p.Roll(now.AddDate(0, 0, 1)); p.Calls != 0 || p.Lent != 0 {
		t.Fatal("a new day begins at zero")
	}
}
