package game

import "math"

// worth is roughly how much health a turn of a condition is worth.
var worth = map[string]float64{
	"burn": 5.5, "blackfire": 9.5, "poison": 6.5, "bleed": 4.5, "stun": 20, "freeze": 24, "sleep": 15, "fear": 6, "confuse": 7,
	"blind": 7, "seal": 6, "chill": 4, "weak": 4.5, "expose": 4.5, "wet": 2,
	"wound": 3, "wither": 7, "static": 5, "root": 4, "tag": 7.5, "dream": 5, "flow": 7, "keen": 4.5, "evasion": 9, "thorns": 6, "kindled": 6, "warlord": 8,
	"opening": 5, "bulwark": 6.5, "swift": 6.5, "warded": 3,
	"echo": 13, "candle": 14, "poised": 12, "guard": 11, "smoke": 12, "veil": 7, "mirror": 9, "regen": 7, "haste": 5, "fury": 6, "steady": 1.5,
}

// quickWorth is what it is worth that the next turn comes sooner.
const quickWorth = 10

// think chooses a technique and a target. The lower temper is, the more often
// the best option is taken. It serves enemies, bots and players who ran out of time.
func (c *core) think(a *Fighter, foes, team []*Fighter, temper float64) (id, target string) {
	if a.Status["charging"] > 0 {
		return "thunderfall", foes[0].Side
	}
	type option struct {
		id, target string
		v          float64
	}
	var opts []option
	best := math.Inf(-1)
	add := func(o option) { opts = append(opts, o); best = max(best, o.v) }
	threat := 0.0 // how much is likely to come back
	for _, f := range foes {
		threat += .55 + .9*float64(f.Energy)/float64(f.MaxEnergy)
	}
	price := .30 * (1 - float64(a.Energy)/(1.7*float64(a.MaxEnergy)))
	seen := map[string]bool{}
	ways := append([]MoveSlot{{ID: Focus, Rank: 1}}, a.Moves...)
	for _, id := range PouchList {
		if a.Pouch[id] > 0 {
			ways = append(ways, MoveSlot{ID: id, Rank: 1})
		}
	}
	for _, m := range ways {
		if seen[m.ID] || !CanUse(a, m.ID) {
			continue
		}
		seen[m.ID] = true
		t, rank, _ := a.move(m.ID)
		base := price * (float64(min(t.Gain, a.MaxEnergy-a.Energy+CostOf(a, t))) - float64(CostOf(a, t)))
		base += c.selfWorth(a, team, t, rank, threat)
		if t.Quick {
			base += quickWorth
		}
		if t.Rewind > 0 {
			for k, n := range a.Cooldowns {
				if k != m.ID {
					base += 3 * float64(min(n, t.Rewind))
				}
			}
		}
		if !t.Attack {
			add(option{m.ID, "", base})
			continue
		}
		for _, f := range foes {
			v := base + c.hitWorth(a, f, t, rank)
			if t.Area == "enemies" {
				for _, o := range foes {
					if o != f {
						v += c.hitWorth(a, o, t, rank)
					}
				}
			}
			add(option{m.ID, f.Side, v})
			if t.Area == "enemies" {
				break
			}
		}
	}
	total := 0.0
	for i := range opts {
		opts[i].v = math.Exp((opts[i].v - best) / temper)
		total += opts[i].v
	}
	r := c.rng.Float64() * total
	for _, o := range opts {
		if r -= o.v; r <= 0 {
			return o.id, o.target
		}
	}
	return opts[0].id, opts[0].target
}

func (c *core) selfWorth(a *Fighter, team []*Fighter, t Technique, rank int, threat float64) float64 {
	v := -float64(t.Blood) * 1.1
	who := []*Fighter{a}
	if t.Area == "team" {
		who = team
	}
	for _, f := range who {
		missing := float64(f.MaxHP - f.HP)
		if t.Heal > 0 {
			h := min(missing, float64(t.Heal)*RankMultiplier(rank)*(1+t.Might)*f.appetite()) * (.6 + .6*missing/float64(f.MaxHP))
			if f.Status["wound"] > 0 {
				h = 0
			}
			v += h
		}
		if t.Cleanse {
			for id, n := range f.Status {
				if !Conditions[id].Good && id != "blackfire" {
					v += worth[id] * float64(min(n, 3)) * .8
				}
			}
		}
		for _, e := range t.Effects {
			if !e.Self || f.Status[e.ID] > 0 {
				continue
			}
			w := worth[e.ID] * float64(e.Turns)
			switch e.ID {
			case "candle": // only worth its while when the end is near
				w = 0
				if f.HP < 45 {
					w = worth[e.ID] * threat * 1.4
				}
			case "echo":
				w = worth[e.ID]
			case "guard", "smoke", "mirror", "poised":
				w = worth[e.ID] * threat
				if e.ID == "guard" && f.Last == t.ID {
					w *= .45
				}
			case "veil":
				w = worth[e.ID] * threat * 1.3
			case "flow":
				w = min(w, float64(f.Energy)*.5) * threat
			case "evasion", "thorns", "bulwark", "swift", "warded":
				w *= threat
			case "regen":
				w *= .3 + missing/float64(f.MaxHP)
			case "charging":
				w = 30
			}
			v += w
		}
	}
	return v
}

func (c *core) hitWorth(a, d *Fighter, t Technique, rank int) float64 {
	t = t.wheel(d)
	_, boost := combo(t, d)
	dmg := float64(t.Lo+t.Hi) / 2 * float64(t.Hits) * power(a, d, t, rank) * boost
	effects := 1.0
	if a.Status["echo"] > 0 && t.Hits > 0 {
		dmg *= 1 + echoShare
	}
	if d.Status["poised"] > 0 {
		dmg *= .5
	}
	if name, _ := combo(t, d); name == "Blast" {
		dmg += float64(6 + 5*d.Status["poison"])
	}
	if d.Status["guard"] > 0 && !t.Shatter && t.Pierce != "full" {
		effects = 0
		dmg *= d.lets(t)
	}
	v := min(dmg, float64(d.HP)) * (1 + t.Leech*.6)
	if dmg >= float64(d.HP) && d.Status["candle"] == 0 {
		v += 40
	} else {
		v += 8 * (1 - float64(d.HP)/float64(d.MaxHP))
	}
	if t.Hits > 0 && d.Status["sleep"] > 1 { // let them lie while there is something better to do
		v -= 10
	}
	list := t.Effects
	if w := a.Look.Arm(); t.ID == "strike" {
		v += w.Leech*dmg*.6 + float64(w.Drain)*.3
		if w.Effect.ID != "" {
			list = []Effect{w.Effect}
		}
	}
	for _, e := range list {
		if e.Self || d.Status[e.ID] > 0 {
			continue
		}
		w := worth[e.ID] * float64(e.Turns)
		if e.Chance > 0 {
			w *= e.Chance
		}
		for _, id := range losesTurn {
			if e.ID == id && d.Status["steady"]+d.Status["stun"]+d.Status["freeze"]+d.Status["sleep"] > 0 {
				w = 0
			}
		}
		v += w * effects
	}
	v += float64(min(t.Drain, d.Energy)) * .3
	if t.Delay > 0 {
		for _, m := range d.Moves {
			if d.Cooldowns[m.ID] > 0 {
				v += .8 * effects * float64(t.Delay)
			}
		}
		v += 1.5 * effects * float64(t.Delay) // and the one that was ready
	}
	if t.Disperse || t.Steal {
		share := .8
		if t.Steal {
			share = 1.5
		}
		for id, n := range d.Status {
			if Conditions[id].Good && id != "steady" {
				v += worth[id] * float64(min(n, 3)) * share
			}
		}
	}
	if t.Pass {
		for id, n := range a.Status {
			if !Conditions[id].Good && id != "blackfire" {
				v += worth[id] * float64(min(n, 3)) * (.8 + effects)
			}
		}
	}
	if d.Status["poised"] > 0 {
		v -= float64(parryLo)
	}
	if d.Status["thorns"] > 0 {
		v -= dmg * .3
	}
	if d.Status["flow"] > 0 {
		v -= min(dmg*.5, float64(d.Energy)) * .5
	}
	if t.Interrupt && d.Status["charging"] > 0 {
		v += 35
	}
	if a.Status["dream"] > 0 && t.Hits > 0 { // better to wake up with something small
		return -min(dreamHeal, dmg/2) - 2
	}
	switch {
	case d.Status["mirror"] > 0:
		v = -.4 * v
	case t.Sure:
	case d.Status["veil"] > 0:
		v = 1
	case d.Status["smoke"] > 0:
		v *= .35
	case a.Status["blind"] > 0:
		v *= .55
	default:
		v *= 1 - agility(a, d)
	}
	if a.Status["bleed"] > 0 {
		v -= bleedLoss
	}
	if a.Status["static"] > 0 {
		v -= 6
	}
	return v
}
