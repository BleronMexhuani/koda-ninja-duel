package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"net/http/httputil"
	"net/netip"
	"net/url"
	"os"
	"regexp"
	"strings"
	"sync"
	"time"
)

// App is the game on one player's computer. Solo is the game that runs right
// here. Online play goes through /online/ to a shared server elsewhere, so the art
// always comes from this computer and only the duel itself travels.
type App struct {
	Solo   http.Handler
	Server string // address of a game server that came with the app, may be empty
	File   string // remembers the server a player was invited to
	Log    *slog.Logger

	mu     sync.Mutex
	at     *url.URL
	remote http.Handler
}

func (a *App) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	switch {
	case r.URL.Path == "/app/online" && r.Method == http.MethodGet:
		at, _ := a.current()
		writeJSON(w, http.StatusOK, map[string]string{"server": at})
	case r.URL.Path == "/app/online" && r.Method == http.MethodPost:
		a.connect(w, r)
	case strings.HasPrefix(r.URL.Path, "/online/api/"):
		_, remote := a.current()
		if remote == nil {
			writeErr(w, http.StatusBadGateway, errAway.Error())
			return
		}
		http.StripPrefix("/online", remote).ServeHTTP(w, r)
	default:
		a.Solo.ServeHTTP(w, r)
	}
}

var (
	errAway  = errors.New("the game server can't be reached, check your connection and try again")
	errLink  = errors.New("that is not an invite link, it should look like https://…/c/ABCDE")
	joinCode = regexp.MustCompile(`(?i)^(?:#?join=)?([a-z0-9]{5})$`)
)

// servers lists the addresses to try: the one from the last invite, then the one
// that came with the app.
func (a *App) servers() []string {
	var list []string
	if b, err := os.ReadFile(a.File); err == nil {
		list = append(list, strings.TrimSpace(string(b)))
	}
	return append(list, a.Server)
}

func (a *App) current() (string, http.Handler) {
	a.mu.Lock()
	defer a.mu.Unlock()
	if a.remote == nil { // the window was reloaded after a restart
		for _, s := range a.servers() {
			if u, _, err := parseInvite(s); err == nil && u != nil {
				a.at, a.remote = u, NewRemote(u, a.Log)
				break
			}
		}
	}
	if a.at == nil {
		return "", nil
	}
	return a.at.String(), a.remote
}

// connect finds a game server that answers: the one in the link a player pasted,
// or one that is known already. It says which page to open.
func (a *App) connect(w http.ResponseWriter, r *http.Request) {
	// JSON only, so other pages in a browser can't send this.
	if !strings.HasPrefix(r.Header.Get("Content-Type"), "application/json") {
		writeErr(w, http.StatusUnsupportedMediaType, "send JSON with Content-Type: application/json")
		return
	}
	var body struct {
		Link string `json:"link"`
	}
	r.Body = http.MaxBytesReader(w, r.Body, 4<<10)
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	given, code, err := parseInvite(body.Link)
	if err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	try := []*url.URL{given}
	if given == nil {
		try = nil
		for _, s := range a.servers() {
			if u, _, err := parseInvite(s); err == nil && u != nil {
				try = append(try, u)
			}
		}
	}
	for _, u := range try {
		if err := answers(r.Context(), u); err != nil {
			a.Log.Warn("game server", "err", err)
			continue
		}
		a.mu.Lock()
		a.at, a.remote = u, NewRemote(u, a.Log)
		a.mu.Unlock()
		if err := os.WriteFile(a.File, []byte(u.String()+"\n"), 0o600); err != nil {
			a.Log.Warn("remember server", "err", err)
		}
		page := "/?app"
		if code != "" {
			page += "#join=" + code
		}
		writeJSON(w, http.StatusOK, map[string]string{"open": page})
		return
	}
	writeErr(w, http.StatusBadGateway, errAway.Error())
}

// parseInvite reads an invite link, the bare address of a server, or only the
// code of a room. Without an address the server is nil.
func parseInvite(link string) (*url.URL, string, error) {
	link = strings.TrimSpace(link)
	if link == "" {
		return nil, "", nil
	}
	if m := joinCode.FindStringSubmatch(link); m != nil {
		return nil, strings.ToUpper(m[1]), nil
	}
	if !strings.Contains(link, "://") {
		link = "https://" + link
	}
	u, err := url.Parse(link)
	if err != nil || u.Host == "" || u.User != nil || !strings.ContainsAny(u.Host, ".:") {
		return nil, "", errLink
	}
	if u.Scheme != "https" && (u.Scheme != "http" || !nearby(u.Hostname())) {
		return nil, "", errLink // passwords don't travel the internet in the open
	}
	code := ""
	if m := joinCode.FindStringSubmatch(u.Fragment); m != nil && strings.Contains(u.Fragment, "=") {
		code = strings.ToUpper(m[1])
	} else if at, ok := strings.CutPrefix(u.Path, "/c/"); ok && roomCode.MatchString(at) {
		code = strings.ToUpper(at)
	}
	return &url.URL{Scheme: u.Scheme, Host: u.Host}, code, nil
}

// nearby is true for this computer and the home network.
func nearby(host string) bool {
	ip, err := netip.ParseAddr(host)
	return host == "localhost" || err == nil && (ip.IsLoopback() || ip.IsPrivate())
}

// answers checks that a game server is running at an address.
func answers(ctx context.Context, u *url.URL) error {
	ctx, cancel := context.WithTimeout(ctx, 8*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, u.String()+"/api/health", nil)
	if err != nil {
		return err
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	var health struct {
		Status string `json:"status"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(nil, res.Body, 4<<10)).Decode(&health); err != nil || res.StatusCode != 200 || health.Status != "ok" {
		return fmt.Errorf("%s is not a running game server (%d)", u.Host, res.StatusCode)
	}
	return nil
}

// The browser keeps one cookie for the game here and one for the game online,
// and each side only ever sees its own.
const onlineCookie = "kd_online"

// NewRemote passes API calls on to a game server elsewhere.
func NewRemote(server *url.URL, log *slog.Logger) http.Handler {
	return &httputil.ReverseProxy{
		Rewrite: func(r *httputil.ProxyRequest) {
			r.SetURL(server)
			for _, h := range []string{"Referer", "Origin", "Cookie"} {
				r.Out.Header.Del(h)
			}
			if c, err := r.In.Cookie(onlineCookie); err == nil {
				r.Out.AddCookie(&http.Cookie{Name: cookieName, Value: c.Value})
			}
		},
		ModifyResponse: func(r *http.Response) error {
			// The page comes from 127.0.0.1 without TLS, where a cookie marked Secure may be dropped.
			for i, c := range r.Header.Values("Set-Cookie") {
				if rest, ok := strings.CutPrefix(c, cookieName+"="); ok {
					c = onlineCookie + "=" + rest
				}
				r.Header["Set-Cookie"][i] = strings.ReplaceAll(c, "; Secure", "")
			}
			return nil
		},
		ErrorHandler: func(w http.ResponseWriter, r *http.Request, err error) {
			if r.Context().Err() != nil {
				return // the player closed the window or left the duel
			}
			log.Warn("game server unreachable", "err", err)
			writeErr(w, http.StatusBadGateway, errAway.Error())
		},
	}
}

// OnlyHost turns away pages on other addresses that point their name at this
// computer to reach the game running on it.
func OnlyHost(host string, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Host != host {
			http.Error(w, "not here", http.StatusForbidden)
			return
		}
		next.ServeHTTP(w, r)
	})
}
