package api

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

type settled struct {
	mode, winner string
	ranked       bool
	seats        []store.DuelSeat
}

func testArena(t *testing.T) (*arena, chan settled) {
	t.Helper()
	out := make(chan settled, 4)
	a := newArena(func(_ context.Context, mode, winner string, ranked bool, _ int, seats []store.DuelSeat) error {
		out <- settled{mode, winner, ranked, seats}
		return nil
	}, slog.New(slog.NewTextHandler(io.Discard, nil)))
	a.turn, a.anim, a.bot, a.fill = 20*time.Millisecond, 0, time.Millisecond, time.Hour
	t.Cleanup(a.close)
	return a, out
}

func testSeat(id int64) *seat {
	return &seat{playerID: id, name: "p", look: game.DefaultLook, rating: 1000, moves: []game.MoveSlot{{ID: "strike", Rank: 1}, {ID: "guard", Rank: 1}}}
}

func (a *arena) locked(fn func()) { a.mu.Lock(); defer a.mu.Unlock(); fn() }

func wait(t *testing.T, ch chan settled) settled {
	t.Helper()
	select {
	case s := <-ch:
		return s
	case <-time.After(20 * time.Second):
		t.Fatal("duel never settled")
		return settled{}
	}
}

func TestQuickMatchPairsAndPlaysOut(t *testing.T) {
	a, out := testArena(t)
	a.turn = time.Hour // nobody times out: the players move themselves
	a.locked(func() {
		r1, err := a.quick("1v1", testSeat(1))
		if err != nil || r1.state != "lobby" {
			t.Fatalf("first player: %v", err)
		}
		if _, err := a.quick("1v1", testSeat(1)); err != errInRoom {
			t.Fatalf("same player twice: %v", err)
		}
		if other, _ := a.quick("2v2", testSeat(3)); other == r1 {
			t.Fatal("modes must not mix")
		}
		r2, err := a.quick("1v1", testSeat(2))
		if err != nil || r2 != r1 || r1.state != "play" {
			t.Fatalf("second player should start the duel: %v", err)
		}
	})
	if err := a.move(2, "strike", "a1"); err != game.ErrNotYourTurn {
		t.Fatalf("out of turn: %v", err)
	}
	var wg sync.WaitGroup // both clients hammer the server at once
	for _, id := range []int64{1, 2} {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for end := time.Now().Add(15 * time.Second); time.Now().Before(end); { // not a number of tries: on a busy machine one side can use them all up before the other gets a turn
				if a.move(id, "strike", "") == errNotIn {
					return
				}
			}
		}()
	}
	s := wait(t, out)
	wg.Wait()
	if !s.ranked || len(s.seats) != 2 {
		t.Fatalf("settled %+v", s)
	}
	if s.seats[0].Rating+s.seats[1].Rating != 0 || s.seats[0].Rating == 0 {
		t.Fatalf("ratings should mirror each other: %+v", s.seats)
	}
	for _, p := range s.seats {
		if p.Won != (p.Rating > 0) || p.Won != (p.Ryo == 140) {
			t.Fatalf("payout: %+v", p)
		}
	}
}

func TestPrivateRoomBotsAreUnranked(t *testing.T) {
	a, out := testArena(t)
	a.locked(func() {
		r, err := a.create("2v2", true, testSeat(1))
		if err != nil {
			t.Fatal(err)
		}
		if q, _ := a.quick("2v2", testSeat(9)); q == r {
			t.Fatal("quick match must not enter private rooms")
		}
		if err := a.join(r, testSeat(2)); err != nil {
			t.Fatal(err)
		}
		if err := a.start(r); err != nil {
			t.Fatal(err)
		}
		if err := a.join(r, testSeat(4)); err != errLobby {
			t.Fatalf("late join: %v", err)
		}
	})
	s := wait(t, out) // both people sleep; bots finish the fight for them
	if s.ranked {
		t.Fatal("bot duel must not be ranked")
	}
	for _, p := range s.seats {
		if p.Rating != 0 || p.Ryo > 40 {
			t.Fatalf("payout: %+v", p)
		}
	}
}

func TestLeavingForfeits(t *testing.T) {
	a, out := testArena(t)
	a.turn = time.Hour
	var r *room
	var winner *seat
	a.locked(func() {
		a.quick("1v1", testSeat(1))
		r, _ = a.quick("1v1", testSeat(2))
		winner = r.seatOf(2)
	})
	if err := a.leave(1); err != nil {
		t.Fatal(err)
	}
	s := wait(t, out)
	if s.winner != "b" || s.seats[0].Ryo != 0 || s.seats[0].Rating >= 0 || s.seats[1].Ryo != 0 || s.seats[1].Rating != 0 {
		t.Fatalf("settled %+v", s)
	}
	told := false
	for end := time.Now().Add(5 * time.Second); !told && time.Now().Before(end); time.Sleep(time.Millisecond) {
		a.locked(func() {
			var last struct{ Type string }
			if err := json.Unmarshal(winner.news[len(winner.news)-1], &last); err != nil {
				t.Fatal(err)
			}
			told = last.Type == "reward"
		})
	}
	if !told {
		t.Fatal("winner was never told")
	}
	if err := a.leave(2); err != nil {
		t.Fatal(err)
	}
	a.locked(func() {
		if len(a.rooms) != 0 || len(a.where) != 0 {
			t.Fatalf("room not cleaned up: %d rooms, %d players", len(a.rooms), len(a.where))
		}
	})
}

func TestBotsTakeTheFreeSeats(t *testing.T) {
	a, out := testArena(t)
	a.fill = 10 * time.Millisecond
	a.locked(func() {
		r, err := a.quick("2v2", testSeat(1))
		if err != nil || r.view(1).FillIn == 0 {
			t.Fatalf("a public room should say when bots come: %v", err)
		}
		if p, _ := a.create("1v1", true, testSeat(2)); p.view(2).FillIn != 0 {
			t.Fatal("a private room waits for friends")
		}
	})
	if s := wait(t, out); s.ranked || len(s.seats) != 4 || s.seats[0].PlayerID != 1 {
		t.Fatalf("settled %+v", s)
	}
	a.locked(func() {
		if r := a.where[2]; r == nil || r.state != "lobby" {
			t.Fatal("the private room should still be waiting")
		}
	})
}

func TestSeatNews(t *testing.T) {
	s := &seat{}
	if got, ok := s.since(0); !ok || got == nil {
		t.Error("a quiet room has an empty list of news, not none")
	}
	for i := range keepNews + 10 {
		s.tell("n", map[string]any{"i": i})
	}
	if got, ok := s.since(s.told - 2); !ok || len(got) != 2 || !strings.Contains(string(got[1]), fmt.Sprint(keepNews+9)) {
		t.Errorf("last two: %v %s", ok, got)
	}
	if got, ok := s.since(s.told); !ok || len(got) != 0 {
		t.Errorf("nothing new: %v %s", ok, got)
	}
	for _, n := range []int{3, s.told + 1, -1} { // forgotten, or from another room
		if _, ok := s.since(n); ok {
			t.Errorf("since %d should ask for a fresh start", n)
		}
	}
}

func TestLeavingLatePays(t *testing.T) {
	a, out := testArena(t)
	a.turn = time.Hour
	a.locked(func() {
		a.quick("1v1", testSeat(1))
		r, _ := a.quick("1v1", testSeat(2))
		r.duel.Turn = earlyTurns
	})
	if err := a.leave(1); err != nil {
		t.Fatal(err)
	}
	if s := wait(t, out); s.seats[1].Ryo != 140 || s.seats[1].Rating <= 0 || s.seats[0].Rating >= 0 {
		t.Fatalf("settled %+v", s)
	}
}

func TestSamePairStopsCounting(t *testing.T) {
	a, out := testArena(t)
	a.turn = time.Hour
	for i := 1; i <= pairLimit+1; i++ {
		a.locked(func() {
			a.quick("1v1", testSeat(1))
			r, _ := a.quick("1v1", testSeat(2))
			r.duel.Turn = earlyTurns
		})
		_ = a.leave(1)
		if s := wait(t, out); s.ranked != (i <= pairLimit) {
			t.Fatalf("duel %d ranked: %v", i, s.ranked)
		}
		_ = a.leave(2)
	}
}

func TestNobodyFightsAnEmptyChair(t *testing.T) {
	a, _ := testArena(t)
	a.locked(func() {
		old, _ := a.quick("1v1", testSeat(1))
		old.seats[0].asked = time.Now().Add(-2 * goneAfter)
		r, err := a.quick("1v1", testSeat(2))
		if err != nil || r == old || r.state != "lobby" || a.where[1] != nil {
			t.Fatalf("matched with somebody who has gone: %v %v", r.state, err)
		}
	})
}

func TestRematchAndBack(t *testing.T) {
	a, out := testArena(t)
	a.turn = time.Hour
	var r *room
	a.locked(func() {
		a.quick("1v1", testSeat(1))
		r, _ = a.quick("1v1", testSeat(2))
		r.seatOf(1).bot = true
	})
	if err := a.back(1); err != nil || r.seatOf(1).bot {
		t.Fatal("the bot kept the seat", err)
	}
	if a.again(1) == nil {
		t.Fatal("a rematch in the middle of a duel")
	}
	a.locked(func() { r.duel.Fighter("b1").HP = 1 })
	for i := 0; i < 400; i++ {
		var over bool
		var who int64
		a.locked(func() {
			over = r.state == "over"
			who = map[string]int64{"a": 1, "b": 2}[r.duel.Active[:1]]
		})
		if over {
			break
		}
		if a.move(who, "strike", "") != nil {
			_ = a.move(who, game.Focus, "")
		}
	}
	wait(t, out)
	if err := a.again(1); err != nil {
		t.Fatal(err)
	}
	a.locked(func() {
		if r.state != "over" {
			t.Fatal("one is not enough for a rematch")
		}
	})
	if err := a.again(2); err != nil {
		t.Fatal(err)
	}
	a.locked(func() {
		if r.state != "play" || r.duel.Turn != 1 || !r.private {
			t.Fatalf("no rematch: %s", r.state)
		}
	})
}
