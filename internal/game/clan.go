package game

import (
	"errors"
	"math"
	"regexp"
	"strconv"
	"strings"
	"time"
)

// Clans: up to thirty ninja under one crest who wear a boss down together every
// week. There is nothing to write but the name, so nobody has to be moderated.

const (
	ClanPrice    = 1500 // ryo to found one
	ClanDoor     = 3    // the level it takes to found or join one
	ClanMost     = 30
	ClanAsks     = 5  // clans somebody can ask at the same time
	ClanWaiting  = 50 // requests a clan keeps
	ClanTries    = 2  // fights against the boss a day
	ClanBounties = 12 // stages of the boss that pay
)

// Roles in a clan.
const (
	ClanMember  = 0
	ClanOfficer = 1 // answers requests and sends members away
	ClanLeader  = 2 // there is always exactly one
)

// Errors about clans.
var (
	ErrClanName   = errors.New("a clan's name has 3 to 18 letters, numbers, single spaces, ' or -")
	ErrClanWord   = errors.New("please choose another name")
	ErrClanTaken  = errors.New("a clan with that name exists already")
	ErrClanCrest  = errors.New("that crest can't be drawn")
	ErrInClan     = errors.New("already in a clan")
	ErrNoClan     = errors.New("you are not in a clan")
	ErrClanGone   = errors.New("there is no such clan")
	ErrClanFull   = errors.New("that clan is full")
	ErrClanAsks   = errors.New("you have asked enough clans, wait for an answer")
	ErrClanAsked  = errors.New("that clan has too many requests waiting")
	ErrClanRole   = errors.New("your role in the clan doesn't allow that")
	ErrNotMate    = errors.New("they are not in your clan")
	ErrNoAsk      = errors.New("that request is gone")
	ErrClanTries  = errors.New("you have fought the boss often enough today")
	ErrOtherClan  = errors.New("you fought for another clan this week, the boss is yours again on Monday")
	ErrOldBoss    = errors.New("that boss is gone, a new one has come")
	ErrClanNobody = errors.New("only somebody with a saved fighter can do that")
)

var clanName = regexp.MustCompile(`^[A-Za-z0-9](?:[ '-]?[A-Za-z0-9])*$`)

// clanWords can't be part of a name, however they are spaced or spelled.
var clanWords = []string{"admin", "moderator", "support", "official", "fuck", "shit", "cunt", "bitch", "nigg", "faggot", "whore", "slut", "rapist", "nazi", "hitler", "penis", "pussy", "dildo"}

var plainLetters = strings.NewReplacer(" ", "", "'", "", "-", "", "0", "o", "1", "i", "3", "e", "4", "a", "5", "s", "7", "t")

// ClanName checks the name of a new clan.
func ClanName(s string) (string, error) {
	s = strings.TrimSpace(s)
	if len(s) < 3 || len(s) > 18 || !clanName.MatchString(s) {
		return "", ErrClanName
	}
	low := plainLetters.Replace(strings.ToLower(s))
	for _, w := range clanWords {
		if strings.Contains(low, w) {
			return "", ErrClanWord
		}
	}
	return s, nil
}

// Crest is put together from drawn parts: a field, a sign on it, and two colours.
type Crest struct {
	Field int `json:"field"`
	Sign  int `json:"sign"`
	Back  int `json:"back"`
	Front int `json:"front"`
}

// How many of each there are. The client draws them, see clan.js.
const (
	CrestFields = 6
	CrestSigns  = 10
	CrestTones  = 10
)

// Check says whether a crest can be drawn and seen.
func (c Crest) Check() error {
	in := func(n, most int) bool { return n >= 0 && n < most }
	if !in(c.Field, CrestFields) || !in(c.Sign, CrestSigns) || !in(c.Back, CrestTones) || !in(c.Front, CrestTones) || c.Back == c.Front {
		return ErrClanCrest
	}
	return nil
}

// ClanBoss comes for a week, to every clan.
type ClanBoss struct {
	Name  string `json:"name"`
	Text  string `json:"text"`
	Enemy string `json:"enemy"`
	Place string `json:"place"`
}

// clanBosses take turns.
var clanBosses = []ClanBoss{
	{"The Gate That Walks", "Onimaru has left the gate, and taken it with him. No single ninja will stop that.", "onimaru", "dusk"},
	{"The Tolling One", "Every evening the bell is one street closer. Zenko is carrying it.", "zenko", "night"},
	{"Garden Without End", "Akane's hedge has reached the first houses. It must be cut back by many hands.", "akane", "day"},
	{"A Thousand Crows", "Take one away and another lands. Kuro is somewhere in the middle.", "kuro", "night"},
	{"The Iron Kitchen", "Tetsuo has cooked for an army, and nobody came. He is not taking it well.", "tetsuo", "dusk"},
	{"Storm With a Name", "Ikaru has stopped holding the thunder back. The village has a week.", "ikaru", "storm"},
	{"Ash on the Wind", "Saya burns the old fields, one after another. Take turns, she doesn't tire.", "saya", "dusk"},
	{"The Empty Robe", "Brother Onen's shadow came back without him. It is asking for more company.", "onen", "night"},
}

// ClanBossOf is the boss of a week. Weeks are counted like those of the trials.
func ClanBossOf(week int) ClanBoss { return clanBosses[(max(1, week)-1)%len(clanBosses)] }

// ClanStage is the health of a stage. When one falls, the boss gets up stronger,
// so there is something to do for three friends and for thirty.
func ClanStage(n int) int {
	return int(math.Round(15*math.Pow(1.35, float64(min(max(1, n), 24)-1)))) * 100
}

// ClanBounty is what everybody who took part gets for a stage that fell.
func ClanBounty(n int) Purse {
	if n < 1 || n > ClanBounties {
		return Purse{}
	}
	return Purse{Ryo: 60 + 20*n, Tokens: (n + 1) % 2}
}

// ClanBountySum adds up the stages after from, up to and including to.
func ClanBountySum(from, to int) (sum Purse) {
	for n := from + 1; n <= min(to, ClanBounties); n++ {
		p := ClanBounty(n)
		sum.Ryo += p.Ryo
		sum.Tokens += p.Tokens
	}
	return sum
}

// ClanStep is a reward for the damage somebody has done themselves in a week.
type ClanStep struct {
	Damage int `json:"damage"`
	Purse
}

// ClanSteps, the lowest first. Whoever has reached the first one took part.
var ClanSteps = []ClanStep{
	{100, Purse{Ryo: 150}},
	{800, Purse{Ryo: 250, Tokens: 1}},
	{2000, Purse{Ryo: 400, Tokens: 2}},
	{3800, Purse{Ryo: 600, Tokens: 3}},
	{6000, Purse{Ryo: 900, Tokens: 4}},
}

// ClanPay adds up the steps that damage reaches beyond those already paid.
func ClanPay(damage, paid int) (upTo int, sum Purse) {
	upTo = paid
	for upTo < len(ClanSteps) && damage >= ClanSteps[upTo].Damage {
		sum.Ryo += ClanSteps[upTo].Ryo
		sum.Tokens += ClanSteps[upTo].Tokens
		upTo++
	}
	return upTo, sum
}

// ClanFightID names the fight against the boss of a week.
func ClanFightID(week int) string { return "clan:" + strconv.Itoa(week) }

// ClanFightNo reads such a name.
func ClanFightNo(id string) (week int, ok bool) {
	n, ok := strings.CutPrefix(id, "clan:")
	week, err := strconv.Atoi(n)
	return week, ok && err == nil && week > 0 && week < 1e6 && ClanFightID(week) == id
}

func clanFight(id string) (Mission, bool) {
	week, ok := ClanFightNo(id)
	if !ok {
		return Mission{}, false
	}
	b := ClanBossOf(week)
	return Mission{ID: id, Rank: "S", Name: b.Name, Brief: b.Text, Enemy: b.Enemy, Mode: "clan", ReqLevel: ClanDoor, Place: b.Place}, true
}

// AtStage fits the boss to its stage, the health others left it, and whoever comes: it hits everybody about
// as hard as they can take, so that the small ones are of use as well.
func (m Mission) AtStage(stage, left, level int) Mission {
	e := Enemies[m.Enemy]
	e.MaxHP, e.Power, e.Rank, e.Title = ClanStage(stage), .95+.012*float64(level), 2, "Stage "+strconv.Itoa(stage)
	m.foe, m.left, m.ReqLevel = &e, left, level
	return m
}

// Damage is what a finished fight took from an opponent who was already hurt.
func (s *State) Damage() int { return max(0, s.From-max(0, s.E.HP)) }

// ClanResult is how a fight against the boss went.
type ClanResult struct {
	Week   int `json:"week"`
	Damage int `json:"damage"`

	Total  int   `json:"total"`  // of this player, this week
	Felled int   `json:"felled"` // stages this fight brought down
	Steps  int   `json:"steps"`  // rewards it reached for the first time
	Paid   Purse `json:"paid"`
	Out    bool  `json:"out,omitempty"` // they left the clan during the fight, so it counts for nobody
}

// ClanEnd is when the boss of a week leaves.
func ClanEnd(week int) time.Time { return TrialEnd(week) }
