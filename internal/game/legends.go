package game

// Legend is a character from Koda's own world with a complete look. Wearing one means
// owning its pieces: they are the same pieces the wardrobe sells one by one.
type Legend struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	Title string `json:"title"`
	Text  string `json:"text"`
	Look  Look   `json:"look"`
}

// Legends in the order of the shelf.
var Legends = []Legend{
	{ID: "ume", Name: "Ume", Title: "The winter courier", Text: "Carries letters over the pass when nobody else will. She has never opened one.",
		Look: Look{Face: "soft", Hair: "buns", Outfit: "wanderer", Gear: "goggles", Back: "scarf", Weapon: "daggers", Pet: "owl", Mark: "freckles", Skin: "sand", HairC: "#3d6b57", Eyes: "#6d8a3a", A: "#d9d2bf", B: "#3c5878", T: "#c46a1c"}},
	{ID: "nagi", Name: "Nagi", Title: "The tide reader", Text: "Learned to fight from the sea: give way, give way, then take everything.",
		Look: Look{Face: "gentle", Hair: "halfup", Outfit: "kimono", Gear: "blossom", Weapon: "fan", Pet: "turtle", Mark: "mole", Skin: "bronze", HairC: "#c4574a", Eyes: "#3f8f88", A: "#1f5a64", B: "#e6e2d8", T: "#d98a6a"}},
	{ID: "benzo", Name: "Benzo", Title: "The lantern smith", Text: "Forged ten thousand lanterns and one mistake, which now follows him around and breathes fire.",
		Look: Look{Face: "stern", Hair: "mohawk", Outfit: "monk", Back: "scroll", Weapon: "ringstaff", Pet: "dragon", Mark: "band", Skin: "umber", HairC: "#c46a1c", Eyes: "#ffd25e", A: "#5a4632", B: "#1b1c24", T: "#d6a53e"}},
	{ID: "tsubaki", Name: "Tsubaki", Title: "Keeper of the long bridge", Text: "Nobody has crossed without her leave in eleven years. Most of them asked politely.",
		Look: Look{Face: "bold", Hair: "braid", Outfit: "samurai", Back: "cape", Weapon: "odachi", Pet: "wolf", Mark: "scar", Skin: "honey", HairC: "#8f97a3", Eyes: "#4d6b8c", A: "#5c6b2e", B: "#2a3247", T: "#cfd8c8"}},
	{ID: "rokuro", Name: "Rokuro", Title: "The bell thief", Text: "Stole the bell of every temple in the valley, and gave each one to the temple next door.",
		Look: Look{Face: "young", Hair: "dreads", Outfit: "rogue", Gear: "monkey_side", Weapon: "staff", Pet: "cat", Mark: "plaster", Skin: "umber", HairC: "#2a1c16", Eyes: "#7a4a1e", A: "#7a2a4c", B: "#3a3f34", T: "#4fa3a0"}},
	{ID: "hotaru", Name: "Hotaru", Title: "The night gardener", Text: "Tends flowers that open only after midnight. Some of them open for the scythe.",
		Look: Look{Face: "fair", Hair: "wolfcut", Outfit: "duelist", Weapon: "scythe", Pet: "fox", Mark: "moon", Iris: "petals", Skin: "ash", HairC: "#7a4b9a", Eyes: "#8a5fd0", A: "#2b3a2c", B: "#3b2c5c", T: "#c9d68a"}},
	{ID: "jinpachi", Name: "Jinpachi", Title: "The marsh ferryman", Text: "Old, slow and always smiling. Ask the bandits at the bottom of the river.",
		Look: Look{Face: "elder", Hair: "topknot", Outfit: "shinobi", Gear: "straw", Weapon: "katana", Pet: "toad", Mark: "stubble", Skin: "honey", HairC: "#d8dde6", Eyes: "#3a2a1c", A: "#4a5a56", B: "#5a4632", T: "#c9b27a"}},
	{ID: "akane", Name: "Akane", Title: "The festival champion", Text: "Won the drum festival, the wrestling and the eating contest on one evening, in that order.",
		Look: Look{Face: "fiery", Hair: "twintails", Outfit: "duelist", Gear: "rabbit_side", Back: "drums", Weapon: "fan", Pet: "crow", Mark: "kabuki", Skin: "ivory", HairC: "#d97a9a", Eyes: "#6fb7dd", A: "#c8553a", B: "#e6e2d8", T: "#2d4a78"}},
	{ID: "garan", Name: "Garan", Title: "The king without a mountain", Text: "His fortress fell in one night. He walked out of the rubble, counted his enemies and began with the largest.",
		Look: Look{Face: "worn", Hair: "dreads", Outfit: "samurai", Gear: "horns", Back: "cape", Weapon: "odachi", Pet: "dragon", Mark: "runes", Skin: "bronze", HairC: "#b9b4aa", Eyes: "#ffd25e", A: "#d9d2bf", B: "#3a2a22", T: "#b8693a"}},
	{ID: "setsu", Name: "Setsu", Title: "The quiet prodigy", Text: "First in every class and friend to nobody. At night she feeds the stray cats and would deny it under oath.",
		Look: Look{Face: "sharp", Hair: "undercut", Outfit: "duelist", Weapon: "daggers", Pet: "cat", Mark: "tears", Skin: "honey", HairC: "#a9c4c9", Eyes: "#8f97a3", A: "#23424a", B: "#c9a24a", T: "#e6e2d8"}},
	{ID: "moku", Name: "Moku", Title: "The nameless judge", Text: "Seven lords were ruined by letters in the same neat hand. Moku was the clerk of all seven.",
		Look: Look{Face: "refined", Hair: "swept", Outfit: "kimono", Gear: "hawk", Back: "scroll", Weapon: "staff", Pet: "owl", Skin: "sand", HairC: "#6a3a1c", Eyes: "#6d8a3a", A: "#e6e2d8", B: "#23262e", T: "#3c5878"}},
}
