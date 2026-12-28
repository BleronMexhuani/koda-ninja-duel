package game

import (
	"maps"
	"math"
	"math/rand/v2"
	"slices"
)

// MoveSlot is a technique a fighter brings into battle, with its rank.
type MoveSlot struct {
	ID   string `json:"id"`
	Rank int    `json:"rank"`
	Form string `json:"form,omitempty"` // how it is performed
	Awake bool  `json:"awake,omitempty"` // it has grown into something greater
}

// Fighter is one participant in a battle.
type Fighter struct {
	Gauge float64 `json:"gauge,omitempty"` // see tempo.go
	Swift float64 `json:"swift,omitempty"` // born faster or slower than others

	Side      string         `json:"side"` // "p" or "e" in missions; "a1", "b1", "a2", "b2" in duels
	Team      string         `json:"team,omitempty"`
	Kind      string         `json:"kind"` // "player" or an enemy id
	Name      string         `json:"name"`
	Title     string         `json:"title,omitempty"`
	Look      Look           `json:"look"`
	MaxHP     int            `json:"maxHp"`
	HP        int            `json:"hp"`
	Energy    int            `json:"energy"`
	MaxEnergy int            `json:"maxEnergy,omitempty"` // how much it can hold, see tempo.go
	Power     float64        `json:"power"`
	Stance    string         `json:"stance,omitempty"` // the nature it used last
	Status    Status         `json:"status"`
	Cooldowns map[string]int `json:"cooldowns"`
	Moves     []MoveSlot     `json:"moves"`
	Paths     Paths          `json:"paths,omitempty"` // nature training
	PetIn     int            `json:"petIn,omitempty"` // turns until its pet acts
	PetBig    bool           `json:"petBig,omitempty"` // and whether it will be the big one
	Member    bool           `json:"member,omitempty"` // wears the crest of the Storm Circle
	Boons     Boons          `json:"boons,omitempty"`  // what its eyes and clothes give
	Grade     int            `json:"grade,omitempty"`  // Genin, Chunin or Jonin
	Pouch     map[string]int `json:"pouch,omitempty"`  // things it carries, see items.go
	Last      string         `json:"last,omitempty"`   // what it did last
	Streak    int            `json:"streak,omitempty"` // and how often in a row before that
	Healed    int            `json:"healed,omitempty"` // times it was healed by a technique or a thing
	Spare     float64        `json:"spare,omitempty"`  // part of a point of energy, kept for the next turn
	Lost      int            `json:"lost,omitempty"`   // turns it has just lost in a row
}

// Hit is one landed (or missed) blow, in the order the client should animate it.
type Hit struct {
	Target      string   `json:"target"`
	Amount      int      `json:"amount"`
	Crit        bool     `json:"crit,omitempty"`
	Guarded     bool     `json:"guarded,omitempty"`
	Held        int      `json:"held,omitempty"` // damage a guard kept away
	Slipped     []string `json:"slipped,omitempty"` // conditions that were only a chance, and didn't take
	Pushed      bool     `json:"pushed,omitempty"` // steady: not held, but the next turn comes later
	Miss        string   `json:"miss,omitempty"` // "smoke", "veil", "blind", "dodge" or "down"
	Edge        int      `json:"edge,omitempty"` // 1 stronger nature, -1 weaker
	Combo       string   `json:"combo,omitempty"`
	Woke        bool     `json:"woke,omitempty"`
	Effects     []Effect `json:"effects,omitempty"`  // conditions left on the target
	Resisted    []string `json:"resisted,omitempty"` // conditions it stood firm against
	Drain       int      `json:"drain,omitempty"`
	Broke       bool     `json:"broke,omitempty"`
	ShieldBreak bool     `json:"shieldBreak,omitempty"`
	Counter     int      `json:"counter,omitempty"`  // damage a guard gave back
	Shock       int      `json:"shock,omitempty"`    // damage a gathering storm gave back
	Reflect     int      `json:"reflect,omitempty"`  // damage a mirror gave back
	Thorn       int      `json:"thorn,omitempty"`    // damage thorns or earth training gave back
	Flow        int      `json:"flow,omitempty"`     // damage paid with energy
	Stripped    []string `json:"stripped,omitempty"` // good conditions that were torn off
	Back        []Effect `json:"back,omitempty"`     // conditions that hit the attacker instead
	Spirit      bool     `json:"spirit,omitempty"`   // struck by the giant around the attacker
	Dream       int      `json:"dream,omitempty"`    // health the target gained, because the blow was only butterflies
	Moth        bool     `json:"moth,omitempty"`     // the blow was only butterflies
	Echo        bool     `json:"echo,omitempty"`     // the second strike of an echo
	Parry       int      `json:"parry,omitempty"`    // damage a waiting blade dealt first
	Stolen      bool     `json:"stolen,omitempty"`   // what was stripped went to the attacker
	Delayed     []string `json:"delayed,omitempty"`  // techniques that have to rest longer
	Cracked     bool     `json:"cracked,omitempty"`  // a big technique went through a guard and broke it
	Opening     bool     `json:"opening,omitempty"`  // the guard held and leaves the target a chance
	Saved       bool     `json:"saved,omitempty"`    // the last candle kept the target standing
	Nature      string   `json:"nature,omitempty"`   // the nature a turning wheel stopped on
}

// Heal restores health to one side.
type Heal struct {
	Target string `json:"target"`
	Amount int    `json:"amount"`
}

// Tick is what a condition did at the start of a turn. Healing is negative.
type Tick struct {
	ID     string `json:"id"`
	Amount int    `json:"amount"`
}

// Buff is a condition a technique gave to the caster's own side.
type Buff struct {
	Target string `json:"target"`
	ID     string `json:"id"`
	Turns  int    `json:"turns"`
}

// FighterSnap is the part of a fighter that changes during a battle.
type FighterSnap struct {
	HP        int            `json:"hp"`
	Energy    int            `json:"energy"`
	Stance    string         `json:"stance,omitempty"`
	Status    Status         `json:"status"`
	Cooldowns map[string]int `json:"cooldowns"`
	PetIn     int            `json:"petIn,omitempty"`
	PetBig    bool           `json:"petBig,omitempty"`
	Gauge     float64        `json:"gauge"` // how close the next turn is, up to 1000
	Speed     float64        `json:"speed"`
	Last      string         `json:"last,omitempty"`
	Streak    int            `json:"streak,omitempty"`
	Healed    int            `json:"healed,omitempty"`
	Pouch     map[string]int `json:"pouch,omitempty"`
}

// Event is something the client plays back, in order.
type Event struct {
	Kind     string   `json:"kind"` // turnStart, move, pet, skip, confused, ko, end
	Actor    string   `json:"actor,omitempty"`
	Turn     int      `json:"turn,omitempty"`
	Move     string   `json:"move,omitempty"`
	Target   string   `json:"target,omitempty"`
	Why      string   `json:"why,omitempty"` // the condition that cost a turn
	Big      bool     `json:"big,omitempty"` // a pet did the second, bigger thing it can do
	Gain     int      `json:"gain,omitempty"`
	Ticks    []Tick   `json:"ticks,omitempty"`
	Ended    []string `json:"ended,omitempty"` // conditions that wore off
	Bleed    int      `json:"bleed,omitempty"`
	Blood    int      `json:"blood,omitempty"`
	Static   int      `json:"static,omitempty"`   // energy an attack cost a fighter full of static
	Sting    int      `json:"sting,omitempty"`    // and health
	Washed   string   `json:"washed,omitempty"`   // a condition that was washed off
	Kindled  bool     `json:"kindled,omitempty"`  // the caster caught fire for its next attack
	Rewound  bool     `json:"rewound,omitempty"`  // the caster's cooldowns moved on
	Cleansed []string `json:"cleansed,omitempty"` // sides that were cleared
	Hits     []Hit    `json:"hits,omitempty"`
	Heals    []Heal   `json:"heals,omitempty"`
	Buffs    []Buff   `json:"buffs,omitempty"`
	Winner   string   `json:"winner,omitempty"`

	Snaps map[string]FighterSnap `json:"snaps,omitempty"` // every fighter after the event
}

// Dusk is the round after which the arena itself starts to wear everyone
// down, a little more each round, so no fight goes on forever.
const Dusk = 18

const (
	burnTick, blackTick, poisonTick, bleedLoss = 5, 9, 4, 7
	regenTick, guardCounter, stormShock        = 7, 4, 3
	sealCost                                   = 40
	staticLoss, staticSting                    = 10, 4
	warlordBlow                                = 8
	tagBlast                                   = 18
	dreamHeal                                  = 16
	parryLo, parryHi                           = 17, 21
	echoShare                                  = .5
)

// wards end at the start of their owner's turn. Everything else counts the
// owner's turns and drops at the end of each.
var wards = map[string]bool{"guard": true, "smoke": true, "veil": true, "mirror": true, "candle": true, "poised": true}

// fuse burns down at the start of its owner's turn and goes off when it is over.
const fuse = "tag"

// core resolves turns and techniques for missions and duels alike.
type core struct {
	rng  *rand.Rand
	turn int
	push func(Event)
}

func snapOf(f *Fighter) FighterSnap {
	cd := map[string]int{}
	for k, v := range f.Cooldowns {
		if v > 0 {
			cd[k] = v
		}
	}
	return FighterSnap{HP: f.HP, Energy: f.Energy, Stance: f.Stance, Status: f.Status.copy(), Cooldowns: cd, PetIn: f.PetIn, PetBig: f.PetBig, Gauge: math.Round(f.Gauge), Speed: f.Speed(), Last: f.Last, Streak: f.Streak, Healed: f.Healed, Pouch: maps.Clone(f.Pouch)}
}

func (f *Fighter) ready() {
	if f.Status == nil {
		f.Status = Status{}
	}
	if f.MaxEnergy == 0 { // fights stored before the pool grew
		f.MaxEnergy = basePool
	}
	if f.Cooldowns == nil {
		f.Cooldowns = map[string]int{}
	}
}

func (f *Fighter) hurt(n int) int {
	if f.Status["candle"] > 0 {
		n = min(n, f.HP-1)
	}
	n = max(0, min(n, f.HP))
	f.HP -= n
	return n
}

// move finds a technique in the form a fighter performs it, and its rank.
// Techniques nobody taught them come back as they are.
func (f *Fighter) move(id string) (t Technique, rank int, ok bool) {
	for _, m := range f.Moves {
		if m.ID == id {
			return In(id, m.Form, m.Awake), max(1, m.Rank), true
		}
	}
	return Techniques[id], 1, id == Focus || id == Wait || f.Pouch[id] > 0 // everyone can always catch their breath
}

// CostOf is the energy a technique takes from a fighter right now.
func CostOf(f *Fighter, t Technique) int {
	if f.Status["wither"] > 0 {
		return (t.Cost*3 + 1) / 2
	}
	return t.Cost
}

// CanUse reports whether a fighter can use a technique right now.
func CanUse(f *Fighter, id string) bool {
	t, _, _ := f.move(id)
	if t.ID == "" || f.Energy < CostOf(f, t) || f.Cooldowns[id] > 0 || t.School == "item" && f.Pouch[id] < 1 {
		return false
	}
	if f.Status["seal"] > 0 && t.Cost >= sealCost || f.Status["root"] > 0 && t.Melee {
		return false
	}
	return t.Blood == 0 || f.HP > t.Blood
}

// begin starts a fighter's turn: wards end, energy returns, conditions bite.
func (c *core) begin(f *Fighter) {
	f.ready()
	ev := Event{Kind: "turnStart", Actor: f.Side}
	for _, id := range []string{"guard", "smoke", "veil", "mirror", "candle", "poised"} {
		if f.Status[id] > 0 {
			if f.Status[id]--; f.Status[id] == 0 {
				delete(f.Status, id)
				ev.Ended = append(ev.Ended, id)
			}
		}
	}
	flow := f.Boons["energy"] + f.Spare // parts of a point are kept for the next turn
	gain := int(math.Floor(flow + .001))
	f.Spare = math.Round((flow-float64(gain))*1000) / 1000
	gain += turnEnergy + int(f.Paths["water"]/5+.001)
	if f.Kind != "player" { // who waits for you in a mission has more health and strength instead
		gain -= turnEnergy - foeEnergy
	}
	if f.Status["haste"] > 0 {
		gain += 10
	}
	if f.Status["chill"] > 0 {
		gain /= 2
	}
	before := f.Energy
	f.Energy = min(f.MaxEnergy, f.Energy+gain)
	ev.Gain = f.Energy - before
	for k, v := range f.Cooldowns {
		if v > 0 {
			f.Cooldowns[k] = v - 1
		}
	}
	tick := func(id string, n int) {
		if n = f.hurt(n); n > 0 {
			ev.Ticks = append(ev.Ticks, Tick{id, n})
		}
	}
	if w := .007*f.Paths["water"] + f.Boons["wash"]; w > 0 && c.rng.Float64() < w {
		if id := worst(f); id != "" {
			delete(f.Status, id)
			ev.Washed = id
			if f.mastered("water") {
				if h := c.heal(f, 6); h.Amount > 0 {
					ev.Ticks = append(ev.Ticks, Tick{"well", -h.Amount})
				}
			}
		}
	}
	if f.Status["regen"] > 0 {
		if h := c.heal(f, regenTick); h.Amount > 0 {
			ev.Ticks = append(ev.Ticks, Tick{"regen", -h.Amount})
		}
	}
	for _, d := range []Tick{{"burn", burnTick}, {"blackfire", blackTick}, {"poison", poisonTick}} {
		if f.Status[d.ID] > 0 {
			tick(d.ID, d.Amount)
		}
	}
	if f.Status[fuse] > 0 {
		if f.Status[fuse]--; f.Status[fuse] == 0 {
			delete(f.Status, fuse)
			tick(fuse, tagBlast)
		}
	}
	if c.turn > Dusk {
		tick("dusk", 3*(c.turn-Dusk))
	}
	c.push(ev)
}

// finish counts a fighter's conditions down at the end of its turn.
func (c *core) finish(f *Fighter) (ended []string) {
	for id := range Conditions {
		n := f.Status[id]
		if n == 0 || wards[id] || id == "charging" || id == fuse {
			continue
		}
		if n == 1 {
			delete(f.Status, id)
			ended = append(ended, id)
		} else {
			f.Status[id] = n - 1
		}
	}
	return ended
}

// lost reports whether a fighter can't act this turn, and ends the turn if so.
func (c *core) lost(f *Fighter) bool {
	why := ""
	for _, id := range losesTurn {
		if f.Status[id] > 0 {
			why = id
		}
	}
	if why == "" && f.Status["fear"] > 0 && f.Status["steady"] == 0 && c.rng.Float64() < 1.0/3 {
		why = "fear"
	}
	if why == "" {
		return false
	}
	delete(f.Status, "charging")
	delete(f.Status, "stun")
	delete(f.Status, "freeze")
	c.finish(f)
	f.regain()
	c.push(Event{Kind: "skip", Actor: f.Side, Why: why})
	return true
}

// regain steadies somebody who has just lost a turn, whatever took it: nobody
// is held twice in a row. Only a sleep that goes on may take a second turn,
// and nothing takes a third.
func (f *Fighter) regain() {
	if f.Lost++; f.Lost > 1 {
		delete(f.Status, "sleep")
	}
	if f.Status["sleep"] == 0 {
		f.Status["steady"] = max(f.Status["steady"], 1)
	}
}

func (c *core) heal(f *Fighter, n int) Heal {
	n = int(math.Round(float64(n) * (1 + f.Boons["heal"])))
	if f.Status["poison"] > 0 {
		n /= 2
	}
	if f.Status["wound"] > 0 {
		n = 0
	}
	n = max(0, min(n, f.MaxHP-f.HP))
	f.HP += n
	return Heal{Target: f.Side, Amount: n}
}

// put leaves a condition on a fighter. actor is the one whose turn it is: its
// own conditions get one turn more, because this turn is about to be counted.
func (c *core) put(f, actor *Fighter, e Effect) bool {
	for _, id := range losesTurn {
		if e.ID == id && (f.Status["steady"] > 0 || f.Status["stun"]+f.Status["freeze"]+f.Status["sleep"] > 0) {
			return false
		}
	}
	if f != actor && illusion(e.ID) && f.Boons["will"] > 0 && c.rng.Float64() < f.Boons["will"] {
		return false
	}
	if e.ID == fuse && f.Status[fuse] > 0 { // a second seal doesn't slow the first one down
		return true
	}
	n := e.Turns
	if f == actor && !wards[e.ID] && e.ID != fuse {
		n++
	}
	f.Status[e.ID] = max(f.Status[e.ID], n)
	return true
}

func cleanse(f *Fighter) bool {
	any := false
	for id := range f.Status {
		if !Conditions[id].Good && id != "blackfire" {
			delete(f.Status, id)
			any = true
		}
	}
	return any
}

// shed takes every condition off a fighter that can be handed on.
func (f *Fighter) shed() Status {
	out := Status{}
	for id, n := range f.Status {
		if !Conditions[id].Good && id != "blackfire" {
			out[id] = n
			delete(f.Status, id)
		}
	}
	return out
}

// pass leaves the conditions somebody shed on a target. A guard keeps them off.
func (c *core) pass(a, d *Fighter, burden Status, h *Hit) {
	if d.HP <= 0 || h.Guarded || h.Miss != "" || h.Reflect > 0 {
		return
	}
	for _, id := range sorted(burden) {
		e := Effect{ID: id, Turns: burden[id]}
		if c.put(d, a, e) {
			h.Effects = append(h.Effects, e)
		} else {
			h.Resisted = append(h.Resisted, id)
		}
	}
}

func sorted(s Status) []string {
	var out []string
	for id := range s {
		out = append(out, id)
	}
	slices.Sort(out)
	return out
}

// combo works out what a technique sets off on a target: how much stronger it
// gets, and the name of the reaction.
func combo(t Technique, d *Fighter) (name string, mult float64) {
	has := func(id string) bool { return d.Status[id] > 0 }
	switch {
	case has("freeze") && (t.Element == "steel" || t.Element == "earth") && t.Hits > 0:
		return "Shatter", 1.5
	case has("wet") && t.Element == "storm" && t.Hits > 0:
		return "Conduct", 1.25
	case has("poison") && t.Element == "fire" && t.Hits > 0:
		return "Blast", 1
	case has("burn") && t.Element == "wind" && t.Hits > 0:
		return "Wildfire", 1.1
	case has("burn") && t.Element == "water" && t.Hits > 0:
		return "Steam", 1
	}
	return "", 1
}

// power is the multiplier on a technique's damage before the target's defences.
func power(a, d *Fighter, t Technique, rank int) float64 {
	v := a.Power * RankMultiplier(rank)
	if a.Status["fury"] > 0 {
		v *= 1.25
	}
	if a.Status["weak"] > 0 {
		v *= .75
	}
	if a.Status["kindled"] > 0 {
		v *= 1.3
	}
	v *= (1 + .005*a.Paths["fire"]) * (1 + .01*a.Paths[t.Element])
	if a.Status["opening"] > 0 {
		v *= 1.25
	}
	if d.Status["bulwark"] > 0 {
		v *= .7
	}
	v *= stale(a, t)
	v *= (1 + t.Might) * (1 + a.Boons["might"]) * (1 - d.Boons["tough"])
	if natureOf(t.Element) >= 0 {
		v *= (1 + a.Boons[t.Element]) * (1 - d.Boons["no:"+t.Element]) * (1 + a.Boons["natures"])
		if d.Status["warded"] > 0 {
			v *= .55
		}
	} else if t.Element == "steel" {
		v *= 1 + a.Boons["steel"]
	}
	if d.Status["expose"] > 0 {
		v *= 1.25
	}
	if d.Status["sleep"] > 0 {
		v *= 1.3
	}
	if t.Finish > 0 {
		v *= 1 + t.Finish*(1-float64(d.HP)/float64(d.MaxHP))
	}
	if t.Spite > 0 {
		v *= 1 + t.Spite*(1-float64(a.HP)/float64(a.MaxHP))
	}
	if t.Prey != "" && d.Status[t.Prey] > 0 {
		v *= 1 + preyBonus
	}
	switch natureEdge(t.Element, d.Stance) {
	case 1:
		v *= 1.2
	case -1:
		v *= .85
	}
	return v
}

// stale is what is left of an attack that comes again and again: the opponent has seen it.
// What costs nothing has no secret to give away.
func stale(a *Fighter, t Technique) float64 {
	if a.Last != t.ID || t.Cost == 0 {
		return 1
	}
	if a.Streak == 0 {
		return .82
	}
	return .66
}

// appetite is what healing is still worth to a fighter who has had some. It
// keeps two healers from fighting until dusk.
func (f *Fighter) appetite() float64 { return max(.34, 1-.22*float64(f.Healed)) }

// Limits, so that no build leaves the others without a chance.
const (
	mostDodge = .55
	mostCrit  = .60
	bigBlow   = 60 // energy a technique costs that cracks a guard
)

// agility is a fighter's own chance to dodge what somebody does.
func agility(a, d *Fighter) float64 {
	if d.Status["root"] > 0 {
		return 0
	}
	p := .004*d.Paths["wind"] + d.Boons["dodge"]
	if d.Status["evasion"] > 0 {
		p += .35
	}
	if d.Status["swift"] > 0 {
		p += .15
	}
	return max(0, min(mostDodge, p)-a.Boons["aim"])
}

// wheel turns a technique that adapts to the nature that beats the target.
func (t Technique) wheel(d *Fighter) Technique {
	if n := natureOf(d.Stance); t.Adapt && n >= 0 {
		t.Element = natures[(n+4)%5]
	}
	return t
}

// critical is the chance of a critical hit and how much it multiplies.
func critical(a *Fighter) (chance, mult float64) {
	chance, mult = .1+.01*a.Paths["storm"]+a.Boons["crit"], 1.5+.01*a.Paths["storm"]+a.Boons["edge"]
	if a.Status["keen"] > 0 {
		chance += .25
	}
	return max(0, min(mostCrit, chance)), mult
}

// dodge decides whether an attack misses a target, and why.
func (c *core) dodge(a, d *Fighter, t Technique) string {
	smoke, veil := d.Status["smoke"] > 0 && d.Status["root"] == 0, d.Status["veil"] > 0
	delete(d.Status, "smoke")
	delete(d.Status, "veil")
	switch {
	case t.Sure:
		return ""
	case veil:
		c.put(a, a, Effect{ID: "blind", Turns: 1})
		return "veil"
	case smoke && c.rng.Float64() < .7-a.Boons["aim"]:
		return "smoke"
	case a.Status["blind"] > 0 && c.rng.Float64() < .5-a.Boons["aim"]:
		return "blind"
	}
	if p := agility(a, d); p > 0 && c.rng.Float64() < p {
		if d.mastered("wind") {
			d.Energy = min(d.MaxEnergy, d.Energy+15)
		}
		return "dodge"
	}
	return ""
}

// strikeAt lands every hit of a technique on one target.
func (c *core) strikeAt(a, d *Fighter, mates []*Fighter, t Technique, rank int) (hits []Hit, dealt int) {
	n := max(1, t.Hits)
	if d.HP <= 0 {
		return []Hit{{Target: d.Side, Miss: "down"}}, 0
	}
	effects := t.Effects
	if t = t.wheel(d); t.Adapt && natureOf(t.Element) >= 0 {
		a.Stance = t.Element
	}
	mul := power(a, d, t, rank)
	drain, weapon := t.Drain, Weapon{}
	if t.ID == "strike" {
		if weapon = a.Look.Arm(); weapon.Effect.ID != "" {
			effects = []Effect{weapon.Effect}
		}
		mul *= 1 + weapon.Power
		drain += weapon.Drain
	}
	if a.Status["dream"] > 0 && t.Hits > 0 { // the blow turns into butterflies
		sum := 0.0
		for range n {
			sum += float64(t.Lo+t.Hi) / 2 * mul
		}
		return []Hit{{Target: d.Side, Moth: true, Dream: c.heal(d, min(dreamHeal, int(math.Round(sum/2)))).Amount}}, 0
	}
	mirrored := d.Status["mirror"] > 0
	if !mirrored {
		if why := c.dodge(a, d, t); why != "" {
			for range n {
				hits = append(hits, Hit{Target: d.Side, Miss: why})
			}
			return hits, 0
		}
	}
	name, boost := combo(t, d)
	mul *= boost
	chance, more := critical(a)
	crit := t.Hits > 0 && c.rng.Float64() < chance
	if crit {
		mul *= more
		if a.mastered("storm") {
			drain += 10
		}
	}
	roll := func() float64 {
		if t.Hits == 0 {
			return 0
		}
		return float64(t.Lo+c.rng.IntN(t.Hi-t.Lo+1)) * mul
	}
	if mirrored {
		delete(d.Status, "mirror")
		total := 0.0
		for range n {
			total += roll()
		}
		h := Hit{Target: d.Side, Reflect: a.hurt(int(math.Round(total * .4)))}
		for _, e := range effects {
			if !e.Self && (e.Chance == 0 || c.rng.Float64() < e.Chance) && a.HP > 0 && c.put(a, a, e) {
				h.Back = append(h.Back, e)
			}
		}
		return []Hit{h}, 0
	}
	parry := 0
	if d.Status["poised"] > 0 { // the waiting blade is faster
		delete(d.Status, "poised")
		parry = a.hurt(int(math.Round(float64(parryLo+c.rng.IntN(parryHi-parryLo+1)) * d.Power)))
		mul *= .5
	}

	for i := range n {
		h := Hit{Target: d.Side, Crit: crit}
		if i == 0 {
			h.Parry = parry
			if t.Adapt && natureOf(t.Element) >= 0 {
				h.Nature = t.Element
			}
		}
		if d.HP <= 0 {
			hits = append(hits, Hit{Target: d.Side, Miss: "down"})
			continue
		}
		v := roll()
		if i == 0 {
			h.Edge, h.Combo = natureEdge(t.Element, d.Stance), name
			if t.Hits > 0 && d.Status["sleep"] > 0 {
				delete(d.Status, "sleep")
				h.Woke = true
			}
			switch name {
			case "Shatter":
				delete(d.Status, "freeze")
			case "Conduct":
				delete(d.Status, "wet")
			case "Steam":
				delete(d.Status, "burn")
			case "Blast":
				v += float64(6 + 5*d.Status["poison"])
				delete(d.Status, "poison")
			}
			if t.Disperse || t.Steal {
				for id := range Conditions { // steady hands can't be blown away, nor a storm that is already falling
					if Conditions[id].Good && d.Status[id] > 0 && id != "steady" && id != "charging" {
						if t.Steal {
							left := d.Status[id]
							if !wards[id] { // the turn it is taken in doesn't count
								left++
							}
							a.Status[id] = max(a.Status[id], left)
							h.Stolen = true
						}
						delete(d.Status, id)
						h.Stripped = append(h.Stripped, id)
					}
				}
				slices.Sort(h.Stripped)
			}
			if t.Shatter && d.Status["guard"] > 0 {
				delete(d.Status, "guard")
				h.ShieldBreak = true
			}
			if t.Interrupt && d.Status["charging"] > 0 {
				delete(d.Status, "charging")
				h.Broke = true
			}
		}
		if d.Status["guard"] > 0 && t.Pierce != "full" {
			h.Guarded = true
			whole := v
			v *= d.lets(t)
			h.Held = int(math.Round(whole - v))
		}
		if d.Status["warlord"] > 0 {
			v *= .7
		}
		if d.mastered("earth") && d.HP*3 < d.MaxHP {
			v *= .9
		}
		if t.Hits > 0 {
			if d.Status["flow"] > 0 {
				h.Flow = min(int(v/2), d.Energy)
				d.Energy -= h.Flow
				v -= float64(h.Flow)
			}
			blow := max(1, int(math.Round(v)))
			h.Amount = d.hurt(blow)
			h.Saved = d.Status["candle"] > 0 && h.Amount < blow
			dealt += h.Amount
		}
		if i == n-1 && dealt > 0 && a.HP > 0 && (d.Status["thorns"] > 0 || d.Paths["earth"] > 0 && c.rng.Float64() < .007*d.Paths["earth"]) {
			h.Thorn = a.hurt(max(1, int(math.Round(float64(dealt)*.3))))
		}
		if i == n-1 && d.HP > 0 {
			if !h.Guarded {
				c.leave(a, d, mates, effects, name, &h)
			}
			if drain > 0 {
				dr := drain
				if h.Guarded {
					dr /= 2
				}
				h.Drain = min(dr, d.Energy)
				d.Energy -= h.Drain
			}
			if t.Delay > 0 && !h.Guarded {
				h.Delayed = d.delay(t.Delay)
			}
		}
		if i == n-1 && h.Guarded && d.HP > 0 && t.Hits > 0 {
			if t.Cost >= bigBlow {
				delete(d.Status, "guard")
				h.Cracked = true
			} else if c.put(d, a, Effect{ID: "opening", Turns: 1}) {
				h.Opening = true
			}
		}
		if t.Melee && d.HP > 0 {
			if h.Guarded {
				h.Counter = a.hurt(guardCounter)
			}
			if d.Status["charging"] > 0 {
				h.Shock = a.hurt(stormShock)
			}
		}
		hits = append(hits, h)
	}
	return hits, dealt
}

// delay makes everything that rests wait longer, and sends the dearest technique
// that is ready and knows rest at all to join it.
func (f *Fighter) delay(turns int) (ids []string) {
	ready, cost := "", -1
	for _, m := range f.Moves {
		t, _, _ := f.move(m.ID)
		if t.Cooldown == 0 {
			continue
		}
		if f.Cooldowns[m.ID] > 0 {
			ids = append(ids, m.ID)
		} else if t.Cost > cost {
			ready, cost = m.ID, t.Cost
		}
	}
	if ready != "" {
		ids = append(ids, ready)
	}
	for _, id := range ids {
		f.Cooldowns[id] += turns
	}
	if ready != "" { // its rest is counted from the next turn, like any other
		f.Cooldowns[ready]++
	}
	return ids
}

// lets is the share of a blow that comes through a fighter's guard.
func (f *Fighter) lets(t Technique) float64 {
	switch {
	case t.Pierce == "half":
		return .6
	case t.Cost >= bigBlow, f.Last == "guard" && f.Streak > 0: // too much for it, or the arms are tired
		return .5
	}
	return .3
}

// leave applies a technique's conditions and the aftermath of its combo.
func (c *core) leave(a, d *Fighter, mates []*Fighter, effects []Effect, name string, h *Hit) {
	try := func(f *Fighter, e Effect) {
		if e.Self {
			return
		}
		if e.Chance > 0 && c.rng.Float64() >= e.Chance+a.Boons["luck"] {
			if f == d && (slices.Contains(losesTurn, e.ID) || e.ID == "seal") {
				h.Slipped = append(h.Slipped, e.ID)
			}
			return
		}
		e.Chance = 0
		if c.put(f, a, e) {
			if f == d {
				h.Effects = append(h.Effects, e)
			}
		} else if f == d {
			h.Resisted = append(h.Resisted, e.ID)
			if slices.Contains(losesTurn, e.ID) && f.Status["steady"] > 0 && !h.Pushed { // it stays on its feet, but it stumbles
				f.Gauge, h.Pushed = max(0, f.Gauge-stumble), true
			}
		}
	}
	switch name {
	case "Conduct":
		try(d, Effect{ID: "stun", Turns: 1, Chance: .5})
	case "Steam":
		try(d, Effect{ID: "blind", Turns: 1})
	case "Wildfire":
		left := d.Status["burn"] + 2
		try(d, Effect{ID: "burn", Turns: left})
		for _, m := range mates {
			if m != d && m.HP > 0 {
				try(m, Effect{ID: "burn", Turns: 2})
			}
		}
	}
	for _, e := range effects {
		try(d, e)
	}
}

// act resolves a technique. targets holds the opponents it reaches (the chosen
// one first), foes the whole opposing side and team the caster's, itself included.
func (c *core) act(a *Fighter, targets, foes, team []*Fighter, id string) {
	t, rank, _ := a.move(id)
	if t.Attack && a.Status["confuse"] > 0 && a.Status["steady"] == 0 && c.rng.Float64() < 1.0/3 {
		n := a.hurt(int(math.Round((20 + float64(c.rng.IntN(5))) * a.Power)))
		c.finish(a)
		a.regain()
		c.push(Event{Kind: "confused", Actor: a.Side, Move: id, Hits: []Hit{{Target: a.Side, Amount: n}}})
		return
	}
	a.Lost = 0
	a.Energy -= CostOf(a, t)
	if t.Cooldown > 0 {
		a.Cooldowns[id] = t.Cooldown + 1
	}
	ev := Event{Kind: "move", Actor: a.Side, Move: id, Blood: t.Blood}
	a.HP -= t.Blood
	delete(a.Status, "charging")

	if t.Attack {
		ev.Target = targets[0].Side
		bleeding, static, kindled := a.Status["bleed"] > 0, a.Status["static"] > 0, a.Status["kindled"] > 0
		dreaming := a.Status["dream"] > 0 && t.Hits > 0
		total := 0
		var burden Status
		if t.Pass {
			burden = a.shed()
		}
		echoes := a.Status["echo"] > 0 && t.Hits > 0 && !dreaming
		for _, d := range targets {
			hits, dealt := c.strikeAt(a, d, foes, t, rank)
			if len(burden) > 0 {
				c.pass(a, d, burden, &hits[len(hits)-1])
			}
			ev.Hits = append(ev.Hits, hits...)
			total += dealt
			if echoes && dealt > 0 && d.HP > 0 && a.HP > 0 {
				n := d.hurt(max(1, int(math.Round(float64(dealt)*echoShare))))
				ev.Hits = append(ev.Hits, Hit{Target: d.Side, Amount: n, Echo: true})
				total += n
			}
		}
		if len(burden) > 0 {
			ev.Cleansed = append(ev.Cleansed, a.Side)
		}
		if echoes {
			delete(a.Status, "echo")
		}
		if t.Hits > 0 {
			delete(a.Status, "opening")
		}
		if kindled && t.Hits > 0 {
			delete(a.Status, "kindled")
		}
		if dreaming {
			delete(a.Status, "dream")
		}
		if d := targets[0]; a.Status["warlord"] > 0 && !dreaming && t.Hits > 0 && a.HP > 0 && d.HP > 0 {
			v := float64(warlordBlow+c.rng.IntN(5)) * a.Power
			if d.Status["guard"] > 0 {
				v *= .3
			}
			ev.Hits = append(ev.Hits, Hit{Target: d.Side, Amount: d.hurt(max(1, int(math.Round(v)))), Spirit: true})
		}
		if a.mastered("fire") && t.Hits > 0 && c.rng.Float64() < .2 {
			c.put(a, a, Effect{ID: "kindled", Turns: 2})
			ev.Kindled = true
		}
		leech := t.Leech + a.Boons["leech"]
		if id == "strike" {
			leech += a.Look.Arm().Leech
		}
		if leech > 0 && total > 0 && a.HP > 0 {
			ev.Heals = append(ev.Heals, c.heal(a, max(1, int(float64(total)*leech))))
		}
		standing := false
		for _, d := range foes {
			standing = standing || d.HP > 0
		}
		if bleeding && standing {
			ev.Bleed = a.hurt(bleedLoss)
		}
		if static && standing {
			ev.Static = min(staticLoss, a.Energy)
			a.Energy -= ev.Static
			ev.Sting = a.hurt(staticSting)
		}
	}

	helped := []*Fighter{a}
	if t.Area == "team" {
		helped = team
	}
	for _, f := range helped {
		if f.HP <= 0 {
			continue
		}
		if t.Cleanse && cleanse(f) {
			ev.Cleansed = append(ev.Cleansed, f.Side)
		}
		if t.Heal > 0 {
			h := c.heal(f, int(math.Round(float64(t.Heal)*RankMultiplier(rank)*(1+t.Might)*f.appetite())))
			if h.Amount > 0 {
				f.Healed++
			}
			ev.Heals = append(ev.Heals, h)
		}
		for _, e := range t.Effects {
			if e.Self && c.put(f, a, e) {
				ev.Buffs = append(ev.Buffs, Buff{f.Side, e.ID, e.Turns})
			}
		}
	}
	gain := t.Gain
	if id == "strike" {
		gain += a.Look.Arm().Gain
	}
	a.Energy = min(a.MaxEnergy, a.Energy+gain)
	if t.Rewind > 0 {
		for k, v := range a.Cooldowns {
			if k != id && v > 0 {
				a.Cooldowns[k] = max(0, v-t.Rewind)
				ev.Rewound = true
			}
		}
	}
	if natureOf(t.Element) >= 0 {
		a.Stance = t.Element
	}
	if t.School == "item" {
		a.Pouch[id]--
	}
	if t.Quick {
		a.Gauge = quickKeeps
	}
	if a.Last == id {
		a.Streak++
	} else {
		a.Last, a.Streak = id, 0
	}
	ev.Ended = c.finish(a)
	c.push(ev)
}
