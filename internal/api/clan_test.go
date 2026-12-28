package api

import (
	"path/filepath"
	"testing"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

func TestClanOnline(t *testing.T) {
	o := onlineGame(t)
	week := game.TrialWeek(game.Clock())
	for game.ClanBossOf(week).Enemy != "onimaru" { // he never keeps anybody from striking
		week++
	}
	o.at(game.ClanEnd(week).Add(-time.Hour))
	newPlayer(t, o.srv.URL).do("GET", "/api/clan", nil, 401)
	a, av := o.person(false)
	b, bv := o.person(false)
	c, cv := o.person(false)
	g, gv := o.person(true)
	crest := map[string]int{"field": 1, "sign": 2, "back": 3, "front": 4}
	name := "K " + o.tag
	a.do("POST", "/api/clan", map[string]any{"name": name, "crest": crest}, 403) // too new
	if _, err := o.st.DB.Exec(`UPDATE players SET xp = 5000, ryo = 3000 WHERE id IN ($1, $2, $3, $4)`, av.ID, bv.ID, cv.ID, gv.ID); err != nil {
		t.Fatal(err)
	}
	g.do("POST", "/api/clan", map[string]any{"name": name, "crest": crest}, 403)
	a.do("POST", "/api/clan", map[string]any{"name": "x", "crest": crest}, 400)
	a.do("POST", "/api/clan", map[string]any{"name": name, "crest": map[string]int{"sign": 99}}, 400)
	fight := map[string]string{"mission": game.ClanFightID(game.TrialWeek(game.Clock()))}
	a.do("POST", "/api/battles", fight, 409) // no clan yet
	a.do("POST", "/api/clan", map[string]any{"name": name, "crest": crest}, 200)
	b.do("POST", "/api/clan", map[string]any{"name": name, "crest": crest}, 409)

	mine := a.do("GET", "/api/clan", nil, 200)["mine"].(map[string]any)
	list := b.do("GET", "/api/clan?find="+o.tag, nil, 200)["clans"].([]any)
	if len(list) != 1 || list[0].(map[string]any)["code"] != nil {
		t.Fatalf("%v", list)
	}
	b.do("POST", "/api/clan/ask", map[string]any{"clan": mine["id"], "yes": true}, 200)
	g.do("POST", "/api/clan/ask", map[string]any{"clan": mine["id"], "yes": true}, 403)
	c.do("POST", "/api/clan/answer", map[string]any{"name": bv.Username, "yes": true}, 409)
	a.do("POST", "/api/clan/answer", map[string]any{"name": bv.Username, "yes": true}, 200)
	c.do("POST", "/api/clan/join", map[string]any{"code": "NOTHING"}, 404)
	c.do("POST", "/api/clan/join", map[string]any{"code": " " + mine["code"].(string) + " "}, 200)
	if v := b.do("GET", "/api/clan", nil, 200)["mine"].(map[string]any); v["code"] != nil || len(v["mates"].([]any)) != 3 {
		t.Errorf("%v", v)
	}
	b.do("POST", "/api/clan/kick", map[string]any{"name": cv.Username}, 403)
	b.do("POST", "/api/clan/role", map[string]any{"name": bv.Username, "role": 2}, 403)
	b.do("POST", "/api/clan/crest", map[string]any{"crest": crest}, 403)
	b.do("POST", "/api/clan/code", map[string]any{}, 403)
	a.do("POST", "/api/clan/role", map[string]any{"name": bv.Username}, 403) // no role named
	a.do("POST", "/api/clan/role", map[string]any{"name": bv.Username, "role": 1}, 200)
	b.do("POST", "/api/clan/kick", map[string]any{"name": av.Username}, 403)
	b.do("POST", "/api/clan/kick", map[string]any{"name": cv.Username}, 200)

	st := b.do("POST", "/api/battles", fight, 201)["battle"].(map[string]any)
	if e := st["state"].(map[string]any)["e"].(map[string]any); e["hp"] != float64(game.ClanStage(1)) {
		t.Errorf("%v", e["hp"])
	}
	id := st["id"].(string)
	for range 3 {
		b.do("POST", "/api/battles/"+id+"/turn", map[string]string{"move": "strike"}, 200)
	}
	r := b.do("POST", "/api/battles/"+id+"/forfeit", nil, 200)["reward"].(map[string]any)["clan"].(map[string]any)
	v := a.do("GET", "/api/clan", nil, 200)["mine"].(map[string]any)
	if r["damage"].(float64) <= 0 || v["hp"].(float64) != float64(game.ClanStage(1))-r["damage"].(float64) {
		t.Errorf("%v, the boss has %v", r, v["hp"])
	}
	a.do("POST", "/api/clan/claim", map[string]any{}, 409)
	a.do("POST", "/api/clan/leave", map[string]any{}, 200)
	if v := b.do("GET", "/api/clan", nil, 200)["mine"].(map[string]any); v["role"] != 2.0 {
		t.Errorf("nobody leads: %v", v)
	}
}

func TestSoloHasNoClan(t *testing.T) {
	p := newPlayer(t, soloGame(t, filepath.Join(t.TempDir(), "save.json")).URL)
	p.do("POST", "/api/auth/guest", nil, 200)
	p.do("GET", "/api/clan", nil, 404)
	p.do("POST", "/api/clan", map[string]any{"name": "abc"}, 404)
	p.do("POST", "/api/battles", map[string]string{"mission": "clan:1"}, 404)
}
