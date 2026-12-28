package api

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/cookiejar"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"testing/fstest"
	"time"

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

// The choices that make two fighters different, from the outside.
func TestNaturesFormsAndExams(t *testing.T) {
	path := filepath.Join(t.TempDir(), "save.json")
	p := newPlayer(t, soloGame(t, path).URL)
	p.do("POST", "/api/auth/guest", nil, 200)
	tech := func(id string) map[string]any {
		for _, x := range p.do("GET", "/api/me", nil, 200)["techniques"].([]any) {
			if m := x.(map[string]any); m["id"] == id {
				return m
			}
		}
		t.Fatal("no technique ", id)
		return nil
	}
	if x := tech("fireball"); x["closed"] != true || x["lockReason"] != "Choose your natures first" {
		t.Errorf("before the choice: %v", x)
	}
	p.do("POST", "/api/shop/buy", map[string]string{"technique": "fireball"}, 403)
	p.do("PUT", "/api/natures", map[string]any{"natures": []string{"fire"}}, 409)
	p.do("PUT", "/api/natures", map[string]any{"natures": []string{"fire", "spirit"}}, 409)
	if got := p.do("PUT", "/api/natures", map[string]any{"natures": []string{"fire", "storm"}, "try": true}, 200); len(got["add"].([]any)) != 2 || tech("bolt")["owned"] == true {
		t.Errorf("a try changes nothing: %v", got)
	}
	p.do("PUT", "/api/natures", map[string]any{"natures": []string{"fire", "storm"}}, 200)
	if tech("bolt")["owned"] != true || tech("fireball")["slot"] == nil || tech("quagmire")["closed"] != true || tech("sunspear")["closed"] == true || tech("magmajaws")["lockReason"] != "Only for masters of Fire and Earth" {
		t.Error("after the choice")
	}
	p.do("POST", "/api/shop/buy", map[string]string{"technique": "quagmire"}, 403)
	p.do("PUT", "/api/natures", map[string]any{"natures": []string{"fire", "earth"}}, 409) // 40 tokens

	p.do("POST", "/api/techniques/bolt/form", map[string]string{"form": "heavy"}, 409) // rank II first
	p.do("PUT", "/api/techniques/bolt/form", map[string]string{"form": "heavy"}, 409)
	p.do("PUT", "/api/techniques/bolt/form", map[string]string{"form": ""}, 200)
	p.do("POST", "/api/techniques/nothing/form", map[string]string{"form": "heavy"}, 404)

	p.do("POST", "/api/exams/chunin", nil, 403)
	p.do("POST", "/api/exams/chunin/answers", map[string]any{"answers": []int{0, 0, 0, 0, 0}}, 409)
	p.do("POST", "/api/battles", map[string]string{"mission": "exam:chunin:1"}, 403)
	p.do("POST", "/api/exams/nothing", nil, 404)

	look := p.do("GET", "/api/me", nil, 200)["player"].(map[string]any)["look"].(map[string]any)
	look["a"] = "#5b3a92"
	p.do("PUT", "/api/look", look, 403)
	look["a"] = "#2a3247" // ink blue comes with the coat
	p.do("PUT", "/api/look", look, 200)
}

// news asks for what happened in a room, like the browser does.
type news struct {
	Room  string
	Since int
	News  []struct {
		Type string
		Room struct {
			State string
			Seats []*seatView
		}
	}
}

// Two people meet on one server, one in a browser and one in the app on their own
// computer, and both hear about it.
func TestOnlinePlay(t *testing.T) {
	open := func(cfg Config) *httptest.Server {
		save, err := store.OpenSave(filepath.Join(t.TempDir(), "save.json"))
		if err != nil {
			t.Fatal(err)
		}
		s := New(save, cfg, fstest.MapFS{"index.html": {Data: []byte("page")}}, quiet)
		h := httptest.NewServer(s)
		t.Cleanup(func() { s.Close(); h.Close() })
		return h
	}
	shared, solo := open(Config{SecureCookies: true}), open(Config{Solo: true})
	file := filepath.Join(t.TempDir(), "online.txt")
	app := httptest.NewServer(&App{Solo: solo.Config.Handler, File: file, Log: quiet})
	defer app.Close()

	jar := map[string]map[string]string{"web": {}, "app": {}}
	call := func(who, method, link, body string, out any) int {
		t.Helper()
		r, _ := http.NewRequest(method, link, strings.NewReader(body))
		if method == "POST" {
			r.Header.Set("Content-Type", "application/json")
		}
		for k, v := range jar[who] {
			r.AddCookie(&http.Cookie{Name: k, Value: v})
		}
		res, err := http.DefaultClient.Do(r)
		if err != nil {
			t.Fatal(err)
		}
		defer res.Body.Close()
		for _, c := range res.Cookies() {
			if who == "app" && (c.Secure || !c.HttpOnly) {
				t.Errorf("cookie in the app: %v", c)
			}
			jar[who][c.Name] = c.Value
		}
		if out != nil {
			_ = json.NewDecoder(res.Body).Decode(out)
		}
		return res.StatusCode
	}

	if got := call("app", "POST", app.URL+"/app/online", `{}`, nil); got != 502 {
		t.Errorf("no server known: got %d", got)
	}
	if got := call("app", "POST", app.URL+"/app/online", `{"link":"http://example.com"}`, nil); got != 400 {
		t.Errorf("open connection over the internet: got %d", got)
	}
	call("app", "POST", app.URL+"/api/auth/guest", `{}`, nil) // the fighter for playing alone

	call("web", "POST", shared.URL+"/api/auth/guest", `{}`, nil)
	var room struct{ Room struct{ Code string } }
	call("web", "POST", shared.URL+"/api/arena/enter", `{"mode":"1v1","private":true}`, &room)
	code := room.Room.Code
	var first news
	call("web", "GET", shared.URL+"/api/arena/news", "", &first)
	if first.Room != code || len(first.News) != 1 || first.News[0].Type != "sync" {
		t.Fatalf("first look at the room: %+v", first)
	}
	heard := make(chan news, 1)
	go func() {
		var n news
		call("web", "GET", fmt.Sprintf("%s/api/arena/news?room=%s&since=%d", shared.URL, code, first.Since), "", &n)
		heard <- n
	}()

	var page struct{ Open string }
	if got := call("app", "POST", app.URL+"/app/online", `{"link":"`+shared.URL+`/#join=`+code+`"}`, &page); got != 200 || page.Open != "/?app#join="+code {
		t.Fatalf("invite: %d %+v", got, page)
	}
	if got := call("app", "GET", app.URL+"/online/api/me", "", nil); got != 401 {
		t.Errorf("the solo fighter went online: %d", got)
	}
	call("app", "POST", app.URL+"/online/api/auth/guest", `{}`, nil)
	if jar["app"][cookieName] == "" || jar["app"][onlineCookie] == "" || jar["app"][cookieName] == jar["app"][onlineCookie] {
		t.Errorf("two fighters need two cookies: %v", jar["app"])
	}
	if got := call("app", "POST", app.URL+"/online/api/arena/enter", `{"code":"`+code+`"}`, nil); got != 200 {
		t.Fatalf("join: %d", got)
	}
	select {
	case n := <-heard:
		if len(n.News) != 1 || n.News[0].Type != "room" || n.News[0].Room.Seats[1] == nil {
			t.Errorf("news of the guest: %+v", n)
		}
	case <-time.After(5 * time.Second):
		t.Fatal("the host never heard of the guest")
	}
	var crowd struct{ Online int }
	call("app", "GET", app.URL+"/online/api/arena", "", &crowd)
	if crowd.Online != 2 {
		t.Errorf("online: %d, want 2", crowd.Online)
	}
	call("app", "POST", app.URL+"/online/api/arena/leave", `{}`, nil)
	if got := call("app", "GET", app.URL+"/online/api/arena/news", "", nil); got != 204 {
		t.Errorf("news outside a room: %d", got)
	}

	shared.Close()
	if got := call("app", "GET", app.URL+"/online/api/me", "", nil); got != 502 {
		t.Errorf("server away: got %d", got)
	}
	if got := call("app", "GET", app.URL+"/api/me", "", nil); got != 200 {
		t.Errorf("playing alone without a connection: got %d", got)
	}
	if b, _ := os.ReadFile(file); strings.TrimSpace(string(b)) != shared.URL {
		t.Errorf("remembered %q", b)
	}
}

func TestParseInvite(t *testing.T) {
	for in, want := range map[string]string{
		"":                                   " ",
		"abcde":                              " ABCDE",
		"https://koda.example/#join=ab2de":   "https://koda.example AB2DE",
		"https://koda.example/c/ab2de":       "https://koda.example AB2DE",
		"koda.example/c/ab2de?x=1":           "https://koda.example AB2DE",
		"https://koda.example/c/ab2de/x":     "https://koda.example ",
		"koda.example":                       "https://koda.example ",
		"http://192.168.1.5:8080/x?y#fight":  "http://192.168.1.5:8080 ",
		"http://koda.example/":               "error",
		"https://name:secret@koda.example/":  "error",
		"file:///c:/windows":                 "error",
		"javascript://koda.example/%0aalert": "error",
		"hello there":                        "error",
	} {
		u, code, err := parseInvite(in)
		got := "error"
		if err == nil {
			got = " " + code
			if u != nil {
				got = u.String() + got
			}
		}
		if got != want {
			t.Errorf("%q: got %q, want %q", in, got, want)
		}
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
