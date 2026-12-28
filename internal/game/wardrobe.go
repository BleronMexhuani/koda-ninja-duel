package game

import (
	"errors"
	"regexp"
	"slices"
	"strings"
)

// Look is everything about how a fighter appears. The weapon and the pet have rules
// of their own; eyes, clothes, headgear and what is worn on the back give small boons.
type Look struct {
	Face   string `json:"face"`
	Hair   string `json:"hair"`
	Outfit string `json:"outfit"`
	Gear   string `json:"gear,omitempty"`
	Back   string `json:"back,omitempty"`
	Weapon string `json:"weapon"`
	Pet    string `json:"pet"`
	Mark   string `json:"mark,omitempty"` // scars, paint and tattoos on the face
	Iris   string `json:"iris,omitempty"` // the pattern of the eyes
	Pose   string `json:"pose,omitempty"` // how they stand when nobody is fighting
	Skin   string `json:"skin"`
	HairC  string `json:"hairC"`
	Eyes   string `json:"eyes"`
	A      string `json:"a"`               // main cloth colour
	B      string `json:"b"`               // second cloth colour
	T      string `json:"t"`               // trim
	Honed  int    `json:"honed,omitempty"` // how far the weapon is forged, and what is worn on the back. The server fills them in
	Bound  int    `json:"bound,omitempty"`
}

// DefaultLook is what a new player wears.
var DefaultLook = Look{Face: "calm", Hair: "spiky", Outfit: "wanderer", Back: "scarf", Weapon: "katana", Pet: "cat", Skin: "sand", HairC: "#2a1c16", Eyes: "#7a4a1e", A: "#8f3526", B: "#2a3247", T: "#b98d4c"}

// Item is one piece of the wardrobe.
type Item struct {
	ID       string `json:"id"` // kind:name
	Kind     string `json:"kind"`
	Part     string `json:"part"`
	Name     string `json:"name"`
	Text     string `json:"text,omitempty"`
	Price    int    `json:"price"`
	Tokens   int    `json:"tokens,omitempty"`
	ReqLevel int    `json:"reqLevel,omitempty"`
	ReqGoal  string `json:"reqGoal,omitempty"`
	Craft    bool   `json:"craft,omitempty"` // made in the Workshop, never sold
	Side     bool   `json:"side,omitempty"`  // can also be worn on the side of the head

	Boons  []Boon     `json:"boons,omitempty"`  // what it gives in a fight
	Nature string     `json:"nature,omitempty"` // only for masters of this nature
	Colour string     `json:"colour,omitempty"` // of a dye
	Dress  *[3]string `json:"dress,omitempty"`  // the colours an outfit was sewn in
	Style  string     `json:"style,omitempty"`  // of an outfit: "light", "robe", "coat" or "armour"; of a weapon: how it is handled; of a back item: its shelf
}

// Free items belong to everyone.
func (i Item) Free() bool { return i.Price == 0 && i.Tokens == 0 && i.ReqGoal == "" && !i.Craft }

func item(kind, part, name string, price int) Item {
	return Item{ID: kind + ":" + part, Kind: kind, Part: part, Name: name, Price: price}
}

func rare(kind, part, name string, tokens, level int, goal string) Item {
	return Item{ID: kind + ":" + part, Kind: kind, Part: part, Name: name, Tokens: tokens, ReqLevel: level, ReqGoal: goal}
}

// A mask can be worn on the face or pushed to the side of the head: the same purchase.
func mask(part, name string, price, tokens int) Item {
	i := item("gear", part, name, price)
	i.Tokens, i.Side = tokens, true
	return i
}

// give adds boons to a piece: the id of a boon, how much, and so on.
func (i Item) give(list ...any) Item {
	for n := 0; n < len(list); n += 2 {
		by, ok := list[n+1].(float64)
		if !ok {
			by = float64(list[n+1].(int))
		}
		i.Boons = append(i.Boons, Boon{list[n].(string), by})
	}
	return i
}

// at sets the level a piece asks for, after the goal it asks for.
func (i Item) at(level int, goal string) Item { i.ReqLevel, i.ReqGoal = level, goal; return i }

// sewn sets the colours an outfit comes in.
func (i Item) sewn(a, b, t string) Item { i.Dress = &[3]string{a, b, t}; return i }

// as sets the shelf an outfit hangs on.
func (i Item) as(style string) Item { i.Style = style; return i }

// natureEyes only open for masters of a nature. They are better at it, and safer from it.
func natureEyes(nature, name string) Item {
	i := item("iris", nature, name, 7000).at(7, "").give(nature, .20, "no:"+nature, .15)
	i.Nature = nature
	return i
}

// dye is a colour for cloth. One pot is enough for everything a fighter owns.
func dye(part, name, colour string, price int) Item {
	i := item("dye", part, name, price)
	i.Colour = colour
	return i
}

func rareDye(part, name, colour string, tokens, level int, goal string) Item {
	i := rare("dye", part, name, tokens, level, goal)
	i.Colour = colour
	return i
}

// Wardrobe in shop order.
var Wardrobe = []Item{
	item("face", "calm", "Calm", 0), item("face", "young", "Young", 0), item("face", "worn", "Weathered", 0), item("face", "stern", "Stern", 0),
	item("face", "sharp", "Sharp", 0), item("face", "gentle", "Gentle", 0), item("face", "bold", "Bold", 0),
	item("face", "refined", "Refined", 0), item("face", "fierce", "Fierce", 0), item("face", "steady", "Steady", 0), item("face", "elder", "Elder", 0),
	item("face", "fair", "Fair", 0), item("face", "soft", "Soft", 0), item("face", "wise", "Wise", 0), item("face", "fiery", "Fiery", 0),

	item("mark", "mole", "Beauty mark", 0), item("mark", "freckles", "Freckles", 0), item("mark", "stubble", "Stubble", 0), item("mark", "plaster", "Plaster", 60), item("mark", "scar", "Old scar", 150), item("mark", "claws", "Claw scars", 200),
	item("mark", "shade", "Dark lids", 150), item("mark", "tears", "Tear lines", 200), item("mark", "fang", "Fang paint", 200), item("mark", "band", "War band", 300), item("mark", "moon", "Moon seal", 350), item("mark", "runes", "Vow script", 400),
	item("mark", "flame", "Flame tattoo", 500), item("mark", "kabuki", "Stage paint", 600),

	// Eyes are the strongest thing a fighter can wear, and priced like it.
	item("iris", "slit", "Cat eyes", 5000).at(5, "").give("dodge", .04, "speed", .01),
	item("iris", "compass", "Compass eyes", 6000).at(6, "").give("crit", .16),
	item("iris", "rings", "Ripple eyes", 6500).at(6, "").give("energy", 3),
	item("iris", "star", "North star eyes", 6500).at(6, "").give("luck", .15, "aim", .10),
	natureEyes("fire", "Ember eyes"), natureEyes("wind", "Gale eyes"), natureEyes("storm", "Thunder eyes"), natureEyes("earth", "Amber eyes"), natureEyes("water", "Tide eyes"),
	rare("iris", "moons", "Twin moon eyes", 90, 8, "").give("will", .5, "dodge", .05),
	rare("iris", "petals", "Red lotus eyes", 120, 10, "chunin").give("might", .04, "leech", .04),

	item("hair", "spiky", "Spiky", 0), item("hair", "crop", "Cropped", 0), item("hair", "bob", "Bob", 0), item("hair", "ponytail", "Ponytail", 0), item("hair", "shaved", "Shaved", 0),
	item("hair", "swept", "Swept", 150), item("hair", "topknot", "Topknot", 150), item("hair", "long", "Long", 200), item("hair", "twintails", "Twin tails", 200), item("hair", "braid", "Braid", 250), item("hair", "mane", "Mane", 300),
	item("hair", "undercut", "Undercut", 150), item("hair", "buns", "Twin buns", 200), item("hair", "wolfcut", "Wolf cut", 250), item("hair", "curls", "Curls", 250), item("hair", "spikytail", "Brush tail", 250), item("hair", "halfup", "Half tied", 300),
	item("hair", "princess", "Court cut", 350), item("hair", "gust", "Gust", 400), item("hair", "dreads", "Rope locks", 400), item("hair", "raven", "Raven", 500), item("hair", "flame", "Rising flame", 600), item("hair", "mohawk", "Crest", 600),
	item("hair", "ronin", "Ronin", 450), item("hair", "thorn", "Thorn", 550), item("hair", "veil", "Veil", 700),
	item("hair", "rose", "Rose", 600), item("hair", "hime", "Straight cut", 350), item("hair", "ribbon", "High ribbon", 450), item("hair", "crest", "Swept band", 400), item("hair", "ripple", "Soft waves", 500),
	item("hair", "plume", "White plume", 650), item("hair", "flip", "Kicked tips", 300), item("hair", "slant", "Slope cut", 350), item("hair", "wildtail", "Wild tail", 400), item("hair", "lowtails", "Low tails", 300),
	item("hair", "bows", "Ribbon tails", 550), item("hair", "pinned", "Pinned bob", 500), item("hair", "feathered", "Feather cut", 350), item("hair", "crossed", "Side sweep", 300), item("hair", "cloud", "Cloud", 600),
	item("hair", "drift", "High parting", 250), item("hair", "cascade", "Cascade", 650), item("hair", "onlooker", "One eye", 450), item("hair", "quill", "Quills", 300), item("hair", "page", "Page", 200),
	item("hair", "halfcut", "Half shaved", 450), item("hair", "tumble", "Tumbled", 300), item("hair", "fuzz", "Tight curls", 250), item("hair", "quiff", "Quiff", 250), item("hair", "burr", "Burr", 400),
	item("hair", "bristle", "Bristle", 350), item("hair", "platform", "Flat top", 300), item("hair", "shag", "Shag", 350), item("hair", "straw", "Sun-dried", 300), item("hair", "bowl", "Bowl cut", 200),
	item("hair", "breeze", "Side wave", 250), item("hair", "drape", "Drape", 450), item("hair", "horns", "Tufts", 400), item("hair", "scruff", "Scruff", 300), item("hair", "moss", "Tousled", 300),

	item("pose", "swagger", "At ease", 0), item("pose", "folded", "Unimpressed", 0), item("pose", "drawn", "Hand on the hilt", 300), item("pose", "perch", "On the rooftop", 400), item("pose", "beckon", "Come on, then", 600),

	item("outfit", "wanderer", "Wanderer", 0).give("heal", .05).sewn("#8f3526", "#2a3247", "#b98d4c"), item("outfit", "shinobi", "Field vest", 400).give("dodge", .02).sewn("#1f4a4a", "#2f6a62", "#cfd8c8"), item("outfit", "rogue", "Road leathers", 500).give("crit", .03).sewn("#7a3b22", "#3a3f34", "#8d7a58"), item("outfit", "kimono", "Silk kimono", 700).give("energy", 1).sewn("#b9c9da", "#3c5878", "#eef3f8"),
	item("outfit", "duelist", "Duelist", 800).give("might", .025).sewn("#23424a", "#c9a24a", "#e6e2d8"), item("outfit", "monk", "Temple robe", 900).give("wash", .06, "heal", .05).sewn("#55606e", "#2b323c", "#a9b6c4"), item("outfit", "samurai", "Laced armour", 2200).give("tough", .04).sewn("#7d1c18", "#1b1c24", "#c9963c"), rare("outfit", "crow", "Crow coat", 40, 7, "").give("will", .15, "dodge", .02).sewn("#17161b", "#6e1214", "#8f8a80"),
	item("outfit", "vanguard", "Vanguard plate", 3200).at(4, "").give("tough", .03, "aim", .04).sewn("#3d5a8a", "#17191f", "#e8ebf2"), rare("outfit", "regent", "Regent's armour", 85, 9, "").give("tough", .04, "will", .15).sewn("#1f4f55", "#5a1a1c", "#e2c67a"),

	item("gear", "headband", "Steel headband", 200).give("tough", .015), item("gear", "halfmask", "Half mask", 250).give("will", .08), item("gear", "straw", "Straw hat", 350).give("wash", .05), item("gear", "browband", "Long browband", 250).give("crit", .015), item("gear", "spectacles", "Dark glasses", 450).give("aim", .05), item("gear", "bowler", "Bowler", 500).give("luck", .04),
	item("gear", "roadscarf", "Road scarf", 500).give("dodge", .015), item("gear", "desert", "Desert cloth", 600).give("no:fire", .04), item("gear", "plumed", "Hunter's visor", 800).give("aim", .05, "crit", .01), item("gear", "chef", "Cook's hat", 700).give("heal", .06), item("gear", "fleece", "Wool hood", 900).give("tough", .015), item("gear", "hood", "Hood", 400).give("dodge", .015),
	item("gear", "bandana", "Bandana", 200).give("crit", .015), item("gear", "goggles", "Brass goggles", 350).give("aim", .05), item("gear", "wrap", "Night wrap", 400).give("dodge", .015), item("gear", "blossom", "Festival pins", 450).give("heal", .06), item("gear", "horns", "Horned band", 700).give("might", .015),
	mask("rabbit", "Rabbit mask", 700, 0).give("start", 6), mask("monkey", "Monkey mask", 700, 0).give("luck", .05), mask("cat", "Cat mask", 900, 0).give("dodge", .02), mask("bear", "Bear mask", 900, 0).give("hp", .025), mask("fox", "Fox mask", 1100, 0).give("will", .18), mask("wolf", "Wolf mask", 1300, 0).give("leech", .03), mask("hawk", "Hawk mask", 1500, 0).give("aim", .05, "crit", .02), mask("hollow", "Hollow mask", 0, 30).give("tough", .03),
	item("gear", "kabuto", "Crescent helmet", 2000).give("tough", .03), rare("gear", "oni", "Oni mask", 25, 0, "hunter10").give("might", .03), rare("gear", "crow", "Crow mask", 0, 0, "nightmare").give("will", .15, "luck", .04),

	item("back", "scarf", "Scarf", 0).give("start", 3).as("cloth"), item("back", "cape", "Cape", 450).give("tough", .015).as("cloth"), item("back", "scroll", "Great scroll", 600).give("start", 8).as("pack"), rare("back", "drums", "Thunder drums", 35, 0, "conductor").give("storm", .06, "crit", .015).as("halo"), rare("back", "wings", "Crow wings", 70, 0, "tower25").give("dodge", .03).as("wings"),

	item("weapon", "katana", "Katana", 0), item("weapon", "daggers", "Twin daggers", 600), item("weapon", "fan", "War fan", 700), item("weapon", "staff", "Storm staff", 800),
	item("weapon", "odachi", "Odachi", 900), item("weapon", "ringstaff", "Ring staff", 1000), rare("weapon", "scythe", "Moon scythe", 30, 6, ""),

	item("pet", "cat", "Ash Cat", 0), item("pet", "toad", "Marsh Toad", 700), item("pet", "crow", "Night Crow", 900), item("pet", "fox", "Snow Fox", 1200), item("pet", "turtle", "River Turtle", 1200),
	item("pet", "wolf", "Grey Wolf", 1500), item("pet", "owl", "Dawn Owl", 1500), rare("pet", "dragon", "Cinder Whelp", 45, 6, ""),

	// Cloth can only be dyed in colours a fighter owns.
	dye("rust", "Rust", "#8f3526", 0),
	dye("ink", "Ink blue", "#2a3247", 0),
	dye("straw", "Straw", "#b98d4c", 0),
	dye("ash", "Ash grey", "#55606e", 150),
	dye("bark", "Bark brown", "#5a4632", 150),
	dye("moss", "Moss", "#4a5a34", 150),
	dye("clay", "Clay", "#a5663f", 150),
	dye("sand", "Sand", "#c9b27a", 200),
	dye("reed", "Reed green", "#7d8a3c", 200),
	dye("slate", "Slate", "#2b323c", 200),
	dye("sky", "Winter sky", "#8fb0cc", 300),
	dye("teal", "Deep teal", "#1f5a64", 300),
	dye("wine", "Wine", "#6e1c2c", 300),
	dye("plum", "Plum", "#5a2f58", 300),
	dye("coral", "Coral", "#c8553a", 300),
	dye("leaf", "Young leaf", "#5f8f45", 400),
	dye("sea", "Sea blue", "#2d5a9a", 400),
	dye("saffron", "Saffron", "#d98f1e", 400),
	dye("rose", "Rose", "#c9627e", 400),
	dye("silver", "Silver thread", "#cfd8c8", 600),
	dye("scarlet", "Scarlet", "#b3201c", 600),
	dye("violet", "Temple violet", "#5b3a92", 600),
	rareDye("night", "Raven black", "#141318", 12, 5, ""),
	rareDye("snow", "Fresh snow", "#eef1f4", 12, 5, ""),
	rareDye("gold", "Royal gold", "#d6a53e", 18, 6, ""),
	rareDye("ice", "Glacier", "#a9dcea", 18, 6, ""),
	rareDye("ember", "Living ember", "#ff5a1f", 25, 8, ""),
	rareDye("jade", "Imperial jade", "#2fae86", 25, 8, ""),
	rareDye("moss2", "Chunin green", "#3f5a3a", 0, 0, "chunin"),
	rareDye("indigo", "Jonin indigo", "#23306e", 0, 0, "jonin"),
}

func init() {
	Wardrobe = slices.Concat(Wardrobe, robes, armoury, crafted)
	first := map[string]string{"kimono": "robe", "duelist": "robe", "monk": "robe", "crow": "coat", "samurai": "armour", "vanguard": "armour", "regent": "armour"}
	for i := range Wardrobe {
		if w := &Wardrobe[i]; w.Kind == "outfit" && w.Style == "" {
			if w.Style = first[w.Part]; w.Style == "" {
				w.Style = "light"
			}
		}
		if Wardrobe[i].Kind == "weapon" {
			w := &Wardrobe[i]
			if w.Style == "" {
				w.Style = w.Part // the first of its kind
			}
			w.Text, handles[w.Part] = Weapons[w.Style].Text, w.Style
		}
		if Wardrobe[i].Kind == "pet" {
			p := Pets[Wardrobe[i].Part]
			Wardrobe[i].Text = p.Text + " Every second time, " + p.Big.Move + ": " + p.Big.Text
		}
		if len(Wardrobe[i].Boons) > 0 {
			Wardrobe[i].Text = strings.TrimSpace(Wardrobe[i].Text + " " + describe(Wardrobe[i].Boons))
		}
	}
}

// handles says which kind of weapon each one is: a festival mallet is swung like a greatsword.
var handles = map[string]string{}

// Arm is what the weapon in the hand does.
func (l Look) Arm() Weapon { return Weapons[handles[l.Weapon]] }

// ItemByID looks a wardrobe piece up.
func ItemByID(id string) (Item, bool) {
	for _, i := range Wardrobe {
		if i.ID == id {
			return i, true
		}
	}
	return Item{}, false
}

var (
	hexColour = regexp.MustCompile(`^#[0-9a-f]{6}$`)
	skinTones = map[string]bool{"ivory": true, "sand": true, "honey": true, "bronze": true, "umber": true, "ash": true}

	// ErrLook is returned for a look that can't be worn.
	ErrLook = errors.New("you can't wear that yet")
	// ErrDye is returned for cloth in a colour the player has not bought.
	ErrDye = errors.New("you don't own that dye yet")
)

// Check makes sure a look only uses real pieces and colours the player owns. was is
// what the player wears now: colours from before dyes were sold stay on it.
func (l Look) Check(owned map[string]bool, was Look) error {
	has := func(id string) bool {
		it, ok := ItemByID(id)
		return ok && (it.Free() || owned[it.ID])
	}
	for _, p := range [][2]string{{"face", l.Face}, {"hair", l.Hair}, {"outfit", l.Outfit}, {"gear", l.Gear}, {"back", l.Back}, {"weapon", l.Weapon}, {"pet", l.Pet}, {"mark", l.Mark}, {"iris", l.Iris}, {"pose", l.Pose}} {
		if p[1] == "" && p[0] != "face" && p[0] != "hair" && p[0] != "outfit" && p[0] != "weapon" {
			continue
		}
		part, turned := strings.CutSuffix(p[1], "_side")
		it, _ := ItemByID(p[0] + ":" + part)
		if turned && !it.Side || !has(p[0]+":"+part) {
			return ErrLook
		}
	}
	if !skinTones[l.Skin] {
		return ErrLook
	}
	for _, c := range []string{l.HairC, l.Eyes, l.A, l.B, l.T} {
		if !hexColour.MatchString(c) {
			return ErrLook
		}
	}
	if l.legend(has) {
		return nil
	}
	for i, c := range [][2]string{{l.A, was.A}, {l.B, was.B}, {l.T, was.T}} {
		if c[0] != c[1] && !l.dyed(c[0], i, has) {
			return ErrDye
		}
	}
	return nil
}

// dyed reports whether cloth i (main, second, trim) may have a colour: the one the
// outfit was sewn in, or a dye the player owns.
func (l Look) dyed(colour string, i int, has func(string) bool) bool {
	if it, _ := ItemByID("outfit:" + l.Outfit); it.Dress != nil && it.Dress[i] == colour {
		return true
	}
	for _, it := range Wardrobe {
		if it.Kind == "dye" && it.Colour == colour && has(it.ID) {
			return true
		}
	}
	return false
}

// legend reports whether the clothes and colours are those of a legend whose every
// piece the player owns: the colours come with the set.
func (l Look) legend(has func(string) bool) bool {
	for _, x := range Legends {
		if x.Look.Outfit == l.Outfit && x.Look.A == l.A && x.Look.B == l.B && x.Look.T == l.T {
			all := true
			for _, id := range x.Look.pieces() {
				all = all && has(id)
			}
			return all
		}
	}
	return false
}

// pieces lists the wardrobe ids of everything a look wears.
func (l Look) pieces() []string {
	var out []string
	for _, p := range [][2]string{{"face", l.Face}, {"hair", l.Hair}, {"outfit", l.Outfit}, {"gear", strings.TrimSuffix(l.Gear, "_side")}, {"back", l.Back}, {"weapon", l.Weapon}, {"pet", l.Pet}, {"mark", l.Mark}, {"iris", l.Iris}, {"pose", l.Pose}} {
		if p[1] != "" {
			out = append(out, p[0]+":"+p[1])
		}
	}
	return out
}
