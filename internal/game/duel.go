package game

import (
	"errors"
	"math/rand/v2"
)

// Duel is a fight between two teams of one or two fighters, each controlled by
// a person or a bot. It uses the same techniques and rules as missions.
type Duel struct {
	Mode     string     `json:"mode"` // "1v1" or "2v2"
	Turn     int        `json:"turn"`
	Active   string     `json:"active"` // side whose turn it is
	Phase    string     `json:"phase"`  // "play" or "over"
	Winner   string     `json:"winner,omitempty"`
	Fighters []*Fighter `json:"fighters"` // in turn order: a1, b1, a2, b2

	rng    *rand.Rand
	events []Event
}

// DuelHP is every fighter's health in a duel, so levels don't decide fights.
const DuelHP = 160

// DuelEntry is one participant.
type DuelEntry struct {
	Name  string
	Skin  string
	Moves []MoveSlot
}

var (
	ErrNotYourTurn = errors.New("it is not your turn")
	ErrBadTarget   = errors.New("pick an opponent who is still standing")
)

// DuelSides lists the seats of a mode in turn order.
func DuelSides(mode string) []string {
	if mode == "2v2" {
		return []string{"a1", "b1", "a2", "b2"}
	}
	return []string{"a1", "b1"}
}

// NewDuel builds the opening state. entries follow DuelSides order.
func NewDuel(mode string, entries []DuelEntry, rng *rand.Rand) (*Duel, []Event, error) {
	sides := DuelSides(mode)
	if len(entries) != len(sides) {
		return nil, nil, errors.New("wrong number of fighters")
	}
	d := &Duel{Mode: mode, Turn: 1, Phase: "play", rng: rng}
	for i, e := range entries {
		skin, ok := SkinByID(e.Skin)
		if !ok {
			skin = Skins[0]
		}
		if len(e.Moves) == 0 {
			return nil, nil, errors.New("equip at least one technique")
		}
		energy := 18
		if i > 0 { // going second is worth a little head start
			energy = 28
		}
		d.Fighters = append(d.Fighters, &Fighter{Side: sides[i], Team: sides[i][:1], Kind: skin.ID, Name: e.Name, Title: skin.Title,
			Style: skin.Style, Palette: skin.ID, MaxHP: DuelHP, HP: DuelHP, Energy: energy, Power: 1, Counter: 4,
			Cooldowns: map[string]int{}, Moves: e.Moves})
	}
	d.Active = d.Fighters[0].Side
	d.begin(d.Fighters[0])
	return d, d.take(), nil
}

// Fighter returns the fighter on a side, or nil.
func (d *Duel) Fighter(side string) *Fighter {
	for _, f := range d.Fighters {
		if f.Side == side {
			return f
		}
	}
	return nil
}

func (d *Duel) take() []Event { ev := d.events; d.events = nil; return ev }

func (d *Duel) push(e Event) {
	e.Turn, e.Snap = d.Turn, nil
	e.Snaps = map[string]FighterSnap{}
	for _, f := range d.Fighters {
		e.Snaps[f.Side] = snapOf(f)
	}
	d.events = append(d.events, e)
}

// run lets the mission engine resolve something and adopts its events.
func (d *Duel) run(fn func(b *Battle)) {
	b := &Battle{S: &State{}, rng: d.rng}
	fn(b)
	for _, e := range b.Events {
		d.push(e)
	}
}

func (d *Duel) team(team string, alive bool) []*Fighter {
	var out []*Fighter
	for _, f := range d.Fighters {
		if f.Team == team && (!alive || f.HP > 0) {
			out = append(out, f)
		}
	}
	return out
}

func otherTeam(t string) string {
	if t == "a" {
		return "b"
	}
	return "a"
}

// Move plays a technique for the active side and advances to the next fighter
// who can act. target may be empty for techniques that need none, or to let the
// first standing opponent be hit.
func (d *Duel) Move(side, id, target string) ([]Event, error) {
	if d.Phase != "play" {
		return nil, ErrOver
	}
	if side != d.Active {
		return nil, ErrNotYourTurn
	}
	a := d.Fighter(side)
	if _, ok := rankOf(a, id); !ok {
		return nil, ErrUnknownMove
	}
	if !CanUse(a, id) {
		return nil, ErrCannotUse
	}
	foes := d.team(otherTeam(a.Team), true)
	pick := 0
	if target != "" && Techniques[id].Attack {
		pick = -1
		for i, f := range foes {
			if f.Side == target {
				pick = i
			}
		}
		if pick < 0 {
			return nil, ErrBadTarget
		}
	}
	targets := []*Fighter{foes[pick]}
	if Techniques[id].Area == "enemies" {
		for i, f := range foes {
			if i != pick {
				targets = append(targets, f)
			}
		}
	}
	before := d.standing()
	d.run(func(b *Battle) { b.resolve(a, targets, d.team(a.Team, true), id) })
	d.fallen(before)
	if !d.checkOver() {
		d.next()
	}
	return d.take(), nil
}

// Concede knocks a fighter out, for players who leave mid-duel.
func (d *Duel) Concede(side string) []Event {
	f := d.Fighter(side)
	if d.Phase != "play" || f == nil || f.HP <= 0 {
		return nil
	}
	before := d.standing()
	f.HP = 0
	d.fallen(before)
	if !d.checkOver() && d.Active == side {
		d.next()
	}
	return d.take()
}

func (d *Duel) standing() map[string]bool {
	m := map[string]bool{}
	for _, f := range d.Fighters {
		m[f.Side] = f.HP > 0
	}
	return m
}

func (d *Duel) fallen(before map[string]bool) {
	for _, f := range d.Fighters {
		if before[f.Side] && f.HP <= 0 {
			f.Status = Status{}
			d.push(Event{Kind: "ko", Actor: f.Side})
		}
	}
}

func (d *Duel) checkOver() bool {
	if d.Phase == "over" {
		return true
	}
	a, b := len(d.team("a", true)), len(d.team("b", true))
	if a > 0 && b > 0 {
		return false
	}
	d.Phase, d.Winner = "over", "a"
	if a == 0 {
		// If a counter drops both at once, the side that was attacked wins.
		d.Winner = "b"
		if b == 0 && d.Active[:1] == "b" {
			d.Winner = "a"
		}
	}
	d.push(Event{Kind: "end", Winner: d.Winner})
	return true
}

func (d *Duel) begin(f *Fighter) {
	d.run(func(b *Battle) { b.turnStart(f) })
}

// next hands the turn to the following fighter, skipping the fallen and the stunned.
func (d *Duel) next() {
	i := 0
	for j, f := range d.Fighters {
		if f.Side == d.Active {
			i = j
		}
	}
	for guard := 0; guard < 32; guard++ {
		i++
		if i == len(d.Fighters) {
			i = 0
			d.Turn++
		}
		f := d.Fighters[i]
		if f.HP <= 0 {
			continue
		}
		d.Active = f.Side
		before := d.standing()
		d.begin(f)
		d.fallen(before)
		if d.checkOver() {
			return
		}
		if f.HP <= 0 {
			continue
		}
		if f.Status.Stun {
			f.Status.Stun = false
			d.push(Event{Kind: "skip", Actor: f.Side})
			continue
		}
		return
	}
}

// BotMove chooses a sensible technique and target for a side. It is used for
// bots and for players who run out of time.
func (d *Duel) BotMove(side string) (id, target string) {
	a := d.Fighter(side)
	foes := d.team(otherTeam(a.Team), true)
	mates := d.team(a.Team, true)
	if len(foes) == 0 {
		return Focus, ""
	}
	t := foes[0]
	for _, f := range foes {
		if f.HP < t.HP {
			t = f
		}
	}
	if len(foes) > 1 && d.rng.Float64() < .25 {
		t = foes[d.rng.IntN(len(foes))]
	}
	hurt := float64(a.HP) / float64(a.MaxHP)
	need := 0.0
	for _, m := range mates {
		need += 1 - float64(m.HP)/float64(m.MaxHP)
	}
	type opt struct {
		id string
		w  float64
	}
	opts := []opt{{Focus, .15}}
	for _, m := range a.Moves {
		if !CanUse(a, m.ID) {
			continue
		}
		tech, w := Techniques[m.ID], 1.0
		switch m.ID {
		case "guard":
			w = .5 + (1-hurt)*1.2
		case "smoke":
			w = .6
		case "meditate":
			w = (1 - hurt) * 4
		case "springrain":
			w = need * 3
		case "strike":
			w = 1.6
		default:
			w = 1 + float64(tech.Cost)/22
		}
		if tech.Attack && t.Status.Guard && m.ID != "windblade" && m.ID != "stonefang" && m.ID != "phoenix" && m.ID != "voidlotus" {
			w *= .4
		}
		if tech.Area == "enemies" && len(foes) > 1 {
			w *= 1.6
		}
		opts = append(opts, opt{m.ID, w})
	}
	total := 0.0
	for _, o := range opts {
		total += o.w
	}
	r := d.rng.Float64() * total
	for _, o := range opts {
		if r -= o.w; r <= 0 {
			return o.id, t.Side
		}
	}
	return Focus, t.Side
}
