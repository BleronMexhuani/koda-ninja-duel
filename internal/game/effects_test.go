package game

import (
	"fmt"
	"maps"
	"math"
	"slices"
	"strings"
	"testing"
)

// Every technique, awakening and thing in the pouch has to do what its card says:
// no more, no less, and for as many turns as it promises.

// mat puts two plain fighters without training, clothes or pets opposite each other.
func mat(seed uint64, moves ...string) (c *core, a, d *Fighter, log *[]Event) {
	log = &[]Event{}
	c = &core{rng: rnd(seed), turn: 1, push: func(e Event) { *log = append(*log, e) }}
	one := func(side string) *Fighter {
		f := &Fighter{Side: side, Kind: "player", MaxHP: 1000, HP: 1000, Energy: 150, MaxEnergy: 200, Power: 1, Moves: slots(1, moves...), Pouch: pouch(PouchList)}
		f.ready()
		return f
	}
	return c, one("a"), one("d"), log
}

func (c *core) use(a, d *Fighter, id string) { c.act(a, []*Fighter{d}, []*Fighter{d}, []*Fighter{a}, id) }

// cards is everything somebody can do in a fight, as it is written on its card.
func cards() map[string]Technique {
	out := maps.Clone(Techniques)
	for _, a := range Awakenings {
		out[a.Of+" awake"] = a.To
	}
	return out
}

func TestEveryTechniqueDoesWhatItsCardSays(t *testing.T) {
	list := cards()
	for _, name := range slices.Sorted(maps.Keys(list)) {
		x := list[name]
		lots := 30
		for _, e := range x.Effects {
			if e.Chance > 0 {
				lots = 1200
			}
		}
		took := map[string]int{}
		for seed := range uint64(lots) {
			c, a, d, log := mat(seed, "strike", x.ID)
			a.Moves[1].Awake = x.Name != Techniques[x.ID].Name
			a.HP = 800
			d.Energy = 100
			mul := power(a, d, x, 1)
			c.use(a, d, x.ID)
			ev := (*log)[0]
			total, heal := 0, 0
			for _, h := range ev.Hits {
				total += h.Amount
			}
			for _, h := range ev.Heals {
				heal += h.Amount
			}
			low, high := float64(x.Hits)*math.Round(float64(x.Lo)*mul), float64(x.Hits)*math.Round(float64(x.Hi)*mul*1.5)
			if float64(total) < low || float64(total) > high || d.HP != 1000-total {
				t.Fatalf("%s: %d damage, the card says %v to %v", name, total, low, high)
			}
			if want := x.Heal + int(float64(total)*x.Leech); heal != want || a.HP != 800-x.Blood+heal {
				t.Fatalf("%s heals %d instead of %d and leaves %d health", name, heal, want, a.HP)
			}
			if want := min(200, 150-x.Cost+x.Gain); a.Energy != want || d.Energy != 100-x.Drain {
				t.Fatalf("%s leaves %d and %d energy, not %d and %d", name, a.Energy, d.Energy, want, 100-x.Drain)
			}
			if x.Cooldown > 0 != (a.Cooldowns[x.ID] > 0) || x.Quick != (a.Gauge == quickKeeps) {
				t.Fatalf("%s: rest %d, gauge %v", name, a.Cooldowns[x.ID], a.Gauge)
			}
			mine, theirs := Status{}, Status{}
			for _, e := range x.Effects {
				switch {
				case e.ID == "charging": // stays until the storm falls
					mine[e.ID] = a.Status[e.ID]
				case e.Self:
					mine[e.ID] = e.Turns
				case e.Chance == 0:
					theirs[e.ID] = e.Turns
				case d.Status[e.ID] > 0:
					took[e.ID]++
					theirs[e.ID] = e.Turns
				}
			}
			if !maps.Equal(a.Status, mine) || !maps.Equal(d.Status, theirs) {
				t.Fatalf("%s leaves %v and %v, the card says %v and %v", name, a.Status, d.Status, mine, theirs)
			}
			if seed < 4 {
				for _, e := range x.Effects {
					if f := map[bool]*Fighter{true: a, false: d}[e.Self]; f.Status[e.ID] > 0 {
						lasts(t, name, c, f, e, log)
						break // the others have run out along with it
					}
				}
			}
		}
		for _, e := range x.Effects {
			if e.Chance > 0 {
				share := float64(took[e.ID]) / float64(lots)
				if off := math.Abs(share - e.Chance); off > 5*math.Sqrt(e.Chance*(1-e.Chance)/float64(lots)) {
					t.Errorf("%s: %s takes %.0f%% of the time, the card says %.0f%%", name, e.ID, 100*share, 100*e.Chance)
				}
			}
		}
	}
}

// lasts plays the turns of somebody with a condition and counts how many of them it is there for.
func lasts(t *testing.T, name string, c *core, f *Fighter, e Effect, log *[]Event) {
	t.Helper()
	if e.ID == "charging" { // stays until the storm falls
		return
	}
	turns := 0
	for range 12 {
		if wards[e.ID] || e.ID == fuse { // these count at the start of a turn
			if c.begin(f); f.Status[e.ID] > 0 {
				turns++
				continue
			}
			if turns++; turns != e.Turns {
				t.Errorf("%s: %s ends at turn %d, not %d", name, e.ID, turns, e.Turns)
			}
			return
		}
		if f.Status[e.ID] == 0 {
			break
		}
		turns++
		c.begin(f)
		if !c.lost(f) {
			c.use(f, f, Focus)
		}
	}
	if turns != e.Turns {
		t.Errorf("%s: %s lasts %d turns, not %d", name, e.ID, turns, e.Turns)
	}
}

// What somebody attacked with once does, by what stands on its card.
func TestEveryPropertyWorks(t *testing.T) {
	list := cards()
	for _, name := range slices.Sorted(maps.Keys(list)) {
		x := list[name]
		play := func(seed uint64, set func(a, d *Fighter)) (a, d *Fighter, ev Event) {
			c, a, d, log := mat(seed, "strike", x.ID)
			a.Moves[1].Awake = x.Name != Techniques[x.ID].Name
			if set(a, d); !CanUse(a, x.ID) {
				t.Fatalf("%s can't be used", name)
			}
			c.use(a, d, x.ID)
			return a, d, (*log)[len(*log)-1]
		}
		if x.Cooldown > 0 {
			c, a, d, _ := mat(1, x.ID)
			c.use(a, d, x.ID)
			rest := 0
			for a.Energy, a.Pouch[x.ID] = 200, 1; ; rest++ {
				if c.begin(a); a.Cooldowns[x.ID] == 0 {
					break
				}
			}
			if rest != x.Cooldown {
				t.Errorf("%s rests %d turns, the card says %d", name, rest, x.Cooldown)
			}
		}
		if x.Cleanse {
			a, _, _ := play(1, func(a, _ *Fighter) {
				for id, q := range Conditions {
					if !q.Good && id != "seal" && id != "wither" {
						a.Status[id] = 9
					}
				}
			})
			for id := range a.Status {
				if !Conditions[id].Good && id != "blackfire" {
					t.Errorf("%s does not clear %s", name, id)
				}
			}
			if a.Status["blackfire"] == 0 {
				t.Errorf("%s puts the black flame out", name)
			}
		}
		if x.Rewind > 0 {
			if a, _, _ := play(1, func(a, _ *Fighter) { a.Cooldowns["strike"] = 5 }); a.Cooldowns["strike"] != 5-x.Rewind {
				t.Errorf("%s: %d turns of rest are left", name, a.Cooldowns["strike"])
			}
		}
		if !x.Attack {
			continue
		}
		missed, slipped := 0, 0
		for seed := range uint64(60) {
			a, d, ev := play(seed, func(a, d *Fighter) { a.Status["blind"], d.Status["smoke"], d.Status["evasion"] = 9, 1, 9 })
			if ev.Hits[0].Miss != "" {
				missed++
			}
			if d.Status["smoke"] != 0 || a.HP != 1000-x.Blood {
				t.Fatalf("%s: smoke is for one attack, and nothing strikes back out of it", name)
			}
			if _, _, ev = play(seed, func(a, d *Fighter) { d.Status["veil"] = 2 }); ev.Hits[0].Miss == "veil" {
				slipped++
			}
			_, d, ev = play(seed, func(a, d *Fighter) { d.Status["guard"] = 1 })
			h := ev.Hits[0]
			if x.Shatter != h.ShieldBreak || (x.Shatter || x.Pierce == "full" || x.Disperse || x.Steal) == h.Guarded {
				t.Fatalf("%s against a guard: %+v", name, h)
			}
			if h.Guarded && slices.ContainsFunc(x.Effects, func(e Effect) bool { return !e.Self && d.Status[e.ID] > 0 }) {
				t.Fatalf("%s goes through a guard: %v", name, d.Status)
			}
			_, d, ev = play(seed, func(a, d *Fighter) { d.Energy = 3 })
			if d.Energy != max(0, 3-x.Drain) {
				t.Fatalf("%s leaves %d of 3 energy", name, d.Energy)
			}
		}
		if x.Sure && missed+slipped > 0 || !x.Sure && (missed < 45 || slipped != 60) {
			t.Errorf("%s: missed %d of 60 in the smoke and %d of 60 in the veil, sure %v", name, missed, slipped, x.Sure)
		}
		if _, d, ev := play(1, func(_, d *Fighter) { d.Status["charging"] = 1 }); x.Interrupt == (d.Status["charging"] > 0) || ev.Hits[0].Broke != x.Interrupt {
			t.Errorf("%s and a gathering storm: %+v", name, ev.Hits[0])
		}
		if a, d, _ := play(1, func(_, d *Fighter) { d.Status["fury"], d.Status["steady"] = 3, 3 }); (x.Disperse || x.Steal) != (d.Status["fury"] == 0) || x.Steal != (a.Status["fury"] == 3) || d.Status["steady"] == 0 {
			t.Errorf("%s and a good condition: %v, %v", name, a.Status, d.Status)
		}
		if a, d, _ := play(1, func(a, _ *Fighter) { a.Status["burn"], a.Status["blackfire"] = 3, 3 }); x.Pass != (a.Status["burn"] == 0) || x.Pass && d.Status["burn"] != 3 || a.Status["blackfire"] != 2 {
			t.Errorf("%s and a burden: %v, %v", name, a.Status, d.Status)
		}
		if x.Delay > 0 {
			c, a, d, _ := mat(1, x.ID)
			d.Moves, d.Cooldowns["emberheart"] = slots(1, "phoenix", "emberheart", "bolt"), 1
			c.use(a, d, x.ID)
			rests := map[string]int{}
			for range 9 {
				c.begin(d)
				for _, m := range d.Moves {
					if d.Cooldowns[m.ID] > 0 {
						rests[m.ID]++
					}
				}
			}
			if rests["phoenix"] != x.Delay || rests["emberheart"] != x.Delay || rests["bolt"] != 0 {
				t.Errorf("%s: after it the target waits %v", name, rests)
			}
		}
		_, a, d, _ := mat(1)
		plain := power(a, d, x, 1)
		for _, q := range []struct {
			what string
			want float64
			set  func()
		}{
			{"prey", map[bool]float64{true: 1 + preyBonus, false: 1}[x.Prey != ""], func() {
				if d.Status = (Status{x.Prey: 2}); x.Prey == "expose" {
					plain *= 1.25
				}
			}},
			{"finish", 1 + x.Finish*.9, func() { d.Status, d.HP = Status{}, 100 }},
			{"spite", 1 + x.Spite*.9, func() { d.HP, a.HP = 1000, 100 }},
		} {
			was := plain
			if q.set(); math.Abs(power(a, d, x, 1)/plain-q.want) > .001 {
				t.Errorf("%s, %s: %.2f times as hard, not %.2f", name, q.what, power(a, d, x, 1)/plain, q.want)
			}
			plain = was
		}
		if x.Hits > 0 && x.Area == "enemies" {
			es := testEntries(4, x.ID)
			dl, _, err := NewDuel("2v2", es, rnd(3))
			if err != nil {
				t.Fatal(err)
			}
			for _, f := range dl.Fighters {
				f.Status, f.Boons, f.Paths = Status{}, nil, nil
			}
			if _, err := dl.Move("a1", x.ID, "b1"); err != nil || dl.Fighter("b1").HP == dl.Fighter("b1").MaxHP || dl.Fighter("b2").HP == dl.Fighter("b2").MaxHP {
				t.Errorf("%s does not reach everybody: %v", name, err)
			}
		}
	}
}

// Every condition, one by one: what it does, and that its text names the right numbers.
func TestEveryConditionDoesWhatItSays(t *testing.T) {
	// share is how much of a plain blow is left when the attacker or the target has a condition.
	share := func(element string, on, by Status) float64 {
		_, a, d, _ := mat(1)
		x := Technique{ID: "x", Element: element, Lo: 100, Hi: 100, Hits: 1, Attack: true, Cost: 10}
		plain := power(a, d, x, 1)
		a.Status, d.Status = by, on
		return power(a, d, x, 1) / plain
	}
	// ticked is what the start of a turn costs, or gives.
	ticked := func(id string, turns int) (hp, energy int) {
		c, f, _, _ := mat(1)
		f.HP, f.Energy, f.Status[id] = 500, 50, turns
		c.begin(f)
		return f.HP - 500, f.Energy - 50
	}
	// blow is one plain attack of 100 on somebody, or by somebody, in some condition.
	blow := func(seed uint64, x Technique, on, by Status) (a, d *Fighter, h []Hit) {
		c, a, d, _ := mat(seed)
		a.Status, d.Status, a.Boons = by, on, Boons{"crit": -1}
		x.Lo, x.Hi, x.Hits, x.Attack = 100, 100, 1, true
		h, _ = c.strikeAt(a, d, nil, x, 1)
		return a, d, h
	}
	odds := func(n int, f func(seed uint64) bool) float64 {
		k := 0
		for seed := range uint64(n) {
			if f(seed) {
				k++
			}
		}
		return float64(k) / float64(n)
	}
	skips := func(id string) float64 {
		return odds(3000, func(seed uint64) bool {
			c, f, _, _ := mat(seed)
			f.Status[id] = 1
			return c.lost(f)
		})
	}
	near := func(v, want float64) bool { return math.Abs(v-want) < .001 }
	about := func(v, want float64) bool { return math.Abs(v-want) < .045 }
	steel, storm := Technique{ID: "x", Element: "steel"}, Technique{ID: "x", Element: "storm"}
	tick := func(id string, n int) func() bool {
		return func() bool { hp, _ := ticked(id, 2); return hp == n }
	}
	acts := func(id string) (a, d *Fighter, ev Event) {
		c, a, d, log := mat(2, "strike")
		a.Status[id] = 2
		c.use(a, d, "strike")
		return a, d, (*log)[0]
	}
	tried := map[string]bool{}
	for id, q := range map[string]struct {
		says []string
		is   func() bool
	}{
		"burn":      {[]string{fmt.Sprint(burnTick)}, tick("burn", -burnTick)},
		"blackfire": {[]string{fmt.Sprint(blackTick)}, tick("blackfire", -blackTick)},
		"poison": {[]string{fmt.Sprint(poisonTick), "half"}, func() bool {
			c, f, _, _ := mat(1)
			f.HP, f.Status["poison"] = 500, 2
			return c.heal(f, 20).Amount == 10 && tick("poison", -poisonTick)()
		}},
		"bleed": {[]string{fmt.Sprint(bleedLoss)}, func() bool { a, _, ev := acts("bleed"); return ev.Bleed == bleedLoss && a.HP == 1000-bleedLoss }},
		"stun":  {[]string{"next turn"}, func() bool { return skips("stun") == 1 }},
		"freeze": {[]string{"next turn", "half"}, func() bool {
			_, d, h := blow(1, steel, Status{"freeze": 1}, Status{})
			return skips("freeze") == 1 && h[0].Amount == 150 && d.Status["freeze"] == 0
		}},
		"sleep": {[]string{"30%"}, func() bool {
			_, d, h := blow(1, steel, Status{"sleep": 2}, Status{})
			return skips("sleep") == 1 && h[0].Amount == 130 && h[0].Woke && d.Status["sleep"] == 0
		}},
		"fear": {[]string{"One chance in three"}, func() bool { return about(skips("fear"), 1.0/3) }},
		"confuse": {[]string{"One chance in three"}, func() bool {
			return about(odds(3000, func(seed uint64) bool {
				c, a, d, log := mat(seed, "strike")
				a.Status["confuse"] = 1
				c.use(a, d, "strike")
				self := (*log)[0].Kind == "confused"
				if self != (a.HP < 1000) || self != (d.HP == 1000) || self != (a.Energy == 150) {
					t.Fatalf("confused: %+v", (*log)[0])
				}
				return self
			}), 1.0/3)
		}},
		"blind": {[]string{"Half"}, func() bool {
			return about(odds(3000, func(seed uint64) bool {
				_, _, h := blow(seed, steel, Status{}, Status{"blind": 1})
				return h[0].Miss == "blind"
			}), .5)
		}},
		"seal": {[]string{fmt.Sprint(sealCost)}, func() bool {
			_, a, _, _ := mat(1, "cyclone", "fireball")
			a.Status["seal"] = 1
			return Techniques["cyclone"].Cost == sealCost && !CanUse(a, "cyclone") && CanUse(a, "fireball")
		}},
		"chill": {[]string{"half", "12%"}, func() bool {
			_, f, _, _ := mat(1)
			v := f.Speed()
			f.Status["chill"] = 1
			_, e := ticked("chill", 2)
			return e == turnEnergy/2 && near(v-f.Speed(), .12)
		}},
		"weak":   {[]string{"25%"}, func() bool { return near(share("steel", Status{}, Status{"weak": 1}), .75) }},
		"expose": {[]string{"25%"}, func() bool { return near(share("steel", Status{"expose": 1}, Status{}), 1.25) }},
		"wet": {[]string{"25%"}, func() bool {
			_, d, h := blow(1, storm, Status{"wet": 2}, Status{})
			return h[0].Amount == 125 && d.Status["wet"] == 0
		}},
		"wound": {nil, func() bool {
			c, f, _, _ := mat(1)
			f.HP, f.Status["wound"] = 500, 2
			return c.heal(f, 20).Amount == 0 && f.HP == 500
		}},
		"wither": {[]string{"half as much"}, func() bool {
			c, a, d, _ := mat(1, "cyclone")
			a.Status["wither"] = 2
			c.use(a, d, "cyclone")
			return a.Energy == 150-60
		}},
		"static": {[]string{fmt.Sprint(staticLoss), fmt.Sprint(staticSting)}, func() bool {
			a, _, ev := acts("static")
			c, b, d, _ := mat(2, "strike")
			b.Energy, b.Status["static"] = 0, 2
			c.use(b, d, "strike")
			return ev.Static == staticLoss && a.HP == 1000-staticSting && b.Energy == Techniques["strike"].Gain
		}},
		"root": {nil, func() bool {
			c, a, d, _ := mat(1, "strike", "fireball")
			a.Status["root"], d.Status["root"], d.Status["evasion"], d.Status["smoke"] = 1, 1, 1, 1
			return !CanUse(a, "strike") && CanUse(a, "fireball") && c.dodge(a, d, steel) == ""
		}},
		"tag": {[]string{fmt.Sprint(tagBlast), "second turn"}, func() bool {
			c, a, f, _ := mat(1)
			c.put(f, a, Effect{ID: fuse, Turns: 2})
			c.begin(f)
			first := f.HP
			c.put(f, a, Effect{ID: fuse, Turns: 2}) // another one doesn't put it off
			c.begin(f)
			return first == 1000 && f.HP == 1000-tagBlast && f.Status[fuse] == 0
		}},
		"dream": {nil, func() bool {
			c, a, d, _ := mat(2, "fireball")
			a.Status["dream"], d.HP = 2, 500
			c.use(a, d, "fireball")
			return d.HP > 500 && d.HP <= 500+dreamHeal && a.Status["dream"] == 0 && d.Status["burn"] == 0
		}},
		"guard": {[]string{"70%", "half", fmt.Sprint(bigBlow)}, func() bool {
			_, _, h := blow(1, Technique{ID: "x", Element: "steel", Cost: 10, Effects: []Effect{fx("burn", 2)}}, Status{"guard": 1}, Status{})
			_, d, big := blow(1, Technique{ID: "x", Element: "steel", Cost: bigBlow}, Status{"guard": 1}, Status{})
			return h[0].Amount == 30 && h[0].Opening && len(h[0].Effects) == 0 && big[0].Amount == 50 && big[0].Cracked && d.Status["guard"] == 0
		}},
		"smoke": {[]string{"70%"}, func() bool {
			return about(odds(3000, func(seed uint64) bool {
				_, d, h := blow(seed, steel, Status{"smoke": 1}, Status{})
				return h[0].Miss == "smoke" && d.Status["smoke"] == 0
			}), .7)
		}},
		"veil": {nil, func() bool {
			a, d, h := blow(1, steel, Status{"veil": 2}, Status{})
			_, _, sure := blow(1, Technique{ID: "x", Element: "steel", Sure: true}, Status{"veil": 2}, Status{})
			return h[0].Miss == "veil" && a.Status["blind"] > 0 && d.Status["veil"] == 0 && sure[0].Amount == 100
		}},
		"mirror": {[]string{"40%"}, func() bool {
			a, d, h := blow(1, Technique{ID: "x", Element: "steel", Effects: []Effect{fx("burn", 2)}}, Status{"mirror": 1}, Status{})
			return h[0].Reflect == 40 && a.HP == 960 && a.Status["burn"] == 3 && d.HP == 1000 && d.Status["burn"]+d.Status["mirror"] == 0
		}},
		"regen": {[]string{fmt.Sprint(regenTick)}, tick("regen", regenTick)},
		"haste": {[]string{"10 more", "15%"}, func() bool {
			_, f, _, _ := mat(1)
			v := f.Speed()
			f.Status["haste"] = 1
			_, e := ticked("haste", 2)
			return e == turnEnergy+10 && near(f.Speed()-v, .15)
		}},
		"fury": {[]string{"25%"}, func() bool { return near(share("steel", Status{}, Status{"fury": 1}), 1.25) }},
		"flow": {[]string{"Half"}, func() bool {
			_, d, h := blow(1, steel, Status{"flow": 2}, Status{})
			return h[0].Amount == 50 && h[0].Flow == 50 && d.Energy == 100
		}},
		"keen": {[]string{"25%"}, func() bool {
			_, f, _, _ := mat(1)
			v, _ := critical(f)
			f.Status["keen"] = 1
			w, _ := critical(f)
			return near(w-v, .25)
		}},
		"evasion": {[]string{"35%"}, func() bool {
			_, a, d, _ := mat(1)
			d.Status["evasion"] = 1
			return near(agility(a, d), .35)
		}},
		"thorns": {[]string{"30%"}, func() bool { a, _, h := blow(1, steel, Status{"thorns": 1}, Status{}); return h[0].Thorn == 30 && a.HP == 970 }},
		"kindled": {[]string{"30%"}, func() bool {
			a, _, _ := acts("kindled")
			return near(share("steel", Status{}, Status{"kindled": 1}), 1.3) && a.Status["kindled"] == 0
		}},
		"warlord": {[]string{"30%"}, func() bool {
			_, _, h := blow(1, steel, Status{"warlord": 2}, Status{})
			_, _, ev := acts("warlord")
			return h[0].Amount == 70 && ev.Hits[len(ev.Hits)-1].Spirit
		}},
		"echo": {[]string{"half as hard"}, func() bool {
			a, _, ev := acts("echo")
			n := len(ev.Hits) - 1
			sum := 0
			for _, h := range ev.Hits[:n] {
				sum += h.Amount
			}
			return ev.Hits[n].Echo && math.Abs(float64(ev.Hits[n].Amount)-float64(sum)*echoShare) <= .5 && a.Status["echo"] == 0
		}},
		"candle": {[]string{"below 1"}, func() bool { _, f, _, _ := mat(1); f.Status["candle"] = 1; f.hurt(5000); return f.HP == 1 }},
		"poised": {[]string{"half"}, func() bool {
			a, d, h := blow(1, steel, Status{"poised": 1}, Status{})
			return h[0].Amount == 50 && a.HP <= 1000-parryLo && a.HP >= 1000-parryHi && d.Status["poised"] == 0
		}},
		"opening": {[]string{"25%"}, func() bool {
			a, _, _ := acts("opening")
			return near(share("steel", Status{}, Status{"opening": 1}), 1.25) && a.Status["opening"] == 0
		}},
		"bulwark": {[]string{"30%"}, func() bool { return near(share("steel", Status{"bulwark": 1}, Status{}), .7) }},
		"swift": {[]string{"15%"}, func() bool {
			_, a, d, _ := mat(1)
			v := d.Speed()
			d.Status["swift"] = 1
			return near(d.Speed()-v, .15) && near(agility(a, d), .15)
		}},
		"warded": {[]string{"45%"}, func() bool {
			return near(share("storm", Status{"warded": 1}, Status{}), .55) && near(share("steel", Status{"warded": 1}, Status{}), 1)
		}},
		"steady": {[]string{"a quarter"}, func() bool {
			for _, id := range []string{"stun", "freeze", "sleep"} {
				c, a, f, _ := mat(1)
				f.Status["steady"] = 1
				if c.put(f, a, Effect{ID: id, Turns: 1}) {
					return false
				}
			}
			return stumble == fullGauge/4 && odds(300, func(seed uint64) bool {
				c, a, d, log := mat(seed, "strike")
				a.Status["steady"], a.Status["fear"], a.Status["confuse"] = 1, 1, 1
				if c.lost(a) {
					return true
				}
				c.use(a, d, "strike")
				return (*log)[0].Kind == "confused"
			}) == 0
		}},
		"charging": {nil, func() bool {
			c, a, d, _ := mat(1, "storm", "thunderfall")
			c.use(a, d, "storm")
			id, _ := c.think(a, []*Fighter{d}, []*Fighter{a}, 5)
			c.use(a, d, "thunderfall")
			return id == "thunderfall" && a.Status["charging"] == 0
		}},
	} {
		if !q.is() {
			t.Errorf("%s does not do what it says: %s", id, Conditions[id].Text)
		}
		for _, s := range q.says {
			if !strings.Contains(Conditions[id].Text, s) {
				t.Errorf("%s: the text does not say %q: %s", id, s, Conditions[id].Text)
			}
		}
		tried[id] = true
	}
	for id := range Conditions {
		if !tried[id] {
			t.Errorf("nobody has tried what %s does", id)
		}
	}
}

// Numbers a technique or a weapon names in words have to be the ones it fights with.
func TestTextsNameTheRightNumbers(t *testing.T) {
	x := func(id string) Technique { return Techniques[id] }
	turns := func(id, c string) int {
		for _, e := range x(id).Effects {
			if e.ID == c {
				return e.Turns
			}
		}
		return 0
	}
	for _, q := range []struct {
		text, says string
		ok         bool
	}{
		{x("guard").Desc, "4 damage", guardCounter == 4},
		{x("bloodoath").Desc, "Pay 12 health. Get 45 energy", x("bloodoath").Blood == 12 && x("bloodoath").Gain == 45},
		{x("leafdance").Desc, "For three turns", turns("leafdance", "evasion") == 3},
		{x("stormvein").Desc, "For three turns", turns("stormvein", "keen") == 3},
		{x("stillwater").Desc, "For three turns half", turns("stillwater", "flow") == 3},
		{x("hourglass").Desc, "two turns sooner", x("hourglass").Rewind == 2},
		{x("inktorrent").Desc, "half as much again", turns("inktorrent", "wither") > 0},
		{x("orbs").Desc, "half of it", x("orbs").Leech == .5},
		{x("shuriken").Desc, "Three stars", x("shuriken").Hits == 3},
		{x("storm").Desc, "five bolts", x("thunderfall").Hits == 5},
		{x(Wait).Desc, "a third sooner", waitKeeps > fullGauge*.3 && waitKeeps < fullGauge*.37},
		{Weapons["katana"].Text, "35%", Weapons["katana"].Effect.Chance == .35},
		{Weapons["daggers"].Text, "10% weaker but has a 40%", Weapons["daggers"].Power == -.1 && Weapons["daggers"].Effect.Chance == .4},
		{Weapons["odachi"].Text, "60% harder", Weapons["odachi"].Power == .6},
		{Weapons["scythe"].Text, "30%", Weapons["scythe"].Leech == .3},
		{Weapons["fan"].Text, "35%", Weapons["fan"].Effect.Chance == .35},
		{Weapons["staff"].Text, "drains 6", Weapons["staff"].Drain == 6},
		{Weapons["ringstaff"].Text, "5 more energy", Weapons["ringstaff"].Gain == 5},
	} {
		if !q.ok || !strings.Contains(q.text, q.says) {
			t.Errorf("%q should say %q, and mean it", q.text, q.says)
		}
	}
	for w, v := range weaponTempo {
		if s := fmt.Sprintf("%.0f%% ", math.Abs(v)*100); v != 0 && !strings.Contains(Weapons[w].Text, s+map[bool]string{true: "faster", false: "slower"}[v > 0]) {
			t.Errorf("%s changes the speed by %v, and says: %s", w, v, Weapons[w].Text)
		}
	}
}

// Somebody who does nothing but hold, with all the energy in the world and
// nothing that needs rest, alone or two against one: nobody loses more than two
// turns in a row, whatever takes them.
func TestNobodyLosesMoreThanTwoTurnsInARow(t *testing.T) {
	var holds []string
	for _, x := range ShopTechniques() {
		if slices.ContainsFunc(x.Effects, func(e Effect) bool {
			return !e.Self && slices.Contains([]string{"stun", "freeze", "sleep", "fear", "confuse"}, e.ID)
		}) {
			holds = append(holds, x.ID)
		}
	}
	most, lost, all := 0, 0, 0
	for _, mode := range []string{"1v1", "2v2"} {
		for seed := range uint64(1500) {
			d, _, err := NewDuel(mode, testEntries(len(DuelSides(mode)), append([]string{"strike"}, holds...)...), rnd(seed))
			if err != nil {
				t.Fatal(err)
			}
			row := map[string]int{}
			look := func(ev []Event) {
				for _, e := range ev {
					switch e.Kind {
					case "skip", "confused":
						row[e.Actor]++
						lost++
						all++
					case "move":
						row[e.Actor] = 0
						all++
					}
					most = max(most, row[e.Actor])
				}
			}
			for range 80 {
				for _, f := range d.Fighters {
					f.HP, f.Energy, f.Cooldowns = f.MaxHP, f.MaxEnergy, map[string]int{}
				}
				id := "strike" // the held side only ever strikes
				if d.Active[:1] == "a" {
					id = holds[d.rng.IntN(len(holds))]
				}
				if !CanUse(d.Fighter(d.Active), id) {
					id = Focus
				}
				d.Turn = 1 // no dusk
				ev, err := d.Move(d.Active, id, "")
				if err != nil {
					t.Fatal(err)
				}
				look(ev)
			}
		}
	}
	t.Logf("%d ways to hold somebody: %d of %d turns lost, at most %d in a row", len(holds), lost, all, most)
	if most > 2 {
		t.Errorf("somebody lost %d turns in a row", most)
	}
}
