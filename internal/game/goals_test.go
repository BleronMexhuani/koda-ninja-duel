package game

import (
	"testing"
	"time"
)

var testDay = time.Date(2027, 1, 10, 12, 0, 0, 0, time.UTC)

func TestDailyGiftsAndStreaks(t *testing.T) {
	p := &Progress{}
	for day := range 8 {
		p.Roll(testDay.AddDate(0, 0, day))
		if _, _, err := p.Claim(1, "gift", ""); err != nil || p.Streak != day+1 {
			t.Fatalf("day %d: streak %d, %v", day, p.Streak, err)
		}
		if _, _, err := p.Claim(1, "gift", ""); err == nil {
			t.Fatal("the gift can be taken once a day")
		}
	}
	p.Roll(testDay.AddDate(0, 0, 10))
	if _, _, _ = p.Claim(1, "gift", ""); p.Streak != 1 {
		t.Fatalf("a missed day should end the streak, has %d", p.Streak)
	}
}

func TestDailyTasks(t *testing.T) {
	p := &Progress{}
	p.Roll(testDay)
	list := DailyGoals(7, p.Day)
	if len(list) != 3 || list[0] != DailyGoals(7, p.Day)[0] {
		t.Fatal("a player should keep the same three tasks all day")
	}
	g := list[0]
	if _, _, err := p.Claim(7, "daily", g.ID); err == nil {
		t.Fatal("unfinished tasks don't pay")
	}
	p.Count(Counters{g.Stat: g.Need})
	if ryo, _, err := p.Claim(7, "daily", g.ID); err != nil || ryo != g.Ryo {
		t.Fatalf("finished task: %d %v", ryo, err)
	}
	if _, _, err := p.Claim(7, "daily", g.ID); err == nil {
		t.Fatal("a task pays once")
	}
}

func TestTowerCarriesWounds(t *testing.T) {
	p := &Progress{}
	p.Roll(testDay)
	m, _ := MissionByID("tower:6")
	r := p.Settle(m, &State{Winner: "p", Turn: 9, P: Fighter{HP: 40, MaxHP: 150}}, false, 0)
	if p.Floor != 6 || p.TowerHP != 90 || !r.FirstClear {
		t.Fatalf("floor %d, health %d, %+v", p.Floor, p.TowerHP, r)
	}
	if again := p.Settle(m, &State{Winner: "p", Turn: 9, P: Fighter{HP: 40, MaxHP: 150}}, false, 0); again.FirstClear {
		t.Fatal("a floor pays its bonus once")
	}
	m, _ = MissionByID("tower:7")
	p.Settle(m, &State{Winner: "e"}, false, 0)
	if p.Floor != 5 || p.TowerHP != 0 {
		t.Fatalf("a loss should lead back to floor 5, not %d", p.Floor)
	}
	for _, id := range []string{"tower:0", "tower:x", "hunt:bandit", "nobody"} {
		if _, ok := MissionByID(id); ok {
			t.Errorf("%s should not exist", id)
		}
	}
}
