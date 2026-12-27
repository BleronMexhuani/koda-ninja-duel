package store

import (
	"context"
	"database/sql"
	"encoding/json"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// DuelSeat is one participant of a finished duel. PlayerID is 0 for bots.
type DuelSeat struct {
	PlayerID int64  `json:"playerId,omitempty"`
	Name     string `json:"name"`
	Side     string `json:"side"`

	Won    bool          `json:"-"`
	Ryo    int           `json:"-"`
	Tokens int           `json:"-"`
	XP     int           `json:"-"`
	Rating int           `json:"-"` // change
	Did    game.Counters `json:"-"` // what the player did, for goals
}

// SettleDuel records a finished duel and pays every player in one transaction.
func (s *Store) SettleDuel(ctx context.Context, mode, winner string, ranked bool, turns int, seats []DuelSeat) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		body, _ := json.Marshal(seats)
		if _, err := tx.ExecContext(ctx, `INSERT INTO duels (mode, ranked, winner, turns, fighters) VALUES ($1, $2, $3, $4, $5)`,
			mode, ranked, winner, turns, body); err != nil {
			return err
		}
		for _, p := range seats {
			if p.PlayerID == 0 {
				continue
			}
			won, lost := 0, 1
			if p.Won {
				won, lost = 1, 0
			}
			rec, err := lockRecord(ctx, tx, p.PlayerID)
			if err != nil {
				return err
			}
			rec.Count(p.Did)
			if err := saveRecord(ctx, tx, p.PlayerID, rec); err != nil {
				return err
			}
			if _, err := tx.ExecContext(ctx, `UPDATE players SET ryo = ryo + $2, xp = xp + $3, rating = GREATEST(0, rating + $4),
				duel_wins = duel_wins + $5, duel_losses = duel_losses + $6, tokens = tokens + $7 WHERE id = $1`, p.PlayerID, p.Ryo, p.XP, p.Rating, won, lost, p.Tokens); err != nil {
				return err
			}
			if err := book(ctx, tx, p.PlayerID, game.Purse{Ryo: p.Ryo, Tokens: p.Tokens}, "duel reward", mode); err != nil {
				return err
			}
		}
		return nil
	})
}
