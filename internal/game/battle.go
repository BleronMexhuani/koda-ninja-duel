package game

import (
	"errors"
	"fmt"
	"math/rand/v2"
)

// State is everything needed to continue a battle. It is stored as JSON.
type State struct {
	MissionID string  `json:"missionId"`
	Turn      int     `json:"turn"`
	Phase     string  `json:"phase"` // "player" or "over"
	Winner    string  `json:"winner,omitempty"`
	P         Fighter `json:"p"`
	E         Fighter `json:"e"`
	Clock     float64 `json:"clock,omitempty"`  // time since the last full round
	Moves     int     `json:"moves"`            // how many the player has made
	Ally      *Ally   `json:"ally,omitempty"`   // who can be called, see allies.go
	From      int     `json:"from,omitempty"`   // health a clan's boss had left when the fight began
	Lesson    int     `json:"lesson,omitempty"` // the first fight of all: which step comes next, see lesson.go
}

// Battle wraps a state with a random source and an event log for one request.
type Battle struct {
	S      *State
	Events []Event
	core
}

// Errors returned for invalid player input.
var (
	ErrOver        = errors.New("this battle is already over")
	ErrUnknownMove = errors.New("that technique is not in your loadout")
	ErrCannotUse   = errors.New("you can't use that technique right now")
)

// Hero is the player's side of a mission.
type Hero struct {
	Name  string
	Level int
	Look  Look
	HP    int // 0 means full health; the tower carries wounds over
	Paths Paths
	Body  Body
	Pouch []string
	Moves []MoveSlot
	// Member shows the crest of the Storm Circle. It changes nothing in the fight.
	Member bool
	Grade  int
	Lent   bool // fights with a borrowed kit, and the clothes don't help
	Pupil  bool // has never fought before
}

// NewBattle builds the opening state for a mission. The returned events cover
// the player's first turn start.
func NewBattle(m Mission, h Hero, rng *rand.Rand) (*Battle, error) {
	en, ok := m.Foe()
	if !ok {
		return nil, fmt.Errorf("unknown enemy %q", m.Enemy)
	}
	if len(h.Moves) == 0 {
		return nil, errors.New("equip at least one technique")
	}
	boons, paths := h.Look.forged(h.Look.Boons()).with(h.Body.rest(h.Level)), h.Paths.rest(h.Level)
	if h.Lent {
		boons = nil
	}
	maxHP := toughen(MaxHPForLevel(h.Level), paths, boons)
	hp := maxHP
	if h.HP > 0 {
		hp = min(h.HP, maxHP)
	}
	var moves []MoveSlot
	for _, id := range en.Moves {
		moves = append(moves, MoveSlot{ID: id, Rank: max(1, en.Rank)})
	}
	s := &State{
		MissionID: m.ID, Turn: 1, Phase: "player",
		P: Fighter{Side: "p", Kind: "player", Name: h.Name, Look: h.Look, MaxHP: maxHP, HP: hp, Power: 1, Moves: armed(h.Moves), Paths: paths, PetIn: PetEvery - 1, Member: h.Member, Boons: boons, Grade: h.Grade, Pouch: pouch(h.Pouch)},
		E: Fighter{Side: "e", Kind: en.ID, Name: en.Name, Title: en.Title, Look: en.Look, MaxHP: en.MaxHP, HP: en.MaxHP, Power: en.Power, Swift: en.Swift, Moves: moves, PetIn: PetEvery},
	}
	s.P.pool(PoolForLevel(h.Level))
	s.E.pool(PoolForLevel(m.ReqLevel + 1))
	if h.Lent {
		s.E.pool(PoolForLevel(h.Level))
	}
	s.E.Energy = min(s.E.MaxEnergy, s.E.MaxEnergy*(50+en.Energy)/100)
	if m.left > 0 {
		s.E.HP, s.From = m.left, m.left
	}
	b := Load(s, rng)
	if m.Rule != "" { // what the place does to both of them
		s.P.Status[m.Rule], s.E.Status[m.Rule] = m.RuleTurns, m.RuleTurns
	}
	if m.Twist != "" {
		if s.E.Status[m.Twist] = m.TwistTurns; m.TwistTurns == 0 {
			s.E.Status[m.Twist] = 99
		}
	}
	if twist := huntTwist(m.ID); twist == "veil" {
		s.E.Status[twist] = 2
	} else if twist != "" {
		s.E.Status[twist] = 99
	}
	if h.Pupil && m.ID == "lesson" {
		b.school()
	}
	s.P.Gauge, s.E.Gauge = 0, fullGauge/2 // the player always begins
	b.begin(&s.P)
	return b, nil
}

// Load wraps an existing state.
func Load(s *State, rng *rand.Rand) *Battle {
	s.P.ready()
	s.E.ready()
	if s.P.Look.Face == "" { // battles stored before looks existed
		s.P.Look = DefaultLook
	}
	if s.E.Look.Face == "" {
		s.E.Look = Enemies[s.E.Kind].Look
	}
	b := &Battle{S: s}
	b.core = core{rng: rng, turn: s.Turn, push: b.record}
	return b
}

func (b *Battle) record(e Event) {
	e.Turn = b.S.Turn
	e.Snaps = map[string]FighterSnap{"p": snapOf(&b.S.P), "e": snapOf(&b.S.E)}
	b.Events = append(b.Events, e)
}

func (b *Battle) perform(a, d *Fighter, id string) {
	foe := []*Fighter{d}
	b.act(a, foe, foe, []*Fighter{a}, id)
}

// PlayerMove resolves the player's choice and then plays the enemy until it is
// the player's turn again or the battle ends.
func (b *Battle) PlayerMove(id string) error {
	s := b.S
	if s.Phase != "player" {
		return ErrOver
	}
	if _, _, ok := s.P.move(id); !ok {
		return ErrUnknownMove
	}
	if !CanUse(&s.P, id) {
		return ErrCannotUse
	}
	s.Moves++
	b.perform(&s.P, &s.E, id)
	if id == Wait {
		s.P.Gauge = waitKeeps
	}
	b.companion(&s.P, []*Fighter{&s.E})
	both, i := []*Fighter{&s.P, &s.E}, 0
	for !b.checkOver() {
		var took float64
		i, took = race(both, i)
		s.Turn += rounds(&s.Clock, took)
		b.turn = s.Turn
		f, foe := both[i], both[1-i]
		b.begin(f)
		if b.checkOver() {
			break
		}
		lost := b.lost(f)
		if f == &s.P && !lost {
			break
		}
		if !lost {
			mv := b.planned(f)
			if mv == "" {
				mv, _ = b.think(f, []*Fighter{foe}, []*Fighter{f}, temperOf(s.MissionID))
			}
			b.perform(f, foe, mv)
		}
		b.companion(f, []*Fighter{foe})
	}
	return nil
}

// temperOf makes early opponents careless and late ones sharp.
func temperOf(mission string) float64 {
	m, _ := MissionByID(mission)
	switch m.Rank {
	case "D":
		return 14
	case "C":
		return 10
	case "B":
		return 7
	}
	return 4.5
}

// Forfeit ends the battle as a loss.
func (b *Battle) Forfeit() {
	if b.S.Phase == "over" {
		return
	}
	b.S.Phase, b.S.Winner = "over", "e"
	b.record(Event{Kind: "end", Winner: "e"})
}

func (b *Battle) checkOver() bool {
	s := b.S
	if s.Phase == "over" {
		return true
	}
	if s.P.HP > 0 && s.E.HP > 0 {
		return false
	}
	s.Phase, s.Winner = "over", "p"
	if s.P.HP <= 0 {
		s.Winner = "e"
	}
	s.P.Status, s.E.Status = Status{}, Status{}
	b.record(Event{Kind: "end", Winner: s.Winner})
	return true
}
