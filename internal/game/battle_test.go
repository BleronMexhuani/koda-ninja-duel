package game

import (
	"math/rand/v2"
	"testing"
)

func rnd(seed uint64) *rand.Rand { return rand.New(rand.NewPCG(seed, seed*7+1)) }

func slots(rank int, ids ...string) []MoveSlot {
	var out []MoveSlot
	for _, id := range ids {
		out = append(out, MoveSlot{ID: id, Rank: rank})
	}
	return out
}

func hero(level int, moves []MoveSlot) Hero {
	return Hero{Name: "Test", Level: level, Look: DefaultLook, Moves: moves}
}

func inRange(t *testing.T, side string, hp, maxHP, energy int, st Status) {
	t.Helper()
	if hp < 0 || hp > maxHP || energy < 0 || energy > 260 {
		t.Fatalf("%s out of range: health %d of %d, energy %d", side, hp, maxHP, energy)
	}
	for id, n := range st {
		if _, ok := Conditions[id]; !ok || n <= 0 {
			t.Fatalf("%s has a broken condition %q: %d", side, id, n)
		}
	}
}

// playOut lets the bot logic play the hero to the end of a mission.
func playOut(t *testing.T, m Mission, h Hero, seed uint64) *State {
	t.Helper()
	b, err := NewBattle(m, h, rnd(seed))
	if err != nil {
		t.Fatal(err)
	}
	for i := 0; i < 200 && b.S.Phase == "player"; i++ {
		id, _ := b.think(&b.S.P, []*Fighter{&b.S.E}, []*Fighter{&b.S.P}, 6)
		b.Events = nil
		if err := b.PlayerMove(id); err != nil {
			t.Fatalf("move %s: %v", id, err)
		}
		if len(b.Events) == 0 {
			t.Fatal("a turn produced no events")
		}
		for _, e := range b.Events {
			inRange(t, "p", e.Snaps["p"].HP, b.S.P.MaxHP, e.Snaps["p"].Energy, e.Snaps["p"].Status)
			inRange(t, "e", e.Snaps["e"].HP, b.S.E.MaxHP, e.Snaps["e"].Energy, e.Snaps["e"].Status)
		}
	}
	if b.S.Phase != "over" {
		t.Fatalf("battle did not finish: %+v", b.S)
	}
	last := b.Events[len(b.Events)-1]
	if last.Kind != "end" || last.Winner != b.S.Winner {
		t.Fatalf("last event should be the end: %+v", last)
	}
	return b.S
}

// kitFor is roughly what a player with some pair of natures owns by a given level.
func kitFor(level int, seed uint64) []MoveSlot {
	pair := rnd(seed).Perm(5)[:2]
	p := &Progress{Natures: []string{natures[pair[0]], natures[pair[1]]}}
	ids := []string{"strike", "guard", "meditate", FirstOf[p.Natures[0]], FirstOf[p.Natures[1]]}
	shop := ShopTechniques()
	for i := len(shop) - 1; i >= 0; i-- { // the dearest they can have
		t := shop[i]
		if t.ReqLevel < level && t.ReqGoal == "" && t.Gems == 0 && t.Attack && t.Hits > 0 && len(t.Needs()) > 0 && p.NatureLock(t.Needs()) == "" && len(ids) < MaxSlots-1 && !contains(ids, t.ID) {
			ids = append(ids, t.ID)
		}
	}
	for _, id := range []string{"purify", "shuriken", "smoke"} {
		if Techniques[id].ReqLevel < level && len(ids) < MaxSlots && p.NatureLock(Techniques[id].Needs()) == "" && !contains(ids, id) {
			ids = append(ids, id)
		}
	}
	rank := 1
	if level >= 5 {
		rank = 2
	}
	if level >= 8 {
		rank = 3
	}
	return slots(rank, ids...)
}

func winRate(t *testing.T, m Mission, h Hero, n int) (rate, turns int) {
	t.Helper()
	wins := 0
	for seed := 1; seed <= n; seed++ {
		h.Moves = kitFor(h.Level, uint64(seed))
		s := playOut(t, m, h, uint64(seed))
		turns += s.Turn
		if s.Winner == "p" {
			wins++
		}
	}
	return wins * 100 / n, turns / n
}

func TestMissionsAreWinnable(t *testing.T) {
	t.Parallel()
	for _, m := range Missions {
		level := m.ReqLevel + 1
		rate, turns := winRate(t, m, hero(level, nil), 300)
		t.Logf("%-9s level %2d: won %3d%%, %d turns", m.ID, level, rate, turns)
		if rate < 25 || rate > 97 && m.Rank < "C" || rate > 97 && m.Rank == "S" {
			t.Errorf("mission %s is won %d%% of the time", m.ID, rate)
		}
	}
	for _, x := range Hunts {
		m, _ := HuntFor(x.Enemy)
		base, _ := MissionByID(x.Enemy)
		level := base.ReqLevel + 3
		rate, turns := winRate(t, m, hero(level, nil), 300)
		t.Logf("hunt %-9s level %2d: won %3d%%, %d turns", x.Enemy, level, rate, turns)
		if rate < 12 {
			t.Errorf("hunt %s is won only %d%% of the time", x.Enemy, rate)
		}
	}
	for _, f := range []int{1, 3, 5, 8, 10, 15, 20, 25, 30} {
		level := min(12, 2+f/2)
		rate, turns := winRate(t, TowerFloor(f), hero(level, nil), 200)
		t.Logf("tower %2d level %2d: won %3d%%, %d turns", f, level, rate, turns)
	}
}

// ring sets up two fighters with nothing random about the first one's choice.
func ring(t *testing.T, seed uint64, moves ...string) *Battle {
	t.Helper()
	m, _ := MissionByID("varga")
	b, err := NewBattle(m, hero(3, slots(1, moves...)), rnd(seed))
	if err != nil {
		t.Fatal(err)
	}
	b.S.P.Energy = 100
	b.S.E.Status, b.Events = Status{}, nil
	return b
}

func (b *Battle) last() Event { return b.Events[len(b.Events)-1] }

func TestRejectsInvalidMoves(t *testing.T) {
	b := ring(t, 1, "strike", "phoenix")
	if err := b.PlayerMove("fireball"); err != ErrUnknownMove {
		t.Fatalf("expected ErrUnknownMove, got %v", err)
	}
	b.S.P.Energy = 10
	if err := b.PlayerMove("phoenix"); err != ErrCannotUse {
		t.Fatalf("expected ErrCannotUse, got %v", err)
	}
	b.S.P.Energy, b.S.P.Status["seal"] = 100, 2
	if err := b.PlayerMove("phoenix"); err != ErrCannotUse {
		t.Fatalf("a seal should block great techniques, got %v", err)
	}
	if err := b.PlayerMove(Focus); err != nil {
		t.Fatalf("focus is always allowed, got %v", err)
	}
}

func TestStormCanBeBroken(t *testing.T) {
	b := ring(t, 3, "shuriken")
	b.S.E.Status["charging"] = 1
	b.perform(&b.S.P, &b.S.E, "shuriken")
	if !b.last().Hits[0].Broke || b.S.E.Status["charging"] > 0 {
		t.Fatal("shuriken should break the storm")
	}
	b.S.E.Status["charging"] = 1
	if id, _ := b.think(&b.S.E, []*Fighter{&b.S.P}, nil, 5); id != "thunderfall" {
		t.Fatalf("a gathered storm should fall, got %s", id)
	}
}

func TestGuard(t *testing.T) {
	b := ring(t, 5, "fireball", "windblade", "phoenix")
	p, e := &b.S.P, &b.S.E
	e.Status["guard"] = 1
	b.perform(p, e, "fireball")
	h := b.last().Hits[0]
	if !h.Guarded || h.Amount > 12 || e.Status["burn"] > 0 {
		t.Fatalf("a guard should take most of a fireball and all of its fire: %+v", h)
	}
	p.Energy = 100
	b.perform(p, e, "windblade")
	if h = b.last().Hits[0]; !h.ShieldBreak || h.Guarded || h.Amount < 12 || e.Status["bleed"] == 0 {
		t.Fatalf("wind blade should shatter the guard: %+v", h)
	}
	e.Status["guard"], p.Energy = 1, 100
	b.perform(p, e, "phoenix")
	if h = b.last().Hits[0]; h.Guarded || h.Amount < 34 {
		t.Fatalf("phoenix ignores guards: %+v", h)
	}
}

func TestCombos(t *testing.T) {
	for _, c := range []struct{ status, move, name, left string }{
		{"freeze", "stonefang", "Shatter", ""},
		{"wet", "bolt", "Conduct", ""},
		{"poison", "fireball", "Blast", "burn"},
		{"burn", "windblade", "Wildfire", "burn"},
		{"burn", "frostlance", "Steam", "blind"},
	} {
		b := ring(t, 11, c.move)
		e := &b.S.E
		e.Status[c.status] = 2
		b.perform(&b.S.P, e, c.move)
		if h := b.last().Hits[0]; h.Combo != c.name {
			t.Errorf("%s on %s: combo %q, want %q", c.move, c.status, h.Combo, c.name)
		}
		if c.left != c.status && e.Status[c.status] > 0 {
			t.Errorf("%s should use up %s", c.name, c.status)
		}
		if c.left != "" && e.Status[c.left] == 0 {
			t.Errorf("%s should leave %s", c.name, c.left)
		}
	}
}

func TestNatures(t *testing.T) {
	want := map[[2]string]int{{"fire", "wind"}: 1, {"wind", "fire"}: -1, {"water", "fire"}: 1, {"earth", "water"}: 1, {"fire", "earth"}: 0, {"steel", "fire"}: 0, {"fire", ""}: 0}
	for k, v := range want {
		if got := natureEdge(k[0], k[1]); got != v {
			t.Errorf("%s against %s: %d, want %d", k[0], k[1], got, v)
		}
	}
}

func TestIllusions(t *testing.T) {
	b := ring(t, 7, "crowveil", "mirroreye", "foxlantern", "fireball")
	p, e := &b.S.P, &b.S.E
	b.perform(p, e, "crowveil")
	hp := p.HP
	e.Energy = 100
	b.perform(e, p, "bolt")
	if p.HP != hp || b.last().Hits[0].Miss != "veil" || e.Status["blind"] == 0 {
		t.Fatalf("the crows should take the hit and blind the attacker: %+v", b.last())
	}
	delete(e.Status, "blind")
	b.perform(p, e, "mirroreye")
	hp, ehp := p.HP, e.HP
	b.perform(e, p, "bolt")
	if h := b.last().Hits[0]; p.HP != hp || h.Reflect == 0 || e.HP != ehp-h.Reflect {
		t.Fatalf("the mirror should throw the bolt back: %+v", b.last())
	}
	p.Energy, e.Status = 100, Status{}
	b.perform(p, e, "foxlantern")
	if e.Status["sleep"] != 2 {
		t.Fatalf("fox lantern should put it to sleep: %+v", e.Status)
	}
	if b.begin(e); !b.lost(e) || e.Status["sleep"] != 1 {
		t.Fatalf("a sleeper loses its turn: %+v", e.Status)
	}
	p.Energy = 100
	b.perform(p, e, "fireball")
	if !b.last().Hits[0].Woke || e.Status["sleep"] != 0 {
		t.Fatalf("a hit should wake it: %+v", b.last())
	}
}

func TestNobodyIsHeldForever(t *testing.T) {
	b := ring(t, 9, "glaciertomb")
	p, e := &b.S.P, &b.S.E
	b.perform(p, e, "glaciertomb")
	if !b.lost(e) {
		t.Fatal("frozen fighters lose a turn")
	}
	p.Energy, p.Cooldowns["glaciertomb"] = 100, 0
	b.perform(p, e, "glaciertomb")
	if h := b.last().Hits[0]; len(h.Resisted) != 1 || b.lost(e) {
		t.Fatalf("the second time in a row should be resisted: %+v", h)
	}
	b.perform(e, p, "staff")
	p.Energy, p.Cooldowns["glaciertomb"] = 100, 0
	if b.perform(p, e, "glaciertomb"); e.Status["freeze"] == 0 {
		t.Fatal("after a free turn it can be frozen again")
	}
}

func TestConditionsLastAsLongAsTheySay(t *testing.T) {
	b := ring(t, 13, "emberheart", "blacksun", "meditate")
	p, e := &b.S.P, &b.S.E
	b.perform(p, e, "emberheart")
	if p.Status["fury"] != 3 {
		t.Fatalf("fury should have 3 turns left, has %d", p.Status["fury"])
	}
	p.Status["poison"], p.Status["blackfire"] = 3, 3
	b.perform(p, e, "meditate")
	if p.Status["poison"] != 0 || p.Status["blackfire"] != 2 || p.Status["fury"] != 2 {
		t.Fatalf("meditate clears poison but not the black flame: %+v", p.Status)
	}
}

func TestTechniquesAreSane(t *testing.T) {
	n := 0
	for id, x := range Techniques {
		if id != x.ID || x.Name == "" || x.Desc == "" || x.School == "" || x.Element == "" {
			t.Errorf("%s is incomplete", id)
		}
		if x.Attack && x.Hits == 0 && len(x.Effects) == 0 || x.Hi < x.Lo {
			t.Errorf("%s does nothing", id)
		}
		for _, e := range x.Effects {
			if _, ok := Conditions[e.ID]; !ok || e.Turns < 1 {
				t.Errorf("%s leaves an unknown condition %+v", id, e)
			}
		}
		if x.Shop {
			n++
			if x.Attack && x.ID != "strike" && len(x.Effects) == 0 && !x.Pass {
				t.Errorf("%s does nothing special to the opponent", id)
			}
			if x.ReqGoal != "" {
				if _, ok := GoalByID(x.ReqGoal); !ok {
					t.Errorf("%s needs an unknown goal", id)
				}
			}
		}
	}
	t.Logf("%d techniques for players", n)
	for id, e := range Enemies {
		owned := map[string]bool{}
		for _, it := range Wardrobe {
			owned[it.ID] = true
		}
		if err := e.Look.Check(owned, e.Look); err != nil {
			t.Errorf("%s wears something that does not exist: %+v", id, e.Look)
		}
		for _, m := range e.Moves {
			if _, ok := Techniques[m]; !ok {
				t.Errorf("%s knows an unknown technique %s", id, m)
			}
		}
	}
	if DefaultLook.Check(nil, Look{}) != nil {
		t.Error("the default look should be free")
	}
}

func TestLevels(t *testing.T) {
	for _, c := range []struct{ xp, level int }{{0, 1}, {99, 1}, {100, 2}, {299, 2}, {300, 3}, {600, 4}} {
		if l, _, _ := LevelFromXP(c.xp); l != c.level {
			t.Errorf("xp %d: level %d, want %d", c.xp, l, c.level)
		}
	}
	m, _ := MissionByID("varga")
	p := &Progress{}
	p.Roll(testDay)
	r := p.Settle(m, &State{Winner: "p", Turn: 5, P: Fighter{HP: 130, MaxHP: 130}}, true, 250)
	if r.Ryo != m.Ryo+m.FirstBonus+2*VowRyo || r.LevelFrom != 2 || r.LevelTo != 3 || len(r.Goals) != 1 {
		t.Fatalf("unexpected reward %+v", r)
	}
	if got, err := p.Claim(1, "goal", "first"); err != nil || got.Ryo != 100 {
		t.Fatalf("first win: %v %v", got, err)
	}
	if _, err := p.Claim(1, "goal", "first"); err == nil {
		t.Fatal("an achievement pays once")
	}
}

func TestNewConditions(t *testing.T) {
	b := ring(t, 21, "strike", "fallingleaf", "fireball", "hourglass", "thorngarden")
	p, e := &b.S.P, &b.S.E
	e.Status = Status{"thorns": 2, "fury": 2, "guard": 1, "steady": 2}
	b.perform(p, e, "fallingleaf")
	h := b.last().Hits[0]
	if len(h.Stripped) != 3 || e.Status["steady"] == 0 || h.Guarded || h.Thorn != 0 {
		t.Fatalf("falling leaf should blow everything but a steady footing away: %+v %+v", h, e.Status)
	}
	p.Energy, e.Status, e.Energy = 100, Status{"flow": 2}, 60
	hp := e.HP
	b.perform(p, e, "fireball")
	if h = b.last().Hits[0]; h.Flow == 0 || e.Energy != 60-h.Flow || e.HP != hp-h.Amount {
		t.Fatalf("still water should pay part of the blow with energy: %+v", h)
	}
	p.Energy, p.HP, e.Status = 100, p.MaxHP, Status{"thorns": 2}
	b.perform(p, e, "fireball")
	if h = b.last().Hits[0]; h.Thorn == 0 || p.HP != p.MaxHP-h.Thorn {
		t.Fatalf("thorns should sting back: %+v", h)
	}
	p.Status = Status{"root": 2, "wither": 2}
	if CanUse(p, "strike") || !CanUse(p, Focus) {
		t.Fatal("the rooted can't run in")
	}
	if p.Energy = 40; CanUse(p, "fireball") {
		t.Fatal("a withered fireball costs 53")
	}
	p.Status, p.HP = Status{"wound": 2}, 40
	if h := b.heal(p, 30); h.Amount != 0 || p.HP != 40 {
		t.Fatalf("an open wound can't be healed: %+v", h)
	}
	p.Status, p.Energy, p.Cooldowns = Status{}, 100, map[string]int{"fireball": 3}
	if b.perform(p, e, "hourglass"); p.Cooldowns["fireball"] != 1 || p.Cooldowns["hourglass"] != Techniques["hourglass"].Cooldown+1 {
		t.Fatalf("the hourglass should turn other cooldowns back: %+v", p.Cooldowns)
	}
}

func TestPetsActOnTheirOwn(t *testing.T) {
	for id, pet := range Pets {
		b := ring(t, 23, "guard")
		p, e := &b.S.P, &b.S.E
		p.Look.Pet, p.PetIn, p.Boons = id, PetEvery, nil
		for i, do := range []Skill{pet.Skill, pet.Big, pet.Skill} {
			b.Events, p.HP, p.Energy, p.Status, e.HP, e.Status = nil, 50, 20, Status{"weak": 2}, e.MaxHP, Status{}
			for range PetEvery {
				b.companion(p, []*Fighter{e})
			}
			if len(b.Events) != 1 || b.last().Kind != "pet" || b.last().Move != id || b.last().Big != (i == 1) || p.PetIn != PetEvery {
				t.Fatalf("the %s should act once in %d turns: %+v", id, PetEvery, b.Events)
			}
			if len(b.last().Hits) != do.Hits || do.Hits > 0 && e.HP >= e.MaxHP || do.Heal > 0 && p.HP != 50+do.Heal || do.Cleanse && p.Status["weak"] > 0 {
				t.Errorf("%s: %+v", do.Move, b.last())
			}
			for _, x := range do.Effects {
				if x.Self && p.Status[x.ID] == 0 || !x.Self && x.Chance == 0 && e.Status[x.ID] == 0 {
					t.Errorf("%s should leave %s", do.Move, x.ID)
				}
			}
		}
	}
}

func TestLegendsWearRealPieces(t *testing.T) {
	owned, seen := map[string]bool{}, map[string]bool{}
	for _, it := range Wardrobe {
		owned[it.ID] = true
	}
	for _, l := range Legends {
		if err := l.Look.Check(owned, Look{}); err != nil {
			t.Errorf("%s wears something that does not exist: %+v", l.ID, l.Look)
		}
		if seen[l.ID] || l.Name == "" || l.Title == "" || l.Text == "" {
			t.Errorf("%s is listed twice or incomplete", l.ID)
		}
		seen[l.ID] = true
		if l.Look.Check(nil, l.Look) == nil {
			t.Errorf("%s has nothing to earn", l.ID)
		}
	}
}
