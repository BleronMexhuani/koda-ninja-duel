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

// bench is what the Workshop needs, so both ways of saving pass the same test.
type bench interface {
	CreatePlayer(ctx context.Context, username, hash string, guest bool) (*Player, error)
	PlayerByID(ctx context.Context, id int64) (*Player, error)
	Record(ctx context.Context, playerID int64) (*game.Progress, error)
	Items(ctx context.Context, playerID int64) (map[string]bool, error)
	SetLook(ctx context.Context, playerID int64, l game.Look) error
	Workshop(ctx context.Context, playerID int64, item string, fn Work) error
	Deal(ctx context.Context, playerID int64, reason, ref string, fn func(p *Player, rec *game.Progress, owned map[string]Owned) (Change, error)) error
}

func testWorkshop(t *testing.T, s bench) {
	ctx := context.Background()
	p, err := s.CreatePlayer(ctx, fmt.Sprintf("smith_%d", time.Now().UnixNano()%1e9), "x", false)
	if err != nil {
		t.Fatal(err)
	}
	give := func(ryo int) {
		t.Helper()
		if err := s.Deal(ctx, p.ID, "test", "", func(_ *Player, rec *game.Progress, _ map[string]Owned) (Change, error) {
			rec.Mats = game.Bag{}
			for _, m := range game.Materials {
				rec.Mats[m.ID] = 100
			}
			return Change{Get: game.Purse{Ryo: ryo}}, nil
		}); err != nil {
			t.Fatal(err)
		}
	}
	now := func() (*Player, *game.Progress, map[string]bool) {
		t.Helper()
		v, err1 := s.PlayerByID(ctx, p.ID)
		rec, err2 := s.Record(ctx, p.ID)
		items, err3 := s.Items(ctx, p.ID)
		if err := errors.Join(err1, err2, err3); err != nil {
			t.Fatal(err)
		}
		return v, rec, items
	}
	forge := func(id string, to int) error {
		it, _ := game.ItemByID(id)
		return s.Workshop(ctx, p.ID, id, func(_ *Player, rec *game.Progress, items map[string]bool) (Job, error) {
			ryo, err := rec.Forge(it, items, to)
			return Job{Act: "forge", Step: to, Ryo: ryo, Mats: rec.Mats}, err
		})
	}
	craft := func(id string) error {
		it, _ := game.ItemByID(id)
		return s.Workshop(ctx, p.ID, id, func(v *Player, rec *game.Progress, items map[string]bool) (Job, error) {
			ryo, err := rec.Craft(it, items, 99)
			return Job{Act: "craft", Ryo: ryo, Mats: rec.Mats, Add: true}, err
		})
	}
	apart := func(id string) error {
		it, _ := game.ItemByID(id)
		return s.Workshop(ctx, p.ID, id, func(v *Player, rec *game.Progress, items map[string]bool) (Job, error) {
			_, err := rec.Dismantle(it, items, v.Look)
			return Job{Act: "dismantle", Mats: rec.Mats, Drop: true}, err
		})
	}
	// at runs the same job eight times at once and counts how often it went through.
	at := func(fn func() error) int {
		var wg sync.WaitGroup
		var mu sync.Mutex
		n := 0
		for range 8 {
			wg.Add(1)
			go func() {
				defer wg.Done()
				if fn() == nil {
					mu.Lock()
					n++
					mu.Unlock()
				}
			}()
		}
		wg.Wait()
		return n
	}
	const knives = "weapon:twoshortstorms"
	it, _ := game.ItemByID(knives)
	katana, _ := game.ItemByID("weapon:katana")

	// Materials without the money: nothing changes.
	give(0)
	if err := craft(knives); !errors.Is(err, ErrNoFunds) {
		t.Fatalf("made without ryo: %v", err)
	}
	if v, rec, items := now(); v.Ryo != p.Ryo || rec.Mats["iron"] != 100 || items[knives] {
		t.Fatalf("a refused job left traces: %d ryo, %v", v.Ryo, rec.Mats)
	}
	give(100000)
	was, _, _ := now()
	cost, mats := katana.ForgeCost(1)
	if n := at(func() error { return forge("weapon:katana", 1) }); n != 1 {
		t.Errorf("the first step was forged %d times", n)
	}
	if v, rec, _ := now(); v.Ryo != was.Ryo-cost || rec.Mats["iron"] != 100-mats["iron"] || rec.Forged["weapon:katana"] != 1 {
		t.Errorf("paid %d ryo and %v left", was.Ryo-v.Ryo, rec.Mats)
	}
	r, _ := game.RecipeFor(knives)
	was, _, _ = now()
	if n := at(func() error { return craft(knives) }); n != 1 {
		t.Errorf("made %d times", n)
	}
	if v, _, items := now(); v.Ryo != was.Ryo-r.Ryo || !items[knives] {
		t.Errorf("paid %d", was.Ryo-v.Ryo)
	}
	look := game.DefaultLook
	look.Weapon = it.Part
	if err := s.SetLook(ctx, p.ID, look); err != nil {
		t.Fatal(err)
	}
	if err := apart(knives); !errors.Is(err, game.ErrWorn) {
		t.Errorf("took apart what is worn: %v", err)
	}
	if err := s.SetLook(ctx, p.ID, game.DefaultLook); err != nil {
		t.Fatal(err)
	}
	_, before, _ := now()
	if n := at(func() error { return apart(knives) }); n != 1 {
		t.Errorf("taken apart %d times", n)
	}
	if _, rec, items := now(); items[knives] || rec.Mats["iron"] != before.Mats["iron"]+it.Salvage(0)["iron"] {
		t.Errorf("left %v", rec.Mats)
	}
	if err := s.SetLook(ctx, p.ID, look); !errors.Is(err, game.ErrLook) {
		t.Errorf("wears what is gone: %v", err)
	}
	// Two windows: one puts the piece on while the other takes it apart. Never both.
	for range 10 {
		give(10000)
		if err := craft(knives); err != nil {
			t.Fatal(err)
		}
		var wg sync.WaitGroup
		wg.Add(2)
		go func() { defer wg.Done(); _ = s.SetLook(ctx, p.ID, look) }()
		go func() { defer wg.Done(); _ = apart(knives) }()
		wg.Wait()
		v, _, items := now()
		if (v.Look.Weapon == it.Part) != items[knives] {
			t.Fatalf("wears %s, owns it: %v", v.Look.Weapon, items[knives])
		}
		if items[knives] {
			if err := errors.Join(s.SetLook(ctx, p.ID, game.DefaultLook), apart(knives)); err != nil {
				t.Fatal(err)
			}
		}
	}
}

func TestWorkshopInSave(t *testing.T) {
	s, err := OpenSave(filepath.Join(t.TempDir(), "save.json"))
	if err != nil {
		t.Fatal(err)
	}
	testWorkshop(t, s)
}

func TestWorkshopInPostgres(t *testing.T) {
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
	testWorkshop(t, s)
	var log, paid int
	if err := s.DB.QueryRowContext(ctx, `SELECT (SELECT count(*) FROM workshop_log), (SELECT count(*) FROM ledger WHERE reason IN ('forge', 'craft'))`).Scan(&log, &paid); err != nil || log == 0 || paid == 0 {
		t.Errorf("%d jobs and %d payments written down, %v", log, paid, err)
	}
}
