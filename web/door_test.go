package web

import (
	"os"
	"path"
	"regexp"
	"slices"
	"strings"
	"testing"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

func script(t *testing.T, name string) string {
	b, err := os.ReadFile("static/" + name)
	if err != nil {
		t.Fatal(err)
	}
	return string(b)
}

// door.js asks for every file of the game at once. A file it doesn't know would
// be found late, and one that is gone would be asked for in vain.
func TestDoorKnowsEveryFile(t *testing.T) {
	m := regexp.MustCompile(`const GAME = "([^"]+)"`).FindStringSubmatch(script(t, "door.js"))
	if m == nil {
		t.Fatal("door.js has no list of files")
	}
	list := strings.Fields(m[1])
	imports := regexp.MustCompile(`(?m)(?:^\s*import\s+|\bfrom\s*)['"](\.[^'"]+)['"]`)
	seen, todo := map[string]bool{"door.js": true, "ui.js": true, "at.js": true}, []string{"app.js"}
	for len(todo) > 0 {
		f := todo[0]
		todo = todo[1:]
		if seen[f] {
			continue
		}
		seen[f] = true
		if !slices.Contains(list, strings.TrimSuffix(f, ".js")) {
			t.Errorf("door.js doesn't ask for %s", f)
		}
		for _, i := range imports.FindAllStringSubmatch(script(t, f), -1) {
			todo = append(todo, path.Join(path.Dir(f), i[1]))
		}
	}
	for _, f := range list {
		if !seen[f+".js"] {
			t.Errorf("door.js asks for %s, which the game doesn't use", f)
		}
	}
	page := script(t, "index.html")
	for _, mark := range []string{"<!--card-->", `href="styles.css"`, `src="door.js"`, `<body data-view="boot"`, "<head>", "img/door-tall.webp", "img/door-wide.webp"} { // what the server fills in, internal/api/page.go
		if strings.Count(page, mark) != 1 {
			t.Errorf("index.html should have %s once", mark)
		}
	}
	for _, f := range []string{"img/share.jpg", "img/door-tall.webp", "img/door-wide.webp"} {
		if _, err := os.Stat("static/" + f); err != nil {
			t.Error(err)
		}
	}
}

// The hero at the door is the one a new player gets, so nothing is loaded twice.
func TestDoorShowsTheFirstHero(t *testing.T) {
	js := script(t, "app.js")
	for name, look := range map[string]game.Look{"HERO": game.DefaultLook, "HANA": game.Enemies["hana"].Look} {
		m := regexp.MustCompile(`const ` + name + ` = \{(.*)\};`).FindStringSubmatch(js)
		if m == nil {
			t.Fatalf("app.js has no %s", name)
		}
		got := map[string]string{}
		for _, p := range regexp.MustCompile(`(\w+): "([^"]*)"`).FindAllStringSubmatch(m[1], -1) {
			got[p[1]] = p[2]
		}
		for k, v := range map[string]string{"face": look.Face, "hair": look.Hair, "outfit": look.Outfit, "back": look.Back, "weapon": look.Weapon, "pet": look.Pet, "skin": look.Skin, "hairC": look.HairC, "eyes": look.Eyes, "a": look.A, "b": look.B, "t": look.T} {
			if got[k] != v {
				t.Errorf("%s: %s is %q in app.js and %q on the server", name, k, got[k], v)
			}
		}
	}
}
