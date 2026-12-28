package api

import (
	"context"
	"fmt"
	"math/rand/v2"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"testing"
	"testing/fstest"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// online is a server many people share, on the test database, in a season of its own.
type online struct {
	t   *testing.T
	st  *store.Store
	srv *httptest.Server
	tag string
	n   int
}

func onlineGame(t *testing.T) *online {
	t.Helper()
	at := os.Getenv("TEST_DATABASE_URL")
	if at == "" {
		t.Skip("TEST_DATABASE_URL is not set")
	}
	st, err := store.Open(context.Background(), at)
	if err != nil {
		t.Fatal(err)
	}
	if err := st.Migrate(context.Background()); err != nil {
		t.Fatal(err)
	}
	o := &online{t: t, st: st, tag: fmt.Sprintf("%08x", rand.Uint32())}
	o.at(game.SeasonNo(100 + rand.IntN(2800)).Start.Add(time.Hour))
	h := New(st, Config{}, fstest.MapFS{"index.html": {Data: []byte("<!doctype html>")}}, quiet)
	o.srv = httptest.NewServer(h)
	t.Cleanup(func() { h.Close(); o.srv.Close(); st.DB.Close(); game.Clock = time.Now })
	return o
}

func (o *online) at(x time.Time) { game.Clock = func() time.Time { return x } }

// person is somebody with an account who is logged in.
func (o *online) person(guest bool) (*player, *store.Player) {
	o.t.Helper()
	o.n++
	v, err := o.st.CreatePlayer(context.Background(), fmt.Sprintf("p%d_%s", o.n, o.tag), "x", guest)
	if err != nil {
		o.t.Fatal(err)
	}
	token, hash, _ := newToken()
	if err := o.st.CreateSession(context.Background(), hash, v.ID, time.Hour); err != nil {
		o.t.Fatal(err)
	}
	p := newPlayer(o.t, o.srv.URL)
	u, _ := url.Parse(o.srv.URL)
	p.c.Jar.SetCookies(u, []*http.Cookie{{Name: cookieName, Value: token, Path: "/"}})
	return p, v
}

func TestSeasonOnline(t *testing.T) {
	o := onlineGame(t)
	newPlayer(t, o.srv.URL).do("GET", "/api/season", nil, 401)
	a, av := o.person(false)
	b, _ := o.person(false)
	if s := a.do("GET", "/api/season", nil, 200); s["ladder"].(map[string]any)["players"] != 0.0 || s["rating"] != 1000.0 || len(s["ranks"].([]any)) != len(game.Ranks) {
		t.Fatalf("a new season: %v", s)
	}
	a.do("POST", "/api/arena/enter", map[string]any{"mode": "1v1"}, 200)
	b.do("POST", "/api/arena/enter", map[string]any{"mode": "1v1"}, 200)
	var won map[string]any
	for i := 0; won == nil && i < 400; i++ {
		news := a.do("GET", "/api/arena/news", nil, 200)["news"].([]any)
		duel := news[0].(map[string]any)["room"].(map[string]any)["duel"].(map[string]any)
		if duel["phase"] == "over" {
			for won == nil { // the reward is told a moment later
				for _, m := range a.do("GET", "/api/arena/news?since=0&room="+news[0].(map[string]any)["room"].(map[string]any)["code"].(string), nil, 200)["news"].([]any) {
					if r, ok := m.(map[string]any)["reward"].(map[string]any); ok {
						won = r
					}
				}
			}
			break
		}
		p := a
		if duel["active"] == "b1" {
			p = b
		}
		p.do("POST", "/api/arena/move", map[string]string{"move": "strike"}, 200)
	}
	if won["ranked"] != true || won["rating"].(float64) != 16 && won["rating"].(float64) != -16 {
		t.Fatalf("reward %v", won)
	}
	s := a.do("GET", "/api/season", nil, 200)
	if l := s["ladder"].(map[string]any); l["players"] != 2.0 || l["duels"] != 1.0 || s["rating"].(float64) != 1000+won["rating"].(float64) {
		t.Fatalf("after a duel: %v", s)
	}

	no := game.SeasonAt(game.Clock()).No
	a.do("POST", "/api/season/claim", map[string]any{"season": no}, 409)
	a.do("POST", "/api/season/claim", map[string]any{"season": "1"}, 400)
	a.do("POST", "/api/season/claim", map[string]any{"season": -5}, 409)
	if _, err := o.st.DB.Exec(`UPDATE season_records SET duels = 5, peak = 1300 WHERE player_id = $1`, av.ID); err != nil {
		t.Fatal(err)
	}
	if me := a.do("GET", "/api/me", nil, 200)["season"].(map[string]any); me["waiting"] != false {
		t.Errorf("%v", me)
	}
	o.at(game.SeasonNo(no + 1).Start)
	if me := a.do("GET", "/api/me", nil, 200)["season"].(map[string]any); me["waiting"] != true || me["no"] != float64(no+1) {
		t.Errorf("%v", me)
	}
	b.do("POST", "/api/season/claim", map[string]any{"season": no}, 409) // one duel is not enough
	title := game.TitleID(no, 4)
	a.do("PUT", "/api/title", map[string]string{"id": title}, 403)
	if got := a.do("POST", "/api/season/claim", map[string]any{"season": no}, 200); got["ryo"] != float64(game.Ranks[4].Ryo) || got["title"] != game.TitleName(title) {
		t.Errorf("%v", got)
	}
	a.do("POST", "/api/season/claim", map[string]any{"season": no}, 409)
	a.do("PUT", "/api/title", map[string]string{"id": ""}, 200)
	a.do("PUT", "/api/title", map[string]string{"id": title}, 200)
	b.do("PUT", "/api/title", map[string]string{"id": title}, 403)
	if p := who(a.do("GET", "/api/me", nil, 200)); p["title"] != game.TitleName(title) {
		t.Errorf("wears %v", p["title"])
	}
}

func TestSoloHasNoSeason(t *testing.T) {
	p := newPlayer(t, soloGame(t, filepath.Join(t.TempDir(), "save.json")).URL)
	p.do("POST", "/api/auth/guest", nil, 200)
	p.do("GET", "/api/season", nil, 404)
	if me := p.do("GET", "/api/me", nil, 200); me["season"] != nil {
		t.Errorf("%v", me["season"])
	}
}
