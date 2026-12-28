// Package api is the HTTP layer: routing, auth, and JSON handlers.
package api

import (
	"context"
	"encoding/json"
	"errors"
	"io/fs"
	"log/slog"
	"net/http"
	"strings"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/chain"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// Config controls server behaviour.
type Config struct {
	SecureCookies bool         // set the Secure flag on cookies (use behind HTTPS)
	TrustProxy    bool         // read client IPs from X-Forwarded-For
	NoGuests      bool         // only accounts with a name and a password may play
	Solo          bool         // one player on their own computer: no passwords, no waiting for other people
	Chain         *chain.Chain // takes payments from wallets, when there is one
	Payments      string       // who takes real money: "" for nobody yet, "test" to hand gems out without paying
}

// Server holds dependencies for the handlers.
type Server struct {
	st      Data
	cfg     Config
	log     *slog.Logger
	authLim *limiter
	linkLim *limiter // invitations and codes of rooms
	files   *files
	arena   *arena
	mux     *http.ServeMux
}

type ctxKey int

const playerKey ctxKey = 1

// New builds the router. static serves the web client.
func New(st Data, cfg Config, static fs.FS, log *slog.Logger) *Server {
	s := &Server{st: st, cfg: cfg, log: log, authLim: newLimiter(10, 10), linkLim: newLimiter(20, 30), files: newFiles(static), mux: http.NewServeMux()}
	s.arena = newArena(st.SettleDuel, log)
	if cfg.Solo {
		s.arena.fill = soloFill
	}
	m := s.mux

	m.HandleFunc("GET /api/health", func(w http.ResponseWriter, r *http.Request) {
		ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
		defer cancel()
		if err := st.Ping(ctx); err != nil {
			writeErr(w, http.StatusServiceUnavailable, "database unavailable")
			return
		}
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	m.HandleFunc("GET /api/door", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, http.StatusOK, map[string]bool{"guests": !cfg.NoGuests}) })
	m.HandleFunc("GET /api/door/{code}", s.roomDoor)
	m.HandleFunc("POST /api/auth/register", s.limited(s.register))
	m.HandleFunc("POST /api/auth/login", s.limited(s.login))
	m.HandleFunc("POST /api/auth/logout", s.logout)
	m.HandleFunc("POST /api/auth/guest", s.limited(s.guest))
	m.HandleFunc("POST /api/auth/keep", s.limited(s.auth(s.keep)))

	m.HandleFunc("GET /api/me", s.auth(s.me))
	m.HandleFunc("POST /api/shop/buy", s.auth(s.buy))
	m.HandleFunc("POST /api/orders", s.auth(s.order))
	m.HandleFunc("GET /api/orders/{id}", s.auth(s.orderState))
	m.HandleFunc("POST /api/orders/{id}/pay", s.auth(s.payTest))
	m.HandleFunc("POST /api/swap", s.auth(s.swap))
	m.HandleFunc("POST /api/member", s.auth(s.join))
	m.HandleFunc("POST /api/member/gift", s.auth(s.stipend))
	m.HandleFunc("PUT /api/sets/{n}", s.auth(s.keepSet))
	m.HandleFunc("POST /api/techniques/{id}/upgrade", s.auth(s.upgrade))
	m.HandleFunc("POST /api/techniques/{id}/form", s.auth(s.form))
	m.HandleFunc("PUT /api/techniques/{id}/form", s.auth(s.form))
	m.HandleFunc("POST /api/techniques/{id}/awaken", s.auth(s.awaken))
	m.HandleFunc("PUT /api/natures", s.auth(s.attune))
	m.HandleFunc("POST /api/exams/{id}", s.auth(s.sitExam))
	m.HandleFunc("POST /api/exams/{id}/answers", s.auth(s.answerExam))
	m.HandleFunc("PUT /api/loadout", s.auth(s.setLoadout))
	m.HandleFunc("POST /api/battles", s.auth(s.startBattle))
	m.HandleFunc("GET /api/battles/active", s.auth(s.activeBattle))
	m.HandleFunc("POST /api/battles/{id}/turn", s.auth(s.turn))
	m.HandleFunc("POST /api/battles/{id}/ally", s.auth(s.callAlly))
	m.HandleFunc("PUT /api/ally", s.auth(s.chooseAlly))
	m.HandleFunc("POST /api/friends", s.limited(s.auth(s.befriend)))
	m.HandleFunc("DELETE /api/friends/{name}", s.auth(s.unfriend))
	m.HandleFunc("POST /api/battles/{id}/forfeit", s.auth(s.forfeit))
	m.HandleFunc("POST /api/wardrobe/{id}/buy", s.auth(s.buyItem))
	m.HandleFunc("PUT /api/look", s.auth(s.setLook))
	m.HandleFunc("POST /api/workshop/{id}/forge", s.auth(s.forge))
	m.HandleFunc("POST /api/workshop/{id}/craft", s.auth(s.craft))
	m.HandleFunc("POST /api/workshop/{id}/dismantle", s.auth(s.dismantle))
	m.HandleFunc("PUT /api/paths", s.auth(s.train))
	m.HandleFunc("PUT /api/body", s.auth(s.shape))
	m.HandleFunc("PUT /api/pouch", s.auth(s.pack))
	m.HandleFunc("POST /api/claim", s.auth(s.claim))
	m.HandleFunc("POST /api/arena/enter", s.auth(s.arenaEnter))
	m.HandleFunc("POST /api/arena/start", s.auth(s.arenaStart))
	m.HandleFunc("POST /api/arena/switch", s.auth(s.arenaSwitch))
	m.HandleFunc("POST /api/arena/move", s.auth(s.arenaMove))
	m.HandleFunc("POST /api/arena/again", s.auth(s.arenaAgain))
	m.HandleFunc("POST /api/arena/back", s.auth(s.arenaBack))
	m.HandleFunc("POST /api/arena/leave", s.auth(s.arenaLeave))
	m.HandleFunc("GET /api/arena/news", s.auth(s.arenaNews))
	m.HandleFunc("GET /api/arena", s.auth(s.arenaCrowd))
	m.HandleFunc("GET /api/leaderboard", s.auth(s.leaderboard))
	m.HandleFunc("GET /api/season", s.ranked(s.season))
	m.HandleFunc("POST /api/season/claim", s.ranked(s.claimSeason))
	m.HandleFunc("GET /api/trial", s.ranked(s.trial))
	s.clanRoutes(m)
	m.HandleFunc("PUT /api/title", s.ranked(s.setTitle))
	m.HandleFunc("/api/", func(w http.ResponseWriter, r *http.Request) { writeErr(w, http.StatusNotFound, "no such endpoint") })

	if !cfg.Solo { // on the player's own computer nothing is worth keeping twice
		s.files.stamp()
	}
	m.HandleFunc("GET /{$}", s.home)
	m.HandleFunc("GET /index.html", s.home)
	m.HandleFunc("GET /c/{code}", s.invited)
	m.Handle("/", s.files)
	return s
}

// Close ends live connections so the HTTP server can shut down cleanly.
func (s *Server) Close() { s.arena.close() }

// secure sets the headers every answer carries.
func secure(w http.ResponseWriter) {
	w.Header().Set("X-Content-Type-Options", "nosniff")
	w.Header().Set("Referrer-Policy", "same-origin")
	w.Header().Set("X-Frame-Options", "DENY")
	// 'unsafe-eval' lets the strategy script tab run the player's own code in their own browser.
	w.Header().Set("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-eval'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data: blob:; connect-src 'self' blob:")
}

func secured(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { secure(w); next.ServeHTTP(w, r) })
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	secure(w)
	if strings.HasPrefix(r.URL.Path, "/api/") {
		w.Header().Set("Cache-Control", "no-store")
		// Every state-changing request must be JSON. Browsers can't send that
		// cross-site without a CORS preflight, which this server never grants.
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			if !strings.HasPrefix(r.Header.Get("Content-Type"), "application/json") {
				writeErr(w, http.StatusUnsupportedMediaType, "send JSON with Content-Type: application/json")
				return
			}
			r.Body = http.MaxBytesReader(w, r.Body, 64<<10)
		}
	}
	start := time.Now()
	rec := &statusRecorder{ResponseWriter: w, code: 200, packs: wantsPacked(r)}
	s.mux.ServeHTTP(rec, r)
	if strings.HasPrefix(r.URL.Path, "/api/") {
		s.log.Info("request", "method", r.Method, "path", r.URL.Path, "status", rec.code, "ms", time.Since(start).Milliseconds())
	}
}

type statusRecorder struct {
	http.ResponseWriter
	code  int
	packs bool // the browser reads compressed answers
}

func (r *statusRecorder) WriteHeader(code int) { r.code = code; r.ResponseWriter.WriteHeader(code) }

// Unwrap lets http.ResponseController reach the real connection.
func (r *statusRecorder) Unwrap() http.ResponseWriter { return r.ResponseWriter }

func (s *Server) auth(next func(http.ResponseWriter, *http.Request, *store.Player)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		c, err := r.Cookie(cookieName)
		if err != nil || c.Value == "" {
			if p := s.lastPlayer(w, r); p != nil {
				next(w, r, p)
				return
			}
			writeErr(w, http.StatusUnauthorized, "log in first")
			return
		}
		p, err := s.st.PlayerBySession(r.Context(), tokenHash(c.Value))
		if errors.Is(err, store.ErrNotFound) {
			if p := s.lastPlayer(w, r); p != nil {
				next(w, r, p)
				return
			}
			s.setSessionCookie(w, "", -1)
			writeErr(w, http.StatusUnauthorized, "your session expired, log in again")
			return
		}
		if err != nil {
			s.internal(w, err)
			return
		}
		if s.cfg.NoGuests && p.Guest && r.URL.Path != "/api/me" && r.URL.Path != "/api/auth/keep" {
			writeErr(w, http.StatusForbidden, "choose a name and a password first, then you can play on")
			return
		}
		s.arena.see(p.ID)
		next(w, r, p)
	}
}

// lastPlayer picks up whoever played last when the game runs on one player's own
// computer, so a cleared browser never costs them their fighter.
func (s *Server) lastPlayer(w http.ResponseWriter, r *http.Request) *store.Player {
	last, ok := s.st.(interface {
		LastPlayer(context.Context) (*store.Player, error)
	})
	if !s.cfg.Solo || !ok {
		return nil
	}
	p, err := last.LastPlayer(r.Context())
	if err != nil || s.openSession(w, r, p) != nil {
		return nil
	}
	return p
}

func (s *Server) limited(next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if !s.authLim.allow(clientIP(r, s.cfg.TrustProxy)) {
			w.Header().Set("Retry-After", "30")
			writeErr(w, http.StatusTooManyRequests, "too many attempts, wait a moment and try again")
			return
		}
		next(w, r)
	}
}

func readJSON(r *http.Request, dst any) error {
	dec := json.NewDecoder(r.Body)
	dec.DisallowUnknownFields()
	if err := dec.Decode(dst); err != nil {
		return errors.New("request body is not valid JSON for this endpoint")
	}
	return nil
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	b, err := json.Marshal(v)
	if err != nil {
		code, b = http.StatusInternalServerError, []byte(`{"error":"something went wrong on the server"}`)
	}
	b = pack(w, append(b, '\n'))
	w.WriteHeader(code)
	_, _ = w.Write(b)
}

func writeErr(w http.ResponseWriter, code int, msg string) {
	writeJSON(w, code, map[string]string{"error": msg})
}

func (s *Server) internal(w http.ResponseWriter, err error) {
	s.log.Error("internal error", "err", err)
	writeErr(w, http.StatusInternalServerError, "something went wrong on the server")
}
