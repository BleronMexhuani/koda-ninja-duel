package store

import (
	"context"
	"os"
	"testing"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

func TestFriends(t *testing.T) {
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
	tag := time.Now().Format("150405.000")[2:]
	a, err := s.CreatePlayer(ctx, "fa"+tag, "x", false)
	if err != nil {
		t.Fatal(err)
	}
	b, err := s.CreatePlayer(ctx, "fb"+tag, "x", false)
	if err != nil {
		t.Fatal(err)
	}
	if err := s.Befriend(ctx, a.ID, "FB"+tag); err != nil {
		t.Fatal(err)
	}
	for name, want := range map[string]error{"fb" + tag: ErrAlready, a.Username: ErrSelf, "nobody" + tag: ErrNobody} {
		if err := s.Befriend(ctx, a.ID, name); err != want {
			t.Errorf("%s: %v", name, err)
		}
	}
	list, err := s.Friends(ctx, a.ID)
	if err != nil || len(list) != 1 || list[0].Username != b.Username || len(list[0].Moves) == 0 || list[0].Look.Face == "" {
		t.Fatalf("%+v %v", list, err)
	}
	for range 12 {
		if err := s.Thank(ctx, b.Username, a.Username); err != nil {
			t.Fatal(err)
		}
	}
	after, _ := s.PlayerByID(ctx, b.ID)
	if got := after.Ryo - b.Ryo; got != game.CallPayMost {
		t.Errorf("paid %d", got)
	}
	if err := s.Unfriend(ctx, a.ID, b.Username); err != nil {
		t.Fatal(err)
	}
	if list, _ = s.Friends(ctx, a.ID); len(list) != 0 {
		t.Error("still there")
	}
}
