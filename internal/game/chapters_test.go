package game

import (
	"testing"
	"time"
)

func TestChaptersHangTogether(t *testing.T) {
	done := map[string]bool{"": true}
	last, level := 0, 0
	for _, m := range Missions {
		if !done[m.ReqMission] {
			t.Errorf("%s asks for %s, which comes later", m.ID, m.ReqMission)
		}
		if m.Chapter > last {
			level = 0 // a tale may run beside the one before
		}
		if m.Chapter < last || m.Chapter < 1 || m.Chapter > len(Chapters) || m.ReqLevel < level {
			t.Errorf("%s is out of order: chapter %d, level %d", m.ID, m.Chapter, m.ReqLevel)
		}
		last, level = m.Chapter, m.ReqLevel
		done[m.ID] = true
		e, ok := Enemies[m.Enemy]
		if !ok {
			t.Fatalf("%s has no opponent %s", m.ID, m.Enemy)
		}
		for _, id := range e.Moves {
			if _, ok := Techniques[id]; !ok {
				t.Errorf("%s knows no technique %q", e.ID, id)
			}
		}
	}
}

func TestVowsPayOnce(t *testing.T) {
	m, _ := MissionByID("rina")
	p := &Progress{}
	p.Roll(testDay)
	won := func(turn, hp int) Reward {
		return p.Settle(m, &State{Winner: "p", Turn: turn, P: Fighter{HP: hp, MaxHP: 200}}, false, 0)
	}
	if r := won(m.Par+1, 100); len(r.Vows) != 1 || r.Ryo != m.Ryo+VowRyo || r.Tokens != m.Tokens+VowTokens {
		t.Fatalf("half the health should keep one vow: %+v", r)
	}
	if r := won(m.Par, 200); len(r.Vows) != 1 {
		t.Fatalf("speed should keep the other: %+v", r)
	}
	if r := won(m.Par, 200); len(r.Vows) != 0 || r.Ryo != m.Ryo || p.Stats["vow"] != 2 {
		t.Fatalf("a vow pays once: %+v", r)
	}
	if r := p.Settle(m, &State{Winner: "e", Turn: 1, P: Fighter{HP: 200, MaxHP: 200}}, false, 0); len(r.Vows) != 0 {
		t.Fatal("a loss keeps no vows")
	}
}

func TestContract(t *testing.T) {
	p := &Progress{}
	p.Roll(testDay)
	m, ok := MissionByID(ContractFor(p.Day, 12))
	if again, _ := MissionByID(m.ID); !ok || again.Enemy != m.Enemy || again.Rule != m.Rule || again.Twist != m.Twist {
		t.Fatal("a contract is the same all day")
	}
	if err := p.Enter(m, false); err != nil {
		t.Fatal(err)
	}
	lost, won := &State{Winner: "e", P: Fighter{MaxHP: 100}}, &State{Winner: "p", Turn: 5, P: Fighter{HP: 50, MaxHP: 100}}
	if r := p.Settle(m, lost, false, 0); r.Gems != 0 || p.Signed {
		t.Fatal("a loss doesn't use it up")
	}
	if r := p.Settle(m, won, false, 0); r.Gems != m.Gems || r.Tokens != m.Tokens || m.Gems == 0 {
		t.Fatalf("it should pay gems: %+v", r)
	}
	if p.Enter(m, false) != ErrContract {
		t.Fatal("one a day")
	}
	if r := p.Settle(m, won, false, 0); r.Gems != 0 || r.Tokens != 0 {
		t.Fatal("gems come once a day")
	}
	p.Roll(testDay.Add(24 * time.Hour))
	if p.Enter(m, false) != ErrOldContract {
		t.Fatal("yesterday's paper is worth nothing")
	}
	next, _ := MissionByID(ContractFor(p.Day, 12))
	if err := p.Enter(next, false); err != nil {
		t.Fatal(err)
	}
	for _, id := range []string{"contract:", "contract:2026-12-27", "contract:2026-12-27:9", "contract:2026-12-27:-1", "contract:x:1"} {
		if _, ok := MissionByID(id); ok {
			t.Errorf("%q is no contract", id)
		}
	}
}

func TestContractsAreWinnable(t *testing.T) {
	t.Parallel()
	day := testDay
	for i, tier := range contractTiers {
		for d := range 12 {
			m, _ := MissionByID(ContractFor(Today(day.AddDate(0, 0, d)), tier.Level))
			rate, turns := winRate(t, m, hero(tier.Level+1, nil), 80)
			t.Logf("level %2d %-10s rule %-6s twist %-6s: won %3d%%, %d turns", tier.Level+1, m.Enemy, m.Rule, m.Twist, rate, turns)
			if rate < 30 {
				t.Errorf("contract %d against %s (%s%s) is won only %d%% of the time", i, m.Enemy, m.Rule, m.Twist, rate)
			}
		}
	}
}
