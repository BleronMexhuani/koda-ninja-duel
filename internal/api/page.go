package api

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"hash/crc64"
	"html"
	"io"
	"io/fs"
	"net/http"
	"path"
	"regexp"
	"strings"
	"time"
)

// The page itself. It is the only file the server fills in: with the addresses
// of the files as they are now, so that browsers keep those for good, with what a
// link shows in a chat, and with the room an invitation leads to.

var (
	roomCode = regexp.MustCompile(`^[A-Za-z0-9]{5}$`)
	hostName = regexp.MustCompile(`^(?i)(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*(?::[0-9]{1,5})?$|^\[[0-9a-f:]+\](?::[0-9]{1,5})?$`)
	artDirs  = []string{"img", "models", "parts"}
)

const (
	forever = "public, max-age=31536000, immutable"
	always  = "no-cache"
)

// stamp works out the version of the client: one for the code, and one for each
// folder of art. The art is large, so that part runs in the background, and the
// page does without its versions until they are known.
func (f *files) stamp() {
	code := sha256.New()
	_ = fs.WalkDir(f.fs, ".", func(name string, d fs.DirEntry, err error) error {
		if err != nil {
			return nil
		}
		if d.IsDir() {
			for _, a := range artDirs {
				if name == a {
					return fs.SkipDir
				}
			}
			return nil
		}
		io.WriteString(code, name+"\n")
		pour(code, f.fs, name)
		return nil
	})
	f.mu.Lock()
	f.code = hex.EncodeToString(code.Sum(nil)[:6])
	f.mu.Unlock()
	go func() {
		table := crc64.MakeTable(crc64.ECMA)
		art := map[string]string{}
		for _, dir := range artDirs {
			h, some := crc64.New(table), false
			_ = fs.WalkDir(f.fs, dir, func(name string, d fs.DirEntry, err error) error {
				if err == nil && !d.IsDir() {
					some = true
					io.WriteString(h, name+"\n")
					pour(h, f.fs, name)
				}
				return nil
			})
			if some {
				art[dir] = hex.EncodeToString(h.Sum(nil))
			}
		}
		f.mu.Lock()
		f.art = art
		f.mu.Unlock()
	}()
}

func pour(w io.Writer, from fs.FS, name string) {
	if r, err := from.Open(name); err == nil {
		_, _ = io.Copy(struct{ io.Writer }{w}, struct{ io.Reader }{r}) // in small bites, never a whole file in memory
		_ = r.Close()
	}
}

// age says how long a browser may keep a file without asking. Only an address
// that names the version in force is good for ever.
func (f *files) age(name, code, art string) string {
	f.mu.Lock()
	defer f.mu.Unlock()
	dir, _, _ := strings.Cut(name, "/")
	if code != "" && code == f.code || art != "" && art == f.art[dir] {
		return forever
	}
	return always
}

// versions is what the page tells the client about the art.
func (f *files) versions() (code, art string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	var l []string
	for _, d := range artDirs {
		if v := f.art[d]; v != "" {
			l = append(l, d+":"+v)
		}
	}
	return f.code, strings.Join(l, " ")
}

// card is what a chat shows for a link.
type card struct{ title, text, path string }

var homeCard = card{"Koda: Path of the Storm", "Ninja duels in 3D, right in your browser. Learn techniques, dress your ninja, fight your friends.", "/"}

// site is the address the visitor used, or "" when it doesn't look like one. The
// name comes from the request, so nothing but a plain host is ever repeated.
func (s *Server) site(r *http.Request) string {
	if len(r.Host) > 255 || !hostName.MatchString(r.Host) {
		return ""
	}
	scheme := "http"
	if r.TLS != nil || s.cfg.SecureCookies || s.cfg.TrustProxy && r.Header.Get("X-Forwarded-Proto") == "https" {
		scheme = "https"
	}
	return scheme + "://" + r.Host
}

func (s *Server) page(w http.ResponseWriter, r *http.Request, c card, room string) {
	e := s.files.get("index.html")
	if e == nil {
		http.NotFound(w, r)
		return
	}
	code, art := s.files.versions()
	swap := []string{}
	if code != "" {
		swap = append(swap, `href="styles.css"`, `href="v/`+code+`/styles.css"`, `src="door.js"`, `src="v/`+code+`/door.js"`)
	}
	var head strings.Builder
	meta := func(kind, name, text string) {
		head.WriteString(`<meta ` + kind + `="` + name + `" content="` + html.EscapeString(text) + "\">\n")
	}
	if art != "" {
		meta("name", "koda-art", art)
		if _, v, ok := strings.Cut(art, "img:"); ok {
			v, _, _ = strings.Cut(v, " ")
			swap = append(swap, "img/door-tall.webp", "img/door-tall.webp?v="+v, "img/door-wide.webp", "img/door-wide.webp?v="+v)
		}
	}
	site := s.site(r)
	meta("name", "description", c.text)
	meta("property", "og:type", "website")
	meta("property", "og:site_name", "Koda")
	meta("property", "og:title", c.title)
	meta("property", "og:description", c.text)
	meta("name", "twitter:card", "summary_large_image")
	meta("name", "twitter:title", c.title)
	meta("name", "twitter:description", c.text)
	if site != "" {
		pic := site + "/img/share.jpg"
		meta("property", "og:url", site+c.path)
		meta("property", "og:image", pic)
		meta("property", "og:image:width", "1200")
		meta("property", "og:image:height", "630")
		meta("property", "og:image:alt", "Two ninja face each other in the arena of Koda")
		meta("name", "twitter:image", pic)
	}
	swap = append(swap, "<!--card-->", head.String())
	body := `<body data-view="boot"`
	if _, err := r.Cookie(cookieName); err != nil && !s.cfg.Solo && !r.URL.Query().Has("solo") && !r.URL.Query().Has("app") {
		body = `<body data-view="auth"` // nobody is logged in: the form is there with the first paint
	}
	if s.cfg.NoGuests {
		body += ` data-guests="closed"`
	}
	if room != "" {
		body += ` data-join="` + html.EscapeString(room) + `"`
		swap = append(swap, "<head>", "<head>\n<base href=\"/\">") // the page lives one folder deeper here
	}
	swap = append(swap, `<body data-view="boot"`, body)
	page := []byte(strings.NewReplacer(swap...).Replace(string(e.body)))
	sum := sha256.Sum256(page)
	h := w.Header()
	h.Set("Content-Type", e.kind)
	h.Set("Cache-Control", "private, no-cache") // it differs from visitor to visitor and repeats the host
	h.Set("ETag", `"`+hex.EncodeToString(sum[:10])+`"`)
	http.ServeContent(w, r, "", time.Time{}, bytes.NewReader(page))
}

func (s *Server) home(w http.ResponseWriter, r *http.Request) { s.page(w, r, homeCard, "") }

// invited opens the game with an invitation. Whoever made the room is named, and
// nothing else about them. A visitor who asks for too many rooms gets a page that
// says nothing about any of them, so codes can't be tried out here.
func (s *Server) invited(w http.ResponseWriter, r *http.Request) {
	code := strings.ToUpper(r.PathValue("code"))
	if !roomCode.MatchString(code) {
		http.Redirect(w, r, "/", http.StatusFound)
		return
	}
	c := card{"You are challenged to a duel in Koda", "Create your ninja and fight, right in your browser.", "/c/" + code}
	if s.linkLim.allow(clientIP(r, s.cfg.TrustProxy)) {
		if name, open := s.arena.hostOf(code); name != "" {
			c.title = name + " challenges you to a duel"
			if !open {
				c.text = "This room has closed, but the arena is always open. Create your ninja and fight, right in your browser."
			}
		}
	}
	s.page(w, r, c, code)
}

// room says who waits behind an invitation, for the page that asks to log in.
func (s *Server) roomDoor(w http.ResponseWriter, r *http.Request) {
	code := strings.ToUpper(r.PathValue("code"))
	if !roomCode.MatchString(code) {
		writeErr(w, http.StatusNotFound, errNoRoom.Error())
		return
	}
	if !s.linkLim.allow(clientIP(r, s.cfg.TrustProxy)) {
		w.Header().Set("Retry-After", "30")
		writeErr(w, http.StatusTooManyRequests, "too many attempts, wait a moment and try again")
		return
	}
	name, open := s.arena.hostOf(code)
	writeJSON(w, http.StatusOK, map[string]any{"host": name, "open": open})
}

// versioned splits "v/<version>/<file>" into its parts.
func versioned(name string) (code, file string) {
	rest, ok := strings.CutPrefix(name, "v/")
	if !ok {
		return "", name
	}
	code, file, ok = strings.Cut(rest, "/")
	if !ok || code == "" || file == "" || path.Clean(file) != file {
		return "", name
	}
	return code, file
}
