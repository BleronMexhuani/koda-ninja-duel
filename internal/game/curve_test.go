package game

import (
	"fmt"
	"slices"
	"sync"
	"testing"
)

// trained is somebody who trains the two natures they fight with.
func trained(level int, seed uint64) Hero {
	h := hero(level, kitFor(level, seed))
	h.Paths = Paths{}
	for _, x := range h.Moves[3:5] { // the first techniques of its two natures
		h.Paths[Techniques[x.ID].Element] = float64(level) / 2
	}
	return h
}

// fights plays a mission n times and gives the share that is won in percent,
// how many turns the player had, and the health of those who won.
func fights(t *testing.T, m Mission, n int, who func(seed uint64) Hero) (rate, moves float64, left []int) {
	t.Helper()
	var mu sync.Mutex
	var crew sync.WaitGroup
	const hands = 6
	won, all := 0, 0
	for hand := range hands {
		crew.Add(1)
		go func() {
			defer crew.Done()
			for i := hand; i < n; i += hands {
				seed := uint64(i + 1)
				s := playOut(t, m, who(seed), seed)
				mu.Lock()
				if all += s.Moves; s.Winner == "p" {
					won++
					left = append(left, min(s.P.MaxHP, s.P.HP+s.P.MaxHP*2/5))
				}
				mu.Unlock()
			}
		}()
	}
	crew.Wait()
	slices.Sort(left)
	return 100 * float64(won) / float64(n), float64(all) / float64(n), left
}

// The last fight of every chapter is the one to remember.
var bosses = []string{"kuro", "daigo", "kiku", "lady_ito", "zenko", "fuyuo", "architect"}

// The story for a trained hero two levels ahead of what a mission asks, one at
// the beginning: the experience of the missions before takes a player there
// without a single repeat. It gets harder, and nowhere does it have a wall.
func TestStoryHasNoWalls(t *testing.T) {
	t.Parallel()
	for _, m := range Missions {
		low, high, level, n := 75.0, 90.0, m.ReqLevel+2, 1200
		who := func(seed uint64) Hero { return trained(level, seed) }
		switch {
		case m.ReqLevel == 1: // with nothing but what everybody starts with
			low, high, level = 95, 100, 1
			who = func(uint64) Hero { return hero(1, slots(1, StarterLoadout...)) }
		case slices.Contains(bosses, m.ID):
			low, high = 50, 65
		case m.ReqLevel >= 15:
			low, high = 60, 75
		}
		if m.ReqLevel < 9 && m.ReqLevel > 1 {
			level = m.ReqLevel + 1
		}
		rate, moves, _ := fights(t, m, n, who)
		t.Logf("%-10s level %2d: won %5.1f%%, %.1f turns", m.ID, level, rate, moves)
		if rate < low || rate > high {
			t.Errorf("%s is won %.1f%% of the time at level %d, not %.0f to %.0f", m.ID, rate, level, low, high)
		}
		if m.ReqLevel > 1 && (moves < 5.5 || moves > 12) {
			t.Errorf("%s takes %.1f turns", m.ID, moves)
		}
	}
}

// Every fight of an exam as somebody meets it who brings the wounds of the ones before.
func TestExamsCanBePassed(t *testing.T) {
	t.Parallel()
	for _, e := range Exams {
		carried, all := []int{0}, 1.0
		for i, x := range e.Trials {
			m, _ := MissionByID(fmt.Sprintf("exam:%s:%d", e.ID, i+1))
			rate, moves, left := fights(t, m, 2000, func(seed uint64) Hero {
				h := trained(e.ReqLevel+2, seed)
				h.HP = carried[int(seed*7919)%len(carried)]
				return h
			})
			carried, all = left, all*rate/100
			t.Logf("%s, %-24s won %.1f%%, %.1f turns", e.ID, x.Name, rate, moves)
			if rate < 50 || rate > 68 {
				t.Errorf("%s is won %.1f%% of the time", x.Name, rate)
			}
		}
		t.Logf("%s: about %.0f%% of all tries go through", e.ID, all*100)
	}
}
