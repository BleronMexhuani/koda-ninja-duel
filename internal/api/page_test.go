package api

import (
	"io"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"testing"
	"testing/fstest"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

const testPage = `<!doctype html><html><head><!--card--><link rel="stylesheet" href="styles.css"><script type="module" src="door.js"></script></head><body data-view="boot"></body></html>`

func testSite(t *testing.T, cfg Config) *Server {
	save, err := store.OpenSave(filepath.Join(t.TempDir(), "save.json"))
	if err != nil {
		t.Fatal(err)
	}
	h := New(save, cfg, fstest.MapFS{"index.html": {Data: []byte(testPage)}, "door.js": {Data: []byte("import './ui.js'")}, "styles.css": {Data: []byte("p{}")}, "img/a.webp": {Data: []byte("pic")}, "parts/a.bin": {Data: []byte("bin")}}, quiet)
	t.Cleanup(h.Close)
	for range 200 { // the versions of the art are worked out beside it
		if _, art := h.files.versions(); art != "" {
			return h
		}
		time.Sleep(5 * time.Millisecond)
	}
	t.Fatal("the art never got its versions")
	return nil
}

func ask(h http.Handler, path, host string, head ...string) *http.Response {
	r := httptest.NewRequest("GET", path, nil)
	r.Host = host
	for i := 0; i+1 < len(head); i += 2 {
		r.Header.Set(head[i], head[i+1])
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	return w.Result()
}

func text(r *http.Response) string { b, _ := io.ReadAll(r.Body); return string(b) }

func TestPageNamesItsFiles(t *testing.T) {
	h := testSite(t, Config{NoGuests: true})
	page := text(ask(h, "/", "koda.example"))
	code, art := h.files.versions()
	for _, want := range []string{`src="v/` + code + `/door.js"`, `href="v/` + code + `/styles.css"`, `content="` + art + `"`, `data-view="auth" data-guests="closed"`, `content="http://koda.example/img/share.jpg"`} {
		if !strings.Contains(page, want) {
			t.Errorf("the page lacks %s in\n%s", want, page)
		}
	}
	if p := text(ask(h, "/", "koda.example", "Cookie", cookieName+"=x")); !strings.Contains(p, `data-view="boot"`) {
		t.Error("somebody who may be logged in should not see the form first")
	}
	v := strings.TrimPrefix(strings.Fields(art)[0], "img:")
	for path, want := range map[string]string{"/v/" + code + "/door.js": forever, "/v/0000/door.js": always, "/door.js": always, "/img/a.webp?v=" + v: forever, "/img/a.webp?v=old": always, "/parts/a.bin?v=" + v: always, "/img/a.webp": always, "/": "private, no-cache"} {
		if r := ask(h, path, "koda.example"); r.StatusCode != 200 || r.Header.Get("Cache-Control") != want {
			t.Errorf("%s: %d, %q instead of %q", path, r.StatusCode, r.Header.Get("Cache-Control"), want)
		}
	}
	if r := ask(h, "/v/"+code+"/nothing.js", "koda.example"); r.StatusCode != 404 || r.Header.Get("Cache-Control") == forever {
		t.Errorf("a file that isn't there: %d %q", r.StatusCode, r.Header.Get("Cache-Control"))
	}
}

// The address in the page comes from the request, so only a plain host is repeated.
func TestPageTrustsNoHost(t *testing.T) {
	h := testSite(t, Config{TrustProxy: true})
	for host, good := range map[string]bool{"koda.example": true, "127.0.0.1:8080": true, "[::1]:8080": true, "a-b.koda.example:443": true, "": false,
		`x"><script>alert(1)</script>`: false, "koda.example/evil": false, "a@b": false, "koda.example:80:80": false, strings.Repeat("a", 300): false, "koda.example\nx": false} {
		page := text(ask(h, "/", host))
		if strings.Contains(page, "og:image\"") != good {
			t.Errorf("%q: repeated %v", host, !good)
		}
		if strings.Contains(page, "<script>") {
			t.Errorf("%q got into the page", host)
		}
	}
	if p := text(ask(h, "/", "koda.example", "X-Forwarded-Proto", "https", "X-Forwarded-Host", "evil.example")); !strings.Contains(p, "https://koda.example/") || strings.Contains(p, "evil") {
		t.Error("behind a proxy the page should say https, and only its own host")
	}
	if p := text(ask(testSite(t, Config{}), "/", "koda.example", "X-Forwarded-Proto", "https")); strings.Contains(p, "https://koda.example") {
		t.Error("without a proxy nobody may choose the scheme")
	}
}

func TestInvitationPage(t *testing.T) {
	h := testSite(t, Config{})
	a := h.arena
	room := func(private bool, name string, id int64) string {
		a.mu.Lock()
		defer a.mu.Unlock()
		r, err := a.create("1v1", private, &seat{playerID: id, name: name, look: game.DefaultLook, moves: []game.MoveSlot{{ID: "strike", Rank: 1}}})
		if err != nil {
			t.Fatal(err)
		}
		return r.code
	}
	mine, public := room(true, `Ren"><b>`, 1), room(false, "Shy_One", 2)
	page := text(ask(h, "/c/"+strings.ToLower(mine), "koda.example"))
	for _, want := range []string{`Ren&#34;&gt;&lt;b&gt; challenges you to a duel`, `<base href="/">`, `data-join="` + mine + `"`, `content="http://koda.example/c/` + mine + `"`} {
		if !strings.Contains(page, want) {
			t.Errorf("the invitation lacks %s in\n%s", want, page)
		}
	}
	if strings.Contains(page, "<b>") {
		t.Error("a name got into the page as it is")
	}
	if p := text(ask(h, "/c/"+public, "koda.example")); strings.Contains(p, "Shy_One") {
		t.Error("a public room is nobody's invitation")
	}
	for _, bad := range []string{"/c/abc", "/c/%22onload", "/c/https:%2F%2Fevil.example", "/c/abcdef"} {
		if r := ask(h, bad, "koda.example"); r.StatusCode != http.StatusFound || r.Header.Get("Location") != "/" {
			t.Errorf("%s: %d to %q", bad, r.StatusCode, r.Header.Get("Location"))
		}
	}
	if err := a.leave(1); err != nil {
		t.Fatal(err)
	}
	if name, open := a.hostOf(mine); name == "" || open {
		t.Errorf("a closed room should still say who invited: %q %v", name, open)
	}
	last := 0
	for range 40 {
		last = ask(h, "/api/door/"+mine, "koda.example").StatusCode
	}
	if last != http.StatusTooManyRequests {
		t.Errorf("trying codes should end: %d", last)
	}
	if p := text(ask(h, "/c/"+mine, "koda.example")); strings.Contains(p, "Ren") || !strings.Contains(p, "data-join") {
		t.Error("after too many tries the page works, but names nobody")
	}
}

// A private room stays open while somebody waits in it, and closes after they are gone.
func TestPrivateRoomWaits(t *testing.T) {
	h := testSite(t, Config{})
	a := h.arena
	a.mu.Lock()
	r, _ := a.create("1v1", true, &seat{playerID: 1, name: "Ren"})
	r.touched = time.Now().Add(-time.Hour)
	a.mu.Unlock()
	a.sweep()
	if _, open := a.hostOf(r.code); !open {
		t.Error("the room closed although its host waits")
	}
	r.seats[0].asked = time.Now().Add(-time.Hour)
	a.sweep()
	if _, open := a.hostOf(r.code); open {
		t.Error("the room is open although nobody waits")
	}
}

func TestBorrowedKit(t *testing.T) {
	kit, lent := borrow([]game.MoveSlot{{ID: "strike", Rank: 1}, {ID: "fireball", Rank: 1}})
	if !lent || len(kit) != 5 {
		t.Errorf("borrowed %v", kit)
	}
	for _, id := range loan {
		if x := game.Techniques[id]; x.ID == "" || !x.Shop {
			t.Errorf("nobody can lend %s", id)
		}
	}
}
