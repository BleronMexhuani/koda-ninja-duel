"""What the painted picture of every technique shows. One style for all of them; every motif is our own.
python art/skillart.py            lists the pictures that are still missing in art/painted
python art/skillart.py prompt ID  prints the full description of one"""
import os
import sys

STYLE = ("Square skill illustration for an original fantasy ninja game. {} Hand-painted gouache and ink look, bold confident brush shapes, {} against a deep dark background, "
         "dramatic rim light, one clear subject filling the frame, readable at very small size. Entirely original design, no existing characters. No text, no letters, no logo, no border.")
ART = {
    "strike": ("Two crossing sword cuts, a gleaming curved blade sweeping in from the lower left with a bright white slash arc crossing an older fading arc, chips of steel and dust flying.", "cool steel and warm sparks"),
    "shuriken": ("Three spinning steel throwing stars with four curved leaf-shaped blades each, flying in a tight fan toward the viewer, a green sleeve and an outstretched hand behind.", "cool steel and warm sparks"),
    "guard": ("Two crossed forearms in heavy bronze and leather bracers blocking a blow, a shield of pale golden light shaped like overlapping tortoise shell plates flaring in front of them.", "bronze and pale gold"),
    "mirage": ("One running swordfighter in a wide straw hat and a grey travelling cloak splitting into five translucent heat-haze echoes, each in a different striking pose, desert shimmer bending the air.", "pale sand and steel blue"),
    "blades": ("A great wheel of dozens of slender floating knives arranged like the petals of a chrysanthemum, all points aimed at the viewer.", "silver and deep crimson accents"),
    "moonslash": ("A single huge crescent of moonlight cutting a bamboo grove in two, the severed stalks still falling, a drawn sword held low in the foreground.", "moon silver and midnight blue"),
    "windblade": ("An open war fan painted with a heron, sweeping sideways and throwing off one sharp crescent blade of pale green wind that slices through falling leaves.", "jade green and ivory"),
    "smoke": ("A round clay smoke bomb wrapped in cord cracking open on the ground, thick rolling smoke curling up into the shape of a sleeping badger.", "smoky grey and soft lavender"),
    "cyclone": ("A towering whirlwind tearing roof tiles, paper umbrellas and autumn leaves into the sky, its funnel braided from three ribbons of teal air.", "teal and cream with rust red accents"),
    "leafdance": ("A dancer in flowing green robes turning on one foot, seen from behind, the lower half of the robes dissolving into a spiral of bright leaves.", "fresh green and gold"),
    "fallingleaf": ("One single maple leaf drifting down, its lower edge a razor-sharp blade of white light splitting a stone lantern cleanly in half beneath it.", "glowing maple orange and pale white"),
    "fireball": ("A roaring ball of fire shaped like a curled ember-koi, its scales made of glowing coals, bursting toward the viewer over dark stone tiles.", "rich orange"),
    "emberheart": ("A human chest seen close up under an open coat, a small iron stove door set over the heart standing ajar with bright embers glowing inside, sparks rising.", "ember orange and iron black"),
    "phoenix": ("A long-necked firebird with a crane's silhouette and wings of layered burning feathers diving straight down like a spear.", "gold and scarlet"),
    "starfall": ("Four burning meteors with glowing cracked cores falling in a diagonal line over a tiny mountain temple at night.", "molten orange and indigo"),
    "blacksun": ("A dark sun hanging like a giant black peony, its petals made of coal and shadow, a thin ring of white-hot light behind it, wilted sunflowers bowing away from it below.", "black, white-hot gold and a touch of crimson"),
    "ashcolossus": ("A colossal giant made of volcanic ash and cooling lava plates raising both joined fists, a chimney-like crown pouring smoke, tiny pine trees at its knees.", "ash grey and molten orange"),
    "thunderstep": ("A straw sandal striking the ground in mid-sprint, seen very low and close, forked lightning bursting out from under the sole and burning a jagged footprint into the stone.", "electric blue and white"),
    "bolt": ("One massive bolt of lightning striking the tip of an iron temple spire, the light branching like the roots of an old tree across storm clouds.", "white, violet and storm blue"),
    "thunderpalm": ("An open palm slamming flat onto the skin of a big war drum, rings of yellow thunder rippling outward from the hand and splitting the wooden rim.", "amber yellow and deep red lacquer"),
    "thunderhawk": ("A fierce hawk formed from storm cloud with wing feathers of forked lightning, talons stretched toward the viewer, rain streaking past.", "storm grey, electric blue and gold eyes"),
    "stormvein": ("A clenched forearm seen close up, the veins under the skin glowing like rivers of lightning on a map, small arcs jumping between the knuckles.", "electric cyan and warm skin tones"),
    "staticfield": ("Six iron rods planted in wet stone in a circle, a humming dome net of thin blue electricity strung between them like a spider web with raindrops caught on it.", "neon blue and iron black"),
    "frostlance": ("Three long lances of clear blue ice with fern-shaped frost growing along the shafts, flying side by side, cold mist around the tips.", "ice blue and white"),
    "tidewyrm": ("A gigantic sea serpent made entirely of a breaking wave, white foam forming its mane and whiskers, fishing boats lifted on its back.", "deep turquoise and white foam"),
    "glaciertomb": ("A tall glacier crystal standing upright on a frozen lake, the dark outline of an armoured figure caught inside, aurora light glowing through the ice.", "glacial blue and soft green"),
    "stillwater": ("A single drop hanging above a perfectly calm round pond that mirrors the night sky, one ring just beginning to spread, a small paper boat at rest.", "deep teal and star white"),
    "quagmire": ("A bubbling swamp closing around an abandoned suit of armour, thick mud pulling it down like fingers, marsh lights glowing between reeds.", "mud brown and sickly green"),
    "stonefang": ("A row of enormous stone teeth bursting out of cracked paving like the jaw of a buried beast, broken tiles thrown into the air.", "granite grey and warm ochre"),
    "mountainfist": ("A mountain peak shaped like a closed fist punching up through a sea of clouds, waterfalls running between the knuckles.", "slate blue and sunrise orange"),
    "dunegrave": ("A half-buried stone door in a desert, a spiral of sand pouring in through its keyhole, a scarab beetle carved from amber standing guard.", "burnt gold and dusky purple"),
    "thorngarden": ("Black iron-hard rose vines knotting into a cage, huge thorns, one white rose blooming in the middle.", "dark green, white and blood red"),
    "golem": ("A gentle moss-covered stone golem with a birdhouse on its shoulder cupping its two huge hands protectively around a small glowing seed.", "moss green and warm lantern gold"),
    "meditate": ("A shaven-headed traveller seated under an old pine on a cliff, breath leaving the mouth as a slow golden ribbon that circles the body.", "soft gold and pine green"),
    "purify": ("A bamboo ladle pouring clear shining water over a pair of ink-stained hands, the stains lifting away as tiny black moths.", "clean white and pale aqua"),
    "springrain": ("Warm glowing raindrops falling on a cracked field, small green shoots and pink blossoms opening wherever they land.", "spring green and blossom pink"),
    "hourglass": ("An hourglass lying on its side with its sand flowing backward and upward as tiny golden swallows.", "antique gold and deep blue"),
    "dawnguardian": ("A tall serene guardian made of sunrise light with a rayed wooden wheel behind its head, spreading a wide cloak of morning sky over a sleeping village.", "rose gold and pale yellow"),
    "warlord": ("A towering guardian warlord built from violet stained glass and folded paper lanterns, candle light glowing inside its hollow chest, a helmet shaped like a temple bell, a temple gong as a shield.", "violet and gold"),
    "orbs": ("Three marbles of black glass with tiny swirling galaxies inside orbiting an open hand, light bending around them.", "ink black and ultraviolet"),
    "viperkiss": ("A lacquered fan opening to reveal a coiled emerald viper made of silk ribbon, three drops of green venom flying from its fangs.", "emerald and plum"),
    "bloodoath": ("A cut palm pressed on an old parchment contract, the red print turning into a burning wax seal, a feather quill standing beside it.", "crimson and parchment"),
    "inkseal": ("A heavy carved ink stamp striking a brass bell and gluing its mouth shut with splashing black ink, the sound waves frozen and broken.", "black ink, vermilion and brass"),
    "shadowbind": ("A runner's ankle caught by long black ribbons that grow out of the shadow of a crooked tree, lamplight stretching the shadows.", "black and cold lamplight yellow"),
    "voidlotus": ("A giant lotus of black glass opening over a hole in the night, stars and stones being drawn into its glowing white heart.", "black, white and deep magenta"),
    "violetrain": ("A paper umbrella full of burning holes under a shower of violet needles of rain, purple steam rising from the ground.", "violet and acid green"),
    "inktorrent": ("A tipped inkwell the size of a house pouring a roaring river of black ink with leaping ink carps down a flight of stairs.", "black ink and ivory paper"),
    "crowveil": ("A cloak hanging in the air with nobody inside it, coming apart into a flock of crows from the hem upward, moonlight behind.", "midnight blue and black"),
    "foxlantern": ("A small paper lantern shaped like a sleeping fox, its soft light turning into drifting feathers, eyelids growing heavy in the haze.", "warm amber and dream blue"),
    "puppetstrings": ("A wooden hand reaching down out of the dark with glowing red threads tied to the hilt of a sword that turns against its own owner.", "blood red and pale wood"),
    "crowstorm": ("Hundreds of crows whirling into the shape of one enormous open beak, a single white feather in the middle.", "black and stormy red"),
    "mirroreye": ("An ornate round bronze hand mirror with a cracked jade handle, its silver surface rippling like pond water around a calm turquoise eye, a bolt of light bending back off the glass.", "teal and bronze"),
    "nightmaregate": ("A narrow wooden door standing alone in a misty field, open a hand's width, many small pale lanterns staring out of the dark behind it.", "cold green and black"),
    "redmoon": ("A huge red moon that is the face of a clock without hands, an endless stairway of tiny identical bedrooms spiralling up to it.", "deep red and midnight violet"),
    "focus": ("Two cupped hands holding a small steady blue flame that does not flicker while papers blow past in the wind.", "calm blue and warm skin tones"),
    "barrier": ("A dome of folded translucent paper screens snapping up around a kneeling monk, arrows sticking in it.", "pale gold and ivory"),
    "storm": ("A monk's staff raised into a coiling thundercloud that is gathering like wool around a spindle.", "storm grey and yellow"),
}

if __name__ == "__main__":
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "painted")
    if len(sys.argv) > 2:
        print(STYLE.format(*ART[sys.argv[2]]))
    else:
        left = [k for k in ART if not os.path.exists(os.path.join(here, k + ".webp"))]
        print(len(ART), "pictures,", len(left), "missing:", " ".join(left))
