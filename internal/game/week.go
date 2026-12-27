package game

import "time"

// Weekly rewards count the daily tasks a player collected since Monday.
var Weekly = []Goal{
	{ID: "w3", Name: "A good start", Text: "3 daily tasks this week", Need: 3, Ryo: 150},
	{ID: "w6", Name: "In the rhythm", Text: "6 daily tasks this week", Need: 6, Ryo: 300, Tokens: 2},
	{ID: "w10", Name: "The whole week", Text: "10 daily tasks this week", Need: 10, Ryo: 500, Tokens: 5, Gems: 5},
}

// BackGift waits for whoever was away for a week or longer.
var BackGift = Purse{Ryo: 400, Tokens: 5}

const awayDays = 7

// weekOf is the Monday a day belongs to.
func weekOf(t time.Time) string {
	t = t.UTC()
	return Today(t.AddDate(0, 0, -(int(t.Weekday())+6)%7))
}

// pass moves the streak and the week on to a new day. One missed day a week is
// forgiven: people have lives.
func (p *Progress) pass(now time.Time) {
	if w := weekOf(now); p.Week != w {
		p.Week, p.Tasks, p.Chests, p.Grace = w, 0, nil, false
	}
	last, err := time.Parse("2006-01-02", p.Day)
	if err != nil {
		p.Streak = 0
		return
	}
	today, _ := time.Parse("2006-01-02", Today(now))
	gone := int(today.Sub(last).Hours()/24 + .5)
	missed := gone - 1
	if !p.Gift {
		missed++
	}
	switch {
	case missed <= 0:
	case missed == 1 && p.Streak > 0 && !p.Grace:
		p.Grace = true
	default:
		p.Streak = 0
	}
	if gone >= awayDays {
		p.Back = true
	}
}

// week pays a weekly reward once.
func (p *Progress) week(id string) (Purse, error) {
	for _, g := range Weekly {
		if g.ID == id && p.Tasks >= g.Need && !p.Chests[id] {
			if p.Chests == nil {
				p.Chests = map[string]bool{}
			}
			p.Chests[id] = true
			return Purse{g.Ryo, g.Tokens, g.Gems}, nil
		}
	}
	return Purse{}, ErrNothing
}
