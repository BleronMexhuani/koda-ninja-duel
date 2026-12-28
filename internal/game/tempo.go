package game

import "math"

// Turns come one after the other, but not always in the same order: everybody
// fills a gauge as fast as they are, and whoever fills it first acts. Two
// fighters of equal speed simply take turns.
const (
	fullGauge = 1000.0
	roundTime = 10.0 // what a fighter of normal speed needs to fill the gauge
	slowest   = .75
	fastest   = 1.35
	stumble   = 250.0 // what somebody steady loses when a stun, ice or sleep would have held it
	waitKeeps = 350.0 // what is left in the gauge of somebody who only waits

	quickKeeps = 500.0 // and of somebody who used a quick technique
)

// Energy flows so that one breath is enough for the next technique: a fight
// starts half full, and nobody has to charge three times in a row.
const (
	startEnergy = 50
	turnEnergy  = 16 // what comes back at the start of every turn
	foeEnergy   = 13 // the same for the opponents in missions
	foeStart    = 18 // and what they begin with on top of their own
	headStart   = 22 // on top, for those who don't begin a duel
)

// Wait is the turn nobody uses: no energy, but the next turn comes sooner.
const Wait = "wait"

// weaponTempo is how a weapon in the hand changes the speed of its owner.
var weaponTempo = map[string]float64{"daggers": .03, "fan": .02, "staff": .01, "katana": 0, "scythe": 0, "ringstaff": .02, "odachi": -.05}

// Speed is how fast a fighter's gauge fills. 1 is normal.
func (f *Fighter) Speed() float64 {
	v := 1 + .003*f.Paths["wind"] + f.Boons["speed"] + weaponTempo[handles[f.Look.Weapon]] + f.Swift
	if f.Status["haste"] > 0 {
		v += .15
	}
	if f.Status["swift"] > 0 {
		v += .15
	}
	if f.Status["chill"] > 0 {
		v -= .12
	}
	return math.Round(max(slowest, min(fastest, v))*1000) / 1000
}

// line puts everybody at the start: the fastest acts at once, the others follow
// at equal distances. It returns the index of the first.
func line(fs []*Fighter) int {
	first := 0
	for i, f := range fs {
		if f.Speed() > fs[first].Speed()+1e-9 {
			first = i
		}
	}
	for i, f := range fs {
		back := (i - first + len(fs)) % len(fs)
		f.Gauge = fullGauge * float64(len(fs)-back) / float64(len(fs))
	}
	fs[first].Gauge = 0
	return first
}

// race lets the gauges run until somebody still standing is ready. Between two
// who are ready at the same moment the one after the last in line goes first.
// It returns the index and the time that passed.
func race(fs []*Fighter, last int) (next int, took float64) {
	next = -1
	for k := 1; k <= len(fs); k++ {
		i := (last + k) % len(fs)
		if fs[i].HP <= 0 {
			continue
		}
		if t := max(0, fullGauge-fs[i].Gauge) / (fs[i].Speed() * fullGauge / roundTime); next < 0 || t < took-1e-6 {
			next, took = i, t
		}
	}
	if next < 0 {
		return last, 0
	}
	for _, f := range fs {
		if f.HP > 0 {
			f.Gauge = min(fullGauge, f.Gauge+took*f.Speed()*fullGauge/roundTime)
		}
	}
	fs[next].Gauge = 0
	return next, took
}

// rounds turns the time that passed into rounds. clock keeps what is left over.
func rounds(clock *float64, took float64) int {
	*clock += took
	n := int((*clock + 1e-6) / roundTime)
	*clock = max(0, *clock-float64(n)*roundTime)
	return n
}
