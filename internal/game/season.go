package game

import (
	"errors"
	"math"
	"strconv"
	"strings"
	"time"
)

// Clock says what time it is for seasons, weekly trials and clan bosses. Tests set it.
var Clock = time.Now

// Seasons follow one another without a break, each four weeks long. Which one is
// running only depends on the time, so nobody has to start or end them.
const (
	SeasonDays   = 28
	SeasonDuels  = 5    // ranked duels it takes to earn the reward of a season
	RatingStart  = 1000 // where everybody begins
	seasonLength = SeasonDays * 24 * time.Hour
)

// seasonOne is the Monday the first season began.
var seasonOne = time.Date(2026, 12, 28, 0, 0, 0, 0, time.UTC)

// seasonNames come round again after a year.
var seasonNames = []string{"First Snow", "Frozen Bell", "Melting River", "White Blossom", "Long Kites", "Green Rain", "Firefly Nights",
	"Paper Lanterns", "Tall Thunder", "Harvest Drum", "Red Leaves", "Crow Moon", "Last Ember"}

// Season is one of them.
type Season struct {
	No    int       `json:"no"` // counted from 1
	Name  string    `json:"name"`
	Start time.Time `json:"start"`
	End   time.Time `json:"end"`
}

// SeasonNo builds season n.
func SeasonNo(n int) Season {
	n = max(1, n)
	start := seasonOne.Add(time.Duration(n-1) * seasonLength)
	return Season{n, seasonNames[(n-1)%len(seasonNames)], start, start.Add(seasonLength)}
}

// SeasonAt is the season running at a moment. Before the first one it is the first.
func SeasonAt(t time.Time) Season {
	if t.Before(seasonOne) {
		return SeasonNo(1)
	}
	return SeasonNo(int(t.Sub(seasonOne)/seasonLength) + 1)
}

// Rank is a step of the duel ranking. Its reward is paid once, after the season,
// for the highest one somebody held. Nothing in it makes a fighter stronger.
type Rank struct {
	Name string `json:"name"`
	From int    `json:"from"` // the rating it begins at
	Purse
	Title bool `json:"title"` // whether it gives a title to wear
}

// Ranks, the lowest first.
var Ranks = []Rank{
	{"Pebble", 0, Purse{Ryo: 200}, false},
	{"Ember", 1040, Purse{Ryo: 400, Tokens: 2}, true},
	{"Lantern", 1100, Purse{Ryo: 700, Tokens: 5}, true},
	{"Heron", 1180, Purse{Ryo: 1100, Tokens: 9}, true},
	{"Stormblade", 1280, Purse{Ryo: 1600, Tokens: 14}, true},
	{"Thunderhead", 1400, Purse{Ryo: 2300, Tokens: 20}, true},
	{"Dragonwake", 1550, Purse{Ryo: 3200, Tokens: 30}, true},
}

// RankAt is the index of the rank a rating belongs to.
func RankAt(rating int) int {
	n := 0
	for i, r := range Ranks {
		if rating >= r.From {
			n = i
		}
	}
	return n
}

// CarryRating takes a rating from one season to a later one. Each new season
// brings everybody half the way back to the start. Ratings from before the
// first season, from 0, count as the first.
func CarryRating(rating, from, to int) int {
	for n := max(1, from); n < to && rating != RatingStart; n++ {
		rating = RatingStart + (rating-RatingStart)/2
	}
	return rating
}

// pairShare is what the first, second and further ranked duels of a day against
// the same person are worth. After the last one they are worth nothing.
var pairShare = []float64{1, .75, .5, .25, .1}

// PairShare is the part of a change of rating that is left at the nth meeting of a day.
func PairShare(n int) float64 {
	if n < 1 || n > len(pairShare) {
		return 0
	}
	return pairShare[n-1]
}

// Shrink applies a share to a change of rating.
func Shrink(change int, share float64) int { return int(math.Round(float64(change) * share)) }

// ErrTitle is returned for a title somebody has not earned.
var ErrTitle = errors.New("you have not earned that title")

// TitleID names the title of a rank in a season.
func TitleID(season, rank int) string { return "s" + strconv.Itoa(season) + ":" + strconv.Itoa(rank) }

// TitleName is how a title reads, or "" if there is no such title.
func TitleName(id string) string {
	season, rank, ok := ParseTitle(id)
	if !ok {
		return ""
	}
	return Ranks[rank].Name + " of the " + SeasonNo(season).Name
}

// ParseTitle takes the name of a title apart.
func ParseTitle(id string) (season, rank int, ok bool) {
	s, r, _ := strings.Cut(strings.TrimPrefix(id, "s"), ":")
	season, err1 := strconv.Atoi(s)
	rank, err2 := strconv.Atoi(r)
	ok = err1 == nil && err2 == nil && season > 0 && season < 3000 && rank > 0 && rank < len(Ranks) && Ranks[rank].Title && TitleID(season, rank) == id
	return season, rank, ok
}
