package api

import (
	"errors"
	"net/http"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// pieceView is an owned piece the Workshop can do something with.
type pieceView struct {
	Step    int       `json:"step,omitempty"`
	Next    *costView `json:"next,omitempty"`    // what the next step of forging takes
	Salvage game.Bag  `json:"salvage,omitempty"` // what it leaves when it is taken apart
}

type costView struct {
	Ryo  int      `json:"ryo"`
	Mats game.Bag `json:"mats"`
}

type recipeView struct {
	game.Recipe
	LockReason string `json:"lockReason,omitempty"`
}

func bag(b game.Bag) game.Bag {
	if b == nil {
		return game.Bag{}
	}
	return b
}

// workshop is what the menu shows.
func workshop(at standing, items map[string]bool) map[string]any {
	pieces := map[string]pieceView{}
	for _, it := range game.Wardrobe {
		if !it.Free() && !items[it.ID] {
			continue
		}
		v := pieceView{Step: at.rec.Forged[it.ID], Salvage: it.Salvage(at.rec.Forged[it.ID])}
		forge := it.Kind == "weapon" || it.Kind == "back"
		if forge && v.Step < game.ForgeMost {
			ryo, mats := it.ForgeCost(v.Step + 1)
			v.Next = &costView{ryo, mats}
		}
		if forge || v.Salvage != nil {
			pieces[it.ID] = v
		}
	}
	recipes := []recipeView{}
	for _, r := range game.Recipes {
		it, _ := game.ItemByID(r.Item)
		recipes = append(recipes, recipeView{r, at.item(it)})
	}
	return map[string]any{"list": game.Materials, "have": bag(at.rec.Mats), "waits": bag(at.rec.Waits), "pieces": pieces, "recipes": recipes, "most": game.ForgeMost, "step": game.ForgeStep}
}

// work does one job and answers like a purchase.
func (s *Server) work(w http.ResponseWriter, r *http.Request, p *store.Player, fn func(it game.Item, p *store.Player, rec *game.Progress, items map[string]bool) (store.Job, error)) {
	it, ok := game.ItemByID(r.PathValue("id"))
	if !ok {
		writeErr(w, http.StatusNotFound, "no such piece")
		return
	}
	var refused error
	err := s.st.Workshop(r.Context(), p.ID, it.ID, func(p *store.Player, rec *game.Progress, items map[string]bool) (store.Job, error) {
		j, err := fn(it, p, rec, items)
		refused, j.Mats = err, bag(rec.Mats)
		return j, err
	})
	if refused != nil {
		writeErr(w, http.StatusConflict, refused.Error())
		return
	}
	if errors.Is(err, store.ErrNotFound) {
		writeErr(w, http.StatusConflict, game.ErrKeep.Error())
		return
	}
	s.bought(w, err)
}

func (s *Server) forge(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		To int `json:"to"` // the step the player saw
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	s.work(w, r, p, func(it game.Item, _ *store.Player, rec *game.Progress, items map[string]bool) (store.Job, error) {
		ryo, err := rec.Forge(it, items, body.To)
		return store.Job{Act: "forge", Step: body.To, Ryo: ryo}, err
	})
}

func (s *Server) craft(w http.ResponseWriter, r *http.Request, p *store.Player) {
	s.work(w, r, p, func(it game.Item, p *store.Player, rec *game.Progress, items map[string]bool) (store.Job, error) {
		ryo, err := rec.Craft(it, items, p.Level)
		return store.Job{Act: "craft", Ryo: ryo, Add: true}, err
	})
}

func (s *Server) dismantle(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Step int `json:"step"` // how far it was forged when the player agreed
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	s.work(w, r, p, func(it game.Item, p *store.Player, rec *game.Progress, items map[string]bool) (store.Job, error) {
		if rec.Forged[it.ID] != body.Step {
			return store.Job{}, errors.New("it has been forged since, look again")
		}
		_, err := rec.Dismantle(it, items, p.Look)
		return store.Job{Act: "dismantle", Step: body.Step, Drop: true}, err
	})
}
