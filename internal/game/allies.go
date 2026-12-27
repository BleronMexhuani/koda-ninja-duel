package game

import "errors"

// Ally is somebody a player can call into a mission: the ninja jumps in,
// performs one technique and is gone again. It doesn't take the player's turn.
type Ally struct {
	ID    string `json:"id"` // an enemy who became a friend, or "u:" and a player's name
	Name  string `json:"name"`
	Title string `json:"title,omitempty"`
	Look  Look   `json:"look"`
	Move  string `json:"move"`
	Level int    `json:"level,omitempty"` // of a player's fighter
	Need  string `json:"need,omitempty"`  // the mission that wins them over, while it isn't done
	Used  bool   `json:"used,omitempty"`
}

const (
	CallsPerDay = 5   // how often allies come
	CallPay     = 15  // ryo a player earns when somebody calls their fighter
	CallPayMost = 150 // a day
	MaxFriends  = 50

	allyPower = .7
	// FriendAlly comes before the name of a player's fighter in an ally's id.
	FriendAlly = "u:"
)

// storyAllies come once their mission has been won. Hana always does.
var storyAllies = []string{"hana", "yuki", "ikaru", "kuro", "raizo", "kiku", "zenko"}

// Errors about calling somebody.
var (
	ErrNoAlly  = errors.New("nobody is standing by in this fight")
	ErrCalled  = errors.New("your ally has already helped in this fight")
	ErrNoCalls = errors.New("your allies have helped enough for today")
)

// callable is an attack somebody can jump in with.
func callable(t Technique) bool {
	return t.Attack && t.Hits > 0 && t.Blood == 0 && !t.Pass && !t.Adapt && t.ID != "strike" && t.ID != "staff"
}

// CallMove is the greatest attack among some techniques.
func CallMove(moves []MoveSlot) string {
	best := ""
	for _, m := range moves {
		if t := Techniques[m.ID]; callable(t) && (best == "" || t.Cost > Techniques[best].Cost) {
			best = m.ID
		}
	}
	if best == "" {
		return "shuriken"
	}
	return best
}

// StoryAllies lists the people of the story, and whether they come yet.
func StoryAllies(won func(mission string) bool) []Ally {
	var out []Ally
	for _, id := range storyAllies {
		e := Enemies[id]
		var moves []MoveSlot
		for _, m := range e.Moves {
			moves = append(moves, MoveSlot{ID: m, Rank: 1})
		}
		a := Ally{ID: id, Name: e.Name, Title: e.Title, Look: e.Look, Move: CallMove(moves)}
		if id == "kiku" { // Kuro brings the black sun already
			a.Move = "maskchoir"
		}
		if m, ok := MissionByID(id); ok && id != "hana" && !won(id) {
			a.Need = m.Name
		}
		out = append(out, a)
	}
	return out
}

// Welcomes tells whether allies may come along. The tower and the exams are
// for one ninja alone, and Hana's lesson is about the player.
func (m Mission) Welcomes(allyID string) bool {
	return m.Mode != "tower" && m.Mode != "exam" && m.ID != "lesson" && m.Enemy != allyID
}

// CallAlly lets the ally act. The player still has the turn afterwards.
func (b *Battle) CallAlly() error {
	s := b.S
	switch {
	case s.Phase != "player":
		return ErrOver
	case s.Ally == nil:
		return ErrNoAlly
	case s.Ally.Used:
		return ErrCalled
	}
	s.Ally.Used = true
	s.Moves++
	f := Fighter{Side: "ally", Kind: s.Ally.ID, Name: s.Ally.Name, Look: s.Ally.Look, MaxHP: 200, HP: 200, Energy: 100, Power: allyPower, Moves: []MoveSlot{{ID: s.Ally.Move, Rank: 1}}}
	f.ready()
	note := b.push
	b.push = func(e Event) { // what the client sees is one thing: somebody came and did this
		e.Kind = "ally"
		note(e)
	}
	b.perform(&f, &s.E, s.Ally.Move)
	b.push = note
	b.checkOver()
	return nil
}

// Call counts one call of the day.
func (p *Progress) Call() error {
	if p.Calls >= CallsPerDay {
		return ErrNoCalls
	}
	p.Calls++
	return nil
}

// Lend books what a player earns because somebody called their fighter.
func (p *Progress) Lend() int {
	p.Lent++
	if p.Lent*CallPay > CallPayMost {
		return 0
	}
	return CallPay
}
