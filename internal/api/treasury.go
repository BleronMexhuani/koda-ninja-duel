package api

import (
	"errors"
	"net/http"
	"slices"
	"strconv"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// testPay is the payment company that takes no money. It is for trying the shop out.
const testPay = "test"

// orders is the order book, when this server may sell gems.
func (s *Server) orders() (Orders, bool) {
	o, ok := s.st.(Orders)
	return o, ok && s.cfg.Payments != "" && !s.cfg.Solo
}

// treasury is everything the shop shows.
func (s *Server) treasury(p *store.Player, rec *game.Progress) map[string]any {
	pay := ""
	if _, ok := s.orders(); ok {
		pay = s.cfg.Payments
	}
	return map[string]any{
		"pay": pay, "crypto": s.cryptoInfo(), "currency": game.Currency, "packs": game.Packs, "swaps": game.Swaps, "plans": game.Plans, "perks": game.Perks,
		"gift": map[string]any{"taken": rec.Paidout, "purse": game.Stipend}, "welcome": game.WelcomeGems,
		"sets": rec.Sets, "setLimit": game.SetLimit(p.Member), "setMost": game.SetsMember,
	}
}

func (s *Server) order(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Pack string `json:"pack"`
		Coin string `json:"coin"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	pack, ok := game.PackByID(body.Pack)
	if !ok {
		writeErr(w, http.StatusNotFound, "no such pack")
		return
	}
	book, open := s.orders()
	if !open && body.Coin == "" {
		writeErr(w, http.StatusConflict, "gems can't be bought yet")
		return
	}
	if p.Guest { // a guest who clears the browser would lose what they paid for
		writeErr(w, http.StatusForbidden, "save your fighter first, so your gems can't get lost")
		return
	}
	if body.Coin != "" {
		s.orderCrypto(w, r, p, pack, body.Coin)
		return
	}
	o, err := book.NewOrder(r.Context(), p.ID, pack, s.cfg.Payments)
	if err != nil {
		s.internal(w, err)
		return
	}
	writeJSON(w, http.StatusCreated, map[string]any{"order": o, "pay": s.cfg.Payments})
}

// payTest finishes an order without money. It exists only while the server runs with test payments.
func (s *Server) payTest(w http.ResponseWriter, r *http.Request, p *store.Player) {
	book, open := s.orders()
	id := r.PathValue("id")
	if !open || s.cfg.Payments != testPay || !uuidRe.MatchString(id) {
		writeErr(w, http.StatusNotFound, "no such order")
		return
	}
	o, first, err := book.PayOrder(r.Context(), id, testPay, "test-"+id)
	switch {
	case errors.Is(err, store.ErrNotFound):
		writeErr(w, http.StatusNotFound, "no such order")
	case err != nil:
		s.internal(w, err)
	default:
		if first {
			s.log.Info("test order paid", "order", o.ID, "pack", o.Pack, "gems", o.Gems)
		}
		writeJSON(w, http.StatusOK, map[string]any{"order": o})
	}
}

// pick reads which offer a player chose.
func pick[T any](w http.ResponseWriter, r *http.Request, find func(string) (T, bool)) (T, bool) {
	var body struct {
		ID string `json:"id"`
	}
	if err := readJSON(r, &body); err != nil {
		var none T
		writeErr(w, http.StatusBadRequest, err.Error())
		return none, false
	}
	x, ok := find(body.ID)
	if !ok {
		writeErr(w, http.StatusNotFound, "that is not for sale")
	}
	return x, ok
}

func (s *Server) swap(w http.ResponseWriter, r *http.Request, p *store.Player) {
	if x, ok := pick(w, r, game.SwapByID); ok {
		s.bought(w, s.st.Swap(r.Context(), p.ID, x))
	}
}

func (s *Server) join(w http.ResponseWriter, r *http.Request, p *store.Player) {
	x, ok := pick(w, r, game.PlanByID)
	if !ok {
		return
	}
	until, err := s.st.Join(r.Context(), p.ID, x)
	if err != nil {
		s.bought(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"until": until})
}

func (s *Server) stipend(w http.ResponseWriter, r *http.Request, p *store.Player) {
	got, err := s.st.Stipend(r.Context(), p.ID)
	switch {
	case errors.Is(err, store.ErrNotMember):
		writeErr(w, http.StatusForbidden, err.Error())
	case errors.Is(err, game.ErrNothing):
		writeErr(w, http.StatusConflict, err.Error())
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, got)
	}
}

// keepSet stores a loadout under a number, so it can be put on again later.
func (s *Server) keepSet(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Slots []string `json:"slots"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	body.Slots = slices.DeleteFunc(body.Slots, func(id string) bool { return id == game.Strike })
	n, err := strconv.Atoi(r.PathValue("n"))
	if err != nil || len(body.Slots) == 0 || len(body.Slots) > game.MaxSlots {
		writeErr(w, http.StatusBadRequest, "that is not a loadout")
		return
	}
	owned, err := s.st.Techniques(r.Context(), p.ID)
	if err != nil {
		s.internal(w, err)
		return
	}
	for i, id := range body.Slots {
		if _, ok := owned[id]; !ok || slices.Contains(body.Slots[:i], id) {
			writeErr(w, http.StatusBadRequest, "that is not a loadout")
			return
		}
	}
	switch err := s.st.Keep(r.Context(), p, n, body.Slots); {
	case errors.Is(err, game.ErrSets):
		writeErr(w, http.StatusForbidden, err.Error())
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
	}
}
