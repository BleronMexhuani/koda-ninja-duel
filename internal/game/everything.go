package game

import "slices"

// TopLevel is the highest level anything in the game asks for.
func TopLevel() int {
	top := 1
	for _, t := range Techniques {
		top = max(top, t.ReqLevel)
	}
	for _, i := range Wardrobe {
		top = max(top, i.ReqLevel)
	}
	for _, m := range Missions {
		top = max(top, m.ReqLevel)
	}
	for _, h := range Hunts {
		if m, ok := HuntFor(h.Enemy); ok {
			top = max(top, m.ReqLevel)
		}
	}
	for _, a := range Awakenings {
		top = max(top, a.ReqLevel)
	}
	for _, e := range Exams {
		top = max(top, e.ReqLevel)
	}
	return top
}

// XPForLevel is the experience it takes to reach a level from nothing.
func XPForLevel(level int) int {
	xp := 0
	for l := 1; l < level; l++ {
		xp += XPToNext(l)
	}
	return xp
}

// Everything opens all a record can hold: every nature, form and awakening, both
// exams and every achievement. It is for the owner's own fighter, to try things out.
func (p *Progress) Everything() {
	for _, g := range Goals {
		p.Stats[g.Stat] = max(p.Stats[g.Stat], g.Need)
		p.Claimed[g.ID] = true
	}
	for _, e := range Exams {
		p.Stats["exam:"+e.ID] = max(p.Stats["exam:"+e.ID], 1)
	}
	p.Exam, p.Natures = nil, nil
	for _, n := range PathList {
		p.Natures = append(p.Natures, n.ID)
	}
	if p.Forms == nil {
		p.Forms = map[string][]string{}
	}
	if p.Awake == nil {
		p.Awake = map[string]bool{}
	}
	for _, t := range ShopTechniques() {
		if f := FormsOf(t.ID); len(f) > 0 {
			p.Forms[t.ID] = slices.Clone(f)
		}
	}
	for _, a := range Awakenings {
		p.Awake[a.Of] = true
	}
	for _, m := range Materials {
		p.stow(Bag{m.ID: max(0, 500-p.Mats[m.ID])})
	}
}
