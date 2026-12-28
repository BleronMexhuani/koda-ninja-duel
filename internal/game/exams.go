package game

import (
	"errors"
	"fmt"
	"math/rand/v2"
	"slices"
	"strconv"
	"strings"
)

// Grades of a ninja. Everybody starts as a Genin.
const (
	Genin = iota
	Chunin
	Jonin
)

// Exam is a grade to be earned: questions about the rules first, then fights in
// a row in places that change them, with the wounds of one carried to the next.
type Exam struct {
	ID       string   `json:"id"`
	Name     string   `json:"name"`
	Text     string   `json:"text"`
	Grade    int      `json:"grade"`
	ReqLevel int      `json:"reqLevel"`
	After    string   `json:"after,omitempty"` // the exam that comes before it
	Ask      int      `json:"ask"`             // questions
	Need     int      `json:"need"`            // right answers it takes
	Trials   []Trial  `json:"trials"`
	Brings   []string `json:"brings"` // what passing it changes
}

// Trial is one fight of an exam.
type Trial struct {
	Name  string `json:"name"`
	Brief string `json:"brief"`
	Rule  string `json:"rule,omitempty"` // a condition on both fighters
	Turns int    `json:"turns,omitempty"`
	Twist string `json:"twist,omitempty"`
	Ryo   int    `json:"ryo"`
	XP    int    `json:"xp"`
	Foe   Enemy  `json:"foe"`
}

// Exams in order.
var Exams = []Exam{
	{ID: "chunin", Name: "The Chunin exam", Grade: Chunin, ReqLevel: 10, Ask: 5, Need: 4,
		Text:   "Five questions and three fights, on one evening. Your wounds come with you from one to the next, and whoever falls starts again.",
		Brings: []string{"The grade beside your name", "The technique Second Echo", "Techniques only a Chunin may learn", "Red lotus eyes in the wardrobe", "The dye Chunin green"},
		Trials: []Trial{
			{Name: "The paper wood", Brief: "Fog hangs between the trees. For three turns half of every attack finds nothing, yours and theirs.", Rule: "blind", Turns: 3, Ryo: 500, XP: 300,
				Foe: Enemy{ID: "toma", Name: "Toma", Title: "Candidate from the salt coast", MaxHP: 235, Power: 1.31, Moves: []string{"strike", "undertow", "frostlance", "tidewyrm", "guard", "stillwater"}, Energy: 30,
					Look: Look{Face: "young", Hair: "crop", Outfit: "rogue", Gear: "bandana", Back: "waterbarrel", Weapon: "fishingtrident", Pet: "turtle", Skin: "bronze", HairC: "#5a3a22", Eyes: "#3f8f88", A: "#2d5a9a", B: "#cfd8c8", T: "#c9b27a"}}},
			{Name: "The narrow bridge", Brief: "One plank over a gorge. For four turns nobody can dodge, and nobody can run in: bring something that reaches across.", Rule: "root", Turns: 4, Ryo: 600, XP: 350,
				Foe: Enemy{ID: "isuzu", Name: "Isuzu", Title: "Candidate from the iron hills", MaxHP: 245, Power: 1.33, Moves: []string{"shuriken", "stonefang", "lodestone", "bolt", "guard", "staticfield"}, Energy: 35,
					Look: Look{Face: "bold", Hair: "undercut", Outfit: "shinobi", Back: "stormquiver", Weapon: "stormforks", Pet: "crow", Mark: "band", Skin: "umber", HairC: "#d8dde6", Eyes: "#ffd25e", A: "#55606e", B: "#2b323c", T: "#d6a53e"}}},
			{Name: "The examiner", Brief: "She has watched you all evening, and she knows every technique you like.", Ryo: 1200, XP: 700,
				Foe: Enemy{ID: "sayo", Name: "Sayo", Title: "Examiner of the night post", MaxHP: 260, Power: 1.17, Rank: 2, Moves: []string{"strike", "waitingblade", "moonslash", "swallowcut", "fallingleaf", "purify", "umbrella"}, Energy: 40,
					Look: Look{Face: "stern", Hair: "ponytail", Outfit: "duelist", Back: "cape", Weapon: "willowleaf", Pet: "owl", Mark: "scar", Skin: "honey", HairC: "#1c1a1a", Eyes: "#6d8a3a", A: "#3f5a3a", B: "#1b1c24", T: "#cfd8c8"}}},
		}},
	{ID: "jonin", Name: "The Jonin exam", Grade: Jonin, ReqLevel: 20, After: "chunin", Ask: 7, Need: 6,
		Text:   "Seven questions and four fights. Three halls each take something away from you, and in the fourth sits somebody who needs none of it.",
		Brings: []string{"The grade beside your name", "A third nature", "The technique Wheel of Five", "The dye Jonin indigo"},
		Trials: []Trial{
			{Name: "The silent hall", Brief: "Every great word is swallowed here: techniques of 40 energy or more won't answer, until something clears the seal.", Rule: "seal", Turns: 99, Ryo: 900, XP: 500,
				Foe: Enemy{ID: "enku", Name: "Enku", Title: "Keeper of the silent hall", MaxHP: 340, Power: 1.62, Rank: 2, Moves: []string{"strike", "windblade", "inkseal", "viperkiss", "purify", "orbs", "guard"}, Energy: 40,
					Look: Look{Face: "wise", Hair: "shaved", Outfit: "monk", Gear: "halfmask", Back: "incenseburner", Weapon: "bellringer", Pet: "toad", Mark: "runes", Skin: "honey", HairC: "#1c1a1a", Eyes: "#5d7a4a", A: "#23262e", B: "#8d7a58", T: "#c9b27a"}}},
			{Name: "The dry well", Brief: "Nothing flows down here. Energy comes back half as fast, until something clears the cold.", Rule: "chill", Turns: 99, Ryo: 1000, XP: 550,
				Foe: Enemy{ID: "kohana", Name: "Kohana", Title: "The well's daughter", MaxHP: 315, Power: 1.44, Rank: 2, Moves: []string{"strike", "undertow", "frostlance", "borrowedface", "glaciertomb", "purify", "shuriken"}, Energy: 60,
					Look: Look{Face: "soft", Hair: "long", Outfit: "kimono", Gear: "blossom", Back: "seasilkcape", Weapon: "smallwave", Pet: "fox", Mark: "tears", Skin: "ivory", HairC: "#8fb0cc", Eyes: "#4d6b8c", A: "#1f5a64", B: "#eef1f4", T: "#a9dcea"}}},
			{Name: "The night without healers", Brief: "Whatever opens tonight stays open. Nothing heals, until something clears the wound.", Rule: "wound", Turns: 99, Ryo: 1100, XP: 600,
				Foe: Enemy{ID: "shiran", Name: "Shiran", Title: "The surgeon of the long war", MaxHP: 320, Power: 1.45, Rank: 2, Moves: []string{"strike", "violetrain", "burden", "shadowbind", "emberheart", "fireball", "guard"}, Energy: 45,
					Look: Look{Face: "refined", Hair: "swept", Outfit: "wanderer", Gear: "wrap", Back: "scarf", Weapon: "heronsneck", Pet: "cat", Skin: "ash", HairC: "#cfd8c8", Eyes: "#8f97a3", A: "#eef1f4", B: "#6e1c2c", T: "#2b323c"}}},
			{Name: "The master", Brief: "Nothing holds him any more: no stun, no ice, no sleep. He gets up slowly, and he is not in a hurry.", Twist: "steady", Ryo: 2500, XP: 1400,
				Foe: Enemy{ID: "genzai", Name: "Genzai", Title: "Master of the five halls", MaxHP: 300, Power: 1.31, Rank: 3, Moves: []string{"strike", "wheel", "echo", "mountainfist", "phoenix", "thunderstep", "dawnguardian", "waitingblade"}, Energy: 50,
					Look: Look{Face: "elder", Hair: "halfup", Outfit: "samurai", Back: "quartermoon", Weapon: "horizon", Pet: "dragon", Mark: "moon", Skin: "sand", HairC: "#eef1f4", Eyes: "#ffd25e", A: "#23306e", B: "#1b1c24", T: "#d6a53e"}}},
		}},
}

// ExamByID looks an exam up.
func ExamByID(id string) (Exam, bool) {
	for _, e := range Exams {
		if e.ID == id {
			return e, true
		}
	}
	return Exam{}, false
}

// Grade is the highest exam a player has passed.
func (p *Progress) Grade() int {
	g := Genin
	for _, e := range Exams {
		if p.Stats["exam:"+e.ID] > 0 {
			g = max(g, e.Grade)
		}
	}
	return g
}

// Sitting is an exam that is under way.
type Sitting struct {
	ID    string `json:"id"`
	Seed  uint32 `json:"seed"`  // decides the questions
	Stage int    `json:"stage"` // 0 while the questions are open, then the number of the fight
	HP    int    `json:"hp"`    // health left after the last fight, 0 for all of it
}

// Errors around exams.
var (
	ErrExam     = errors.New("that exam is not open to you")
	ErrAnswers  = errors.New("answer every question")
	ErrExamDoor = errors.New("the exam goes in order: questions first, then one fight after the other")
)

// SitExam opens an exam.
func (p *Progress) SitExam(id string, seed uint32) error {
	e, ok := ExamByID(id)
	if !ok || p.Grade() >= e.Grade || e.After != "" && p.Stats["exam:"+e.After] == 0 {
		return ErrExam
	}
	if p.Exam == nil || p.Exam.ID != id { // whoever is in the middle of it goes on
		p.Exam = &Sitting{ID: id, Seed: seed}
	}
	return nil
}

// Answer marks the questions. It returns the right answers, and whether they were enough.
func (p *Progress) Answer(given []int) (right []int, passed bool, err error) {
	if p.Exam == nil || p.Exam.Stage != 0 {
		return nil, false, ErrExamDoor
	}
	e, _ := ExamByID(p.Exam.ID)
	list := e.Questions(p.Exam.Seed)
	if len(given) != len(list) {
		return nil, false, ErrAnswers
	}
	good := 0
	for i, q := range list {
		right = append(right, q.right)
		if given[i] == q.right {
			good++
		}
	}
	if passed = good >= e.Need; passed {
		p.Exam.Stage = 1
	} else {
		p.Exam = nil
	}
	return right, passed, nil
}

func examFight(ref string) (Mission, bool) {
	id, no, _ := strings.Cut(ref, ":")
	n, err := strconv.Atoi(no)
	e, ok := ExamByID(id)
	if !ok || err != nil || n < 1 || n > len(e.Trials) {
		return Mission{}, false
	}
	t := e.Trials[n-1]
	foe := t.Foe
	return Mission{ID: "exam:" + ref, Mode: "exam", Rank: "S", Name: t.Name, Brief: t.Brief, Enemy: foe.ID, foe: &foe,
		Ryo: t.Ryo, XP: t.XP, ReqLevel: e.ReqLevel, Rule: t.Rule, RuleTurns: t.Turns, Twist: t.Twist}, true
}

// examDoor lets a player into a fight of the exam they are sitting.
func (p *Progress) examDoor(m Mission) error {
	if p.Exam == nil || m.ID != fmt.Sprintf("exam:%s:%d", p.Exam.ID, p.Exam.Stage) {
		return ErrExamDoor
	}
	return nil
}

// examWon moves on to the next fight, and returns the exam's id when that was the last one.
func (p *Progress) examWon(m Mission, s *State) string {
	if p.examDoor(m) != nil {
		return ""
	}
	e, _ := ExamByID(p.Exam.ID)
	if p.Exam.Stage < len(e.Trials) {
		p.Exam.Stage++
		p.Exam.HP = min(s.P.MaxHP, s.P.HP+s.P.MaxHP*2/5)
		return ""
	}
	p.Exam = nil
	return e.ID
}

// ---------- questions ----------

// Question is one of the written part. The right answer never leaves the server
// before the paper is handed in.
type Question struct {
	Text    string   `json:"text"`
	Options []string `json:"options"`
	right   int
}

// Questions of a sitting. They are made from the rules themselves, so they are always true.
func (e Exam) Questions(seed uint32) []Question {
	r := rand.New(rand.NewPCG(uint64(seed), uint64(e.Grade)))
	kinds := []func(*rand.Rand) Question{askNature, askCondition, askTechnique, askCombo, askTechnique, askCondition, askWeapon}
	if e.Grade >= Jonin {
		kinds = append(kinds, askMastery, askWait, askCombo)
	}
	r.Shuffle(len(kinds), func(i, j int) { kinds[i], kinds[j] = kinds[j], kinds[i] })
	var out []Question
	for i := 0; len(out) < e.Ask; i++ {
		q := kinds[i%len(kinds)](r)
		if !slices.ContainsFunc(out, func(o Question) bool { return o.Text == q.Text }) {
			out = append(out, q)
		}
	}
	return out
}

// ask mixes the right answer among three wrong ones.
func ask(r *rand.Rand, text, right string, wrong []string) Question {
	wrong = slices.Clone(wrong)
	slices.Sort(wrong)
	wrong = slices.DeleteFunc(slices.Compact(wrong), func(s string) bool { return s == right })
	r.Shuffle(len(wrong), func(i, j int) { wrong[i], wrong[j] = wrong[j], wrong[i] })
	q := Question{Text: text, Options: append([]string{right}, wrong[:min(3, len(wrong))]...)}
	r.Shuffle(len(q.Options), func(i, j int) { q.Options[i], q.Options[j] = q.Options[j], q.Options[i] })
	q.right = slices.Index(q.Options, right)
	return q
}

func natureNames() []string {
	var out []string
	for _, n := range natures {
		out = append(out, natureName(n))
	}
	return out
}

func askNature(r *rand.Rand) Question {
	i := r.IntN(5)
	return ask(r, fmt.Sprintf("Your opponent has just used a %s technique. Which nature hits them 20%% harder now?", strings.ToLower(natureName(natures[i]))), natureName(natures[(i+4)%5]), natureNames())
}

func askCondition(r *rand.Rand) Question {
	var ids, names []string
	for id, c := range Conditions {
		if !strings.Contains(strings.ToLower(c.Text), strings.ToLower(c.Name)) {
			ids = append(ids, id)
		}
	}
	slices.Sort(ids)
	pick := Conditions[ids[r.IntN(len(ids))]]
	for _, id := range ids {
		if Conditions[id].Good == pick.Good {
			names = append(names, Conditions[id].Name)
		}
	}
	return ask(r, "“"+pick.Text+"” Which condition is that?", pick.Name, names)
}

func askTechnique(r *rand.Rand) Question {
	marks := []struct {
		text string
		is   func(Technique) bool
	}{
		{"can't be dodged", func(t Technique) bool { return t.Sure }},
		{"breaks a guard to pieces", func(t Technique) bool { return t.Shatter }},
		{"stops a gathering storm", func(t Technique) bool { return t.Interrupt }},
		{"clears conditions", func(t Technique) bool { return t.Cleanse }},
		{"reaches every opponent", func(t Technique) bool { return t.Area == "enemies" }},
		{"helps your partner as well", func(t Technique) bool { return t.Area == "team" }},
		{"ignores a guard completely", func(t Technique) bool { return t.Pierce == "full" }},
		{"burns some of the target's energy", func(t Technique) bool { return t.Drain > 0 }},
		{"leaves the target rooted", leaves("root")},
		{"leaves the target blind", leaves("blind")},
		{"leaves the target soaked", leaves("wet")},
		{"seals the target's great techniques", leaves("seal")},
		{"makes sure the target can't be healed", leaves("wound")},
	}
	m := marks[r.IntN(len(marks))]
	var yes, no []string
	for _, t := range ShopTechniques() {
		if m.is(t) {
			yes = append(yes, t.Name)
		} else {
			no = append(no, t.Name)
		}
	}
	slices.Sort(yes)
	return ask(r, "Which of these techniques "+m.text+"?", yes[r.IntN(len(yes))], no)
}

func leaves(id string) func(Technique) bool {
	return func(t Technique) bool {
		return slices.ContainsFunc(t.Effects, func(e Effect) bool { return e.ID == id && !e.Self })
	}
}

func askCombo(r *rand.Rand) Question {
	list := [][2]string{
		{"Your opponent is soaked. Which nature hits a quarter harder now, and may stun?", "Storm"},
		{"Your opponent is on fire. Which nature spreads the flames to the whole side?", "Wind"},
		{"Your opponent is on fire. Which nature turns that into blinding steam?", "Water"},
		{"Your opponent is poisoned. Which nature makes the poison explode?", "Fire"},
		{"Your opponent is frozen. Which nature shatters the ice for half as much damage again?", "Earth"},
	}
	x := list[r.IntN(len(list))]
	return ask(r, x[0], x[1], natureNames())
}

func askWeapon(r *rand.Rand) Question {
	var names, texts []string
	for _, i := range Wardrobe {
		if i.Kind == "weapon" && i.Part == i.Style { // the first of every kind, or two answers would be right
			names, texts = append(names, i.Name), append(texts, i.Text)
		}
	}
	n := r.IntN(len(names))
	return ask(r, "“"+texts[n]+"” Which weapon is that?", names[n], names)
}

func askMastery(r *rand.Rand) Question {
	p := PathList[r.IntN(len(PathList))]
	return ask(r, "“"+p.Text+"” Ten points in which nature teach you that?", p.Name, natureNames())
}

func askWait(r *rand.Rand) Question {
	list := [][2]string{
		{"Which of these can nothing wash off?", Conditions["blackfire"].Name},
		{"Which of these goes off by itself if nobody clears it?", Conditions["tag"].Name},
		{"Which of these keeps a fighter from losing a turn?", Conditions["steady"].Name},
		{"Which of these ends at the first blow?", Conditions["sleep"].Name},
	}
	x := list[r.IntN(len(list))]
	return ask(r, x[0], x[1], []string{Conditions["poison"].Name, Conditions["chill"].Name, Conditions["weak"].Name, Conditions["wither"].Name, Conditions["static"].Name})
}
