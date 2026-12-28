package game

import (
	"fmt"
	"slices"
	"testing"
	"time"
)

func TestTrialWeeks(t *testing.T) {
	for _, c := range []struct {
		at   time.Time
		week int
	}{{seasonOne.Add(-time.Hour), 1}, {seasonOne, 1}, {seasonOne.Add(trialWeek - time.Second), 1}, {seasonOne.Add(trialWeek), 2}, {seasonOne.Add(60 * trialWeek), 61}} {
		if n := TrialWeek(c.at); n != c.week {
			t.Errorf("%s is week %d, want %d", c.at, n, c.week)
		}
	}
	if !TrialEnd(1).Equal(seasonOne.Add(trialWeek)) || TrialWeek(TrialEnd(7)) != 8 {
		t.Error("a week ends when the next begins")
	}
	names := map[string]bool{}
	for w := 1; w <= len(Trials); w++ {
		names[TrialOf(w).Name] = true
	}
	if len(Trials) < 12 || len(names) != len(Trials) || TrialOf(len(Trials)+1).Name != TrialOf(1).Name {
		t.Errorf("%d different trials", len(names))
	}
	for _, id := range []string{"trial:", "trial:0", "trial:-1", "trial:01", "trial:1x", "trial:+1", "trial:99999999999999999999", "trial"} {
		if _, ok := MissionByID(id); ok {
			t.Errorf("%q is a fight", id)
		}
	}
	defer func() { Clock = time.Now }()
	Clock = func() time.Time { return seasonOne.Add(3 * trialWeek) }
	for id, want := range map[string]error{"trial:4": nil, "trial:3": ErrOldTrial, "trial:5": ErrOldTrial} {
		m, _ := MissionByID(id)
		if err := (&Progress{}).Enter(m, false); err != want {
			t.Errorf("%s: %v", id, err)
		}
	}
}

// Nothing a player owns may show in the opening of a trial but the clothes.
func TestTrialsAreFair(t *testing.T) {
	poor := Hero{Name: "a", Level: 2, Look: DefaultLook, Moves: slots(1, "strike"), Pouch: DefaultPouch}
	rich := Hero{Name: "a", Level: 60, Look: Look{Face: "fair", Outfit: "samurai", Iris: "storm", Gear: "oni", Back: "wings", Weapon: "scythe", Pet: "dragon", Honed: 5, Bound: 5}, Moves: slots(3, "voidlotus"),
		Paths: Paths{"fire": 40, "earth": 40}, Body: Body{}, HP: 5, Pouch: []string{"wardcharm"}, Member: true, Grade: 3}
	for w := 1; w <= len(Trials); w++ {
		tr := TrialOf(w)
		m, ok := MissionByID(TrialID(w))
		if !ok || m.Ryo+m.XP+m.Tokens+m.FirstBonus != 0 {
			t.Fatalf("%s pays by itself", tr.Name)
		}
		if len(m.Drops()) > 0 {
			t.Errorf("%s can be tried without end and leaves materials behind", tr.Name)
		}
		if l := tr.Lend(rich).Look; l.Honed != 0 || l.Bound != 0 {
			t.Errorf("%s: forged steps come along", tr.Name)
		}
		if len(tr.Kit) == 0 || len(tr.Kit) > MaxSlots || len(tr.Pouch) != PouchSize || Pets[tr.pet].Name == "" || handles[tr.weapon] == "" {
			t.Errorf("%s: kit %v, pouch %v, %s, %s", tr.Name, tr.Kit, tr.Pouch, tr.pet, tr.weapon)
		}
		for _, id := range append(slices.Clone(tr.Kit), tr.Pouch...) {
			if _, ok := Techniques[id]; !ok {
				t.Errorf("%s lends an unknown %q", tr.Name, id)
			}
		}
		a, err := NewBattle(m, tr.Lend(poor), rnd(9))
		if err != nil {
			t.Fatal(err)
		}
		b, _ := NewBattle(m, tr.Lend(rich), rnd(9))
		x, y := a.S.P, b.S.P
		if x.HP != y.HP || x.MaxHP != y.MaxHP || x.Energy != y.Energy || x.MaxEnergy != y.MaxEnergy || x.Speed() != y.Speed() || len(x.Moves) != len(y.Moves) || len(y.Boons) != 0 || fmt.Sprint(x.Paths, x.Moves, x.Pouch, x.Status) != fmt.Sprint(y.Paths, y.Moves, y.Pouch, y.Status) || a.S.E.MaxHP != b.S.E.MaxHP {
			t.Errorf("%s:\n%+v\n%+v", tr.Name, x, y)
		}
		if tr.rule != "" && (x.Status[tr.rule] < 90 || a.S.E.Status[tr.rule] < 90) || tr.twist != "" && (x.Status[tr.twist] > 0 || a.S.E.Status[tr.twist] < 90) {
			t.Errorf("%s: the law doesn't hold: %v %v", tr.Name, x.Status, a.S.E.Status)
		}
	}
}

func TestTrialScores(t *testing.T) {
	state := func(winner string, turn, hp, energy, foe int) *State {
		return &State{Turn: turn, Winner: winner, P: Fighter{HP: hp, MaxHP: 200, Energy: energy, MaxEnergy: 100}, E: Fighter{HP: foe, MaxHP: 300}}
	}
	for _, c := range []struct {
		s    *State
		want int
	}{{state("p", 5, 200, 100, 0), TrialMost}, {state("p", 16, 100, 50, 0), 750}, {state("p", 60, 1, 0, 0), 500}, {state("e", 20, 0, 0, 1), 398}, {state("e", 1, 200, 100, 300), 0}, {state("e", 9, 0, 0, 150), 200}} {
		if got := ScoreTrial(1, c.s); got.Score != c.want {
			t.Errorf("%+v is worth %d, want %d", c.s, got.Score, c.want)
		}
	}
	if n, p := TrialPay(0, 0); n != 0 || p != (Purse{}) {
		t.Error("giving up at once pays")
	}
	if n, p := TrialPay(720, 1); n != 4 || p.Ryo != 200+350+500 || p.Tokens != 8 {
		t.Errorf("%d %+v", n, p)
	}
	if n, p := TrialPay(300, 4); n != 4 || p != (Purse{}) {
		t.Errorf("a worse try takes something back: %d %+v", n, p)
	}
}

func TestTrialsCanBeWon(t *testing.T) {
	t.Parallel()
	const n = 200
	for w := 1; w <= len(Trials); w++ {
		tr := TrialOf(w)
		m, _ := MissionByID(TrialID(w))
		var scores []int
		wins, turns := 0, 0
		for seed := range n {
			s := playOut(t, m, tr.Lend(Hero{Name: "k", Look: DefaultLook}), uint64(seed+1))
			scores, turns = append(scores, ScoreTrial(w, s).Score), turns+s.Turn
			if s.Winner == "p" {
				wins++
			}
		}
		slices.Sort(scores)
		t.Logf("%-26s won %3d%%, %2d turns, scores %d to %d, half above %d, one in ten above %d", tr.Name, wins*100/n, turns/n, scores[0], scores[n-1], scores[n/2], scores[n*9/10])
		if wins*100 < 15*n || wins*100 > 92*n {
			t.Errorf("%s is won %d%% of the time", tr.Name, wins*100/n)
		}
	}
}
