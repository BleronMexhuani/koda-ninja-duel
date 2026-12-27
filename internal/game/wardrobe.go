package game

import (
	"errors"
	"regexp"
	"strings"
)

// Look is everything about how a fighter appears. Only the weapon and the pet matter in battle.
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
	Skin   string `json:"skin"`
	HairC  string `json:"hairC"`
	Eyes   string `json:"eyes"`
	A      string `json:"a"` // main cloth colour
	B      string `json:"b"` // second cloth colour
	T      string `json:"t"` // trim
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
	Side     bool   `json:"side,omitempty"` // can also be worn on the side of the head
}

// Free items belong to everyone.
func (i Item) Free() bool { return i.Price == 0 && i.Tokens == 0 && i.ReqGoal == "" }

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

// Wardrobe in shop order.
var Wardrobe = []Item{
	item("face", "calm", "Calm", 0), item("face", "young", "Young", 0), item("face", "worn", "Weathered", 0), item("face", "stern", "Stern", 0),
	item("face", "sharp", "Sharp", 0), item("face", "gentle", "Gentle", 0), item("face", "bold", "Bold", 0),
	item("face", "refined", "Refined", 0), item("face", "fierce", "Fierce", 0), item("face", "steady", "Steady", 0), item("face", "elder", "Elder", 0),
	item("face", "fair", "Fair", 0), item("face", "soft", "Soft", 0), item("face", "wise", "Wise", 0), item("face", "fiery", "Fiery", 0),

	item("mark", "mole", "Beauty mark", 0), item("mark", "freckles", "Freckles", 0), item("mark", "stubble", "Stubble", 0), item("mark", "plaster", "Plaster", 60), item("mark", "scar", "Old scar", 150), item("mark", "claws", "Claw scars", 200),
	item("mark", "shade", "Dark lids", 150), item("mark", "tears", "Tear lines", 200), item("mark", "fang", "Fang paint", 200), item("mark", "band", "War band", 300), item("mark", "moon", "Moon seal", 350), item("mark", "runes", "Vow script", 400),
	item("mark", "flame", "Flame tattoo", 500), item("mark", "kabuki", "Stage paint", 600),

	item("iris", "slit", "Cat eyes", 800), item("iris", "rings", "Ripple eyes", 1200), item("iris", "star", "North star eyes", 1200), item("iris", "compass", "Compass eyes", 1400), rare("iris", "moons", "Twin moon eyes", 25, 4, ""), rare("iris", "petals", "Red lotus eyes", 40, 6, ""),

	item("hair", "spiky", "Spiky", 0), item("hair", "crop", "Cropped", 0), item("hair", "bob", "Bob", 0), item("hair", "ponytail", "Ponytail", 0), item("hair", "shaved", "Shaved", 0),
	item("hair", "swept", "Swept", 150), item("hair", "topknot", "Topknot", 150), item("hair", "long", "Long", 200), item("hair", "twintails", "Twin tails", 200), item("hair", "braid", "Braid", 250), item("hair", "mane", "Mane", 300),
	item("hair", "undercut", "Undercut", 150), item("hair", "buns", "Twin buns", 200), item("hair", "wolfcut", "Wolf cut", 250), item("hair", "curls", "Curls", 250), item("hair", "spikytail", "Brush tail", 250), item("hair", "halfup", "Half tied", 300),
	item("hair", "princess", "Court cut", 350), item("hair", "gust", "Gust", 400), item("hair", "dreads", "Rope locks", 400), item("hair", "raven", "Raven", 500), item("hair", "flame", "Rising flame", 600), item("hair", "mohawk", "Crest", 600),

	item("outfit", "wanderer", "Wanderer", 0), item("outfit", "shinobi", "Field vest", 400), item("outfit", "rogue", "Road leathers", 500), item("outfit", "kimono", "Silk kimono", 700),
	item("outfit", "duelist", "Duelist", 800), item("outfit", "monk", "Temple robe", 900), item("outfit", "samurai", "Laced armour", 2200), rare("outfit", "crow", "Crow coat", 40, 7, ""),

	item("gear", "headband", "Steel headband", 200), item("gear", "halfmask", "Half mask", 250), item("gear", "straw", "Straw hat", 350), item("gear", "hood", "Hood", 400),
	item("gear", "bandana", "Bandana", 200), item("gear", "goggles", "Brass goggles", 350), item("gear", "wrap", "Night wrap", 400), item("gear", "blossom", "Festival pins", 450), item("gear", "horns", "Horned band", 700),
	mask("rabbit", "Rabbit mask", 700, 0), mask("monkey", "Monkey mask", 700, 0), mask("cat", "Cat mask", 900, 0), mask("bear", "Bear mask", 900, 0), mask("fox", "Fox mask", 1100, 0), mask("wolf", "Wolf mask", 1300, 0), mask("hawk", "Hawk mask", 1500, 0), mask("hollow", "Hollow mask", 0, 30),
	item("gear", "kabuto", "Crescent helmet", 2000), rare("gear", "oni", "Oni mask", 25, 0, "hunter10"), rare("gear", "crow", "Crow mask", 0, 0, "nightmare"),

	item("back", "scarf", "Scarf", 0), item("back", "cape", "Cape", 450), item("back", "scroll", "Great scroll", 600), rare("back", "drums", "Thunder drums", 35, 0, "conductor"), rare("back", "wings", "Crow wings", 70, 0, "tower25"),

	item("weapon", "katana", "Katana", 0), item("weapon", "daggers", "Twin daggers", 600), item("weapon", "fan", "War fan", 700), item("weapon", "staff", "Storm staff", 800),
	item("weapon", "odachi", "Odachi", 900), item("weapon", "ringstaff", "Ring staff", 1000), rare("weapon", "scythe", "Moon scythe", 30, 6, ""),

	item("pet", "cat", "Ash Cat", 0), item("pet", "toad", "Marsh Toad", 700), item("pet", "crow", "Night Crow", 900), item("pet", "fox", "Snow Fox", 1200), item("pet", "turtle", "River Turtle", 1200),
	item("pet", "wolf", "Grey Wolf", 1500), item("pet", "owl", "Dawn Owl", 1500), rare("pet", "dragon", "Cinder Whelp", 45, 6, ""),
}

func init() {
	for i := range Wardrobe {
		if Wardrobe[i].Kind == "weapon" {
			Wardrobe[i].Text = Weapons[Wardrobe[i].Part].Text
		}
		if Wardrobe[i].Kind == "pet" {
			p := Pets[Wardrobe[i].Part]
			Wardrobe[i].Text = p.Text + " Every second time, " + p.Big.Move + ": " + p.Big.Text
		}
	}
}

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
)

// Check makes sure a look only uses real pieces the player owns.
func (l Look) Check(owned map[string]bool) error {
	for _, p := range [][2]string{{"face", l.Face}, {"hair", l.Hair}, {"outfit", l.Outfit}, {"gear", l.Gear}, {"back", l.Back}, {"weapon", l.Weapon}, {"pet", l.Pet}, {"mark", l.Mark}, {"iris", l.Iris}} {
		if p[1] == "" && p[0] != "face" && p[0] != "hair" && p[0] != "outfit" && p[0] != "weapon" {
			continue
		}
		part, turned := strings.CutSuffix(p[1], "_side")
		it, ok := ItemByID(p[0] + ":" + part)
		if turned && !it.Side {
			return ErrLook
		}
		if !ok || !it.Free() && !owned[it.ID] {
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
	return nil
}
