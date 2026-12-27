package game

import "errors"

// Awakening is what a few techniques grow into. An awakened technique is still
// the same one, only greater: everything it could do before, and one thing more.
type Awakening struct {
	Of       string    `json:"of"`
	Text     string    `json:"text"`
	Tokens   int       `json:"tokens"`
	ReqLevel int       `json:"reqLevel"`
	To       Technique `json:"to"`

	name  string
	desc  string
	raise func(*Technique)
}

// AwakenRank is the rank a technique needs before it can be awakened.
const AwakenRank = 2

// Awakenings in shop order. The last blow of each is new: the client gives it a scene of its own.
var Awakenings = []*Awakening{
	{Of: "fireball", Tokens: 25, ReqLevel: 5, name: "White Fireball", Text: "Burns white, breaks a guard, and the ground opens in a second blast.",
		desc:  "It has burned for so long that it has no colour left. What it leaves behind burns as well.",
		raise: func(t *Technique) { t.Lo, t.Hi, t.Hits, t.Shatter = 12, 14, 2, true }},
	{Of: "windblade", Tokens: 25, ReqLevel: 5, name: "Threefold Wind Blade", Text: "Three blades instead of one, and the last can't be dodged by standing still.",
		desc:  "The first one you see. The second one you hear.",
		raise: func(t *Technique) { t.Lo, t.Hi, t.Hits, t.Interrupt = 6, 7, 3, true }},
	{Of: "bolt", Tokens: 30, ReqLevel: 6, name: "Judgement Lightning", Text: "The sky opens. Burns more energy and stuns more often.",
		desc:  "The first bolt finds them. The second one was always meant for them.",
		raise: func(t *Technique) { t.Lo, t.Hi, t.Hits, t.Drain, t.Effects = 10, 13, 2, 20, []Effect{fx("stun", 1, .3)} }},
	{Of: "stonefang", Tokens: 30, ReqLevel: 6, name: "Dragon Stone Fang", Text: "A second row of fangs, as tall as a gate, roots everybody it reaches.",
		desc:  "Those were only the teeth. Now it closes its mouth.",
		raise: func(t *Technique) { t.Lo, t.Hi, t.Hits, t.Effects = 10, 14, 2, []Effect{fx("bleed", 3), fx("root", 1)} }},
	{Of: "blades", Tokens: 35, ReqLevel: 7, name: "Ten Thousand Blades", Text: "One more blade, and it is as long as a tower. Opens a wound that can't be healed.",
		desc:  "They looked up and tried to count them.",
		raise: func(t *Technique) { t.Lo, t.Hi, t.Hits, t.Effects = 5, 7, 7, []Effect{fx("bleed", 3), fx("wound", 1)} }},
	{Of: "tidewyrm", Tokens: 40, ReqLevel: 8, name: "Elder Tide Wyrm", Text: "The whole sea follows the wyrm. Leaves everybody soaked and chilled.",
		desc:  "The old one has come up. It brought the depth with it.",
		raise: func(t *Technique) { t.Lo, t.Hi, t.Hits, t.Effects = 17, 20, 2, []Effect{fx("wet", 3), fx("chill", 2)} }},
	{Of: "crowstorm", Tokens: 45, ReqLevel: 8, name: "Midnight Crow Storm", Text: "The flock becomes one crow, as big as the night. Leaves fear behind.",
		desc:  "At midnight they remember that they were always one bird.",
		raise: func(t *Technique) { t.Lo, t.Hi, t.Hits, t.Effects = 5, 7, 6, []Effect{fx("blind", 2), fx("fear", 1, .35)} }},
	{Of: "moonslash", Tokens: 55, ReqLevel: 10, name: "Full Moon Cut", Text: "The moon itself is cut in two. Tears away whatever protects the target and heals you more.",
		desc:  "One cut for them, and one for the moon behind them.",
		raise: func(t *Technique) { t.Lo, t.Hi, t.Hits, t.Disperse, t.Leech = 24, 28, 2, true, .30 }},
}

var awakened = map[string]*Awakening{}

func awakenAll() {
	for _, a := range Awakenings {
		t := Techniques[a.Of]
		t.Name, t.Desc = a.name, a.desc
		a.raise(&t)
		a.To = t
		awakened[a.Of] = a
	}
}

// Awake returns a technique as it is after its awakening, or as it was taught.
func Awake(id string, awake bool) Technique {
	if a := awakened[id]; awake && a != nil {
		return a.To
	}
	return Techniques[id]
}

// AwakeningOf finds what a technique can grow into.
func AwakeningOf(id string) (*Awakening, bool) { a, ok := awakened[id]; return a, ok }

// Errors around awakenings.
var (
	ErrAwaken     = errors.New("that technique can't be awakened")
	ErrAwakenRank = errors.New("raise the technique to rank II first")
	ErrAwakenDone = errors.New("that technique is awake already")
)

// Awaken makes a technique grow for good.
func (p *Progress) Awaken(id string, rank int) error {
	switch {
	case awakened[id] == nil:
		return ErrAwaken
	case p.Awake[id]:
		return ErrAwakenDone
	case rank < AwakenRank:
		return ErrAwakenRank
	}
	if p.Awake == nil {
		p.Awake = map[string]bool{}
	}
	p.Awake[id] = true
	p.Count(Counters{"awaken": 1})
	return nil
}
