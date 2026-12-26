package store

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

var (
	ErrSkinOwned = errors.New("you already have that character")
	ErrSkinLock  = errors.New("you don't have that character yet")
)

// Skins returns the ids of the characters a player owns.
func (s *Store) Skins(ctx context.Context, playerID int64) (map[string]bool, error) {
	rows, err := s.DB.QueryContext(ctx, `SELECT skin_id FROM player_skins WHERE player_id = $1`, playerID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := map[string]bool{game.DefaultSkin: true}
	for rows.Next() {
		var id string
		if err := rows.Scan(&id); err != nil {
			return nil, err
		}
		out[id] = true
	}
	return out, rows.Err()
}

// BuySkin purchases a character and switches to it.
func (s *Store) BuySkin(ctx context.Context, playerID int64, k game.Skin) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		if _, err := tx.ExecContext(ctx, `SELECT id FROM players WHERE id = $1 FOR UPDATE`, playerID); err != nil {
			return err
		}
		res, err := tx.ExecContext(ctx, `INSERT INTO player_skins (player_id, skin_id) VALUES ($1, $2) ON CONFLICT DO NOTHING`, playerID, k.ID)
		if err != nil {
			return err
		}
		if n, _ := res.RowsAffected(); n == 0 {
			return ErrSkinOwned
		}
		if err := spend(ctx, tx, playerID, k.Price, "buy character", k.ID); err != nil {
			return err
		}
		_, err = tx.ExecContext(ctx, `UPDATE players SET skin = $2 WHERE id = $1`, playerID, k.ID)
		return err
	})
}

// WearSkin switches to an owned character.
func (s *Store) WearSkin(ctx context.Context, playerID int64, id string) error {
	res, err := s.DB.ExecContext(ctx, `UPDATE players SET skin = $2 WHERE id = $1
		AND ($2 = $3 OR EXISTS (SELECT 1 FROM player_skins WHERE player_id = $1 AND skin_id = $2))`, playerID, id, game.DefaultSkin)
	if err != nil {
		return err
	}
	if n, _ := res.RowsAffected(); n == 0 {
		return ErrSkinLock
	}
	return nil
}

// DuelSeat is one participant of a finished duel. PlayerID is 0 for bots.
type DuelSeat struct {
	PlayerID int64  `json:"playerId,omitempty"`
	Name     string `json:"name"`
	Skin     string `json:"skin"`
	Side     string `json:"side"`

	Won    bool `json:"-"`
	Ryo    int  `json:"-"`
	XP     int  `json:"-"`
	Rating int  `json:"-"` // change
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
			if _, err := tx.ExecContext(ctx, `UPDATE players SET ryo = ryo + $2, xp = xp + $3, rating = GREATEST(0, rating + $4),
				duel_wins = duel_wins + $5, duel_losses = duel_losses + $6 WHERE id = $1`, p.PlayerID, p.Ryo, p.XP, p.Rating, won, lost); err != nil {
				return err
			}
			if p.Ryo > 0 {
				if _, err := tx.ExecContext(ctx, `INSERT INTO ledger (player_id, amount, reason, ref) VALUES ($1, $2, 'duel reward', $3)`, p.PlayerID, p.Ryo, mode); err != nil {
					return err
				}
			}
		}
		return nil
	})
}
