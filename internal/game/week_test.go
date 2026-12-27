package game

import (
	"testing"
	"time"
)

func TestOneMissedDayIsForgiven(t *testing.T) {
	mon := time.Date(2026, 12, 28, 9, 0, 0, 0, time.UTC)
	if weekOf(mon) != "2026-12-28" || weekOf(mon.AddDate(0, 0, 6)) != "2026-12-28" || weekOf(mon.AddDate(0, 0, 7)) != "2027-01-04" {
		t.Fatal("weeks begin on Monday")
	}
	p := &Progress{}
	for _, x := range []struct{ day, streak int }{{0, 1}, {1, 2}, {3, 3}, {5, 1}, {7, 2}, {8, 3}, {11, 1}} {
		p.Roll(mon.AddDate(0, 0, x.day))
		if _, err := p.Claim(1, "gift", ""); err != nil || p.Streak != x.streak {
			t.Fatalf("day %d: streak %d, want %d", x.day, p.Streak, x.streak)
		}
	}
	p.Roll(mon.AddDate(0, 0, 12)) // looked in, but took nothing
	if p.Roll(mon.AddDate(0, 0, 13)); p.Streak != 0 {
		t.Fatalf("this week already forgave one, and one gift not taken is one missed day: %d", p.Streak)
	}
	if p.Back {
		t.Fatal("nobody was away")
	}
	if p.Roll(mon.AddDate(0, 0, 21)); !p.Back || p.Streak != 0 {
		t.Fatal("eight days away")
	}
	if got, err := p.Claim(1, "back", ""); err != nil || got != BackGift {
		t.Fatal(got, err)
	}
	if _, err := p.Claim(1, "back", ""); err != ErrNothing {
		t.Fatal("once")
	}
}

func TestWeeklyRewards(t *testing.T) {
	p := &Progress{}
	mon := time.Date(2026, 12, 28, 9, 0, 0, 0, time.UTC)
	for day := range 4 {
		p.Roll(mon.AddDate(0, 0, day))
		for _, g := range DailyGoals(1, p.Day) {
			p.Today[g.Stat] = g.Need
			if _, err := p.Claim(1, "daily", g.ID); err != nil {
				t.Fatal(err)
			}
		}
	}
	for _, g := range Weekly {
		if got, err := p.Claim(1, "week", g.ID); err != nil || got.Ryo != g.Ryo {
			t.Fatal(g.ID, err)
		}
		if _, err := p.Claim(1, "week", g.ID); err != ErrNothing {
			t.Fatal("twice")
		}
	}
	if p.Roll(mon.AddDate(0, 0, 7)); p.Tasks != 0 || len(p.Chests) != 0 {
		t.Fatal("a new week begins at zero")
	}
}
