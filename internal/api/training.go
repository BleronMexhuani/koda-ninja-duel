package api

import (
	"errors"
	"net/http"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// ---------- natures ----------

func (s *Server) natures(rec *game.Progress) map[string]any {
	chosen := rec.Natures
	if chosen == nil {
		chosen = []string{}
	}
	return map[string]any{"chosen": chosen, "limit": rec.NatureLimit(), "change": game.NatureChange, "first": game.FirstOf, "bonds": game.Bonds()}
}

// errTry ends a deal that was only meant to show what would happen.
var errTry = errors.New("only a try")

// refusal is an error that is the player's to read, not a fault of the server.
type refusal struct{ error }

func refuse(err error) error {
	if err == nil {
		return nil
	}
	return refusal{err}
}

// dealt answers a deal. It reports whether the deal went through.
func (s *Server) dealt(w http.ResponseWriter, err error) bool {
	var no refusal
	switch {
	case errors.As(err, &no):
		writeErr(w, http.StatusConflict, no.Error())
	case err != nil:
		s.bought(w, err)
	}
	return err == nil
}

// attune chooses a player's natures. With try it only says what the choice would change.
func (s *Server) attune(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Natures []string `json:"natures"`
		Try     bool     `json:"try"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	var a game.Attunement
	err := s.st.Deal(r.Context(), p.ID, "natures", "", func(_ *store.Player, rec *game.Progress, owned map[string]store.Owned) (store.Change, error) {
		ranks := map[string]int{}
		for id, o := range owned {
			ranks[id] = o.Rank
		}
		var err error
		if a, err = rec.Attune(body.Natures, ranks); err != nil {
			return store.Change{}, refuse(err)
		}
		if body.Try {
			return store.Change{}, errTry
		}
		return store.Change{Pay: a.Pay, Get: a.Back, Drop: a.Drop, Add: a.Add}, nil
	})
	if errors.Is(err, errTry) {
		err = nil
	}
	if s.dealt(w, err) {
		writeJSON(w, http.StatusOK, map[string]any{"pay": a.Pay, "back": a.Back, "drop": a.Drop, "add": a.Add})
	}
}

// ---------- forms ----------

// form teaches a form of a technique (POST), or changes the one in use (PUT).
func (s *Server) form(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Form string `json:"form"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	t, ok := game.Techniques[r.PathValue("id")]
	if !ok || !t.Shop {
		writeErr(w, http.StatusNotFound, "no such technique")
		return
	}
	learn := r.Method == http.MethodPost
	err := s.st.Deal(r.Context(), p.ID, "learn form", t.ID+":"+body.Form, func(_ *store.Player, rec *game.Progress, owned map[string]store.Owned) (store.Change, error) {
		o, ok := owned[t.ID]
		if !ok {
			return store.Change{}, refuse(errors.New("you don't own that technique"))
		}
		if !learn {
			return store.Change{}, refuse(rec.UseForm(t.ID, body.Form))
		}
		return store.Change{Pay: game.Purse{Ryo: game.FormCost(t)}}, refuse(rec.LearnForm(t.ID, body.Form, o.Rank))
	})
	if s.dealt(w, err) {
		writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
	}
}

// awaken lets one of the few techniques that can grow do so, for tokens.
func (s *Server) awaken(w http.ResponseWriter, r *http.Request, p *store.Player) {
	a, ok := game.AwakeningOf(r.PathValue("id"))
	if !ok {
		writeErr(w, http.StatusNotFound, game.ErrAwaken.Error())
		return
	}
	at, err := s.standing(r.Context(), p)
	if err != nil {
		s.internal(w, err)
		return
	}
	if reason := at.lock(a.ReqLevel, "", ""); reason != "" {
		writeErr(w, http.StatusForbidden, "locked: "+reason)
		return
	}
	err = s.st.Deal(r.Context(), p.ID, "awaken", a.Of, func(_ *store.Player, rec *game.Progress, owned map[string]store.Owned) (store.Change, error) {
		o, ok := owned[a.Of]
		if !ok {
			return store.Change{}, refuse(errors.New("you don't own that technique"))
		}
		return store.Change{Pay: game.Purse{Tokens: a.Tokens}}, refuse(rec.Awaken(a.Of, o.Rank))
	})
	if s.dealt(w, err) {
		writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
	}
}

// ---------- exams ----------

type examView struct {
	game.Exam
	Passed     bool            `json:"passed"`
	LockReason string          `json:"lockReason,omitempty"`
	Stage      int             `json:"stage"` // -1 while nobody is sitting it
	HP         int             `json:"hp,omitempty"`
	Questions  []game.Question `json:"questions,omitempty"`
}

func (s *Server) exams(at standing) []examView {
	var out []examView
	for _, e := range game.Exams {
		v := examView{Exam: e, Passed: at.rec.Grade() >= e.Grade, Stage: -1, LockReason: at.lock(e.ReqLevel, "", e.After)}
		if x := at.rec.Exam; x != nil && x.ID == e.ID {
			v.Stage, v.HP = x.Stage, x.HP
			if x.Stage == 0 {
				v.Questions = e.Questions(x.Seed)
			}
		}
		out = append(out, v)
	}
	return out
}

func (s *Server) sitExam(w http.ResponseWriter, r *http.Request, p *store.Player) {
	e, ok := game.ExamByID(r.PathValue("id"))
	if !ok {
		writeErr(w, http.StatusNotFound, "no such exam")
		return
	}
	at, err := s.standing(r.Context(), p)
	if err != nil {
		s.internal(w, err)
		return
	}
	if reason := at.lock(e.ReqLevel, "", e.After); reason != "" {
		writeErr(w, http.StatusForbidden, "locked: "+reason)
		return
	}
	stage, questions := 0, []game.Question{}
	err = s.st.Deal(r.Context(), p.ID, "exam", e.ID, func(_ *store.Player, rec *game.Progress, _ map[string]store.Owned) (store.Change, error) {
		if err := rec.SitExam(e.ID, newRNG().Uint32()); err != nil {
			return store.Change{}, refuse(err)
		}
		if stage = rec.Exam.Stage; stage == 0 {
			questions = e.Questions(rec.Exam.Seed)
		}
		return store.Change{}, nil
	})
	if s.dealt(w, err) {
		writeJSON(w, http.StatusOK, map[string]any{"stage": stage, "questions": questions, "need": e.Need})
	}
}

func (s *Server) answerExam(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Answers []int `json:"answers"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	var right []int
	var passed bool
	err := s.st.Deal(r.Context(), p.ID, "exam", r.PathValue("id"), func(_ *store.Player, rec *game.Progress, _ map[string]store.Owned) (_ store.Change, err error) {
		if rec.Exam == nil || rec.Exam.ID != r.PathValue("id") {
			return store.Change{}, refuse(game.ErrExamDoor)
		}
		right, passed, err = rec.Answer(body.Answers)
		return store.Change{}, refuse(err)
	})
	if s.dealt(w, err) {
		writeJSON(w, http.StatusOK, map[string]any{"right": right, "passed": passed})
	}
}
