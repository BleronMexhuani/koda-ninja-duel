package game

import "testing"

func TestClanNames(t *testing.T) {
	for in, want := range map[string]error{"Storm Foxes": nil, "  Ash 9 ": nil, "O'Hara-Clan": nil, "abc": nil, "ab": ErrClanName, "": ErrClanName, "Nineteen letters ab": ErrClanName,
		"two  spaces": ErrClanName, "-dash": ErrClanName, "end-": ErrClanName, "<b>x</b>": ErrClanName, "ädler": ErrClanName, "a\nb c": ErrClanName, "Adm1n Team": ErrClanWord, "s h i t": ErrClanWord, "F-U-C-K 1": ErrClanWord} {
		if _, err := ClanName(in); err != want {
			t.Errorf("%q: %v", in, err)
		}
	}
	if n, _ := ClanName("  Ash 9 "); n != "Ash 9" {
		t.Errorf("%q", n)
	}
	for c, ok := range map[Crest]bool{{0, 0, 0, 1}: true, {5, 9, 9, 0}: true, {6, 0, 0, 1}: false, {0, 10, 0, 1}: false, {0, 0, 3, 3}: false, {-1, 0, 0, 1}: false, {0, 0, 10, 1}: false} {
		if (c.Check() == nil) != ok {
			t.Errorf("%+v", c)
		}
	}
}

func TestClanStages(t *testing.T) {
	for n := 1; n < 24; n++ {
		if ClanStage(n+1) <= ClanStage(n) {
			t.Errorf("stage %d", n)
		}
	}
	if ClanStage(1) != 1500 || ClanStage(0) != 1500 || ClanStage(500) != ClanStage(24) {
		t.Error(ClanStage(1), ClanStage(24))
	}
	if ClanBountySum(0, 40) != ClanBountySum(0, ClanBounties) || ClanBountySum(3, 3) != (Purse{}) || ClanBountySum(20, 30) != (Purse{}) || ClanBountySum(0, 2) != (Purse{Ryo: 180, Tokens: 1}) {
		t.Errorf("%+v", ClanBountySum(0, 2))
	}
	if n, p := ClanPay(900, 1); n != 2 || p.Ryo != 250 {
		t.Error(n, p)
	}
	if n, p := ClanPay(99, 0); n != 0 || p != (Purse{}) {
		t.Error(n, p)
	}
	for _, id := range []string{"clan:0", "clan:", "clan:1 ", "clan:01"} {
		if _, ok := MissionByID(id); ok {
			t.Error(id)
		}
	}
}

// Everybody can do something to every boss, whatever their level.
func TestClanBossesCanBeHurt(t *testing.T) {
	t.Parallel()
	for w := 1; w <= len(clanBosses); w++ {
		m, ok := MissionByID(ClanFightID(w))
		if !ok {
			t.Fatal(w)
		}
		for _, level := range []int{3, 12, 30} {
			sum := 0
			for seed := uint64(1); seed <= 40; seed++ {
				b, err := NewBattle(m.AtStage(9, 9000, level), hero(level, kitFor(level, seed)), rnd(seed))
				if err != nil {
					t.Fatal(err)
				}
				if b.S.E.HP != 9000 || b.S.From != 9000 || b.S.E.MaxHP != ClanStage(9) || b.Events[0].Snaps["e"].HP != 9000 {
					t.Fatalf("the boss begins with %d of %d", b.S.E.HP, b.S.E.MaxHP)
				}
				for b.S.Phase == "player" {
					id, _ := b.think(&b.S.P, []*Fighter{&b.S.E}, []*Fighter{&b.S.P}, 6)
					if err := b.PlayerMove(id); err != nil {
						t.Fatal(err)
					}
				}
				sum += b.S.Damage()
			}
			t.Logf("%-18s level %2d: %d damage a fight", m.Name, level, sum/40)
			if sum/40 < 60 || sum/40 > 900 {
				t.Errorf("%s at level %d takes %d damage", m.Name, level, sum/40)
			}
		}
	}
}
