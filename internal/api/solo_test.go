package api

import (
	"bytes"
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/cookiejar"
	"net/http/httptest"
	"net/url"
	"path/filepath"
	"testing"
	"testing/fstest"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

var quiet = slog.New(slog.NewTextHandler(io.Discard, nil))

// soloGame runs the game the way the PC app does, on one save file.
func soloGame(t *testing.T, path string) *httptest.Server {
	t.Helper()
	save, err := store.OpenSave(path)
	if err != nil {
		t.Fatal(err)
	}
	h := New(save, Config{Solo: true}, fstest.MapFS{"index.html": {Data: []byte("<!doctype html>")}}, quiet)
	srv := httptest.NewServer(h)
	t.Cleanup(func() { h.Close(); srv.Close() })
	return srv
}

type player struct {
	t   *testing.T
	url string
	c   *http.Client
}

func newPlayer(t *testing.T, url string) *player {
	jar, _ := cookiejar.New(nil)
	return &player{t, url, &http.Client{Jar: jar}}
}

func (p *player) do(method, path string, body any, want int) map[string]any {
	p.t.Helper()
	b, _ := json.Marshal(body)
	r, _ := http.NewRequest(method, p.url+path, bytes.NewReader(b))
	r.Header.Set("Content-Type", "application/json")
	res, err := p.c.Do(r)
	if err != nil {
		p.t.Fatal(err)
	}
	defer res.Body.Close()
	out := map[string]any{}
	_ = json.NewDecoder(res.Body).Decode(&out)
	if res.StatusCode != want {
		p.t.Fatalf("%s %s: got %d %v, want %d", method, path, res.StatusCode, out["error"], want)
	}
	return out
}

func who(m map[string]any) map[string]any { return m["player"].(map[string]any) }

func TestSoloGame(t *testing.T) {
	path := filepath.Join(t.TempDir(), "save.json")
	srv := soloGame(t, path)
	p := newPlayer(t, srv.URL)
	p.do("GET", "/api/me", nil, 401)
	p.do("POST", "/api/auth/guest", nil, 200)
	me := p.do("GET", "/api/me", nil, 200)
	if me["solo"] != true {
		t.Fatal("the client is not told that it plays alone")
	}
	before := who(me)["ryo"].(float64)

	p.do("POST", "/api/auth/keep", map[string]string{"username": "no", "password": ""}, 400)
	if n := who(p.do("POST", "/api/auth/keep", map[string]string{"username": "Akira", "password": ""}, 200))["username"]; n != "Akira" {
		t.Fatalf("name is %v", n)
	}
	p.do("POST", "/api/auth/login", map[string]string{"username": "Akira", "password": ""}, 401) // no password is never a password

	b := p.do("POST", "/api/battles", map[string]string{"mission": me["missions"].([]any)[0].(map[string]any)["id"].(string)}, 201)["battle"].(map[string]any)
	id := b["id"].(string)
	var last map[string]any
	for range 200 {
		last = p.do("POST", "/api/battles/"+id+"/turn", map[string]string{"move": "strike"}, 200)
		if last["reward"] != nil {
			break
		}
	}
	if last["reward"] == nil {
		t.Fatal("the fight never ended")
	}
	p.do("GET", "/api/battles/active", nil, 404)
	after := who(p.do("GET", "/api/me", nil, 200))
	if after["wins"].(float64)+after["losses"].(float64) != 1 || after["ryo"].(float64) < before {
		t.Fatalf("the fight was not settled: %v", after)
	}

	// The next day: another browser window, no cookie, the same file.
	again := newPlayer(t, soloGame(t, path).URL)
	now := who(again.do("GET", "/api/me", nil, 200))
	for _, k := range []string{"username", "ryo", "xp", "wins", "losses"} {
		if now[k] != after[k] {
			t.Errorf("%s was %v and is %v after a restart", k, after[k], now[k])
		}
	}
}

func TestRemoteGame(t *testing.T) {
	far := http.NewServeMux()
	far.HandleFunc("/api/me", func(w http.ResponseWriter, r *http.Request) {
		http.SetCookie(w, &http.Cookie{Name: "kd_session", Value: "x", Path: "/", Secure: true, HttpOnly: true})
		writeJSON(w, 200, map[string]string{"host": r.Host})
	})
	server := httptest.NewServer(far)
	u, _ := url.Parse(server.URL)
	near := httptest.NewServer(NewRemote(u, fstest.MapFS{"index.html": {Data: []byte("here")}}, quiet))
	defer near.Close()

	res, err := http.Get(near.URL + "/api/me")
	if err != nil {
		t.Fatal(err)
	}
	if c := res.Cookies(); len(c) != 1 || c[0].Secure || !c[0].HttpOnly {
		t.Errorf("cookie: %v", c)
	}
	if res, _ = http.Get(near.URL + "/"); res.StatusCode != 200 || res.Header.Get("X-Frame-Options") != "DENY" {
		t.Errorf("client page: %d %v", res.StatusCode, res.Header)
	}
	server.Close()
	if res, _ = http.Get(near.URL + "/api/me"); res.StatusCode != http.StatusBadGateway {
		t.Errorf("server away: got %d", res.StatusCode)
	}
}

func TestOnlyHost(t *testing.T) {
	h := OnlyHost("127.0.0.1:1", http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {}))
	for host, want := range map[string]int{"127.0.0.1:1": 200, "evil.example": 403} {
		w, r := httptest.NewRecorder(), httptest.NewRequest("GET", "/", nil)
		r.Host = host
		h.ServeHTTP(w, r)
		if w.Code != want {
			t.Errorf("%s: got %d, want %d", host, w.Code, want)
		}
	}
}
