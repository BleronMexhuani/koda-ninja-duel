package game

import (
	"fmt"
	"math"
	"slices"
	"strings"
)

// Boon is something a piece of the wardrobe gives while it is worn.
type Boon struct {
	ID string  `json:"id"`
	By float64 `json:"by"`
}

// Boons is the sum of everything a fighter wears.
type Boons map[string]float64

// boonText says what a boon does. %s is the amount.
var boonText = map[string]string{
	"speed":  "%s speed, so your turns come sooner",
	"dodge":  "%s chance to dodge",
	"crit":   "%s chance of a critical hit",
	"luck":   "%s better odds for every condition you try to cause",
	"aim":    "opponents dodge %s less of what you do",
	"might":  "%s damage",
	"tough":  "%s less damage taken",
	"hp":     "%s health",
	"heal":   "%s healing",
	"leech":  "%s of your damage heals you",
	"will":   "%s chance to shake off an illusion",
	"wash":   "%s chance each turn to wash a condition off",
	"energy": "%s energy each turn",
	"start":  "%s energy at the start of a fight",

	"edge":    "%s critical damage",
	"natures": "%s damage with all five natures",
	"steel":   "%s damage with steel",
}

// whole boons are amounts, all the others are shares of a hundred.
var whole = map[string]bool{"energy": true, "start": true}

// Text describes a boon.
func (b Boon) Text() string {
	n := fmt.Sprintf("%g%%", math.Round(b.By*1000)/10)
	if whole[b.ID] {
		n = fmt.Sprintf("%g", b.By)
	}
	if e, ok := strings.CutPrefix(b.ID, "no:"); ok {
		return n + " less damage from " + e + " techniques"
	}
	if natureOf(b.ID) >= 0 {
		return "+" + n + " damage with " + b.ID + " techniques"
	}
	switch b.ID {
	case "aim", "tough", "leech", "will", "wash":
		if b.By < 0 { // a loss reads the other way round
			return map[string]string{"tough": n[1:] + " more damage taken"}[b.ID]
		}
	default:
		if b.By > 0 {
			n = "+" + n
		}
	}
	if b.ID == "speed" && b.By < 0 {
		return n + " speed, so your turns come later"
	}
	return fmt.Sprintf(boonText[b.ID], n)
}

func describe(list []Boon) string {
	var parts []string
	for _, b := range list {
		parts = append(parts, b.Text())
	}
	s := strings.Join(parts, " and ")
	if s == "" {
		return ""
	}
	return strings.ToUpper(s[:1]) + s[1:] + "."
}

// Boons adds up what a look gives in a fight. The kind of a weapon and the pet have rules of their own.
func (l Look) Boons() Boons {
	out := Boons{}
	for _, id := range []string{"iris:" + l.Iris, "outfit:" + l.Outfit, "gear:" + strings.TrimSuffix(l.Gear, "_side"), "back:" + l.Back, "weapon:" + l.Weapon} {
		it, _ := ItemByID(id)
		for _, b := range it.Boons {
			out[b.ID] += b.By
		}
	}
	return out
}

// illusions are the conditions that happen in the head.
var illusions = []string{"sleep", "fear", "confuse", "blind", "dream"}

func illusion(id string) bool { return slices.Contains(illusions, id) }
