package api

import (
	"path/filepath"
	"testing"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

func TestTrialOnline(t *testing.T) {
	o := onlineGame(t)
	p, v := o.person(false)
	week := game.TrialWeek(game.Clock())
	for game.TrialOf(week).Name != "Two Tempers" { // nothing there keeps anybody from striking
		week++
	}
	o.at(game.TrialEnd(week).Add(-time.Hour))
	id := game.TrialID(week)
	p.do("POST", "/api/battles", map[string]string{"mission": id}, 403) // the door opens at level 2
	if _, err := o.st.DB.Exec(`UPDATE players SET xp = 5000 WHERE id = $1`, v.ID); err != nil {
		t.Fatal(err)
	}
	view := p.do("GET", "/api/trial", nil, 200)
	if view["id"] != id || view["locked"] != false || view["ladder"].(map[string]any)["tries"] != 0.0 {
		t.Fatalf("%v", view)
	}
	for _, old := range []string{game.TrialID(week - 1), game.TrialID(week + 1)} {
		p.do("POST", "/api/battles", map[string]string{"mission": old}, 409)
	}
	p.do("POST", "/api/battles", map[string]string{"mission": "trial:0"}, 404)

	play := func() map[string]any {
		b := p.do("POST", "/api/battles", map[string]string{"mission": id}, 201)["battle"].(map[string]any)
		if st := b["state"].(map[string]any); st["ally"] != nil || st["p"].(map[string]any)["maxHp"].(float64) > 260 {
			t.Fatalf("more than was lent: %v", st)
		}
		p.do("POST", "/api/battles/"+b["id"].(string)+"/ally", map[string]any{}, 409)
		p.do("POST", "/api/battles/"+b["id"].(string)+"/turn", map[string]string{"move": "redmoon"}, 409) // not in the kit
		for range 400 {
			if r, ok := p.do("POST", "/api/battles/"+b["id"].(string)+"/turn", map[string]string{"move": "strike"}, 200)["reward"].(map[string]any); ok {
				p.do("POST", "/api/battles/"+b["id"].(string)+"/turn", map[string]string{"move": "strike"}, 404)
				return r
			}
		}
		t.Fatal("it never ends")
		return nil
	}
	first := play()
	score := first["trial"].(map[string]any)
	if score["score"].(float64) <= 0 || score["best"] != true || first["xp"] != 0.0 || first["ryo"] != 0.0 {
		t.Fatalf("%v", first)
	}
	play()
	l := p.do("GET", "/api/trial", nil, 200)["ladder"].(map[string]any)
	if l["tries"] != 2.0 || l["score"].(float64) < score["score"].(float64) || l["paid"].(float64) < 1 {
		t.Errorf("%v", l)
	}

	// a fight that began on Sunday night still counts for its own week
	b := p.do("POST", "/api/battles", map[string]string{"mission": id}, 201)["battle"].(map[string]any)
	o.at(game.TrialEnd(week).Add(time.Hour))
	r := p.do("POST", "/api/battles/"+b["id"].(string)+"/forfeit", nil, 200)["reward"].(map[string]any)["trial"].(map[string]any)
	if r["week"] != float64(week) || r["score"] != 0.0 || r["steps"] != 0.0 {
		t.Errorf("%v", r)
	}
	if l := p.do("GET", "/api/trial", nil, 200)["ladder"].(map[string]any); l["tries"] != 0.0 || l["week"] != float64(week+1) {
		t.Errorf("%v", l)
	}
}

func TestSoloHasNoTrial(t *testing.T) {
	p := newPlayer(t, soloGame(t, filepath.Join(t.TempDir(), "save.json")).URL)
	p.do("POST", "/api/auth/guest", nil, 200)
	p.do("GET", "/api/trial", nil, 404)
	p.do("POST", "/api/battles", map[string]string{"mission": game.TrialID(game.TrialWeek(game.Clock()))}, 404)
}
