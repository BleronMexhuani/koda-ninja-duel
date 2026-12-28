package game

import (
	"testing"
	"time"
)

func TestSeasonsFollowTheTime(t *testing.T) {
	at := func(s string) time.Time {
		x, err := time.Parse(time.RFC3339, s)
		if err != nil {
			t.Fatal(err)
		}
		return x
	}
	if seasonOne.Weekday() != time.Monday {
		t.Error("a season begins on a Monday, like the week")
	}
	for s, want := range map[string]int{"2020-01-01T00:00:00Z": 1, "2026-12-28T00:00:00Z": 1, "2027-01-24T23:59:59Z": 1, "2027-01-25T00:00:00Z": 2,
		"2027-01-25T00:30:00+01:00": 1, "2027-12-26T12:00:00Z": 13, "2027-12-27T00:00:00Z": 14} {
		got := SeasonAt(at(s))
		if got.No != want {
			t.Errorf("%s: season %d, want %d", s, got.No, want)
		}
		if x := at(s); got.No > 1 && (x.Before(got.Start) || !x.Before(got.End)) {
			t.Errorf("%s lies outside %+v", s, got)
		}
	}
	if SeasonNo(1).Name != SeasonNo(14).Name || SeasonNo(1).Name == SeasonNo(2).Name {
		t.Error("names come round once a year")
	}
	if !SeasonNo(3).End.Equal(SeasonNo(4).Start) {
		t.Error("a gap between two seasons")
	}
}

func TestRanksAndSoftReset(t *testing.T) {
	for r, want := range map[int]int{0: 0, 1000: 0, 1039: 0, 1040: 1, 1399: 4, 1400: 5, 9999: 6} {
		if RankAt(r) != want {
			t.Errorf("rating %d is rank %d, want %d", r, RankAt(r), want)
		}
	}
	for i := 1; i < len(Ranks); i++ {
		a, b := Ranks[i-1], Ranks[i]
		if b.From <= a.From || b.Ryo <= a.Ryo || b.Tokens <= a.Tokens || b.Gems != 0 {
			t.Errorf("%s is no step up from %s", b.Name, a.Name)
		}
	}
	for _, x := range []struct{ rating, from, to, want int }{{1400, 1, 1, 1400}, {1400, 0, 1, 1400}, {1400, 1, 2, 1200}, {1400, 1, 3, 1100}, {800, 2, 3, 900}, {1000, 0, 9, 1000}, {1500, 3, 2, 1500}, {1400, 1, 1 << 30, 1000}, {601, 1, 1 << 30, 1000}} {
		if got := CarryRating(x.rating, x.from, x.to); got != x.want {
			t.Errorf("%+v: got %d", x, got)
		}
	}
}

func TestPairsAndTitles(t *testing.T) {
	last := 2.0
	for n := 1; n <= len(pairShare); n++ {
		if s := PairShare(n); s <= 0 || s >= last {
			t.Errorf("meeting %d is worth %v after %v", n, s, last)
		} else {
			last = s
		}
	}
	if PairShare(0) != 0 || PairShare(len(pairShare)+1) != 0 {
		t.Error("too many meetings still count")
	}
	if Shrink(-16, .5) != -8 || Shrink(16, .5) != 8 || Shrink(3, .1) != 0 {
		t.Error("shares")
	}
	if n := TitleName(TitleID(1, 2)); n != "Lantern of the First Snow" {
		t.Error(n)
	}
	for _, id := range []string{"", "s1:0", "s0:2", "s1:99", "s-1:2", "s1", "1:2", "s01:2", "s1:2:3", "s1:+2"} {
		if TitleName(id) != "" {
			t.Errorf("%q is a title", id)
		}
	}
}
