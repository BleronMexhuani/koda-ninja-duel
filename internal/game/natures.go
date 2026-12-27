package game

import (
	"fmt"
	"slices"
	"strings"
)

// NatureStart is how many of the five natures a fighter masters from the
// beginning. A Jonin masters one more.
const NatureStart = 2

// NatureChange is what giving up a nature for another one costs, in tokens.
const NatureChange = 40

// FirstOf is the technique that comes with a nature.
var FirstOf = map[string]string{"fire": "fireball", "wind": "windblade", "storm": "bolt", "earth": "stonefang", "water": "frostlance"}

// Needs lists the natures a technique takes. Most take one, a bond takes two,
// and steel, spirit, void and illusion are open to everybody.
func (t Technique) Needs() []string {
	var out []string
	for _, n := range []string{t.Element, t.With} {
		if natureOf(n) >= 0 {
			out = append(out, n)
		}
	}
	return out
}

func natureName(id string) string { return PathList[natureOf(id)].Name }

// NatureLimit is how many natures a player can hold.
func (p *Progress) NatureLimit() int {
	if p.Grade() >= Jonin {
		return NatureStart + 1
	}
	return NatureStart
}

// NatureLock says why a player's natures don't allow something, or "".
func (p *Progress) NatureLock(needs []string) string {
	var missing []string
	for _, n := range needs {
		if !slices.Contains(p.Natures, n) {
			missing = append(missing, natureName(n))
		}
	}
	switch {
	case len(missing) == 0:
		return ""
	case len(p.Natures) == 0:
		return "Choose your natures first"
	case len(needs) == 2:
		return fmt.Sprintf("Only for masters of %s and %s", natureName(needs[0]), natureName(needs[1]))
	}
	return "Only for masters of " + missing[0]
}

// Attunement is what a choice of natures does to a player's techniques and purse.
type Attunement struct {
	Pay, Back Purse
	Drop, Add []string
}

// Attune chooses a player's natures. The first choice is free, and so is adding
// one. Techniques of a nature that is given up are taken back at the full price.
// owned holds the rank of every technique the player has.
func (p *Progress) Attune(chosen []string, owned map[string]int) (Attunement, error) {
	var a Attunement
	limit := p.NatureLimit()
	for i, n := range chosen {
		if natureOf(n) < 0 || slices.Contains(chosen[:i], n) {
			return a, fmt.Errorf("pick %d different natures", limit)
		}
	}
	if len(chosen) != limit {
		return a, fmt.Errorf("pick %d different natures", limit)
	}
	first := len(p.Natures) == 0
	for _, n := range p.Natures {
		if !slices.Contains(chosen, n) {
			a.Pay = Purse{Tokens: NatureChange}
		}
	}
	gift := map[string]bool{}
	for _, n := range chosen {
		if id := FirstOf[n]; owned[id] == 0 {
			a.Add = append(a.Add, id)
		} else if first { // bought before it was a present
			a.Back.Ryo += Techniques[id].Price
		}
	}
	for _, id := range FirstOf {
		gift[id] = !first
	}
	p.Natures = slices.Clone(chosen)
	for id, rank := range owned {
		t := Techniques[id]
		if p.NatureLock(t.Needs()) == "" {
			continue
		}
		a.Drop = append(a.Drop, id)
		if !gift[id] {
			a.Back.Ryo += t.Price
			a.Back.Tokens += t.Tokens
		}
		for r := 1; r < rank; r++ {
			a.Back.Ryo += UpgradeCost(t, r)
		}
		a.Back.Ryo += len(p.Forms[id]) * FormCost(t)
		if p.Awake[id] {
			a.Back.Tokens += awakened[id].Tokens
			delete(p.Awake, id)
		}
		delete(p.Forms, id)
		delete(p.Form, id)
	}
	slices.Sort(a.Drop)
	for i := range p.Sets {
		p.Sets[i] = slices.DeleteFunc(p.Sets[i], func(id string) bool { return slices.Contains(a.Drop, id) })
	}
	return a, nil
}

// Bond names the technique two natures make together, for the choice at the beginning.
func Bond(one, two string) string {
	for _, t := range ShopTechniques() {
		if n := t.Needs(); len(n) == 2 && slices.Contains(n, one) && slices.Contains(n, two) {
			return t.ID
		}
	}
	return ""
}

// Bonds lists the technique of every pair, keyed "fire+wind" in the order of the circle.
func Bonds() map[string]string {
	out := map[string]string{}
	for i, a := range natures {
		for _, b := range natures[i+1:] {
			out[strings.Join([]string{a, b}, "+")] = Bond(a, b)
		}
	}
	return out
}
