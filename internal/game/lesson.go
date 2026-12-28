package game

import "slices"

// The very first fight of a player is a lesson. Hana lends a technique, starts
// them with little energy and keeps to a plan, so that each rule is met by doing:
// the weapon costs nothing, techniques cost energy, Charge brings it back, and a
// guard or an interrupting throw takes the sting out of a big attack. Whoever
// comes back to the lesson later finds an ordinary fight.

const (
	lessonLent   = "fireball"
	lessonEnergy = 15 // enough for two quiet turns and one Fireball, not for a second
	lessonHealth = 88
)

// lessonPlan is what Hana does in her first turns. After that she thinks for herself.
var lessonPlan = []string{"staff", "staff", "storm"}

// school turns a new battle into the first lesson.
func (b *Battle) school() {
	s := b.S
	s.Lesson = 1
	s.E.MaxHP, s.E.HP = lessonHealth, lessonHealth
	s.E.Moves = append(s.E.Moves, MoveSlot{ID: "storm", Rank: 1})
	s.P.Energy = min(s.P.MaxEnergy, lessonEnergy)
	if !slices.ContainsFunc(s.P.Moves, func(m MoveSlot) bool { return m.ID == lessonLent }) {
		s.P.Moves = append(s.P.Moves, MoveSlot{ID: lessonLent, Rank: 1})
	}
}

// planned is what Hana does next in a lesson, or "" when she may choose.
func (b *Battle) planned(f *Fighter) string {
	n := b.S.Lesson
	if n < 1 || n > len(lessonPlan) || f.Status["charging"] > 0 {
		return ""
	}
	b.S.Lesson++
	if id := lessonPlan[n-1]; CanUse(f, id) {
		return id
	}
	return ""
}
