package api

import (
	"context"
	"net/http/httptest"
	"path/filepath"
	"testing"
	"testing/fstest"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

func TestWorkshop(t *testing.T) {
	save, err := store.OpenSave(filepath.Join(t.TempDir(), "save.json"))
	if err != nil {
		t.Fatal(err)
	}
	h := New(save, Config{Solo: true}, fstest.MapFS{"index.html": {Data: []byte("<!doctype html>")}}, quiet)
	srv := httptest.NewServer(h)
	t.Cleanup(func() { h.Close(); srv.Close() })
	p := newPlayer(t, srv.URL)
	p.do("POST", "/api/workshop/weapon:katana/forge", map[string]int{"to": 1}, 401)
	p.do("POST", "/api/auth/guest", nil, 200)
	me := p.do("GET", "/api/me", nil, 200)
	ws := func() map[string]any { return p.do("GET", "/api/me", nil, 200)["workshop"].(map[string]any) }
	piece := func(id string) map[string]any { v, _ := ws()["pieces"].(map[string]any)[id].(map[string]any); return v }
	if len(ws()["have"].(map[string]any)) != 0 || piece("weapon:katana")["next"] == nil || piece("weapon:lanterneel") != nil {
		t.Errorf("a new player sees %v", ws())
	}
	m := me["missions"].([]any)[0].(map[string]any)
	if len(m["drops"].([]any)) < 2 {
		t.Error("the player is not told what a mission can leave")
	}
	p.do("POST", "/api/workshop/weapon:katana/forge", map[string]int{"to": 1}, 409)

	// Every won mission leaves something, and it is there afterwards.
	won := false
	for range 6 {
		id := p.do("POST", "/api/battles", map[string]string{"mission": m["id"].(string)}, 201)["battle"].(map[string]any)["id"].(string)
		var last map[string]any
		for last["reward"] == nil {
			last = p.do("POST", "/api/battles/"+id+"/turn", map[string]string{"move": "strike"}, 200)
		}
		rw := last["reward"].(map[string]any)
		if won = rw["won"].(bool); won != (rw["loot"] != nil) {
			t.Fatalf("won %v, loot %v", won, rw["loot"])
		}
		if won {
			break
		}
	}
	if have := ws()["have"].(map[string]any); won && have["iron"] == nil {
		t.Errorf("the bag holds %v", have)
	}

	who1, err := save.PlayerByUsername(context.Background(), who(me)["username"].(string))
	if err != nil {
		t.Fatal(err)
	}
	if err := save.Deal(context.Background(), who1.ID, "test", "", func(_ *store.Player, rec *game.Progress, _ map[string]store.Owned) (store.Change, error) {
		rec.Mats = game.Bag{}
		for _, m := range game.Materials {
			rec.Mats[m.ID] = 50
		}
		return store.Change{Get: game.Purse{Ryo: 9000}}, nil
	}); err != nil {
		t.Fatal(err)
	}
	for _, to := range []int{-1, 0, 2, 99} {
		p.do("POST", "/api/workshop/weapon:katana/forge", map[string]int{"to": to}, 409)
	}
	p.do("POST", "/api/workshop/weapon:katana/forge", map[string]int{"to": 1}, 200)
	p.do("POST", "/api/workshop/weapon:katana/forge", map[string]int{"to": 1}, 409) // the second click
	p.do("POST", "/api/workshop/weapon:lanterneel/forge", map[string]int{"to": 1}, 409)
	p.do("POST", "/api/workshop/weapon:nothing/craft", map[string]int{}, 404)
	p.do("POST", "/api/workshop/weapon:lanterneel/craft", map[string]int{}, 409) // level 5
	p.do("POST", "/api/workshop/weapon:katana/dismantle", map[string]int{"step": 1}, 409)
	p.do("POST", "/api/wardrobe/weapon:lanterneel/buy", map[string]int{}, 404)
	look := who(p.do("GET", "/api/me", nil, 200))["look"].(map[string]any)
	if look["honed"] != 1.0 {
		t.Errorf("the step does not show: %v", look)
	}
	look["honed"], look["bound"] = 5, 5
	p.do("PUT", "/api/look", look, 200)
	if l := who(p.do("GET", "/api/me", nil, 200))["look"].(map[string]any); l["honed"] != 1.0 || l["bound"] != nil {
		t.Errorf("a player can claim steps: %v", l)
	}

	const hood = "weapon:kitchenjustice"
	it, _ := game.ItemByID(hood)
	if it.Price > 0 {
		if err := save.BuyItem(context.Background(), who1.ID, it); err != nil {
			t.Fatal(err)
		}
		p.do("POST", "/api/workshop/"+hood+"/dismantle", map[string]int{"step": 1}, 409)
		p.do("POST", "/api/workshop/"+hood+"/dismantle", map[string]int{"step": 0}, 200)
		p.do("POST", "/api/workshop/"+hood+"/dismantle", map[string]int{"step": 0}, 409)
	}
}
