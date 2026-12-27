package api

import (
	"context"
	"errors"
	"net/http"
	"strings"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

type allyView struct {
	game.Ally
	Friend bool `json:"friend,omitempty"`
	Member bool `json:"member,omitempty"`
	Grade  int  `json:"grade,omitempty"`
}

// allies are all who could stand by: the people of the story and the player's friends.
func (s *Server) allies(ctx context.Context, p *store.Player, at standing) ([]allyView, error) {
	var out []allyView
	for _, a := range game.StoryAllies(func(id string) bool { return at.clears[id].Clears > 0 }) {
		out = append(out, allyView{Ally: a})
	}
	friends, err := s.st.Friends(ctx, p.ID)
	if err != nil {
		return nil, err
	}
	for _, f := range friends {
		out = append(out, allyView{Ally: game.Ally{ID: game.FriendAlly + f.Username, Name: f.Username, Look: f.Look, Level: f.Level, Move: game.CallMove(f.Moves)}, Friend: true, Member: f.Member, Grade: f.Grade})
	}
	return out, nil
}

// standby is the ally a player has chosen, or Hana.
func standby(list []allyView, chosen string) *game.Ally {
	for i := range list {
		if list[i].ID == chosen && list[i].Need == "" {
			return &list[i].Ally
		}
	}
	return &list[0].Ally
}

func (s *Server) allyState(ctx context.Context, p *store.Player, at standing) (map[string]any, error) {
	list, err := s.allies(ctx, p, at)
	if err != nil {
		return nil, err
	}
	return map[string]any{"list": list, "chosen": standby(list, at.rec.Ally).ID, "left": max(0, game.CallsPerDay-at.rec.Calls), "perDay": game.CallsPerDay, "lent": at.rec.Lent, "pay": game.CallPay, "payMost": game.CallPayMost}, nil
}

func (s *Server) chooseAlly(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		ID string `json:"id"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	at, err := s.standing(r.Context(), p)
	if err != nil {
		s.internal(w, err)
		return
	}
	list, err := s.allies(r.Context(), p, at)
	if err != nil {
		s.internal(w, err)
		return
	}
	if standby(list, body.ID).ID != body.ID {
		writeErr(w, http.StatusConflict, "they don't come with you yet")
		return
	}
	if err := s.st.Standby(r.Context(), p.ID, body.ID); err != nil {
		s.internal(w, err)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}

func (s *Server) befriend(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Name string `json:"name"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	switch err := s.st.Befriend(r.Context(), p.ID, strings.TrimSpace(body.Name)); {
	case errors.Is(err, store.ErrNobody):
		writeErr(w, http.StatusNotFound, err.Error())
	case errors.Is(err, store.ErrSelf), errors.Is(err, store.ErrFriends), errors.Is(err, store.ErrAlready):
		writeErr(w, http.StatusConflict, err.Error())
	case err != nil:
		s.internal(w, err)
	default:
		w.WriteHeader(http.StatusNoContent)
	}
}

func (s *Server) unfriend(w http.ResponseWriter, r *http.Request, p *store.Player) {
	if err := s.st.Unfriend(r.Context(), p.ID, r.PathValue("name")); err != nil {
		s.internal(w, err)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}

// callAlly brings the ally into the fight. Whoever lent the fighter is paid.
func (s *Server) callAlly(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		At *int `json:"at"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	from := ""
	ok := s.advance(w, r, p, func(b *game.Battle, rec *game.Progress) error {
		if body.At != nil && *body.At != b.S.Moves {
			return errMoved
		}
		if err := b.CallAlly(); err != nil {
			return err
		}
		from = b.S.Ally.ID
		return rec.Call()
	})
	if name, friend := strings.CutPrefix(from, game.FriendAlly); ok && friend {
		if err := s.st.Thank(context.WithoutCancel(r.Context()), name, p.Username); err != nil {
			s.log.Error("thank an ally", "err", err)
		}
	}
}
