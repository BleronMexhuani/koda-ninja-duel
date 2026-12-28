package api

import (
	"slices"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// Invitations: links to private rooms, what is left of them when the room has
// closed, and the techniques a newcomer borrows for a duel with a friend.

const (
	pastFor  = 48 * time.Hour // how long a link still says who sent it
	pastMost = 4000
	waitMost = 3 * time.Hour // a private room stays that long while its host has the page open
)

type pastRoom struct {
	host string
	at   time.Time
}

// remember keeps the name behind a private room that closes. The caller holds the lock.
func (a *arena) remember(r *room) {
	if name := r.hostName(); r.private && name != "" && len(a.past) < pastMost {
		a.past[r.code] = pastRoom{name, time.Now()}
	}
}

func (r *room) hostName() string {
	for _, s := range r.seats {
		if s != nil && s.playerID != 0 && s.playerID == r.host {
			return s.name
		}
	}
	return r.opener
}

// waitedFor tells whether somebody still sits in a private lobby with the page open.
func (r *room) waitedFor() bool {
	if !r.private || r.state != "lobby" || time.Since(r.touched) > waitMost {
		return false
	}
	return slices.ContainsFunc(r.seats, func(s *seat) bool {
		return s != nil && s.playerID != 0 && (s.bell != nil || time.Since(s.asked) < goneAfter)
	})
}

// hostOf names who invited with a code, and tells whether the room can still be
// joined. Public rooms are nobody's invitation, so nothing is said about them.
func (a *arena) hostOf(code string) (name string, open bool) {
	a.mu.Lock()
	defer a.mu.Unlock()
	if r := a.rooms[code]; r != nil && r.private {
		return r.hostName(), r.state == "lobby" && !r.full()
	}
	return a.past[code].host, false
}

// loan is what a newcomer borrows: one plain technique of four natures, so that
// a first duel is more than three moves long.
var loan = []string{"fireball", "windblade", "frostlance", "mountainfist"}

func borrow(kit []game.MoveSlot) ([]game.MoveSlot, bool) {
	kit = slices.Clone(kit)
	for _, id := range loan {
		if len(kit) < game.MaxSlots && !slices.ContainsFunc(kit, func(m game.MoveSlot) bool { return m.ID == id }) {
			kit = append(kit, game.MoveSlot{ID: id, Rank: 1})
		}
	}
	return kit, true
}
