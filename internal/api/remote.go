package api

import (
	"io/fs"
	"log/slog"
	"net/http"
	"net/http/httputil"
	"net/url"
	"strings"
)

// NewRemote serves the client from this computer and passes everything else on
// to a game server elsewhere, so the PC app has its art at hand and still plays
// against other people.
func NewRemote(server *url.URL, static fs.FS, log *slog.Logger) http.Handler {
	pass := &httputil.ReverseProxy{
		Rewrite: func(r *httputil.ProxyRequest) {
			r.SetURL(server)
			r.Out.Header.Del("Referer")
		},
		FlushInterval: -1, // live duels are a stream, every message goes out at once
		ModifyResponse: func(r *http.Response) error {
			// The page comes from 127.0.0.1 without TLS, where a cookie marked Secure may be dropped.
			for i, c := range r.Header.Values("Set-Cookie") {
				r.Header["Set-Cookie"][i] = strings.ReplaceAll(c, "; Secure", "")
			}
			return nil
		},
		ErrorHandler: func(w http.ResponseWriter, r *http.Request, err error) {
			if r.Context().Err() != nil {
				return // the player closed the window or left the duel
			}
			log.Warn("game server unreachable", "err", err)
			writeErr(w, http.StatusBadGateway, "the game server can't be reached, check your connection and try again")
		},
	}
	m := http.NewServeMux()
	m.Handle("/api/", pass)
	m.Handle("/", secured(newFiles(static)))
	return m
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
