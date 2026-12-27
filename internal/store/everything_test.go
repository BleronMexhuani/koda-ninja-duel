package store

import (
	"context"
	"fmt"
	"os"
	"testing"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

func TestEverythingInPostgres(t *testing.T) {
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
	p, err := s.CreatePlayer(ctx, fmt.Sprintf("all_%d", time.Now().UnixNano()%1e12), "x", false)
	if err != nil {
		t.Fatal(err)
	}
	want := game.Purse{Ryo: 1_000_000, Tokens: 5000, Gems: 1_000_000}
	for range 2 { // the second time changes nothing
		if err := s.Everything(ctx, p.ID, want); err != nil {
			t.Fatal(err)
		}
		if p, err = s.PlayerByID(ctx, p.ID); err != nil {
			t.Fatal(err)
		}
		if p.Ryo != want.Ryo || p.Gems != want.Gems || p.Tokens != want.Tokens || p.Level < game.TopLevel() || !p.Member {
			t.Fatalf("got %+v", p)
		}
	}
	rec, _ := s.Record(ctx, p.ID)
	owned, _ := s.Techniques(ctx, p.ID)
	items, _ := s.Items(ctx, p.ID)
	for _, x := range game.ShopTechniques() {
		if owned[x.ID].Rank != game.MaxRank || rec.NatureLock(x.Needs()) != "" || len(rec.Forms[x.ID]) != len(game.FormsOf(x.ID)) {
			t.Errorf("%s is not fully open", x.ID)
		}
	}
	for _, it := range game.Wardrobe {
		if !items[it.ID] {
			t.Errorf("%s is missing", it.ID)
		}
	}
	if rec.Grade() != game.Jonin {
		t.Errorf("grade %d", rec.Grade())
	}
}
