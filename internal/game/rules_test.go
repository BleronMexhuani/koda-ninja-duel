package game

import (
	"slices"
	"testing"
)

func TestNaturesLimitWhatCanBeLearned(t *testing.T) {
	p := &Progress{}
	if p.NatureLock(Techniques["orbs"].Needs()) != "" || p.NatureLock(Techniques["fireball"].Needs()) == "" {
		t.Error("before the choice only open techniques can be learned")
	}
	if _, err := p.Attune([]string{"fire", "fire"}, nil); err == nil {
		t.Error("the same nature twice")
	}
	if _, err := p.Attune([]string{"fire", "storm", "earth"}, nil); err == nil {
		t.Error("a Genin with three natures")
	}
	// somebody who bought all sorts of things before natures had to be chosen
	owned := map[string]int{"strike": 2, "fireball": 1, "phoenix": 2, "stonefang": 3, "orbs": 1}
	p.Forms, p.Form = map[string][]string{"stonefang": {"heavy"}}, map[string]string{"stonefang": "heavy"}
	p.Sets = [][]string{{"strike", "stonefang", "orbs"}}
	a, err := p.Attune([]string{"fire", "storm"}, owned)
	if err != nil {
		t.Fatal(err)
	}
	fang, bird := Techniques["stonefang"], Techniques["phoenix"]
	back := Techniques["fireball"].Price + fang.Price + UpgradeCost(fang, 1) + UpgradeCost(fang, 2) + FormCost(fang) + bird.Price + UpgradeCost(bird, 1)
	if a.Pay != (Purse{}) || a.Back.Ryo != back || !slices.Equal(a.Drop, []string{"phoenix", "stonefang"}) || !slices.Equal(a.Add, []string{"bolt"}) {
		t.Errorf("first choice: %+v, expected %d back", a, back)
	}
	if len(p.Forms) != 0 || len(p.Form) != 0 || slices.Contains(p.Sets[0], "stonefang") {
		t.Errorf("traces of a technique that is gone: %+v", p)
	}
	for id, open := range map[string]bool{"starfall": true, "sunspear": true, "phoenix": false, "quagmire": false, "blades": true, "redmoon": true} {
		if got := p.NatureLock(Techniques[id].Needs()) == ""; got != open {
			t.Errorf("%s open: %v", id, got)
		}
	}
	// a change of mind costs tokens, and the present is not paid back
	a, err = p.Attune([]string{"fire", "earth"}, map[string]int{"strike": 1, "fireball": 1, "bolt": 1, "thunderstep": 1})
	if err != nil || a.Pay.Tokens != NatureChange || a.Back.Ryo != Techniques["thunderstep"].Price {
		t.Errorf("second choice: %+v %v", a, err)
	}
	// a Jonin adds one without giving anything up
	p.Stats = Counters{"exam:chunin": 1, "exam:jonin": 1}
	a, err = p.Attune([]string{"fire", "earth", "water"}, map[string]int{"fireball": 1, "stonefang": 1})
	if err != nil || a.Pay != (Purse{}) || a.Back != (Purse{}) || !slices.Equal(a.Add, []string{"frostlance"}) || len(a.Drop) != 0 {
		t.Errorf("third nature: %+v %v", a, err)
	}
}

func TestEveryPairHasABond(t *testing.T) {
	seen := map[string]bool{}
	for pair, id := range Bonds() {
		if id == "" || seen[id] {
			t.Errorf("%s makes %q", pair, id)
		}
		seen[id] = true
	}
	for n, id := range FirstOf {
		if x := Techniques[id]; x.Element != n || x.With != "" || x.ReqGoal != "" || !x.Attack {
			t.Errorf("%s is no first technique of %s", id, n)
		}
	}
	for i, a := range natures { // nobody may run out of things to learn
		for _, b := range natures[i+1:] {
			p, n := &Progress{Natures: []string{a, b}}, 0
			for _, x := range ShopTechniques() {
				if len(x.Needs()) > 0 && p.NatureLock(x.Needs()) == "" {
					n++
				}
			}
			if n < 9 {
				t.Errorf("%s and %s open only %d techniques", a, b, n)
			}
		}
	}
}

func TestForms(t *testing.T) {
	total := 0
	for _, x := range ShopTechniques() {
		n := len(FormsOf(x.ID))
		total += n
		if n < 1 && x.Cost > 0 {
			t.Errorf("%s has only %d forms", x.ID, n)
		}
		for _, f := range FormsOf(x.ID) {
			if y := In(x.ID, f, false); y.Cost < 0 || y.Cost > 100 || y.Cooldown < 0 || y.Name != x.Name {
				t.Errorf("%s %s: %+v", f, x.ID, y)
			}
		}
	}
	t.Logf("%d forms altogether", total)
	p := &Progress{Stats: Counters{}, Today: Counters{}}
	if p.LearnForm("fireball", "heavy", 1) != ErrFormRank || p.LearnForm("fireball", "narrow", 2) != ErrForm || p.UseForm("fireball", "heavy") != ErrForm {
		t.Error("a form that can't be learned yet")
	}
	if err := p.LearnForm("fireball", "heavy", 2); err != nil || p.LearnForm("fireball", "heavy", 2) != ErrFormOwn {
		t.Error("learning a form", err)
	}
	kit := p.Kit(slots(2, "strike", "fireball"))
	if kit[0].Form != "" || kit[1].Form != "heavy" {
		t.Errorf("kit: %+v", kit)
	}
	f := &Fighter{Energy: 40, Moves: kit, Status: Status{}, Cooldowns: map[string]int{}}
	if CanUse(f, "fireball") { // 44 energy now
		t.Error("the heavy fireball costs more")
	}
	if err := p.UseForm("fireball", ""); err != nil || p.Kit(slots(2, "fireball"))[0].Form != "" {
		t.Error("back to the way it was taught", err)
	}
}

// A form may suit somebody better. It may not simply be better.
func TestFormsAreFair(t *testing.T) {
	t.Parallel()
	for _, f := range Forms {
		if f.ID == "wide" || f.ID == "shared" { // these are for two against two
			continue
		}
		formed := func(e *DuelEntry) {
			for i, m := range e.Moves {
				if slices.Contains(FormsOf(m.ID), f.ID) {
					e.Moves[i].Form = f.ID
				}
			}
		}
		rate := contest(t, 2500, formed, func(*DuelEntry) {})
		if rate < 42 || rate > 57 { // chance, or real? look longer
			rate = contest(t, 15000, formed, func(*DuelEntry) {})
		}
		t.Logf("%-9s %d%%", f.ID, rate)
		if rate < 42 || rate > 57 {
			t.Errorf("a fighter with nothing but %s forms wins %d%% of duels", f.ID, rate)
		}
	}
}

// Eyes should be felt, and still not decide a duel. Clothes are a nudge.
func TestBoonsAreFair(t *testing.T) {
	t.Parallel()
	for _, it := range Wardrobe {
		if len(it.Boons) == 0 {
			continue
		}
		t.Run(it.ID, func(t *testing.T) {
			t.Parallel()
			if it.Text == "" {
				t.Error("does not say what it does")
			}
			bare := func(e *DuelEntry) {
				e.Look.Iris, e.Look.Gear, e.Look.Back, e.Look.Outfit = "", "", "", ""
				if it.Kind == "weapon" {
					e.Look.Weapon = it.Style // against the first of its kind
				}
			}
			wearing := func(e *DuelEntry) {
				bare(e)
				switch it.Kind {
				case "iris":
					e.Look.Iris = it.Part
				case "gear":
					e.Look.Gear = it.Part
				case "back":
					e.Look.Back = it.Part
				case "outfit":
					e.Look.Outfit = it.Part
				case "weapon":
					e.Look.Weapon = it.Part
				default:
					t.Fatalf("nobody tries on a %s here", it.Kind)
				}
			}
			low, high := 47, 56
			if it.Kind == "iris" {
				low, high = 50, 61
			}
			rate := contest(t, 2500, wearing, bare)
			if rate < low || rate > high { // chance, or real? look longer
				rate = contest(t, 15000, wearing, bare)
			}
			t.Logf("%d%%  %s", rate, it.Text)
			if rate < low || rate > high {
				t.Errorf("wins %d%% of duels", rate)
			}
		})
	}
}

func TestDyes(t *testing.T) {
	was := DefaultLook
	was.A = "#123456" // from before dyes were sold
	l := was
	if err := l.Check(nil, was); err != nil {
		t.Error("what somebody wears already stays on:", err)
	}
	l.B = "#5b3a92"
	if l.Check(nil, was) != ErrDye {
		t.Error("a dye nobody paid for")
	}
	if err := l.Check(map[string]bool{"dye:violet": true}, was); err != nil {
		t.Error(err)
	}
	l = DefaultLook
	l.Outfit, l.A, l.B, l.T = "shinobi", "#1f4a4a", "#2f6a62", "#cfd8c8"
	if err := l.Check(map[string]bool{"outfit:shinobi": true}, was); err != nil {
		t.Error("the colours an outfit was sewn in:", err)
	}
	l.HairC, l.Eyes = "#ff00ff", "#00ff00"
	if err := l.Check(map[string]bool{"outfit:shinobi": true}, was); err != nil {
		t.Error("hair and eyes are free:", err)
	}
	for _, it := range Wardrobe {
		if it.Kind == "dye" && !hexColour.MatchString(it.Colour) || it.Kind == "outfit" && it.Dress == nil {
			t.Errorf("%s has no colour", it.ID)
		}
		if it.Kind == "iris" && it.Price < 5000 && it.Tokens < 90 {
			t.Errorf("%s is too cheap", it.ID)
		}
	}
}

// face puts two fighters opposite each other with nothing left to chance.
func face(t *testing.T, seed uint64, moves ...string) (*Battle, *Fighter, *Fighter) {
	t.Helper()
	b := ring(t, seed, moves...)
	p, e := &b.S.P, &b.S.E
	p.Paths, e.Paths, p.Boons, e.Boons, p.Look.Pet, e.Look.Pet, e.MaxHP, e.HP = nil, nil, nil, nil, "", "", 200, 200
	return b, p, e
}

func TestRareTechniques(t *testing.T) {
	b, p, e := face(t, 3, "echo", "fireball")
	b.perform(p, e, "echo")
	p.Energy = 100
	b.perform(p, e, "fireball")
	h := b.last().Hits
	if len(h) != 2 || !h[1].Echo || h[1].Amount < h[0].Amount/2-1 || h[1].Amount > h[0].Amount/2+1 || p.Status["echo"] != 0 {
		t.Errorf("echo: %+v", h)
	}

	b, p, e = face(t, 4, "lastcandle")
	b.perform(p, e, "lastcandle")
	p.HP = 5
	e.Moves, e.Energy = slots(1, "voidlotus"), 100
	b.perform(e, p, "voidlotus")
	if p.HP != 1 || !b.last().Hits[0].Saved {
		t.Errorf("the candle went out at %d health: %+v", p.HP, b.last())
	}
	b.begin(p)
	if p.Status["candle"] != 0 {
		t.Error("the candle burns too long")
	}

	b, p, e = face(t, 5, "waitingblade")
	b.perform(p, e, "waitingblade")
	e.Moves, e.Energy = slots(1, "strike"), 100
	b.perform(e, p, "strike")
	if x := b.last().Hits[0]; x.Parry < parryLo || x.Parry > parryHi || p.Status["poised"] != 0 || e.HP > 200-parryLo {
		t.Errorf("waiting blade: %+v", x)
	}

	b, p, e = face(t, 6, "burden")
	p.Status = Status{"burn": 3, "poison": 2, "blackfire": 3, "haste": 2}
	b.perform(p, e, "burden")
	if e.Status["burn"] != 3 || e.Status["poison"] != 2 || e.Status["blackfire"] != 0 || p.Status["burn"] != 0 || p.Status["blackfire"] == 0 || p.Status["haste"] == 0 {
		t.Errorf("burden: %v and %v", p.Status, e.Status)
	}
	p.Status, e.Status, p.Energy, p.Cooldowns = Status{"burn": 3}, Status{"guard": 1}, 100, map[string]int{}
	b.perform(p, e, "burden")
	if e.Status["burn"] != 0 || p.Status["burn"] != 0 {
		t.Errorf("a guard keeps a burden off: %v and %v", p.Status, e.Status)
	}

	b, p, e = face(t, 7, "borrowedface")
	e.Status = Status{"fury": 2, "regen": 3, "steady": 2, "burn": 2}
	b.perform(p, e, "borrowedface")
	if x := b.last().Hits[0]; !x.Stolen || p.Status["fury"] != 2 || p.Status["regen"] != 3 || p.Status["burn"] != 0 || e.Status["fury"] != 0 || e.Status["steady"] == 0 {
		t.Errorf("borrowed face: %v and %v, %+v", p.Status, e.Status, x)
	}

	b, p, e = face(t, 8, "wheel")
	e.Stance = "fire"
	b.perform(p, e, "wheel")
	if x := b.last().Hits[0]; x.Nature != "water" || x.Edge != 1 || p.Stance != "water" {
		t.Errorf("wheel: %+v, stance %s", x, p.Stance)
	}
}

func TestEyesDoWhatTheySay(t *testing.T) {
	b, p, e := face(t, 9, "strike")
	p.Boons = Boons{"energy": 3, "start": 5}
	p.Energy = 10
	b.begin(p)
	if p.Energy != 10+turnEnergy+3 {
		t.Errorf("energy after a turn: %d", p.Energy)
	}
	e.Boons = Boons{"will": 1}
	if b.put(e, p, Effect{ID: "fear", Turns: 2}) || !b.put(e, p, Effect{ID: "burn", Turns: 2}) {
		t.Error("a strong will shakes off fear, not fire")
	}
	if v := agility(&Fighter{Boons: Boons{"aim": .1}}, &Fighter{Boons: Boons{"dodge": .1}}); v > .001 {
		t.Errorf("aim against dodge: %v", v)
	}
	l := DefaultLook
	l.Iris, l.Gear = "slit", "cat_side"
	if got := l.Boons(); got["dodge"] < .0599 || got["dodge"] > .0601 {
		t.Errorf("boons add up: %v", got)
	}
}

func TestQuestions(t *testing.T) {
	texts := map[string]bool{}
	for _, e := range Exams {
		for seed := range uint32(400) {
			list := e.Questions(seed)
			if len(list) != e.Ask {
				t.Fatalf("%d questions", len(list))
			}
			for _, q := range list {
				texts[q.Text] = true
				o := slices.Clone(q.Options)
				slices.Sort(o)
				if len(o) != 4 || len(slices.Compact(o)) != 4 || q.right < 0 || q.right > 3 {
					t.Fatalf("%+v", q)
				}
			}
			if again := e.Questions(seed); again[0].Text != list[0].Text || again[0].right != list[0].right {
				t.Fatal("the paper changes while it is written")
			}
		}
	}
	t.Logf("%d different questions", len(texts))
}

func TestExam(t *testing.T) {
	p := &Progress{Stats: Counters{}, Today: Counters{}}
	fight := func(id string, n int) Mission {
		m, ok := MissionByID("exam:" + id + ":" + string(rune('0'+n)))
		if !ok {
			t.Fatal(id, n)
		}
		return m
	}
	if p.SitExam("jonin", 1) != ErrExam || p.SitExam("nothing", 1) != ErrExam || p.Enter(fight("chunin", 1), false) != ErrExamDoor {
		t.Error("in through the back door")
	}
	if err := p.SitExam("chunin", 5); err != nil {
		t.Fatal(err)
	}
	e, _ := ExamByID("chunin")
	var good []int
	for _, q := range e.Questions(5) {
		good = append(good, q.right)
	}
	if _, _, err := p.Answer(good[:3]); err != ErrAnswers {
		t.Error("an unfinished paper:", err)
	}
	if p.Enter(fight("chunin", 1), false) != ErrExamDoor {
		t.Error("the fights open after the questions")
	}
	bad := slices.Clone(good)
	bad[0], bad[1] = (bad[0]+1)%4, (bad[1]+1)%4
	if right, ok, err := p.Answer(bad); ok || err != nil || !slices.Equal(right, good) || p.Exam != nil {
		t.Error("two wrong answers are too many", right, ok, err)
	}
	pass := func() {
		if err := p.SitExam("chunin", 5); err != nil {
			t.Fatal(err)
		}
		if _, ok, err := p.Answer(good); !ok || err != nil {
			t.Fatal("all answers right", err)
		}
	}
	end := func(m Mission, winner string) Reward {
		if err := p.Enter(m, false); err != nil {
			t.Fatal(m.ID, err)
		}
		return p.Settle(m, &State{MissionID: m.ID, Winner: winner, Turn: 9, P: Fighter{HP: 60, MaxHP: 200}}, true, 5000)
	}
	pass()
	end(fight("chunin", 1), "p")
	if p.Exam.Stage != 2 || p.Exam.HP != 140 {
		t.Errorf("after the first fight: %+v", p.Exam)
	}
	end(fight("chunin", 2), "e")
	if p.Exam != nil || p.Grade() != Genin {
		t.Error("whoever falls starts again")
	}
	pass()
	for n := 1; n <= 3; n++ {
		r := end(fight("chunin", n), "p")
		if (r.Grade == Chunin) != (n == 3) || r.Ryo == 0 {
			t.Errorf("fight %d: %+v", n, r)
		}
	}
	if p.Grade() != Chunin || !p.Reached("chunin") || p.Exam != nil || p.SitExam("chunin", 1) != ErrExam || p.SitExam("jonin", 1) != nil {
		t.Errorf("a new Chunin: %+v", p)
	}
	p.Abandon("exam:jonin:1")
	if p.Exam != nil {
		t.Error("walking out ends the exam")
	}
}

// The places of an exam change the fight, and every nature must have a way through.
func TestExamsCanBePassed(t *testing.T) {
	t.Parallel()
	for _, e := range Exams {
		all := 1.0
		for i, x := range e.Trials {
			m, _ := MissionByID("exam:" + e.ID + ":" + string(rune('1'+i)))
			rate, turns := winRate(t, m, hero(e.ReqLevel+1, nil), 500)
			all *= float64(rate) / 100
			t.Logf("%s, %-24s won %3d%%, %d turns", e.ID, x.Name, rate, turns)
			if rate < 30 || rate > 92 {
				t.Errorf("%s is won %d%% of the time", x.Name, rate)
			}
			if x.Rule != "" && Conditions[x.Rule].Name == "" || e.ReqLevel == 0 {
				t.Errorf("%s: unknown rule %q", x.Name, x.Rule)
			}
			owned := map[string]bool{}
			for _, it := range Wardrobe {
				owned[it.ID] = true
			}
			if err := x.Foe.Look.Check(owned, x.Foe.Look); err != nil {
				t.Errorf("%s wears something that does not exist", x.Foe.Name)
			}
			for _, id := range x.Foe.Moves {
				if Techniques[id].ID == "" {
					t.Errorf("%s knows an unknown technique %s", x.Foe.Name, id)
				}
			}
		}
		t.Logf("%s: about %.0f%% of all tries go through", e.ID, all*100)
	}
}

// What a duel is decided by: not levels, and not ranks.
func TestRanksDoNotCountInDuels(t *testing.T) {
	e := testEntries(2)
	e[0].Moves, e[1].Moves = slots(3, "strike", "fireball"), slots(1, "strike", "fireball")
	d, _, err := NewDuel("1v1", e, rnd(1))
	if err != nil || d.Fighters[0].Moves[1].Rank != 1 || e[0].Moves[1].Rank != 3 {
		t.Errorf("%+v %v", d.Fighters[0].Moves, err)
	}
}
