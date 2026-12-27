package store

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sync"
	"testing"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// keeper is what the treasury needs, so both ways of saving pass the same test.
type keeper interface {
	CreatePlayer(ctx context.Context, username, hash string, guest bool) (*Player, error)
	NameGuest(ctx context.Context, playerID int64, username, hash string) (*Player, error)
	PlayerByID(ctx context.Context, id int64) (*Player, error)
	Buy(ctx context.Context, playerID int64, t game.Technique, cost game.Purse) error
	Swap(ctx context.Context, playerID int64, x game.Swap) error
	Join(ctx context.Context, playerID int64, p game.Plan) (time.Time, error)
	Stipend(ctx context.Context, playerID int64) (game.Purse, error)
	Keep(ctx context.Context, p *Player, n int, ids []string) error
	Record(ctx context.Context, playerID int64) (*game.Progress, error)
}

func testTreasury(t *testing.T, s keeper, rich func(id int64, gems int)) {
	ctx, tag := context.Background(), fmt.Sprintf("%d", time.Now().UnixNano()%1e9)
	p, err := s.CreatePlayer(ctx, "guest_"+tag, "", true)
	if err != nil {
		t.Fatal(err)
	}
	now := func() *Player {
		v, err := s.PlayerByID(ctx, p.ID)
		if err != nil {
			t.Fatal(err)
		}
		return v
	}
	if p.Gems != 0 || p.Member {
		t.Errorf("a guest starts with %d gems, member %v", p.Gems, p.Member)
	}
	if v, err := s.NameGuest(ctx, p.ID, "named_"+tag, "x"); err != nil || v.Gems != game.WelcomeGems {
		t.Errorf("gems for a name: %+v %v", v, err)
	}

	// what can't be paid changes nothing
	bell, plan, swap := game.Techniques["lastbell"], game.Plans[0], game.Swaps[0]
	if err := s.Buy(ctx, p.ID, bell, bell.Ask(false)); !errors.Is(err, ErrNoGems) {
		t.Errorf("a technique without the gems: %v", err)
	}
	if _, err := s.Join(ctx, p.ID, plan); !errors.Is(err, ErrNoGems) {
		t.Errorf("a membership without the gems: %v", err)
	}
	if err := s.Swap(ctx, p.ID, game.Swap{ID: "x", Gems: 1 << 20, Gets: game.Purse{Ryo: 5}}); !errors.Is(err, ErrNoGems) {
		t.Errorf("a swap without the gems: %v", err)
	}
	if _, err := s.Stipend(ctx, p.ID); !errors.Is(err, ErrNotMember) {
		t.Errorf("a member's gift for everybody: %v", err)
	}
	if v := now(); v.Gems != game.WelcomeGems || v.Ryo != game.StartingRyo || v.Member {
		t.Errorf("something was taken anyway: %+v", v)
	}

	rich(p.ID, 2000)
	have := now()
	if err := s.Swap(ctx, p.ID, swap); err != nil {
		t.Fatal(err)
	}
	if v := now(); v.Gems != have.Gems-swap.Gems || v.Tokens != have.Tokens+swap.Gets.Tokens {
		t.Errorf("swap: %+v", v)
	}
	one, err := s.Join(ctx, p.ID, plan)
	if err != nil {
		t.Fatal(err)
	}
	two, err := s.Join(ctx, p.ID, plan) // time that is left is kept
	if d := two.Sub(one).Hours() / 24; err != nil || d < float64(plan.Days)-.1 || d > float64(plan.Days)+.1 {
		t.Errorf("the second month adds %.1f days, %v", d, err)
	}
	v := now()
	if !v.Member || v.Gems != have.Gems-swap.Gems-2*plan.Gems {
		t.Errorf("member %v with %d gems", v.Member, v.Gems)
	}
	if got, err := s.Stipend(ctx, p.ID); err != nil || got != game.Stipend {
		t.Errorf("gift: %v %v", got, err)
	}
	if _, err := s.Stipend(ctx, p.ID); !errors.Is(err, game.ErrNothing) {
		t.Errorf("second gift of the day: %v", err)
	}
	if w := now(); w.Gems != v.Gems+game.Stipend.Gems || w.Ryo != v.Ryo+game.Stipend.Ryo {
		t.Errorf("the gift did not arrive: %+v", w)
	}
	if err := s.Keep(ctx, v, 2, []string{"strike"}); err != nil {
		t.Error(err)
	}
	if rec, err := s.Record(ctx, p.ID); err != nil || len(rec.Sets) != 3 {
		t.Errorf("saved loadouts: %+v %v", rec, err)
	}
	if err := s.Buy(ctx, p.ID, bell, bell.Ask(false)); err != nil {
		t.Error(err)
	}
}

func TestTreasuryOnOneComputer(t *testing.T) {
	s, err := OpenSave(filepath.Join(t.TempDir(), "save.json"))
	if err != nil {
		t.Fatal(err)
	}
	testTreasury(t, s, func(id int64, gems int) {
		if err := s.with(id, func(p *savePlayer) error { p.Gems += gems; return nil }); err != nil {
			t.Fatal(err)
		}
	})
}

// TestTreasuryInPostgres needs an empty database, e.g.
// TEST_DATABASE_URL=postgres://koda:koda@localhost:5432/koda_test?sslmode=disable
func TestTreasuryInPostgres(t *testing.T) {
	url := os.Getenv("TEST_DATABASE_URL")
	if url == "" {
		t.Skip("TEST_DATABASE_URL is not set")
	}
	ctx := context.Background()
	s, err := Open(ctx, url)
	if err != nil {
		t.Fatal(err)
	}
	defer s.DB.Close()
	if err := s.Migrate(ctx); err != nil {
		t.Fatal(err)
	}
	testTreasury(t, s, func(id int64, gems int) {
		// The way gems are bought. The company reports the payment five times at once.
		o, err := s.NewOrder(ctx, id, game.Pack{ID: "test", Gems: gems, Cents: 100}, "test")
		if err != nil {
			t.Fatal(err)
		}
		if _, _, err := s.PayOrder(ctx, o.ID, "other", "x"); !errors.Is(err, ErrNotFound) {
			t.Errorf("another company paid the order: %v", err)
		}
		before, _ := s.PlayerByID(ctx, id)
		var wg sync.WaitGroup
		var mu sync.Mutex
		times := 0
		for range 5 {
			wg.Add(1)
			go func() {
				defer wg.Done()
				_, first, err := s.PayOrder(ctx, o.ID, "test", "ref-"+o.ID)
				mu.Lock()
				defer mu.Unlock()
				if err != nil {
					t.Error(err)
				}
				if first {
					times++
				}
			}()
		}
		wg.Wait()
		if after, _ := s.PlayerByID(ctx, id); times != 1 || after.Gems != before.Gems+gems {
			t.Errorf("paid out %d times, %d gems became %d", times, before.Gems, after.Gems)
		}
	})
	var off int
	if err := s.DB.QueryRowContext(ctx, `SELECT count(*) FROM players p WHERE p.gems <> (SELECT COALESCE(sum(l.gems), 0) FROM ledger l WHERE l.player_id = p.id)`).Scan(&off); err != nil || off != 0 {
		t.Errorf("%d players have gems the ledger does not know, %v", off, err)
	}
}
