package game

import (
	"errors"
	"slices"
	"testing"
	"time"
)

func TestOffersAreSane(t *testing.T) {
	last := 0.0
	for _, p := range Packs {
		if got, ok := PackByID(p.ID); !ok || got != p {
			t.Errorf("%s can't be found", p.ID)
		}
		each := float64(p.Gems) / float64(p.Cents)
		if each < last {
			t.Errorf("%s gives fewer gems for the money than the pack before it", p.ID)
		}
		last = each
		if real := (each/(float64(Packs[0].Gems)/float64(Packs[0].Cents)) - 1) * 100; float64(p.More) > real+1e-9 || float64(p.More) < real-1 {
			t.Errorf("%s says %d%% more, but it is %.1f%%", p.ID, p.More, real)
		}
	}
	for i, x := range Swaps { // three sizes of each, and more is never a worse deal
		if i%3 == 0 {
			continue
		}
		a, b := Swaps[i-1], x
		if (b.Gets.Ryo+b.Gets.Tokens)*a.Gems < (a.Gets.Ryo+a.Gets.Tokens)*b.Gems {
			t.Errorf("%s is a worse deal than %s", b.ID, a.ID)
		}
	}
	for _, x := range ShopTechniques() {
		if x.Gems > 0 && x.School != "illusion" && (x.Price == 0 || x.Ask(true) != Purse{Ryo: x.Price} || x.Ask(false) != Purse{Gems: x.Gems}) {
			t.Errorf("%s has a strange price", x.ID)
		}
	}
}

func TestGemsCanBeWon(t *testing.T) {
	won := 0
	for _, g := range Goals {
		won += g.Gems
	}
	for _, x := range ShopTechniques() {
		if x.Gems > won+WelcomeGems {
			t.Errorf("%s can't be learned without paying: %d gems, %d to win", x.ID, x.Gems, won)
		}
	}
}

func TestMembership(t *testing.T) {
	p, now := &Progress{}, time.Date(2026, 12, 27, 9, 0, 0, 0, time.UTC)
	p.Roll(now)
	if got, err := p.TakeStipend(); err != nil || got != Stipend {
		t.Fatalf("first gift: %v %v", got, err)
	}
	if _, err := p.TakeStipend(); !errors.Is(err, ErrNothing) {
		t.Error("the gift was paid twice")
	}
	p.Roll(now.AddDate(0, 0, 1))
	if _, err := p.TakeStipend(); err != nil {
		t.Error("no gift on the next day")
	}

	hunt, _ := HuntFor("yuki")
	for i := range MemberHunts {
		if err := p.Enter(hunt, false); (err == nil) != (i < HuntsPerDay) {
			t.Errorf("hunt %d: %v", i+1, err)
		}
	}
	for p.Hunts < MemberHunts {
		if err := p.Enter(hunt, true); err != nil {
			t.Fatal(err)
		}
	}
	if p.Enter(hunt, true) == nil {
		t.Error("members hunt without a limit")
	}

	kit := []string{"strike", "guard"}
	if err := p.Keep(1, kit, false); !errors.Is(err, ErrSets) {
		t.Errorf("a second loadout without membership: %v", err)
	}
	if err := p.Keep(3, kit, true); err != nil || len(p.Sets) != 4 || !slices.Equal(p.Sets[3], kit) {
		t.Errorf("fourth loadout: %v %v", p.Sets, err)
	}
	if p.Keep(4, kit, true) == nil || p.Keep(-1, kit, true) == nil {
		t.Error("loadouts beyond the limit")
	}

	r := Reward{Won: true, Ryo: 100, XP: 80}
	if r.Boost(0); r.Ryo != 125 || r.Extra != 25 || r.XP != 100 {
		t.Errorf("bonus: %+v", r)
	}
}

func TestPaperSealsGoOff(t *testing.T) {
	b := ring(t, 3, "strike", "papercranes")
	b.S.E.HP, b.S.E.MaxHP = 200, 200
	b.S.E.Status = Status{fuse: 2}
	b.begin(&b.S.E)
	if b.S.E.HP != 200 || b.S.E.Status[fuse] != 1 {
		t.Fatalf("went off too early: %d %v", b.S.E.HP, b.S.E.Status)
	}
	b.finish(&b.S.E)
	b.begin(&b.S.E)
	if b.S.E.HP != 200-tagBlast || b.S.E.Status[fuse] != 0 {
		t.Errorf("did not go off: %d %v", b.S.E.HP, b.S.E.Status)
	}
	b.S.E.Status = Status{fuse: 2}
	if cleanse(&b.S.E); b.S.E.Status[fuse] != 0 {
		t.Error("the seal can't be cleared")
	}
}

func TestButterflyDream(t *testing.T) {
	b := ring(t, 5, "strike", "fireball")
	p, e := &b.S.P, &b.S.E
	p.Energy, e.HP, e.MaxHP = 100, 100, 200
	p.Status = Status{"dream": 2}
	b.act(p, []*Fighter{e}, []*Fighter{e}, []*Fighter{p}, "fireball")
	h := b.last().Hits
	if len(h) != 1 || !h[0].Moth || h[0].Dream < 1 || h[0].Dream > dreamHeal || e.HP != 100+h[0].Dream || e.Status["burn"] != 0 {
		t.Errorf("the blow landed: %+v, %d health, %v", h, e.HP, e.Status)
	}
	if p.Status["dream"] != 0 {
		t.Error("still dreaming after the blow")
	}
}

func TestLastBellIsLouderForTheWounded(t *testing.T) {
	bell := Techniques["lastbell"]
	a, d := &Fighter{Power: 1}, &Fighter{MaxHP: 100, HP: 100}
	fresh := power(a, d, bell, 1)
	d.HP = 10
	if worn := power(a, d, bell, 1); fresh != 1 || worn < 1.8 || worn > 1.82 {
		t.Errorf("fresh %.2f, wounded %.2f", fresh, worn)
	}
}
