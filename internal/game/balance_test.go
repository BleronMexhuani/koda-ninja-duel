package game

import (
	"slices"
	"sync"
	"sync/atomic"
	"testing"
)

// Things that have to stay true whatever numbers change: no simple habit beats
// a fighter who thinks, going first is no gift, every build and every thing in
// the pouch is worth taking, and the story gets harder without walls.

// habit is a simple way to play.
type habit func(d *Duel, a *Fighter) string

func thinker(d *Duel, a *Fighter) string { id, _ := d.BotMove(a.Side); return id }

// dearest is the usable technique with the highest score, or a deep breath.
func dearest(a *Fighter, score func(Technique) float64) string {
	best, id := 0.0, Focus
	for _, m := range a.Moves {
		t, _, _ := a.move(m.ID)
		if v := score(t); v > best && CanUse(a, m.ID) {
			best, id = v, m.ID
		}
	}
	return id
}

func punch(t Technique) float64 { return float64(t.Lo+t.Hi) / 2 * float64(t.Hits) }

// causes is what the conditions of a technique are worth, of those on the list.
func causes(ids ...string) func(Technique) float64 {
	return func(t Technique) (v float64) {
		for _, e := range t.Effects {
			if !e.Self && slices.Contains(ids, e.ID) {
				w := worth[e.ID] * float64(e.Turns)
				if e.Chance > 0 {
					w *= e.Chance
				}
				v += w
			}
		}
		return v
	}
}

// orHit uses the strongest blow when a habit has nothing to do and energy to spare.
func orHit(a *Fighter, id string) string {
	if id == Focus && a.Energy > 60 {
		return dearest(a, punch)
	}
	return id
}

var habits = map[string]habit{
	"at random": func(d *Duel, a *Fighter) string {
		ids := []string{Focus}
		for _, m := range a.Moves {
			if CanUse(a, m.ID) {
				ids = append(ids, m.ID)
			}
		}
		return ids[d.rng.IntN(len(ids))]
	},
	"always the strongest": func(d *Duel, a *Fighter) string { return dearest(a, punch) },
	"always hold": func(d *Duel, a *Fighter) string {
		return orHit(a, dearest(a, causes("stun", "freeze", "sleep", "seal", "confuse", "fear", "root", "blind")))
	},
	"always wear down": func(d *Duel, a *Fighter) string {
		return orHit(a, dearest(a, causes("burn", "blackfire", "poison", "bleed", "tag", "static")))
	},
	"always heal": func(d *Duel, a *Fighter) string {
		if a.HP*10 < a.MaxHP*9 {
			if id := dearest(a, func(t Technique) float64 { return float64(t.Heal) }); id != Focus {
				return id
			}
		}
		return dearest(a, punch)
	},
	"guard and strike back": func(d *Duel, a *Fighter) string {
		if a.Status["opening"] > 0 || a.Energy >= 90 {
			return dearest(a, punch)
		}
		return "guard"
	},
	"only guard": func(d *Duel, a *Fighter) string { return "guard" },
}

// goalLevel is about when a goal that opens a technique is within reach.
var goalLevel = map[string]int{"tower5": 6, "hunter": 8, "chunin": 10, "tower15": 12, "crowhunter": 12, "jonin": 20}

// lawful is a kit for a level: strike, guard and six techniques two natures allow.
func lawful(seed uint64, level int) []MoveSlot {
	r := rnd(seed)
	pair := r.Perm(5)[:2]
	p := &Progress{Natures: []string{natures[pair[0]], natures[pair[1]]}}
	var pool []string
	for _, t := range ShopTechniques() {
		if t.ReqLevel <= level && (t.ReqGoal == "" || level >= goalLevel[t.ReqGoal]) && t.ID != "strike" && t.ID != "guard" && p.NatureLock(t.Needs()) == "" {
			pool = append(pool, t.ID)
		}
	}
	r.Shuffle(len(pool), func(i, j int) { pool[i], pool[j] = pool[j], pool[i] })
	return slots(1, append([]string{"strike", "guard"}, pool[:min(len(pool), MaxSlots-2)]...)...)
}

// series plays n duels with equal kits and gives the share the first entry and
// the one who began have won, in percent. The entries take turns on the left.
func series(t *testing.T, n, level int, one, two func(*DuelEntry), x, y habit) (rate, first float64) {
	t.Helper()
	var wins, begun atomic.Int64
	var crew sync.WaitGroup
	const hands = 4
	for hand := range hands {
		crew.Add(1)
		go func() {
			defer crew.Done()
			for i := hand; i < n; i += hands {
				seed := uint64(i)
				kit := lawful(seed/2, level)
				es := []DuelEntry{{Name: "x", Look: DefaultLook, Moves: kit, Pouch: DefaultPouch}, {Name: "y", Look: DefaultLook, Moves: kit, Pouch: DefaultPouch}}
				plays := []habit{x, y}
				if one != nil {
					one(&es[0])
				}
				if two != nil {
					two(&es[1])
				}
				if i%2 == 1 {
					slices.Reverse(es)
					slices.Reverse(plays)
				}
				d, _, err := NewDuel("1v1", es, rnd(seed+1000))
				if err != nil {
					t.Error(err)
					return
				}
				began := d.Active
				for d.Phase == "play" {
					a := d.Fighter(d.Active)
					play := plays[0]
					if a.Side == "b1" {
						play = plays[1]
					}
					if _, err := d.Move(a.Side, play(d, a), ""); err != nil {
						t.Error(err)
						return
					}
				}
				if (d.Winner == "a") == (i%2 == 0) {
					wins.Add(1)
				}
				if d.Winner == began[:1] {
					begun.Add(1)
				}
			}
		}()
	}
	crew.Wait()
	return 100 * float64(wins.Load()) / float64(n), 100 * float64(begun.Load()) / float64(n)
}

func TestNoHabitBeatsAThinker(t *testing.T) {
	t.Parallel()
	for name, play := range habits {
		for _, level := range []int{3, 26} {
			rate, _ := series(t, 1000, level, nil, nil, play, thinker)
			t.Logf("level %2d, %-22s wins %4.1f%%", level, name, rate)
			if rate > 36 {
				t.Errorf("%s wins %.1f%% against a fighter who thinks", name, rate)
			}
		}
	}
}

// Whoever does not begin stands behind Guard and Bulwark until their own first
// turn. 10000 duels a level: chance alone moves a result by half a point.
func TestGoingFirstIsNoGift(t *testing.T) {
	t.Parallel()
	gale := func(e *DuelEntry) { e.Body = body(Presets[0].Split) }
	for level := 1; level <= 26; level++ {
		if level > 12 && level != 20 && level != 26 { // nothing new to learn in between
			continue
		}
		_, first := series(t, 10000, level, nil, nil, thinker, thinker)
		quick, _ := series(t, 3000, level, gale, nil, thinker, thinker) // it always begins
		t.Logf("level %2d: whoever begins wins %.1f%%, a fast build against the middle path %.1f%%", level, first, quick)
		if first < 46 || first > 53 {
			t.Errorf("level %d: whoever begins wins %.1f%%", level, first)
		}
		if quick < 44 || quick > 55 {
			t.Errorf("level %d: a fast build wins %.1f%%", level, quick)
		}
	}
}

func TestReadyStance(t *testing.T) {
	d := newTestDuel(t, "2v2", "fireball", "strike")
	for _, f := range d.Fighters {
		if ready := f.Status["guard"] == 1 && f.Status["bulwark"] == 1; ready == (f.Side == d.Active) {
			t.Fatalf("%s begins with %v, %s is first", f.Side, f.Status, d.Active)
		}
	}
	if _, err := d.Move("a1", "fireball", "b1"); err != nil {
		t.Fatal(err)
	}
	if b := d.Fighter("b1"); b.Status["burn"] != 0 || b.Status["guard"] != 0 || b.MaxHP-b.HP > 10 {
		t.Fatalf("the first blow lands on somebody who is ready: %d of %d health, %v", b.HP, b.MaxHP, b.Status)
	}
	if _, err := d.Move("b1", "strike", "a1"); err != nil {
		t.Fatal(err)
	}
	if b := d.Fighter("b1"); b.Status["bulwark"] != 0 {
		t.Fatalf("it is over after the first turn: %v", b.Status)
	}
}

// Each usual build against the four others, and each attribute alone against the middle path.
func TestBuildsAreFairAtEveryLevel(t *testing.T) {
	t.Parallel()
	wear := func(b Body) func(*DuelEntry) { return func(e *DuelEntry) { e.Body = b } }
	for _, level := range []int{5, 15, 26} {
		sum := map[string]float64{}
		for i, x := range Presets {
			for _, y := range Presets[i+1:] {
				rate, _ := series(t, 1200, level, wear(body(x.Split)), wear(body(y.Split)), thinker, thinker)
				sum[x.ID] += rate / float64(len(Presets)-1)
				sum[y.ID] += (100 - rate) / float64(len(Presets)-1)
			}
		}
		for _, x := range Presets {
			t.Logf("level %2d %-6s %.1f%%", level, x.ID, sum[x.ID])
			if sum[x.ID] < 45 || sum[x.ID] > 55 {
				t.Errorf("level %d: %s wins %.1f%% of all duels", level, x.ID, sum[x.ID])
			}
		}
	}
	for _, a := range AttrList {
		rate, _ := series(t, 3000, 26, wear(Body{a.ID: 10}), nil, thinker, thinker)
		t.Logf("all in %-9s %.1f%%", a.ID, rate)
		if rate < 42 || rate > 58 {
			t.Errorf("everything in %s wins %.1f%% against the middle path", a.ID, rate)
		}
	}
}

// Everything in the pouch has to be worth at least the place it takes.
func TestPouchIsFair(t *testing.T) {
	t.Parallel()
	if Techniques["embertea"].Gain <= Techniques[Focus].Gain {
		t.Error("a deep breath is free: tea has to give more than that")
	}
	for _, id := range PouchList {
		rate, _ := series(t, 5000, 26, func(e *DuelEntry) { e.Pouch = []string{id} }, func(e *DuelEntry) { e.Pouch = nil }, thinker, thinker)
		t.Logf("%-12s %.1f%% against an empty pouch", id, rate)
		if rate < 48 || rate > 56 {
			t.Errorf("%s wins %.1f%%", id, rate)
		}
	}
}

// Whoever has not given out any points must not run into a wall for it.
func TestPointsTrainThemselves(t *testing.T) {
	sum := func(m map[string]float64) (n float64) {
		for _, v := range m {
			n += v
		}
		return n
	}
	for _, b := range []Body{nil, {"attack": 3}, {"attack": 15, "health": 5}} {
		if got := sum(b.rest(20)); got < 19.99 || got > 20.01 {
			t.Errorf("%v fights with %.2f points at level 20", b, got)
		}
	}
	if got := sum(Paths{"fire": 4}.rest(9)); got < 8.99 || got > 9.01 {
		t.Errorf("%.2f points of nature training at level 9", got)
	}
	if b := (Body{"attack": 5}).rest(5); len(b) != 1 {
		t.Errorf("a finished split stays as it is: %v", b)
	}
}

// What the target has for one of its turns only is gone before the attacker is
// back. That is right for fear, but Exposed and Soaked wait for the next blow.
func TestNoConditionIsGoneBeforeItCounts(t *testing.T) {
	for id, x := range Techniques {
		for _, e := range x.Effects {
			if !e.Self && e.Turns < 2 && (e.ID == "expose" || e.ID == "wet") {
				t.Errorf("%s leaves %s for a single turn, which nobody can use", id, e.ID)
			}
		}
	}
}

// A pet acts after its owner's turn was counted: two turns are two turns.
func TestPetsKeepTheirWord(t *testing.T) {
	b, p, e := face(t, 31, "strike")
	p.Look.Pet, p.PetIn, p.PetBig, p.Status = "owl", 1, true, Status{}
	b.companion(p, []*Fighter{e})
	if p.Status["evasion"] != 2 {
		t.Errorf("two turns of evasion, not %d", p.Status["evasion"])
	}
}

func TestEnergyAddsUpAndStaysInBounds(t *testing.T) {
	b, p, _ := face(t, 32, "strike")
	p.Boons, p.Energy = Boons{"energy": .3}, 0
	for range 5 {
		b.begin(p)
	}
	if p.Energy != 5*turnEnergy+1 {
		t.Errorf("five turns with .3 more give %d", p.Energy)
	}
	es := testEntries(2, "strike")
	for i := range es {
		es[i].Body, es[i].Look.Back, es[i].Look.Gear = Body{"chakra": 10}, "scroll", "rabbit"
	}
	d, _, err := NewDuel("1v1", es, rnd(1))
	if err != nil {
		t.Fatal(err)
	}
	for _, f := range d.Fighters {
		if f.Energy > f.MaxEnergy || f.MaxEnergy <= fullPool {
			t.Errorf("%s begins with %d energy", f.Side, f.Energy)
		}
	}
}

func TestQuickTechniques(t *testing.T) {
	n := 0
	for id, x := range Techniques {
		if !x.Quick {
			continue
		}
		n++
		if x.Attack || slices.ContainsFunc(x.Effects, func(e Effect) bool { return wards[e.ID] }) {
			t.Errorf("%s can't be quick", id)
		}
	}
	if n < 10 {
		t.Errorf("only %d quick techniques", n)
	}
	d := newTestDuel(t, "1v1", "emberheart")
	d.Fighter("a1").Energy = 100
	if _, err := d.Move("a1", "emberheart", ""); err != nil {
		t.Fatal(err)
	}
	if g := d.Fighter("a1").Gauge; g < quickKeeps+400 {
		t.Errorf("the next turn should be close, gauge %v", g)
	}
	if d.Active != "b1" {
		t.Error("but the opponent is first")
	}
}
