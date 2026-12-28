package api

import (
	"context"
	"errors"
	"net/http"
	"strconv"
	"strings"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// Clans is where clans are kept. Like the seasons, they need other people.
type Clans interface {
	ClanOf(ctx context.Context, playerID int64) (*store.ClanView, error)
	ClanWeek(ctx context.Context, playerID int64) (store.ClanWeek, error)
	Clans(ctx context.Context, playerID int64, find string) ([]store.ClanCard, error)
	FoundClan(ctx context.Context, playerID int64, name string, crest game.Crest) error
	JoinClan(ctx context.Context, playerID int64, code string) error
	AskClan(ctx context.Context, playerID, clan int64, ask bool) error
	AnswerClan(ctx context.Context, playerID int64, name string, yes bool) error
	LeaveClan(ctx context.Context, playerID int64) error
	KickMate(ctx context.Context, playerID int64, name string) error
	SetRole(ctx context.Context, playerID int64, name string, to int) error
	SetCrest(ctx context.Context, playerID int64, crest game.Crest) error
	NewClanCode(ctx context.Context, playerID int64) error
	ClaimClan(ctx context.Context, playerID int64) (game.Purse, error)
	StartClanFight(ctx context.Context, playerID int64, build func(p *game.Progress, stage, hp int) (*game.State, error)) (string, error)
}

var _ Clans = (*store.Store)(nil)

func (s *Server) clans() (Clans, bool) {
	x, ok := s.st.(Clans)
	return x, ok && !s.cfg.Solo
}

// clanErrors are what a player can be told, and how.
var clanErrors = map[error]int{
	game.ErrClanName: 400, game.ErrClanWord: 400, game.ErrClanCrest: 400, game.ErrClanTaken: 409, game.ErrInClan: 409, game.ErrNoClan: 409, game.ErrClanGone: 404, game.ErrClanFull: 409, game.ErrClanAsks: 409,
	game.ErrClanAsked: 409, game.ErrClanRole: 403, game.ErrNotMate: 404, game.ErrNoAsk: 404, game.ErrClanTries: 409, game.ErrOtherClan: 409, game.ErrOldBoss: 409, game.ErrClanNobody: 403, game.ErrNothing: 409, store.ErrNoFunds: 409,
}

// clanRefused answers with the reason if it is one a player can be told.
func clanRefused(w http.ResponseWriter, err error) bool {
	for e, code := range clanErrors {
		if errors.Is(err, e) {
			writeErr(w, code, e.Error())
			return true
		}
	}
	return false
}

// clan answers GET /api/clan: the player's own clan, the boss of the week, and
// clans to join for whoever has none.
func (s *Server) clan(w http.ResponseWriter, r *http.Request, p *store.Player) {
	x, ok := s.clans()
	if !ok {
		writeErr(w, http.StatusNotFound, "that needs other people, play online")
		return
	}
	ctx := r.Context()
	mine, err := x.ClanOf(ctx, p.ID)
	if err != nil {
		s.internal(w, err)
		return
	}
	did, err := x.ClanWeek(ctx, p.ID)
	if err != nil {
		s.internal(w, err)
		return
	}
	list, err := x.Clans(ctx, p.ID, strings.TrimSpace(r.URL.Query().Get("find")))
	if err != nil {
		s.internal(w, err)
		return
	}
	week := game.TrialWeek(game.Clock())
	stage := 1
	if mine != nil {
		stage = mine.Stage
	}
	bounties := []game.Purse{}
	for n := 1; n <= game.ClanBounties; n++ {
		bounties = append(bounties, game.ClanBounty(n))
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"mine": mine, "week": did, "clans": list, "boss": game.ClanBossOf(week), "id": game.ClanFightID(week), "end": game.ClanEnd(week), "now": game.Clock().UTC(), "stageHp": game.ClanStage(stage),
		"steps": game.ClanSteps, "bounties": bounties, "tries": game.ClanTries, "most": game.ClanMost, "price": game.ClanPrice, "door": game.ClanDoor, "locked": p.Level < game.ClanDoor, "guest": p.Guest,
	})
}

type clanBody struct {
	Name  string     `json:"name"`
	Crest game.Crest `json:"crest"`
	Code  string     `json:"code"`
	Clan  int64      `json:"clan"`
	Yes   bool       `json:"yes"`
	Role  *int       `json:"role"`
}

// clanDo reads the request, lets do change something and says how it went.
func (s *Server) clanDo(open bool, do func(ctx context.Context, x Clans, p *store.Player, b clanBody) error) http.HandlerFunc {
	return s.auth(func(w http.ResponseWriter, r *http.Request, p *store.Player) {
		x, ok := s.clans()
		if !ok {
			writeErr(w, http.StatusNotFound, "that needs other people, play online")
			return
		}
		var b clanBody
		if err := readJSON(r, &b); err != nil {
			writeErr(w, http.StatusBadRequest, err.Error())
			return
		}
		if open && p.Guest { // a guest may be gone tomorrow, and nobody could tell them apart
			writeErr(w, http.StatusForbidden, game.ErrClanNobody.Error())
			return
		}
		if open && p.Level < game.ClanDoor {
			writeErr(w, http.StatusForbidden, "clans open at level "+strconv.Itoa(game.ClanDoor))
			return
		}
		switch err := do(r.Context(), x, p, b); {
		case err == nil:
			writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
		case !clanRefused(w, err):
			s.internal(w, err)
		}
	})
}

func (s *Server) clanRoutes(m *http.ServeMux) {
	m.HandleFunc("GET /api/clan", s.auth(s.clan))
	m.HandleFunc("POST /api/clan", s.clanDo(true, func(ctx context.Context, x Clans, p *store.Player, b clanBody) error {
		return x.FoundClan(ctx, p.ID, b.Name, b.Crest)
	}))
	m.HandleFunc("POST /api/clan/join", s.limited(s.clanDo(true, func(ctx context.Context, x Clans, p *store.Player, b clanBody) error {
		return x.JoinClan(ctx, p.ID, strings.ToUpper(strings.TrimSpace(b.Code)))
	})))
	m.HandleFunc("POST /api/clan/ask", s.clanDo(true, func(ctx context.Context, x Clans, p *store.Player, b clanBody) error {
		return x.AskClan(ctx, p.ID, b.Clan, b.Yes)
	}))
	m.HandleFunc("POST /api/clan/answer", s.clanDo(false, func(ctx context.Context, x Clans, p *store.Player, b clanBody) error {
		return x.AnswerClan(ctx, p.ID, b.Name, b.Yes)
	}))
	m.HandleFunc("POST /api/clan/leave", s.clanDo(false, func(ctx context.Context, x Clans, p *store.Player, _ clanBody) error { return x.LeaveClan(ctx, p.ID) }))
	m.HandleFunc("POST /api/clan/kick", s.clanDo(false, func(ctx context.Context, x Clans, p *store.Player, b clanBody) error {
		return x.KickMate(ctx, p.ID, b.Name)
	}))
	m.HandleFunc("POST /api/clan/role", s.clanDo(false, func(ctx context.Context, x Clans, p *store.Player, b clanBody) error {
		if b.Role == nil {
			return game.ErrClanRole
		}
		return x.SetRole(ctx, p.ID, b.Name, *b.Role)
	}))
	m.HandleFunc("POST /api/clan/crest", s.clanDo(false, func(ctx context.Context, x Clans, p *store.Player, b clanBody) error {
		return x.SetCrest(ctx, p.ID, b.Crest)
	}))
	m.HandleFunc("POST /api/clan/code", s.clanDo(false, func(ctx context.Context, x Clans, p *store.Player, _ clanBody) error { return x.NewClanCode(ctx, p.ID) }))
	m.HandleFunc("POST /api/clan/claim", s.claimClan())
}

func (s *Server) claimClan() http.HandlerFunc {
	return s.auth(func(w http.ResponseWriter, r *http.Request, p *store.Player) {
		x, ok := s.clans()
		if !ok {
			writeErr(w, http.StatusNotFound, "that needs other people, play online")
			return
		}
		got, err := x.ClaimClan(r.Context(), p.ID)
		if err == nil {
			writeJSON(w, http.StatusOK, got)
		} else if !clanRefused(w, err) {
			s.internal(w, err)
		}
	})
}
