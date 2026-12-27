package api

import (
	"net/http/httptest"
	"path/filepath"
	"testing"
	"testing/fstest"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// A server without guests refuses new ones, and lets those who are there already
// do one thing: choose a name.
func TestNoGuests(t *testing.T) {
	save, err := store.OpenSave(filepath.Join(t.TempDir(), "save.json"))
	if err != nil {
		t.Fatal(err)
	}
	serve := func(cfg Config) *httptest.Server {
		h := New(save, cfg, fstest.MapFS{"index.html": {Data: []byte("<!doctype html>")}}, quiet)
		srv := httptest.NewServer(h)
		t.Cleanup(func() { h.Close(); srv.Close() })
		return srv
	}
	open, shut := serve(Config{}), serve(Config{NoGuests: true})

	p := newPlayer(t, open.URL)
	p.do("POST", "/api/auth/guest", nil, 200)
	p.do("PUT", "/api/natures", map[string]any{"natures": []string{"fire", "storm"}}, 200)

	newPlayer(t, shut.URL).do("POST", "/api/auth/guest", nil, 403)
	if d := p.do("GET", "/api/door", nil, 200); d["guests"] != true {
		t.Errorf("the open door says %v", d)
	}
	p.url = shut.URL // cookies don't look at the port, so this is the same guest
	if d := p.do("GET", "/api/door", nil, 200); d["guests"] != false {
		t.Errorf("the shut door says %v", d)
	}
	p.do("GET", "/api/me", nil, 200)
	p.do("POST", "/api/battles", map[string]any{"mission": "bandit"}, 403)
	p.do("POST", "/api/arena/enter", map[string]any{"mode": "1v1"}, 403)
	p.do("POST", "/api/auth/keep", map[string]any{"username": "Kept_One", "password": "long-enough-1"}, 200)
	p.do("GET", "/api/leaderboard", nil, 200)

	q := newPlayer(t, shut.URL)
	q.do("POST", "/api/auth/register", map[string]any{"username": "With_Name", "password": "long-enough-1"}, 200)
	q.do("GET", "/api/leaderboard", nil, 200)
}
