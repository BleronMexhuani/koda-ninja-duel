package api

import (
	"net/http"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// trial shows the fight of the week, what is lent for it, and how others did.
func (s *Server) trial(w http.ResponseWriter, r *http.Request, p *store.Player, x Seasons) {
	v, err := x.Trial(r.Context(), p.ID)
	if err != nil {
		s.internal(w, err)
		return
	}
	id := game.TrialID(v.Week)
	m, _ := game.MissionByID(id)
	foe, _ := m.Foe()
	kit := game.TrialOf(v.Week).Lend(game.Hero{})
	b, err := game.NewBattle(m, kit, newRNG()) // the numbers the fight will show
	if err != nil {
		s.internal(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"id": id, "trial": game.TrialOf(v.Week), "foe": foe, "end": game.TrialEnd(v.Week), "now": game.Clock().UTC(), "ladder": v, "steps": game.TrialSteps, "most": game.TrialMost,
		"level": kit.Level, "health": b.S.P.MaxHP, "form": kit.Moves[0].Rank, "weapon": kit.Look.Weapon, "pet": kit.Look.Pet, "locked": p.Level < game.TrialDoor, "door": game.TrialDoor, "guest": p.Guest,
	})
}
