package game

import (
	"errors"
	"math/rand/v2"
	"slices"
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

	events []Event
	clock  float64
	core
}

// DuelHP is every fighter's health in a duel before earth training, so levels don't decide fights.
const DuelHP = 175

// DuelEntry is one participant.
type DuelEntry struct {
	Name  string
	Look  Look
	Moves []MoveSlot
	Paths Paths
	Body  Body
	Pouch []string
	// Member shows the crest. It changes nothing in the fight.
	Member bool
	Grade  int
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
	d := &Duel{Mode: mode, Turn: 1, Phase: "play"}
	d.core = core{rng: rng, turn: 1, push: d.record}
	for i, e := range entries {
		if len(e.Moves) == 0 {
			return nil, nil, errors.New("equip at least one technique")
		}
		paths := e.Paths.ForDuel()
		boons := e.Look.Boons().with(e.Body.ForDuel())
		hp := toughen(DuelHP, paths, boons)
		moves := slices.Clone(e.Moves)
		for i := range moves { // ranks are for missions: here everybody's techniques are equally strong
			moves[i].Rank = 1
		}
		f := &Fighter{Side: sides[i], Team: sides[i][:1], Kind: "player", Name: e.Name, Look: e.Look, MaxHP: hp, HP: hp, Power: 1, Moves: moves, Boons: boons, Grade: e.Grade, Pouch: pouch(e.Pouch), Paths: paths, PetIn: PetEvery - 1, Member: e.Member}
		f.ready()
		d.Fighters = append(d.Fighters, f)
	}
	first := line(d.Fighters)
	for i, f := range d.Fighters {
		f.Energy = startEnergy + int(f.Boons["start"])
		if i != first { // not to go first is worth a head start
			f.Energy += headStart
			f.Status["bulwark"] = 1 // and the first blow doesn't come as a surprise
		}
		f.Energy = min(100, f.Energy)
	}
	d.Active = d.Fighters[first].Side
	d.begin(d.Fighters[first])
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

func (d *Duel) record(e Event) {
	e.Turn = d.Turn
	e.Snaps = map[string]FighterSnap{}
	for _, f := range d.Fighters {
		e.Snaps[f.Side] = snapOf(f)
	}
	d.events = append(d.events, e)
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
	t, _, ok := a.move(id)
	if !ok {
		return nil, ErrUnknownMove
	}
	if !CanUse(a, id) {
		return nil, ErrCannotUse
	}
	foes := d.team(otherTeam(a.Team), true)
	pick := 0
	if target != "" && t.Attack {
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
	if t.Area == "enemies" {
		for i, f := range foes {
			if i != pick {
				targets = append(targets, f)
			}
		}
	}
	before := d.standing()
	d.act(a, targets, foes, d.team(a.Team, true), id)
	if id == Wait {
		a.Gauge = waitKeeps
	}
	d.companion(a, foes)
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
			d.record(Event{Kind: "ko", Actor: f.Side})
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
	d.record(Event{Kind: "end", Winner: d.Winner})
	return true
}

// next hands the turn to whoever is ready first, skipping the fallen and those who lose their turn.
func (d *Duel) next() {
	i := 0
	for j, f := range d.Fighters {
		if f.Side == d.Active {
			i = j
		}
	}
	for {
		var took float64
		i, took = race(d.Fighters, i)
		d.Turn += rounds(&d.clock, took)
		d.turn = d.Turn
		f := d.Fighters[i]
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
		if !d.lost(f) {
			return
		}
		before = d.standing() // a pet acts even when its owner can't
		d.companion(f, d.team(otherTeam(f.Team), true))
		d.fallen(before)
		if d.checkOver() {
			return
		}
	}
}

// BotMove chooses a sensible technique and target for a side. It is used for
// bots and for players who run out of time.
func (d *Duel) BotMove(side string) (id, target string) {
	a := d.Fighter(side)
	foes := d.team(otherTeam(a.Team), true)
	if len(foes) == 0 {
		return Focus, ""
	}
	return d.think(a, foes, d.team(a.Team, true), 6)
}
