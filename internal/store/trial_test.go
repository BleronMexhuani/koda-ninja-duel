package store

import (
	"context"
	"errors"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// try ends a trial of this week with a score, however many hands press at once.
func try(t *testing.T, s *Store, p *Player, score, hands int) (settled int, last *game.TrialScore) {
	t.Helper()
	ctx, id := context.Background(), game.TrialID(game.TrialWeek(game.Clock()))
	fight, err := s.StartBattle(ctx, p.ID, func(*game.Progress) (*game.State, error) { return &game.State{MissionID: id, Turn: 9}, nil })
	if err != nil {
		t.Fatal(err)
	}
	var n atomic.Int32
	var got atomic.Pointer[game.TrialScore]
	var wg sync.WaitGroup
	for range hands {
		wg.Add(1)
		go func() {
			defer wg.Done()
			sc := &game.TrialScore{Week: game.TrialWeek(game.Clock()), Score: score, Turns: 9}
			err := s.WithBattle(ctx, p.ID, fight, func(*BattleRow, *game.Progress, bool, int) (*Settlement, error) {
				return &Settlement{Won: score >= 500, Turns: 9, Trial: sc}, nil
			})
			if err == nil {
				n.Add(1)
				got.Store(sc)
			} else if !errors.Is(err, ErrNotFound) {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	return int(n.Load()), got.Load()
}

func TestTrialPaysOnce(t *testing.T) {
	s, set := testStore(t)
	ctx, p := context.Background(), testPlayers(t, s, 1, false)[0]
	purse := func() game.Purse {
		v, err := s.PlayerByID(ctx, p.ID)
		if err != nil {
			t.Fatal(err)
		}
		return game.Purse{Ryo: v.Ryo, Tokens: v.Tokens}
	}
	from := purse()
	for i, c := range []struct {
		score, steps, best int
		first              bool
	}{{300, 2, 300, true}, {300, 0, 300, false}, {720, 2, 720, true}, {10, 0, 720, false}, {990, 1, 990, true}} {
		n, got := try(t, s, p, c.score, 6)
		if n != 1 || got.Steps != c.steps || got.Best != c.first {
			t.Errorf("try %d settled %d times: %+v", i+1, n, got)
		}
		if score, tries, _, err := s.TrialBest(ctx, p.ID); err != nil || score != c.best || tries != i+1 {
			t.Errorf("after try %d: %d in %d tries, %v", i+1, score, tries, err)
		}
	}
	_, all := game.TrialPay(game.TrialMost, 0)
	if now := purse(); now.Ryo-from.Ryo != all.Ryo || now.Tokens-from.Tokens != all.Tokens {
		t.Errorf("paid %+v, want %+v", now, all)
	}
	set(game.Clock().Add(7 * 24 * time.Hour))
	if score, tries, paid, _ := s.TrialBest(ctx, p.ID); score+tries+paid != 0 {
		t.Error("a new week begins with nothing")
	}
	if _, got := try(t, s, p, 260, 1); got.Steps != 2 {
		t.Errorf("a new week pays again: %+v", got)
	}
}

func TestTrialBoard(t *testing.T) {
	s, set := testStore(t)
	week := game.TrialWeek(game.Clock())
	if _, err := s.DB.Exec(`DELETE FROM trial_scores WHERE week BETWEEN $1 AND $1 + 1`, week); err != nil {
		t.Fatal(err)
	}
	p, guest := testPlayers(t, s, 3, false), testPlayers(t, s, 1, true)[0]
	for i, score := range []int{400, 900, 400} {
		try(t, s, p[i], score, 1)
	}
	try(t, s, guest, 1000, 1)
	v, err := s.Trial(context.Background(), p[2].ID)
	if err != nil || v.Players != 3 || len(v.Rows) != 3 || v.Last != nil || v.Rows[0].Username != p[1].Username || v.Rows[1].Username != p[0].Username || !v.Rows[2].You || v.Score != 400 {
		t.Fatalf("%+v %v", v, err)
	}
	set(game.Clock().Add(7 * 24 * time.Hour))
	if v, err = s.Trial(context.Background(), p[2].ID); err != nil || len(v.Rows) != 0 || v.Last == nil || v.Last.Username != p[1].Username {
		t.Errorf("a week later: %+v %v", v, err)
	}
}
