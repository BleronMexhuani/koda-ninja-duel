package store

import (
	"context"
	"errors"
	"fmt"
	"math/rand/v2"
	"os"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// testStore opens the test database and stops the clock in the middle of a
// season no other test has used.
func testStore(t *testing.T) (s *Store, set func(time.Time)) {
	t.Helper()
	url := os.Getenv("TEST_DATABASE_URL")
	if url == "" {
		t.Skip("TEST_DATABASE_URL is not set")
	}
	s, err := Open(context.Background(), url)
	if err != nil {
		t.Fatal(err)
	}
	if err := s.Migrate(context.Background()); err != nil {
		t.Fatal(err)
	}
	set = func(x time.Time) { game.Clock = func() time.Time { return x } }
	n := 100 + rand.IntN(2800)
	if _, err := s.DB.Exec(`DELETE FROM season_records WHERE season BETWEEN $1 AND $1 + 3`, n); err != nil {
		t.Fatal(err)
	}
	set(game.SeasonNo(n).Start.Add(50 * time.Hour))
	t.Cleanup(func() { game.Clock = time.Now; s.DB.Close() })
	return s, set
}

func testPlayers(t *testing.T, s *Store, n int, guest bool) []*Player {
	t.Helper()
	tag, out := fmt.Sprintf("%08x", rand.Uint32()), []*Player{}
	for i := range n {
		p, err := s.CreatePlayer(context.Background(), fmt.Sprintf("s%d_%s", i, tag), "x", guest)
		if err != nil {
			t.Fatal(err)
		}
		out = append(out, p)
	}
	return out
}

func ranked(t *testing.T, s *Store, win, lose *Player, change int) []DuelSeat {
	t.Helper()
	seats := []DuelSeat{{PlayerID: win.ID, Name: win.Username, Side: "a1", Won: true, Rating: change, Ryo: 140, Counts: true, Did: game.Counters{}}, {PlayerID: lose.ID, Name: lose.Username, Side: "b1", Rating: -change, Counts: true, Did: game.Counters{}}}
	if err := s.SettleDuel(context.Background(), "1v1", "a", true, 9, seats); err != nil {
		t.Fatal(err)
	}
	return seats
}

func ratingOf(t *testing.T, s *Store, p *Player) int {
	t.Helper()
	v, err := s.PlayerByID(context.Background(), p.ID)
	if err != nil {
		t.Fatal(err)
	}
	return v.Rating
}

func TestMeetingsShrink(t *testing.T) {
	s, set := testStore(t)
	p := testPlayers(t, s, 3, false)
	for i, want := range []int{16, 12, 8, 4, 2, 0, 0} {
		if got := ranked(t, s, p[0], p[1], 16); got[0].Rating != want || got[1].Rating != -want {
			t.Errorf("meeting %d moved the rating by %d and %d, want %d", i+1, got[0].Rating, got[1].Rating, want)
		}
	}
	if got := ranked(t, s, p[1], p[0], 16); got[0].Rating != 0 {
		t.Error("the other way round it is the same pair")
	}
	if got := ranked(t, s, p[0], p[2], 16); got[0].Rating != 16 {
		t.Error("somebody else counts in full")
	}
	if n := ratingOf(t, s, p[0]); n != 1058 {
		t.Errorf("rating %d", n)
	}
	v, err := s.Season(context.Background(), p[0].ID)
	if err != nil || v.Duels != 6 || v.Wins != 6 || v.Peak != 1058 {
		t.Errorf("%+v %v", v, err)
	}
	set(game.Clock().Add(24 * time.Hour))
	if got := ranked(t, s, p[0], p[1], 16); got[0].Rating != 16 || got[0].Rank != "" {
		t.Errorf("a new day: %+v", got[0])
	}
}

func TestTwoTeamsShareTheirMeetings(t *testing.T) {
	s, _ := testStore(t)
	p := testPlayers(t, s, 4, false)
	ranked(t, s, p[0], p[1], 16)
	seats := []DuelSeat{}
	for i, side := range []string{"a1", "b1", "a2", "b2"} {
		seats = append(seats, DuelSeat{PlayerID: p[i].ID, Side: side, Won: side[:1] == "a", Rating: 16 - 32*(i%2), Counts: true, Did: game.Counters{}})
	}
	if err := s.SettleDuel(context.Background(), "2v2", "a", true, 9, seats); err != nil {
		t.Fatal(err)
	}
	for _, x := range seats { // one pair of them has met before
		if x.Rating != 12 && x.Rating != -12 {
			t.Errorf("%+v", x)
		}
	}
}

func TestManyDuelsAtOnce(t *testing.T) {
	s, _ := testStore(t)
	p := testPlayers(t, s, 2, false)
	var wg sync.WaitGroup
	for i := range 12 {
		wg.Add(1)
		go func() { // half of them name the seats the other way round
			defer wg.Done()
			a, b := p[i%2], p[1-i%2]
			seats := []DuelSeat{{PlayerID: a.ID, Side: "a1", Won: a == p[0], Rating: 16, Counts: true, Did: game.Counters{}}, {PlayerID: b.ID, Side: "b1", Won: b == p[0], Rating: 16, Counts: true, Did: game.Counters{}}}
			seats[i%2].Rating, seats[1-i%2].Rating = 16, -16
			if err := s.SettleDuel(context.Background(), "1v1", "a", true, 9, seats); err != nil {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	if a, b := ratingOf(t, s, p[0]), ratingOf(t, s, p[1]); a != 1042 || b != 958 {
		t.Errorf("ratings %d and %d", a, b)
	}
}

func TestSeasonEnds(t *testing.T) {
	s, set := testStore(t)
	ctx, at := context.Background(), game.SeasonAt(game.Clock())
	p := testPlayers(t, s, 8, false)
	hero, idle := p[0], p[7]
	for _, foe := range p[1:7] {
		ranked(t, s, hero, foe, 32)
	}
	if n := ratingOf(t, s, hero); n != 1192 || ratingOf(t, s, idle) != 1000 {
		t.Fatalf("rating %d", n)
	}
	if yes, _ := s.SeasonWaiting(ctx, hero.ID); yes {
		t.Error("the season is still running")
	}
	if _, _, err := s.ClaimSeason(ctx, hero.ID, at.No); !errors.Is(err, game.ErrNothing) {
		t.Errorf("claimed too early: %v", err)
	}
	set(at.End)
	if n := ratingOf(t, s, hero); n != 1096 {
		t.Errorf("after the reset: %d", n)
	}
	v, err := s.Season(ctx, hero.ID)
	if err != nil || v.Season.No != at.No+1 || len(v.Rows) != 0 || v.Duels != 0 || len(v.Past) != 1 || v.Past[0].Place != 1 || v.Past[0].Reward.Name != "Heron" {
		t.Fatalf("%+v %v", v, err)
	}
	for _, x := range []*Player{p[1], idle} { // too few duels, and none
		if yes, _ := s.SeasonWaiting(ctx, x.ID); yes {
			t.Errorf("%s gets a reward", x.Username)
		}
		if _, _, err := s.ClaimSeason(ctx, x.ID, at.No); !errors.Is(err, game.ErrNothing) {
			t.Error(err)
		}
	}
	if err := s.SetTitle(ctx, hero.ID, game.TitleID(at.No, 3)); !errors.Is(err, game.ErrTitle) {
		t.Errorf("a title before it was collected: %v", err)
	}

	before, _ := s.PlayerByID(ctx, hero.ID)
	var paid atomic.Int32
	var wg sync.WaitGroup
	for range 10 { // ten tabs at once
		wg.Add(1)
		go func() {
			defer wg.Done()
			switch got, title, err := s.ClaimSeason(ctx, hero.ID, at.No); {
			case err == nil:
				paid.Add(1)
				if got != game.Ranks[3].Purse || title != "Heron of the "+at.Name {
					t.Errorf("%+v %q", got, title)
				}
			case !errors.Is(err, game.ErrNothing):
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	after, _ := s.PlayerByID(ctx, hero.ID)
	if paid.Load() != 1 || after.Ryo-before.Ryo != game.Ranks[3].Ryo || after.Tokens-before.Tokens != game.Ranks[3].Tokens || after.Title != "Heron of the "+at.Name {
		t.Errorf("paid %d times: %+v", paid.Load(), after)
	}
	var lines int
	_ = s.DB.QueryRow(`SELECT count(*) FROM ledger WHERE player_id = $1 AND reason = 'season reward'`, hero.ID).Scan(&lines)
	if lines != 1 {
		t.Errorf("%d lines in the ledger", lines)
	}

	if err := s.SetTitle(ctx, hero.ID, ""); err != nil {
		t.Error(err)
	}
	for _, id := range []string{game.TitleID(at.No, 4), game.TitleID(at.No, 2), game.TitleID(at.No+1, 3), "x"} {
		if err := s.SetTitle(ctx, hero.ID, id); !errors.Is(err, game.ErrTitle) {
			t.Errorf("%s: %v", id, err)
		}
	}
	if err := s.SetTitle(ctx, hero.ID, game.TitleID(at.No, 3)); err != nil {
		t.Error(err)
	}
	if v, _ := s.Season(ctx, hero.ID); len(v.Past) != 0 || len(v.Titles) != 1 || v.Title != v.Titles[0].ID {
		t.Errorf("%+v", v)
	}
	set(at.End.Add(30 * 24 * time.Hour)) // a duel after a season away starts from the rating that was carried twice
	ranked(t, s, hero, p[1], 10)
	if n := ratingOf(t, s, hero); n != 1058 {
		t.Errorf("rating %d", n)
	}
}

func TestLadder(t *testing.T) {
	s, _ := testStore(t)
	ctx := context.Background()
	p, guest := testPlayers(t, s, 30, false), testPlayers(t, s, 1, true)[0]
	ranked(t, s, guest, p[29], 32)
	for i := range 29 { // the first is the best
		ranked(t, s, p[i], p[(i+1+i%3)%29], 0)
	}
	for i := range 29 {
		if _, err := s.DB.Exec(`UPDATE season_records SET rating = $2 WHERE player_id = $1`, p[i].ID, 1500-10*i); err != nil {
			t.Fatal(err)
		}
	}
	at := func(v *SeasonView) (out []int) {
		for _, r := range v.Rows {
			out = append(out, r.Place)
		}
		return out
	}
	for i, want := range map[int]string{0: "[1 2 3 4 5 6 7 8 9 10]", 9: "[1 2 3 4 5 6 7 8 9 10 11 12 13]", 19: "[1 2 3 4 5 6 7 8 9 10 17 18 19 20 21 22 23]", 28: "[1 2 3 4 5 6 7 8 9 10 26 27 28 29 30]"} {
		v, err := s.Season(ctx, p[i].ID)
		if err != nil || fmt.Sprint(at(v)) != want || v.Players != 30 {
			t.Errorf("from place %d: %v of %d, %v", i+1, at(v), v.Players, err)
		}
		you := 0
		for _, r := range v.Rows {
			if r.You {
				you++
				if r.Place != i+1 || r.Username != p[i].Username {
					t.Errorf("%+v", r)
				}
			}
		}
		if you != 1 {
			t.Errorf("place %d is shown %d times", i+1, you)
		}
	}
	if v, err := s.Season(ctx, guest.ID); err != nil || len(v.Rows) != 10 || v.Duels != 1 {
		t.Errorf("a guest looks on: %+v %v", v, err)
	}
}

func TestForfeitsDontCount(t *testing.T) {
	s, _ := testStore(t)
	p := testPlayers(t, s, 2, false)
	seats := []DuelSeat{{PlayerID: p[0].ID, Side: "a1", Won: true, Did: game.Counters{}}, {PlayerID: p[1].ID, Side: "b1", Rating: -16, Did: game.Counters{}}}
	if err := s.SettleDuel(context.Background(), "1v1", "a", true, 2, seats); err != nil {
		t.Fatal(err)
	}
	for i, want := range []int{1000, 984} {
		v, err := s.Season(context.Background(), p[i].ID)
		if n := ratingOf(t, s, p[i]); err != nil || n != want || v.Duels != 0 || v.Peak != 0 || len(v.Rows) != 0 {
			t.Errorf("%d: rating %d, %+v %v", i, n, v, err)
		}
	}
}
