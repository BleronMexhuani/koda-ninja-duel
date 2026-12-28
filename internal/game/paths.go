package game

import "errors"

// Paths is a fighter's nature training: points spent on each of the five natures.
type Paths map[string]float64

// PathInfo describes one nature for the training screen.
type PathInfo struct {
	ID      string   `json:"id"`
	Name    string   `json:"name"`
	Per     []string `json:"per"` // what every point gives
	Mastery string   `json:"mastery"`
	Text    string   `json:"text"` // what the mastery does
}

// Mastery is the number of points at which a nature opens its last secret.
const Mastery = 10

// DuelPoints is what everybody fights with in a duel, whatever their level.
const DuelPoints = 10

// PathList in the order of the circle.
var PathList = []PathInfo{
	{"fire", "Fire", []string{"+0.5% damage", "+1% more with fire techniques"}, "Backdraft", "One attack in five leaves you kindled: the next one hits 30% harder."},
	{"wind", "Wind", []string{"+0.3% speed, so your turns come sooner", "+0.4% chance to dodge", "+1% damage with wind techniques"}, "Slipstream", "Every blow you dodge gives you 15 energy."},
	{"storm", "Storm", []string{"+1% chance of a critical hit", "+1% critical damage", "+1% damage with storm techniques"}, "Overcharge", "Critical hits also burn 10 of the target's energy."},
	{"earth", "Earth", []string{"+0.3% health", "+0.7% chance to throw 30% of a blow back", "+1% damage with earth techniques"}, "Bedrock", "Below a third of your health you take 10% less damage."},
	{"water", "Water", []string{"+1 energy each turn for every 5 points", "+0.7% chance to wash a condition off each turn", "+1% damage with water techniques"}, "Deep Well", "Washing a condition off also heals you for 6."},
}

// ErrPoints is returned for a split a player can't afford.
var (
	ErrPoints = errors.New("you don't have that many points")
	ErrPouch  = errors.New("that doesn't fit in your pouch")
)

// PointsFor is how many points a level has earned.
func PointsFor(level int) int { return level }

// Train checks and stores a new split. Points can be moved freely between fights.
func (p *Progress) Train(level int, split map[string]int) error {
	sum, out := 0, map[string]int{}
	for id, n := range split {
		if natureOf(id) < 0 || n < 0 {
			return ErrPoints
		}
		if sum += n; n > 0 {
			out[id] = n
		}
	}
	if sum > PointsFor(level) {
		return ErrPoints
	}
	p.Paths = out
	return nil
}

// Training is the split a player takes into missions.
func (p *Progress) Training() Paths {
	out := Paths{}
	for id, n := range p.Paths {
		out[id] = float64(n)
	}
	return out
}

// rest spreads the points nobody has given out yet evenly over the five natures.
func (p Paths) rest(level int) Paths {
	left, out := float64(PointsFor(level)), Paths{}
	for id, n := range p {
		out[id] = n
		left -= n
	}
	for _, id := range natures {
		if left > 0 {
			out[id] += left / float64(len(natures))
		}
	}
	return out
}

// ForDuel scales a split to the same total for everyone, so levels don't decide
// duels. Whoever has not trained yet fights with an even split.
func (p Paths) ForDuel() Paths {
	sum, out := 0.0, Paths{}
	for _, n := range p {
		sum += n
	}
	for _, id := range natures {
		if sum == 0 {
			out[id] = DuelPoints / float64(len(natures))
		} else if p[id] > 0 {
			out[id] = p[id] * DuelPoints / sum
		}
	}
	return out
}

// mastered allows for rounding after scaling.
func (f *Fighter) mastered(id string) bool { return f.Paths[id] > Mastery-.01 }

// toughen adds the health earth training and clothes give.
func toughen(hp int, p Paths, b Boons) int { return int(float64(hp)*(1+.003*p["earth"]+b["hp"]) + .5) }
