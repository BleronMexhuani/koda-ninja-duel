package api

import (
	"context"
	"errors"
	"net/http"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// Seasons is where the ranking of duels against real people is kept. The game on
// one computer has no other people, so it has none.
type Seasons interface {
	Season(ctx context.Context, playerID int64) (*store.SeasonView, error)
	SeasonWaiting(ctx context.Context, playerID int64) (bool, error)
	ClaimSeason(ctx context.Context, playerID int64, season int) (game.Purse, string, error)
	SetTitle(ctx context.Context, playerID int64, id string) error
	Trial(ctx context.Context, playerID int64) (*store.TrialView, error)
	TrialBest(ctx context.Context, playerID int64) (score, tries, paid int, err error)
}

var _ Seasons = (*store.Store)(nil)

func (s *Server) seasons() (Seasons, bool) {
	x, ok := s.st.(Seasons)
	return x, ok && !s.cfg.Solo
}

// ranked hands the ranking to a handler, or says that there is none here.
func (s *Server) ranked(next func(http.ResponseWriter, *http.Request, *store.Player, Seasons)) http.HandlerFunc {
	return s.auth(func(w http.ResponseWriter, r *http.Request, p *store.Player) {
		if x, ok := s.seasons(); ok {
			next(w, r, p, x)
			return
		}
		writeErr(w, http.StatusNotFound, "that needs other people, play online")
	})
}

// seasonBrief is what the village has to know about the season, or nil.
func (s *Server) seasonBrief(ctx context.Context, p *store.Player) (map[string]any, error) {
	x, ok := s.seasons()
	if !ok {
		return nil, nil
	}
	waiting, err := x.SeasonWaiting(ctx, p.ID)
	if err != nil {
		return nil, err
	}
	var clan map[string]any
	if c, ok := s.clans(); ok {
		did, err := c.ClanWeek(ctx, p.ID)
		if err != nil {
			return nil, err
		}
		clan = map[string]any{"waits": did.Stages, "tries": did.Tries, "place": game.ClanBossOf(game.TrialWeek(game.Clock())).Place}
	}
	score, tries, _, err := x.TrialBest(ctx, p.ID)
	week := game.TrialWeek(game.Clock())
	at := game.SeasonAt(game.Clock())
	return map[string]any{"no": at.No, "name": at.Name, "end": at.End, "rank": game.RankAt(p.Rating), "waiting": waiting, "ranks": game.Ranks, "clan": clan,
		"trial": map[string]any{"id": game.TrialID(week), "name": game.TrialOf(week).Name, "law": game.TrialOf(week).Law, "place": game.TrialOf(week).Place, "enemy": game.TrialOf(week).Enemy, "end": game.TrialEnd(week), "score": score, "tries": tries, "door": game.TrialDoor}}, err
}

func (s *Server) season(w http.ResponseWriter, r *http.Request, p *store.Player, x Seasons) {
	v, err := x.Season(r.Context(), p.ID)
	if err != nil {
		s.internal(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"ladder": v, "ranks": game.Ranks, "need": game.SeasonDuels, "rating": p.Rating, "rank": game.RankAt(p.Rating), "guest": p.Guest, "now": game.Clock().UTC()})
}

func (s *Server) claimSeason(w http.ResponseWriter, r *http.Request, p *store.Player, x Seasons) {
	var body struct {
		Season int `json:"season"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	got, title, err := x.ClaimSeason(r.Context(), p.ID, body.Season)
	switch {
	case errors.Is(err, game.ErrNothing):
		writeErr(w, http.StatusConflict, err.Error())
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, map[string]any{"ryo": got.Ryo, "tokens": got.Tokens, "gems": got.Gems, "title": title})
	}
}

func (s *Server) setTitle(w http.ResponseWriter, r *http.Request, p *store.Player, x Seasons) {
	var body struct {
		ID string `json:"id"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	switch err := x.SetTitle(r.Context(), p.ID, body.ID); {
	case errors.Is(err, game.ErrTitle):
		writeErr(w, http.StatusForbidden, err.Error())
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
	}
}
