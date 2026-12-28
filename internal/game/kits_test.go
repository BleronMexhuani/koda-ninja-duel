package game

import (
	"slices"
	"sync"
	"testing"
)

// The ways to put a kit together. Each may have its prey and its hunter, but
// none may beat all the others, and none may lose to all of them.
var styles = []struct {
	id    string
	picks int // techniques of its own kind among the six it chooses
	score func(Technique) float64
}{
	{"damage", 6, punch},
	{"wear", 3, causes("burn", "blackfire", "poison", "bleed", "tag")},
	{"control", 3, causes("stun", "freeze", "sleep", "seal", "confuse", "fear", "root", "blind", "dream")},
	{"defence", 3, func(t Technique) (v float64) {
		if t.Attack {
			return 0
		}
		v = float64(t.Heal)
		for _, e := range t.Effects {
			if slices.Contains([]string{"guard", "smoke", "veil", "mirror", "poised", "candle", "regen", "evasion", "thorns", "bulwark", "warded", "flow", "steady"}, e.ID) {
				v += worth[e.ID] * float64(e.Turns)
			}
		}
		return v
	}},
	{"drain", 3, func(t Technique) float64 { return .3*float64(t.Drain) + 4*float64(t.Delay) + causes("static", "wither", "chill")(t) }},
	{"balanced", 0, nil},
}

// styled is a kit of a style for a level: strike, guard, the best a random pair of
// natures offers for it, and something to fill the gaps: a strong blow, a heal.
func styled(style int, seed uint64, level int) []MoveSlot {
	r, s := rnd(seed*31+uint64(style)), styles[style]
	pair := r.Perm(5)[:2]
	p := &Progress{Natures: []string{natures[pair[0]], natures[pair[1]]}}
	var pool []Technique
	for _, t := range ShopTechniques() {
		if t.ReqLevel <= level && (t.ReqGoal == "" || level >= goalLevel[t.ReqGoal]) && t.ID != "strike" && t.ID != "guard" && p.NatureLock(t.Needs()) == "" {
			pool = append(pool, t)
		}
	}
	ids := []string{"strike", "guard"}
	take := func(n int, score func(Technique) float64) {
		v := map[string]float64{}
		for _, t := range pool { // not everybody finds the very best
			v[t.ID] = score(t) * (.6 + .4*r.Float64())
		}
		slices.SortStableFunc(pool, func(a, b Technique) int {
			switch {
			case v[a.ID] > v[b.ID]:
				return -1
			case v[a.ID] < v[b.ID]:
				return 1
			}
			return 0
		})
		for _, t := range pool {
			if n > 0 && v[t.ID] > 0 && !slices.Contains(ids, t.ID) {
				ids = append(ids, t.ID)
				n--
			}
		}
	}
	if s.score != nil {
		take(s.picks, s.score)
	} else { // one of everything
		for _, o := range styles[:5] {
			take(1, o.score)
		}
	}
	if s.id == "wear" || s.id == "control" || s.id == "drain" {
		take(1, func(t Technique) float64 { return float64(t.Heal) })
	}
	take(MaxSlots-len(ids), punch)
	return slots(1, ids...)
}

// meet plays n duels between two styles and gives the share the first one wins, in percent.
func meet(t *testing.T, x, y, n, level int) float64 {
	t.Helper()
	wins := 0
	var mu sync.Mutex
	var crew sync.WaitGroup
	const hands = 6
	for hand := range hands {
		crew.Add(1)
		go func() {
			defer crew.Done()
			won := 0
			for i := hand; i < n; i += hands {
				seed := uint64(i)
				es := []DuelEntry{{Name: "x", Look: DefaultLook, Moves: styled(x, seed, level), Pouch: DefaultPouch}, {Name: "y", Look: DefaultLook, Moves: styled(y, seed+uint64(n), level), Pouch: DefaultPouch}}
				if i%2 == 1 {
					slices.Reverse(es)
				}
				d, _, err := NewDuel("1v1", es, rnd(seed+5000))
				if err != nil {
					t.Error(err)
					return
				}
				for d.Phase == "play" {
					id, to := d.BotMove(d.Active)
					if _, err := d.Move(d.Active, id, to); err != nil {
						t.Error(err)
						return
					}
				}
				if (d.Winner == "a") == (i%2 == 0) {
					won++
				}
			}
			mu.Lock()
			wins += won
			mu.Unlock()
		}()
	}
	crew.Wait()
	return 100 * float64(wins) / float64(n)
}

func TestNoStyleRulesTheOthers(t *testing.T) {
	t.Parallel()
	for _, level := range []int{5, 10, 18, 26} {
		var table [6][6]float64
		var sum [6]float64
		for x := range styles {
			for y := x + 1; y < len(styles); y++ {
				v := meet(t, x, y, 2000, level)
				table[x][y], table[y][x] = v, 100-v
				sum[x] += v / 5
				sum[y] += (100 - v) / 5
			}
		}
		for x, s := range styles {
			t.Logf("level %2d %-8s %4.1f%%  against each: %3.0f", level, s.id, sum[x], table[x])
			if sum[x] < 45 || sum[x] > 55 {
				t.Errorf("level %d: %s wins %.1f%% of all duels", level, s.id, sum[x])
			}
		}
	}
}
