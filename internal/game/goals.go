package game

import (
	"errors"
	"hash/fnv"
	"math/rand/v2"
	"strconv"
	"strings"
	"time"
)

// Counters are named tallies, such as "dmg" or "combo".
type Counters map[string]int

// Add merges another tally into this one. "best:" entries keep the highest value.
func (c Counters) Add(o Counters) {
	for k, v := range o {
		if strings.HasPrefix(k, "best:") {
			c[k] = max(c[k], v)
		} else {
			c[k] += v
		}
	}
}

// Tally counts what a side did in a list of events.
func Tally(events []Event, side string) Counters {
	c := Counters{}
	for _, e := range events {
		if e.Actor != side || e.Kind != "move" {
			continue
		}
		t := Techniques[e.Move]
		c["cast"]++
		c["school:"+t.School]++
		c["element:"+t.Element]++
		if t.With != "" {
			c["bond"]++
		}
		total := 0
		for _, h := range e.Hits {
			if h.Target == side {
				continue
			}
			total += h.Amount
			if h.Crit {
				c["crit"]++
			}
			if h.Combo != "" {
				c["combo"]++
				c["combo:"+h.Combo]++
			}
			if h.Edge > 0 {
				c["edge"]++
			}
			if h.ShieldBreak {
				c["shatter"]++
			}
			for _, x := range h.Effects {
				c["put:"+x.ID]++
			}
		}
		c["dmg"] += total
		c["best:move"] = max(c["best:move"], total)
	}
	return c
}

// Goal is an achievement or a daily task.
type Goal struct {
	ID     string `json:"id"`
	Name   string `json:"name"`
	Text   string `json:"text"`
	Stat   string `json:"stat"`
	Need   int    `json:"need"`
	Ryo    int    `json:"ryo,omitempty"`
	Tokens int    `json:"tokens,omitempty"`
	Gems   int    `json:"gems,omitempty"`
	Hard   bool   `json:"hard,omitempty"`
}

// Goals are achievements: each pays once.
var Goals = []Goal{
	{ID: "first", Name: "First blood", Text: "Win a fight", Stat: "win", Need: 1, Ryo: 100},
	{ID: "road", Name: "On the road", Text: "Win 25 fights", Stat: "win", Need: 25, Ryo: 500, Tokens: 3},
	{ID: "veteran", Name: "Veteran", Text: "Win 150 fights", Stat: "win", Need: 150, Ryo: 2000, Tokens: 12, Gems: 40, Hard: true},
	{ID: "duelist", Name: "Challenger", Text: "Win 5 duels against people", Stat: "win:duel", Need: 5, Ryo: 400, Tokens: 4},
	{ID: "duelist50", Name: "Name on every tongue", Text: "Win 50 duels against people", Stat: "win:duel", Need: 50, Ryo: 3000, Tokens: 25, Gems: 60, Hard: true},
	{ID: "partners", Name: "Back to back", Text: "Win 10 fights two against two", Stat: "win:2v2", Need: 10, Ryo: 600, Tokens: 5},
	{ID: "combo", Name: "Chain of thought", Text: "Trigger 10 combos", Stat: "combo", Need: 10, Ryo: 400, Tokens: 3},
	{ID: "shatter", Name: "Icebreaker", Text: "Shatter 15 frozen opponents", Stat: "combo:Shatter", Need: 15, Ryo: 800, Tokens: 6},
	{ID: "conductor", Name: "Conductor", Text: "Send 12 storms through soaked opponents", Stat: "combo:Conduct", Need: 12, Ryo: 800, Tokens: 6, Gems: 15, Hard: true},
	{ID: "edge", Name: "Student of nature", Text: "Land 60 hits with the stronger nature", Stat: "edge", Need: 60, Ryo: 700, Tokens: 5},
	{ID: "heavy", Name: "One was enough", Text: "Deal 90 damage with a single technique", Stat: "best:move", Need: 90, Ryo: 900, Tokens: 8, Gems: 15, Hard: true},
	{ID: "nightmare", Name: "Lord of nightmares", Text: "Use 100 illusions", Stat: "school:illusion", Need: 100, Ryo: 1200, Tokens: 8, Gems: 20, Hard: true},
	{ID: "flawless", Name: "Untouched", Text: "Win 5 missions with 90% of your health left", Stat: "flawless", Need: 5, Ryo: 800, Tokens: 6},
	{ID: "swift", Name: "Before the tea was cold", Text: "Win 10 fights in 6 turns or less", Stat: "swift", Need: 10, Ryo: 700, Tokens: 5},
	{ID: "edgeoflife", Name: "Still standing", Text: "Win 3 fights with 10 health or less", Stat: "narrow", Need: 3, Ryo: 700, Tokens: 6, Gems: 15, Hard: true},
	{ID: "tower5", Name: "First landing", Text: "Reach floor 5 of the tower", Stat: "best:tower", Need: 5, Ryo: 300, Tokens: 3},
	{ID: "tower15", Name: "Above the clouds", Text: "Reach floor 15 of the tower", Stat: "best:tower", Need: 15, Ryo: 1200, Tokens: 10, Gems: 25, Hard: true},
	{ID: "tower25", Name: "Where the crows nest", Text: "Reach floor 25 of the tower", Stat: "best:tower", Need: 25, Ryo: 3000, Tokens: 30, Gems: 60, Hard: true},
	{ID: "hunter", Name: "Hunter", Text: "Bring down 3 marks", Stat: "win:hunt", Need: 3, Ryo: 500, Tokens: 4},
	{ID: "hunter10", Name: "Demon hunter", Text: "Bring down 10 marks", Stat: "win:hunt", Need: 10, Ryo: 1500, Tokens: 10, Gems: 25, Hard: true},
	{ID: "contracts", Name: "Reliable", Text: "Finish 5 contracts of the day", Stat: "win:contract", Need: 5, Ryo: 600, Tokens: 4, Gems: 5},
	{ID: "contracts30", Name: "Name on every door", Text: "Finish 30 contracts of the day", Stat: "win:contract", Need: 30, Ryo: 3000, Tokens: 20, Gems: 50, Hard: true},
	{ID: "vows", Name: "Word kept", Text: "Keep 10 vows in the story", Stat: "vow", Need: 10, Ryo: 600, Tokens: 4},
	{ID: "vows40", Name: "Word of iron", Text: "Keep 40 vows in the story", Stat: "vow", Need: 40, Ryo: 3000, Tokens: 20, Gems: 40, Hard: true},
	{ID: "crowhunter", Name: "Crow hunter", Text: "Bring down Kuro on a hunt, 3 times", Stat: "hunt:kuro", Need: 3, Ryo: 2000, Tokens: 15, Gems: 30, Hard: true},
	{ID: "chunin", Name: "Chunin", Text: "Pass the Chunin exam", Stat: "exam:chunin", Need: 1, Ryo: 2000, Tokens: 15, Gems: 40, Hard: true},
	{ID: "jonin", Name: "Jonin", Text: "Pass the Jonin exam", Stat: "exam:jonin", Need: 1, Ryo: 5000, Tokens: 40, Gems: 100, Hard: true},
	{ID: "bond", Name: "Two rivers, one sea", Text: "Use 40 techniques made of two natures", Stat: "bond", Need: 40, Ryo: 900, Tokens: 7},
	{ID: "forms", Name: "My own way", Text: "Learn 6 forms of techniques", Stat: "form", Need: 6, Ryo: 800, Tokens: 6, Gems: 15, Hard: true},
	{ID: "week", Name: "Discipline", Text: "Play 7 days in a row", Stat: "best:streak", Need: 7, Ryo: 700, Tokens: 7, Gems: 20},
}

// dailyPool holds the tasks a day can pick from.
var dailyPool = []Goal{
	{ID: "d-win", Name: "Win 3 fights", Stat: "win", Need: 3, Ryo: 150, Tokens: 1},
	{ID: "d-duel", Name: "Play a duel in the arena", Stat: "duel", Need: 1, Ryo: 150, Tokens: 1},
	{ID: "d-dmg", Name: "Deal 600 damage", Stat: "dmg", Need: 600, Ryo: 140, Tokens: 1},
	{ID: "d-combo", Name: "Trigger 3 combos", Stat: "combo", Need: 3, Ryo: 180, Tokens: 2},
	{ID: "d-edge", Name: "Hit with the stronger nature 6 times", Stat: "edge", Need: 6, Ryo: 160, Tokens: 1},
	{ID: "d-burn", Name: "Set 4 opponents on fire", Stat: "put:burn", Need: 4, Ryo: 140, Tokens: 1},
	{ID: "d-bleed", Name: "Cause Bleed 5 times", Stat: "put:bleed", Need: 5, Ryo: 140, Tokens: 1},
	{ID: "d-illusion", Name: "Use 5 illusions", Stat: "school:illusion", Need: 5, Ryo: 180, Tokens: 2},
	{ID: "d-tower", Name: "Clear 3 tower floors", Stat: "floor", Need: 3, Ryo: 200, Tokens: 2},
	{ID: "d-hunt", Name: "Bring down a mark", Stat: "win:hunt", Need: 1, Ryo: 200, Tokens: 2},
	{ID: "d-swift", Name: "Win in 8 turns or less, twice", Stat: "swift8", Need: 2, Ryo: 160, Tokens: 1},
	{ID: "d-shatter", Name: "Break 2 guards", Stat: "shatter", Need: 2, Ryo: 140, Tokens: 1},
}

// HuntsPerDay limits boss hunts.
const HuntsPerDay = 3

// Progress is everything a player has done, stored as JSON.
type Progress struct {
	Stats   Counters        `json:"stats"`
	Claimed map[string]bool `json:"claimed"` // achievements already paid
	Day     string          `json:"day"`     // the day the fields below belong to
	Today   Counters        `json:"today"`
	Done    map[string]bool `json:"done"` // daily tasks already paid
	Hunts   int             `json:"hunts"`
	Gift    bool            `json:"gift"`              // today's login gift was taken
	Paidout bool            `json:"stipend,omitempty"` // and the members' gift
	Streak  int             `json:"streak"`
	Floor   int             `json:"floor"` // tower floors cleared in this climb
	TowerHP int             `json:"towerHp"`
	Paid    int             `json:"paid"`            // highest floor that has paid its first-time reward
	Paths   map[string]int  `json:"paths,omitempty"` // nature training
	Attrs   map[string]int  `json:"attrs,omitempty"` // the body, see build.go
	Pouch   []string        `json:"pouch"`           // what it carries into a fight; nil: never packed
	Sets    [][]string      `json:"sets,omitempty"`  // loadouts to switch between

	Natures []string            `json:"natures,omitempty"` // the natures the player masters
	Forms   map[string][]string `json:"forms,omitempty"`   // forms learned, by technique
	Form    map[string]string   `json:"form,omitempty"`    // and the one in use
	Awake   map[string]bool     `json:"awake,omitempty"`   // techniques that have been awakened
	Exam    *Sitting            `json:"exam,omitempty"`    // an exam that is under way
	Vows    map[string]int      `json:"vows,omitempty"`    // vows kept, one bit each, by mission
	Signed  bool                `json:"signed,omitempty"`  // today's contract is done
	Week    string              `json:"week,omitempty"`    // the Monday the four fields below belong to
	Tasks   int                 `json:"tasks,omitempty"`   // daily tasks collected
	Chests  map[string]bool     `json:"chests,omitempty"`  // weekly rewards paid
	Grace   bool                `json:"grace,omitempty"`   // the missed day was forgiven
	Back    bool                `json:"back,omitempty"`    // a gift waits after a long time away
	Ally    string              `json:"ally,omitempty"`    // who stands by in missions
	Calls   int                 `json:"calls,omitempty"`   // how often allies came today
	Lent    int                 `json:"lent,omitempty"`    // and how often others called this fighter

	Mats   Bag            `json:"mats,omitempty"`   // materials for the Workshop, see workshop.go
	Waits  Bag            `json:"waits,omitempty"`  // wins since a material last turned up
	Forged map[string]int `json:"forged,omitempty"` // how far pieces are forged
}

// Today turns a time into the key a day is stored under.
func Today(t time.Time) string { return t.UTC().Format("2006-01-02") }

// Roll moves the record on to a new day when needed.
func (p *Progress) Roll(now time.Time) {
	if p.Stats == nil {
		p.Stats = Counters{}
	}
	if p.Claimed == nil {
		p.Claimed = map[string]bool{}
	}
	day := Today(now)
	if p.Day == day && p.Today != nil && p.Done != nil {
		return
	}
	if p.Day != day {
		p.pass(now)
		p.Day, p.Hunts, p.Gift, p.Paidout, p.Signed, p.Calls, p.Lent = day, 0, false, false, false, 0, 0
	}
	p.Today, p.Done = Counters{}, map[string]bool{}
}

// Errors a player can run into with goals, hunts and the tower.
var (
	ErrNothing = errors.New("there is nothing to collect there right now")
	ErrFloor   = errors.New("climb the tower one floor at a time")
	ErrHunts   = errors.New("no hunts left today, come back tomorrow")
)

// Enter checks whether a fight may start, and counts it when it is limited.
func (p *Progress) Enter(m Mission, member bool) error {
	switch m.Mode {
	case "tower":
		if m.ID != "tower:"+strconv.Itoa(p.Floor+1) {
			return ErrFloor
		}
	case "hunt":
		if p.Hunts >= HuntLimit(member) {
			return ErrHunts
		}
		p.Hunts++
	case "exam":
		return p.examDoor(m)
	case "contract":
		if !strings.HasPrefix(m.ID, "contract:"+p.Day+":") {
			return ErrOldContract
		}
		if p.Signed {
			return ErrContract
		}
	case "trial":
		if m.ID != TrialID(TrialWeek(Clock())) {
			return ErrOldTrial
		}
	case "clan":
		if m.ID != ClanFightID(TrialWeek(Clock())) {
			return ErrOldBoss
		}
	}
	return nil
}

// Abandon records that a running fight was left. Walking out of the tower is a
// loss there too.
func (p *Progress) Abandon(mission string) {
	if strings.HasPrefix(mission, "tower:") {
		p.Floor, p.TowerHP = p.Floor/5*5, 0
	}
	if strings.HasPrefix(mission, "exam:") {
		p.Exam = nil
	}
}

// Count records what happened in a fight.
func (p *Progress) Count(c Counters) { p.Stats.Add(c); p.Today.Add(c) }

// DailyGoals picks three tasks for a player and a day, always the same three.
func DailyGoals(playerID int64, day string) []Goal {
	h := fnv.New64a()
	_, _ = h.Write([]byte(day + ":" + strconv.FormatInt(playerID, 10)))
	r := rand.New(rand.NewPCG(h.Sum64(), 7))
	out := make([]Goal, 0, 3)
	for _, i := range r.Perm(len(dailyPool))[:3] {
		out = append(out, dailyPool[i])
	}
	return out
}

// GiftFor is the login gift on the nth day in a row.
func GiftFor(streak int) (ryo, tokens int) {
	n := (streak-1)%7 + 1
	ryo = 40 + 20*n
	if n == 4 {
		tokens = 2
	}
	if n == 7 {
		tokens = 5
	}
	return ryo, tokens
}

// ---- the tower ----

// TowerLevel is when the tower opens.
const TowerLevel = 2

var towerLine = []string{"bandit", "acolyte", "kunoichi", "yuki", "varga", "doku", "onimaru", "ikaru", "kuro"}

// TowerFloor builds floor n, counted from 1. Opponents grow without end and
// borrow techniques from one another.
func TowerFloor(n int) Mission {
	r := rand.New(rand.NewPCG(uint64(n), 99))
	boss := n%5 == 0
	pool := min(len(towerLine), 3+n/3)
	e := Enemies[towerLine[r.IntN(pool)]]
	if boss {
		e = Enemies[towerLine[min(len(towerLine)-1, 3+n/5)]]
	}
	e.MaxHP = 70 + 9*n
	e.Power = .74 + .018*float64(n)
	if boss {
		e.MaxHP += 40
		e.Title = "Keeper of floor " + strconv.Itoa(n)
	}
	e.Rank = min(MaxRank, 1+n/9)
	other := Enemies[towerLine[r.IntN(pool)]]
	e.Moves = append([]string{}, e.Moves...)
	for _, m := range other.Moves {
		if len(e.Moves) < 8 && r.IntN(2) == 0 && !contains(e.Moves, m) && Techniques[m].Shop {
			e.Moves = append(e.Moves, m)
		}
	}
	rank := "D"
	for i, k := range []string{"C", "B", "A", "S"} {
		if n > (i+1)*5 {
			rank = k
		}
	}
	return Mission{ID: "tower:" + strconv.Itoa(n), Mode: "tower", Rank: rank, Name: "Tower, floor " + strconv.Itoa(n), Enemy: e.ID, foe: &e,
		Brief: "Your wounds come with you. A third of your health returns between floors.", Ryo: 25 + 6*n, XP: 25 + 7*n, ReqLevel: TowerLevel}
}

// FloorBonus is paid the first time a floor is cleared.
func FloorBonus(n int) (ryo, tokens int) {
	ryo = 30 + 10*n
	if n%5 == 0 {
		tokens = 3 + n/5
	}
	return ryo, tokens
}

// ---- boss hunts ----

// Hunts are stronger versions of opponents already beaten. They pay tokens.
var Hunts = []struct {
	Enemy, Twist, Text string
	Tokens             int
}{
	{"yuki", "haste", "She has learned to breathe faster.", 3},
	{"varga", "regen", "The storm keeps closing his wounds.", 4},
	{"doku", "fury", "He tested the new mixture on himself.", 5},
	{"ikaru", "haste", "The sky has not been quiet since.", 6},
	{"onimaru", "steady", "Nothing makes him kneel any more: no stun, no ice, no sleep.", 8},
	{"kuro", "veil", "There were more crows than last time.", 10},
}

// HuntFor builds a hunt.
func HuntFor(enemy string) (Mission, bool) {
	for _, h := range Hunts {
		if h.Enemy != enemy {
			continue
		}
		e := Enemies[enemy]
		if h.Twist == "regen" { // he already heals himself and brings an owl that heals him too
			e.MaxHP = e.MaxHP * 8 / 10
		} else if h.Twist != "veil" { // the first blows miss a veiled one anyway
			e.MaxHP = e.MaxHP * 11 / 10
		}
		e.Title = "Marked: " + e.Title
		return Mission{ID: "hunt:" + enemy, Mode: "hunt", Rank: "S", Name: "Hunt: " + e.Name, Brief: h.Text, Enemy: enemy, foe: &e, Ryo: 260 + 50*h.Tokens, XP: 200 + 40*h.Tokens, Tokens: h.Tokens, ReqMission: enemy}, true
	}
	return Mission{}, false
}

func huntTwist(id string) string {
	for _, h := range Hunts {
		if "hunt:"+h.Enemy == id {
			return h.Twist
		}
	}
	return ""
}

// MissionByID looks a mission, a tower floor or a hunt up.
func MissionByID(id string) (Mission, bool) {
	if n, ok := strings.CutPrefix(id, "tower:"); ok {
		f, err := strconv.Atoi(n)
		if err != nil || f < 1 || f > 9999 {
			return Mission{}, false
		}
		return TowerFloor(f), true
	}
	if e, ok := strings.CutPrefix(id, "hunt:"); ok {
		return HuntFor(e)
	}
	if e, ok := strings.CutPrefix(id, "exam:"); ok {
		return examFight(e)
	}
	if e, ok := strings.CutPrefix(id, "contract:"); ok {
		return contract(e)
	}
	if strings.HasPrefix(id, "trial:") {
		return trialFight(id)
	}
	if strings.HasPrefix(id, "clan:") {
		return clanFight(id)
	}
	for _, m := range Missions {
		if m.ID == id {
			return m, true
		}
	}
	return Mission{}, false
}

// ---- payouts ----

// Reward is what a finished battle pays out.
type Reward struct {
	Won        bool     `json:"won"`
	Ryo        int      `json:"ryo"`
	XP         int      `json:"xp"`
	Tokens     int      `json:"tokens,omitempty"`
	Gems       int      `json:"gems,omitempty"`
	Vows       []string `json:"vows,omitempty"` // vows kept for the first time
	FirstClear bool     `json:"firstClear"`
	Bonus      int      `json:"bonus"`
	Extra      int      `json:"extra,omitempty"` // ryo that membership added
	LevelFrom  int      `json:"levelFrom"`
	LevelTo    int      `json:"levelTo"`
	Floor      int      `json:"floor,omitempty"`
	Grade      int      `json:"grade,omitempty"` // the grade an exam just gave
	Goals      []string `json:"goals,omitempty"` // achievements this fight completed
	Loot       []Found  `json:"loot,omitempty"`  // materials the opponent left behind

	Trial *TrialScore `json:"trial,omitempty"` // of a try at the weekly trial
	Clan  *ClanResult `json:"clan,omitempty"`  // of a fight against the clan's boss
}

// Settle works out the payout of a finished mission, floor or hunt and records
// it. Losses still give a quarter of the experience.
func (p *Progress) Settle(m Mission, s *State, firstClear bool, xpBefore int) Reward {
	won := s.Winner == "p"
	open := p.open()
	r := Reward{Won: won, XP: m.XP / 4}
	c := Counters{"fight": 1}
	floor := 0
	if m.Mode == "tower" {
		floor, _ = strconv.Atoi(strings.TrimPrefix(m.ID, "tower:"))
	}
	if won {
		r.Ryo, r.XP, r.Tokens = m.Ryo, m.XP, m.Tokens
		c["win"] = 1
		if s.Turn <= 6 {
			c["swift"] = 1
		}
		if s.Turn <= 8 {
			c["swift8"] = 1
		}
		if s.P.HP <= 10 {
			c["narrow"] = 1
		}
		switch m.Mode {
		case "tower":
			r.Floor = floor
			c["floor"], c["best:tower"] = 1, floor
			p.Floor = floor
			p.TowerHP = min(s.P.MaxHP, s.P.HP+s.P.MaxHP/3)
			if floor > p.Paid {
				p.Paid = floor
				ryo, tokens := FloorBonus(floor)
				r.FirstClear, r.Bonus = true, ryo
				r.Ryo += ryo
				r.Tokens += tokens
			}
		case "trial", "clan": // these pay by score and by damage
		case "hunt":
			c["win:hunt"], c["hunt:"+m.Enemy] = 1, 1
		case "contract":
			if !p.Signed { // a fight begun before midnight pays, but only once
				r.Gems = m.Gems
			} else {
				r.Tokens = 0
			}
			p.Signed = true
			c["win:contract"] = 1
		case "exam":
			if passed := p.examWon(m, s); passed != "" {
				c["exam:"+passed] = 1
				e, _ := ExamByID(passed)
				r.Grade = e.Grade
			}
		default:
			if s.P.HP*10 >= s.P.MaxHP*9 {
				c["flawless"] = 1
			}
			if firstClear {
				r.FirstClear, r.Bonus = true, m.FirstBonus
				r.Ryo += m.FirstBonus
			}
			if r.Vows = p.keepVows(m, s); len(r.Vows) > 0 {
				r.Ryo += VowRyo * len(r.Vows)
				r.Tokens += VowTokens * len(r.Vows)
				c["vow"] = len(r.Vows)
			}
		}
	} else {
		p.Abandon(m.ID) // back to the last keeper's landing
	}
	p.Count(c)
	r.Goals = p.fresh(open)
	r.LevelFrom, _, _ = LevelFromXP(xpBefore)
	r.LevelTo, _, _ = LevelFromXP(xpBefore + r.XP)
	return r
}

// open lists achievements that are not reached yet.
func (p *Progress) open() map[string]bool {
	out := map[string]bool{}
	for _, g := range Goals {
		if p.Stats[g.Stat] < g.Need {
			out[g.ID] = true
		}
	}
	return out
}

func (p *Progress) fresh(before map[string]bool) []string {
	var out []string
	for _, g := range Goals {
		if before[g.ID] && p.Stats[g.Stat] >= g.Need {
			out = append(out, g.Name)
		}
	}
	return out
}

// Reached reports whether an achievement is complete.
func (p *Progress) Reached(id string) bool {
	for _, g := range Goals {
		if g.ID == id {
			return p.Stats[g.Stat] >= g.Need
		}
	}
	return false
}

// DuelCounters is what a finished duel adds to a player's record. Only duels
// between people that anyone could join count as wins over people.
func DuelCounters(mode string, won, people bool, turns int) Counters {
	c := Counters{"fight": 1, "duel": 1}
	if !won {
		return c
	}
	c["win"] = 1
	if mode == "2v2" {
		c["win:2v2"] = 1
	}
	if people {
		c["win:duel"] = 1
	}
	if turns <= 6 {
		c["swift"] = 1
	}
	if turns <= 8 {
		c["swift8"] = 1
	}
	return c
}

// GoalByID looks an achievement up.
func GoalByID(id string) (Goal, bool) {
	for _, g := range Goals {
		if g.ID == id {
			return g, true
		}
	}
	return Goal{}, false
}

// Claim pays out a gift, a daily task or an achievement, once.
func (p *Progress) Claim(playerID int64, kind, id string) (Purse, error) {
	switch kind {
	case "gift":
		if p.Gift {
			return Purse{}, ErrNothing
		}
		p.Gift = true
		p.Streak++
		p.Stats.Add(Counters{"best:streak": p.Streak})
		ryo, tokens := GiftFor(p.Streak)
		return Purse{Ryo: ryo, Tokens: tokens}, nil
	case "daily":
		for _, g := range DailyGoals(playerID, p.Day) {
			if g.ID == id && !p.Done[id] && p.Today[g.Stat] >= g.Need {
				p.Done[id] = true
				p.Tasks++
				return Purse{g.Ryo, g.Tokens, g.Gems}, nil
			}
		}
	case "week":
		return p.week(id)
	case "back":
		if p.Back {
			p.Back = false
			return BackGift, nil
		}
	case "goal":
		if g, ok := GoalByID(id); ok && !p.Claimed[id] && p.Reached(id) {
			p.Claimed[id] = true
			return Purse{g.Ryo, g.Tokens, g.Gems}, nil
		}
	}
	return Purse{}, ErrNothing
}

func contains(list []string, s string) bool {
	for _, x := range list {
		if x == s {
			return true
		}
	}
	return false
}
