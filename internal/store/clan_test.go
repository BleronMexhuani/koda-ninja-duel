package store

import (
	"context"
	"errors"
	"fmt"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

var bg = context.Background()

func rich(t *testing.T, s *Store, ps ...*Player) {
	t.Helper()
	for _, p := range ps {
		if _, err := s.DB.Exec(`UPDATE players SET ryo = 5000 WHERE id = $1`, p.ID); err != nil {
			t.Fatal(err)
		}
	}
}

// founded gives a clan led by the first player, with the others in it.
func founded(t *testing.T, s *Store, ps ...*Player) *ClanView {
	t.Helper()
	rich(t, s, ps[0])
	if err := s.FoundClan(bg, ps[0].ID, strings.ReplaceAll(ps[0].Username, "_", " "), game.Crest{Front: 1}); err != nil {
		t.Fatal(err)
	}
	c, err := s.ClanOf(bg, ps[0].ID)
	if err != nil {
		t.Fatal(err)
	}
	for _, p := range ps[1:] {
		if err := s.JoinClan(bg, p.ID, c.Code); err != nil {
			t.Fatal(err)
		}
	}
	return clanOf(t, s, ps[0])
}

func clanOf(t *testing.T, s *Store, p *Player) *ClanView {
	t.Helper()
	c, err := s.ClanOf(bg, p.ID)
	if err != nil {
		t.Fatal(err)
	}
	return c
}

func roles(c *ClanView) string {
	out := map[string]int{}
	for _, m := range c.Mates {
		out[m.Username[:2]] = m.Role
	}
	return fmt.Sprint(out)
}

func want(t *testing.T, what string, got, want error) {
	t.Helper()
	if !errors.Is(got, want) {
		t.Errorf("%s: %v, want %v", what, got, want)
	}
}

// charge begins a fight against the boss; strike ends it with some damage.
func charge(t *testing.T, s *Store, p *Player) (string, error) {
	t.Helper()
	return s.StartClanFight(bg, p.ID, func(_ *game.Progress, stage, hp int) (*game.State, error) {
		return &game.State{MissionID: game.ClanFightID(game.TrialWeek(game.Clock())), Turn: 7, From: hp, E: game.Fighter{HP: hp}}, nil
	})
}

func strike(s *Store, p *Player, fight string, damage int) (*game.ClanResult, error) {
	c := &game.ClanResult{Damage: damage}
	return c, s.WithBattle(bg, p.ID, fight, func(b *BattleRow, _ *game.Progress, _ bool, _ int) (*Settlement, error) {
		c.Week, _ = game.ClanFightNo(b.MissionID)
		return &Settlement{Turns: 7, Clan: c}, nil
	})
}

func TestClanFounding(t *testing.T) {
	s, _ := testStore(t)
	p := testPlayers(t, s, 3, false)
	name := "F " + p[0].Username[3:]
	want(t, "without money", s.FoundClan(bg, p[0].ID, name, game.Crest{Front: 1}), ErrNoFunds)
	rich(t, s, p...)
	want(t, "bad name", s.FoundClan(bg, p[0].ID, "<x>", game.Crest{Front: 1}), game.ErrClanName)
	want(t, "bad crest", s.FoundClan(bg, p[0].ID, name, game.Crest{}), game.ErrClanCrest)
	var ok, taken atomic.Int32
	var wg sync.WaitGroup
	for i := range 9 { // three people, three clicks each, one name in two spellings
		wg.Add(1)
		go func() {
			defer wg.Done()
			n := name
			if i%2 == 1 {
				n = strings.ToUpper(name)
			}
			switch err := s.FoundClan(bg, p[i%3].ID, n, game.Crest{Front: 1}); {
			case err == nil:
				ok.Add(1)
			case errors.Is(err, game.ErrClanTaken) || errors.Is(err, game.ErrInClan):
				taken.Add(1)
			default:
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	if ok.Load() != 1 || taken.Load() != 8 {
		t.Errorf("founded %d times", ok.Load())
	}
	paid := 0
	for _, x := range p {
		v, _ := s.PlayerByID(bg, x.ID)
		paid += 5000 - v.Ryo
	}
	if paid != game.ClanPrice {
		t.Errorf("paid %d", paid)
	}
}

func TestClanRoles(t *testing.T) {
	s, set := testStore(t)
	p := testPlayers(t, s, 7, false)
	c := founded(t, s, p[0], p[1], p[2], p[3])
	want(t, "somebody else's clan", s.KickMate(bg, p[4].ID, p[1].Username), game.ErrNoClan)
	if roles(c) != "map[s0:2 s1:0 s2:0 s3:0]" || c.Code == "" || clanOf(t, s, p[1]).Code != "" {
		t.Fatalf("%s %+v", roles(c), c)
	}
	want(t, "a member kicks", s.KickMate(bg, p[1].ID, p[2].Username), game.ErrClanRole)
	want(t, "a member promotes", s.SetRole(bg, p[1].ID, p[1].Username, 2), game.ErrClanRole)
	want(t, "a member answers", s.AnswerClan(bg, p[1].ID, p[2].Username, true), game.ErrClanRole)
	want(t, "a member's crest", s.SetCrest(bg, p[1].ID, game.Crest{Front: 2}), game.ErrClanRole)
	want(t, "a member's code", s.NewClanCode(bg, p[1].ID), game.ErrClanRole)
	want(t, "officer", s.SetRole(bg, p[0].ID, p[1].Username, 1), nil)
	want(t, "officer", s.SetRole(bg, p[0].ID, p[2].Username, 1), nil)
	want(t, "an officer kicks an officer", s.KickMate(bg, p[1].ID, p[2].Username), game.ErrClanRole)
	want(t, "an officer kicks the leader", s.KickMate(bg, p[1].ID, p[0].Username), game.ErrClanRole)
	want(t, "an officer kicks themselves", s.KickMate(bg, p[1].ID, p[1].Username), game.ErrClanRole)
	want(t, "an officer promotes", s.SetRole(bg, p[1].ID, p[3].Username, 1), game.ErrClanRole)
	want(t, "a strange role", s.SetRole(bg, p[0].ID, p[3].Username, 9), game.ErrClanRole)
	want(t, "the leader's own role", s.SetRole(bg, p[0].ID, p[0].Username, 0), game.ErrClanRole)
	want(t, "a stranger", s.KickMate(bg, p[0].ID, p[5].Username), game.ErrNotMate)
	want(t, "an officer kicks a member", s.KickMate(bg, p[1].ID, p[3].Username), nil)
	want(t, "hand over", s.SetRole(bg, p[0].ID, p[2].Username, 2), nil)
	if r := roles(clanOf(t, s, p[0])); r != "map[s0:1 s1:1 s2:2]" {
		t.Error(r)
	}

	for i := range 2 { // asking twice is asking once
		want(t, "ask", s.AskClan(bg, p[4+i/2].ID, c.ID, true), nil)
	}
	want(t, "ask", s.AskClan(bg, p[5].ID, c.ID, true), nil)
	want(t, "ask", s.AskClan(bg, p[6].ID, c.ID, true), nil)
	want(t, "ask nobody", s.AskClan(bg, p[6].ID, 1<<40, true), game.ErrClanGone)
	want(t, "in a clan", s.AskClan(bg, p[0].ID, c.ID, true), game.ErrInClan)
	if n := len(clanOf(t, s, p[1]).Requests); n != 3 {
		t.Errorf("%d requests", n)
	}
	want(t, "yes", s.AnswerClan(bg, p[1].ID, p[4].Username, true), nil)
	want(t, "no", s.AnswerClan(bg, p[1].ID, p[5].Username, false), nil)
	want(t, "take it back", s.AskClan(bg, p[6].ID, c.ID, false), nil)
	want(t, "too late", s.AnswerClan(bg, p[1].ID, p[6].Username, true), game.ErrNoAsk)

	old := clanOf(t, s, p[2]).Code
	want(t, "new code", s.NewClanCode(bg, p[2].ID), nil)
	want(t, "the old code", s.JoinClan(bg, p[6].ID, old), game.ErrClanGone)

	want(t, "the leader leaves", s.LeaveClan(bg, p[2].ID), nil)
	if r := roles(clanOf(t, s, p[0])); r != "map[s0:2 s1:1 s4:0]" { // the officer who has been there the longest
		t.Error(r)
	}
	for _, x := range []*Player{p[0], p[4], p[1]} {
		want(t, "leave", s.LeaveClan(bg, x.ID), nil)
	}
	want(t, "leave twice", s.LeaveClan(bg, p[1].ID), game.ErrNoClan)
	var n int
	if _ = s.DB.QueryRow(`SELECT count(*) FROM clans WHERE id = $1`, c.ID).Scan(&n); n != 0 {
		t.Error("an empty clan stays")
	}
	rich(t, s, p[6])
	want(t, "the name is free again", s.FoundClan(bg, p[6].ID, c.Name, game.Crest{Front: 1}), nil)
	_ = set
}

func TestClanIsFull(t *testing.T) {
	s, _ := testStore(t)
	p := testPlayers(t, s, game.ClanMost+6, false)
	c := founded(t, s, p[0])
	var full atomic.Int32
	var wg sync.WaitGroup
	for _, x := range p[1:] {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if err := s.JoinClan(bg, x.ID, c.Code); errors.Is(err, game.ErrClanFull) {
				full.Add(1)
			} else if err != nil {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	if n := len(clanOf(t, s, p[0]).Mates); n != game.ClanMost || full.Load() != 6 {
		t.Errorf("%d members, %d turned away", n, full.Load())
	}
}

func TestEverybodyLeavesAtOnce(t *testing.T) {
	s, _ := testStore(t)
	p := testPlayers(t, s, 8, false)
	c := founded(t, s, p...)
	var wg sync.WaitGroup
	for _, x := range p[:7] {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if err := s.LeaveClan(bg, x.ID); err != nil {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	if v := clanOf(t, s, p[7]); v == nil || v.ID != c.ID || len(v.Mates) != 1 || v.Role != game.ClanLeader {
		t.Errorf("%+v", v)
	}
}

func TestClanBossTogether(t *testing.T) {
	s, _ := testStore(t)
	p := testPlayers(t, s, 6, false)
	founded(t, s, p...)
	fights := make([]string, len(p))
	for i, x := range p {
		id, err := charge(t, s, x)
		if err != nil {
			t.Fatal(err)
		}
		fights[i] = id
	}
	var settled, felled atomic.Int32
	var wg sync.WaitGroup
	for i := range 4 * len(p) { // six fights end in the same moment, and everybody clicks four times
		wg.Add(1)
		go func() {
			defer wg.Done()
			r, err := strike(s, p[i%6], fights[i%6], 400)
			if err == nil {
				settled.Add(1)
				felled.Add(int32(r.Felled))
			} else if !errors.Is(err, ErrNotFound) {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	v := clanOf(t, s, p[0])
	if settled.Load() != 6 || felled.Load() != 1 || v.Stage != 2 || v.HP != game.ClanStage(2)-(2400-game.ClanStage(1)) {
		t.Errorf("%d settled, %d felled, stage %d with %d", settled.Load(), felled.Load(), v.Stage, v.HP)
	}
	for _, m := range v.Mates {
		if m.Damage != 400 {
			t.Errorf("%+v", m)
		}
	}

	from, _ := s.PlayerByID(bg, p[0].ID)
	var paid atomic.Int32
	for range 8 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if got, err := s.ClaimClan(bg, p[0].ID); err == nil {
				paid.Add(1)
				if got != game.ClanBounty(1) {
					t.Errorf("%+v", got)
				}
			} else if !errors.Is(err, game.ErrNothing) {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	if to, _ := s.PlayerByID(bg, p[0].ID); paid.Load() != 1 || to.Ryo-from.Ryo != game.ClanBounty(1).Ryo {
		t.Errorf("paid %d times", paid.Load())
	}
	id, err := charge(t, s, p[0])
	want(t, "the second try", err, nil)
	if r, err := strike(s, p[0], id, 9000); err != nil || r.Felled != 3 || r.Total != 9400 || r.Steps != 4 { // through several stages at once
		t.Errorf("%+v %v", r, err)
	}
	_, err = charge(t, s, p[0])
	want(t, "a third try", err, game.ErrClanTries)
	if w, err := s.ClanWeek(bg, p[0].ID); err != nil || w.Tries != 0 || w.Stages != 3 || w.Waits != game.ClanBountySum(1, 4) {
		t.Errorf("%+v %v", w, err)
	}
}

func TestClanTriesAtOnce(t *testing.T) {
	s, set := testStore(t)
	p := testPlayers(t, s, 1, false)
	founded(t, s, p[0])
	var ok atomic.Int32
	var wg sync.WaitGroup
	for range 8 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if _, err := charge(t, s, p[0]); err == nil {
				ok.Add(1)
			} else if !errors.Is(err, game.ErrClanTries) {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	if ok.Load() != game.ClanTries {
		t.Errorf("%d fights in a day", ok.Load())
	}
	set(game.Clock().Add(24 * time.Hour))
	if _, err := charge(t, s, p[0]); err != nil {
		t.Errorf("the next day: %v", err)
	}
}

func TestClanHopping(t *testing.T) {
	s, set := testStore(t)
	p := testPlayers(t, s, 4, false)
	one, two := founded(t, s, p[0], p[1]), founded(t, s, p[2], p[3])
	id, err := charge(t, s, p[1])
	want(t, "a fight", err, nil)
	want(t, "kicked while fighting", s.KickMate(bg, p[0].ID, p[1].Username), nil)
	if r, err := strike(s, p[1], id, 700); err != nil || !r.Out || r.Paid != (game.Purse{}) {
		t.Errorf("%+v %v", r, err)
	}
	if v := clanOf(t, s, p[0]); v.HP != game.ClanStage(1) {
		t.Errorf("somebody from outside hurt the boss: %d", v.HP)
	}
	want(t, "back in", s.JoinClan(bg, p[1].ID, one.Code), nil)
	id, err = charge(t, s, p[1])
	want(t, "the second try", err, nil)
	if r, err := strike(s, p[1], id, 1600); err != nil || r.Out || r.Felled != 1 || r.Steps != 2 {
		t.Errorf("%+v %v", r, err)
	}
	want(t, "leave", s.LeaveClan(bg, p[1].ID), nil)
	want(t, "into the other clan", s.JoinClan(bg, p[1].ID, two.Code), nil)
	set(game.Clock().Add(24 * time.Hour))
	_, err = charge(t, s, p[1])
	want(t, "a second boss in the same week", err, game.ErrOtherClan)
	if w, _ := s.ClanWeek(bg, p[1].ID); !w.Other || w.Tries != 2 || w.Stages != 1 {
		t.Errorf("%+v", w)
	}

	want(t, "the last one leaves", s.LeaveClan(bg, p[0].ID), nil) // and the first clan is gone
	if got, err := s.ClaimClan(bg, p[1].ID); err != nil || got != game.ClanBounty(1) {
		t.Errorf("what was earned in a clan that is gone: %+v %v", got, err)
	}
	_, err = s.ClaimClan(bg, p[1].ID)
	want(t, "twice", err, game.ErrNothing)
	_, err = s.ClaimClan(bg, p[3].ID)
	want(t, "who did nothing", err, game.ErrNothing)

	set(game.Clock().Add(7 * 24 * time.Hour))
	if _, err = charge(t, s, p[1]); err != nil {
		t.Errorf("the week after: %v", err)
	}
}

func TestClanWeekTurns(t *testing.T) {
	s, set := testStore(t)
	p := testPlayers(t, s, 1, false)
	founded(t, s, p[0])
	id, err := charge(t, s, p[0])
	want(t, "a fight", err, nil)
	week := game.TrialWeek(game.Clock())
	set(game.ClanEnd(week).Add(time.Hour))
	if r, err := strike(s, p[0], id, 1500); err != nil || r.Week != week || r.Felled != 1 {
		t.Errorf("%+v %v", r, err)
	}
	if v := clanOf(t, s, p[0]); v.Stage != 1 || v.HP != game.ClanStage(1) || v.Mates[0].Damage != 0 {
		t.Errorf("a new boss is unhurt: %+v", v)
	}
	if got, err := s.ClaimClan(bg, p[0].ID); err != nil || got != game.ClanBounty(1) {
		t.Errorf("last week's stage: %+v %v", got, err)
	}
}
