package web

import (
	"os"
	"regexp"
	"strings"
	"testing"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// Whatever the rules know has to be there on the screen as well: a scene and a
// picture for every technique, a face for every opponent, cloth for every outfit.
func TestEverythingHasItsPicture(t *testing.T) {
	read := func(name string) string {
		b, err := os.ReadFile("static/" + name)
		if err != nil {
			t.Fatal(err)
		}
		return string(b)
	}
	there := func(name string) bool { _, err := os.Stat("static/" + name); return err == nil }
	var scenes strings.Builder
	for _, f := range []string{"moves.js", "greats.js", "legends.js", "rares.js", "genjutsu.js", "forms.js", "arts.js"} {
		if there(f) {
			scenes.WriteString(read(f))
		}
	}
	all := scenes.String()
	for _, x := range game.ShopTechniques() {
		if !strings.Contains(all, "async "+x.ID+"(") && !strings.Contains(all, `art("`+x.ID+`"`) {
			t.Errorf("nothing shows how %s is performed", x.ID)
		}
		if !there("img/t/" + x.ID + ".webp") {
			t.Errorf("%s has no picture", x.ID)
		}
	}
	for _, m := range regexp.MustCompile(`(?m)^art\("(\w+)", "\w+", (?:\[[^\]]*\]|\w+), \[([^\]]*)\]`).FindAllStringSubmatch(read("arts.js"), -1) {
		if _, ok := game.Techniques[m[1]]; !ok {
			t.Errorf("a scene for %s, which nobody can learn", m[1])
		}
		for _, f := range regexp.MustCompile(`\w+`).FindAllString(m[2], -1) {
			if !there("parts/a_" + f + ".bin") {
				t.Errorf("%s needs the object %s", m[1], f)
			}
		}
	}
	for _, m := range game.Missions {
		if !there("img/e/" + m.Enemy + ".webp") {
			t.Errorf("%s has no portrait", m.Enemy)
		}
	}
	robes, armoury, parts := read("robes.js")+read("crafted.js"), read("armoury.js")+read("crafted.js"), map[string]bool{}
	for _, i := range game.Wardrobe {
		parts[i.Kind+":"+i.Part] = true
		if i.Kind == "weapon" || i.Kind == "back" {
			if !there("img/w/" + i.Kind + "-" + i.Part + ".webp") {
				t.Errorf("%s has no picture", i.ID)
			}
			if i.Style == "" {
				t.Errorf("%s lies on no shelf", i.ID)
			}
			if _, ok := game.Weapons[i.Style]; i.Kind == "weapon" && !ok {
				t.Errorf("nobody knows how to handle %s", i.ID)
			}
			if there("parts/hold_"+i.Part+".bin") || there("parts/back_"+i.Part+".bin") {
				continue // made in one piece
			}
			m := regexp.MustCompile(`(?m)^  ` + i.Part + `: \{.*parts: \[(.*)\]`).FindStringSubmatch(armoury)
			if m == nil {
				t.Errorf("%s was never forged", i.ID)
				continue
			}
			if i.Kind == "weapon" && !strings.Contains(armoury, "\n  "+i.Part+`: { of: "`+i.Style+`"`) {
				t.Errorf("%s is held one way and fights another", i.ID)
			}
			for _, k := range regexp.MustCompile(`"(\w+)"`).FindAllStringSubmatch(m[1], -1) {
				if !there("parts/k_" + k[1] + ".bin") {
					t.Errorf("%s needs the part %s", i.ID, k[1])
				}
			}
			continue
		}
		if i.Kind != "outfit" {
			continue
		}
		if !there("img/w/outfit-" + i.Part + ".webp") {
			t.Errorf("outfit %s has no picture", i.Part)
		}
		if there("parts/outfit_" + i.Part + "_m.bin") {
			continue
		}
		m := regexp.MustCompile(`\b` + i.Part + `: \{ cut: "(\w+)"`).FindStringSubmatch(robes)
		if m == nil || !there("parts/outfit_"+m[1]+"_m.bin") || !there("parts/outfit_"+m[1]+"_f.bin") {
			t.Errorf("outfit %s was never cut", i.Part)
		}
	}
	for id, e := range game.Enemies {
		l := e.Look
		for kind, part := range map[string]string{"face": l.Face, "hair": l.Hair, "outfit": l.Outfit, "gear": l.Gear, "back": l.Back, "weapon": l.Weapon, "pet": l.Pet, "mark": l.Mark} {
			if part != "" && !parts[kind+":"+part] {
				t.Errorf("%s wears the %s %q, which does not exist", id, kind, part)
			}
		}
	}
	m := regexp.MustCompile(`ONLY_FULL = /(.*?)/;`).FindStringSubmatch(read("look.js"))
	if m == nil {
		t.Fatal("look.js no longer says what has no light copy")
	}
	full := regexp.MustCompile(m[1])
	files, err := os.ReadDir("static/parts")
	if err != nil {
		t.Fatal(err)
	}
	for _, f := range files {
		if strings.HasSuffix(f.Name(), ".bin") && !full.MatchString(f.Name()) && !there("parts/lite/"+f.Name()) {
			t.Errorf("phones ask for a light copy of %s, and there is none", f.Name())
		}
	}
}
