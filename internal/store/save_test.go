package store

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

func TestSave(t *testing.T) {
	ctx, path := context.Background(), filepath.Join(t.TempDir(), "deep", "save.json")
	s, err := OpenSave(path)
	if err != nil {
		t.Fatal(err)
	}
	p, err := s.CreatePlayer(ctx, "Ronin_1", "", true)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := s.CreatePlayer(ctx, "ronin_1", "", true); !errors.Is(err, ErrUsernameTaken) {
		t.Errorf("same name twice: %v", err)
	}
	moves, _ := s.Loadout(ctx, p.ID)
	if len(moves) != len(game.StarterLoadout) || moves[0].ID != game.StarterLoadout[0] {
		t.Errorf("starting techniques: %v", moves)
	}

	// A purchase that can't be paid changes nothing.
	if err := s.BuyItem(ctx, p.ID, game.Item{ID: "outfit:gold", Price: 1 << 30}); !errors.Is(err, ErrNoFunds) {
		t.Errorf("too expensive: %v", err)
	}
	if err := s.BuyItem(ctx, p.ID, game.Item{ID: "outfit:jade", Tokens: 1 << 30}); !errors.Is(err, ErrNoTokens) {
		t.Errorf("too much jade: %v", err)
	}
	if items, _ := s.Items(ctx, p.ID); len(items) != 0 {
		t.Errorf("unpaid items were kept: %v", items)
	}
	if err := s.BuyItem(ctx, p.ID, game.Item{ID: "outfit:x", Price: 10}); err != nil {
		t.Error(err)
	}
	if err := s.BuyItem(ctx, p.ID, game.Item{ID: "outfit:x", Price: 10}); !errors.Is(err, ErrOwned) {
		t.Errorf("bought twice: %v", err)
	}
	if err := s.SetLoadout(ctx, p.ID, []string{"never-learned"}); err == nil {
		t.Error("equipped a technique nobody owns")
	}
	if now, _ := s.Loadout(ctx, p.ID); len(now) != len(moves) {
		t.Errorf("a refused loadout changed the old one: %v", now)
	}
	if err := s.SettleDuel(ctx, "1v1", "a", true, 5, []DuelSeat{{PlayerID: p.ID, Won: true, Ryo: 50, XP: 20, Rating: 12}, {Name: "Bot"}}); err != nil {
		t.Error(err)
	}
	if err := s.CreateSession(ctx, []byte("old"), p.ID, -time.Second); err != nil {
		t.Error(err)
	}
	if _, err := s.PlayerBySession(ctx, []byte("old")); !errors.Is(err, ErrNotFound) {
		t.Errorf("an old session still works: %v", err)
	}

	check := func(s *Save, rating int) {
		t.Helper()
		now, err := s.LastPlayer(ctx)
		if err != nil {
			t.Fatal(err)
		}
		if now.Rating != rating || now.DuelWins != 1 || now.Ryo != game.StartingRyo+40 || !now.Guest {
			t.Errorf("after a restart: %+v", now)
		}
	}
	if s, err = OpenSave(path); err != nil {
		t.Fatal(err)
	}
	check(s, 1012)

	// A damaged file falls back to the change before the last one.
	if err := s.SetLook(ctx, p.ID, game.DefaultLook); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, []byte(`{"players":`), 0o600); err != nil {
		t.Fatal(err)
	}
	if s, err = OpenSave(path); err != nil {
		t.Fatal(err)
	}
	check(s, 1012)
	if err := os.WriteFile(path+".bak", nil, 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err = OpenSave(path); err == nil {
		t.Error("two damaged files were taken for a new game")
	}
}
