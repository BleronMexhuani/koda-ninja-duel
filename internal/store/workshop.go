package store

import (
	"context"
	"database/sql"
	"encoding/json"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// Job is what was done in the Workshop.
type Job struct {
	Act       string // "forge", "craft" or "dismantle"
	Step      int    // of forging
	Ryo       int
	Mats      game.Bag // the bag after it
	Add, Drop bool     // the piece itself
}

// Work changes a player's materials, purse and pieces in one go, or not at all. fn
// sees the player as they are now and may change the record it is given.
type Work func(p *Player, rec *game.Progress, items map[string]bool) (Job, error)

// Workshop does one job on one piece.
func (s *Store) Workshop(ctx context.Context, playerID int64, item string, fn Work) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		rec, err := lockRecord(ctx, tx, playerID)
		if err != nil {
			return err
		}
		p, err := scanPlayer(tx.QueryRowContext(ctx, `SELECT `+playerCols+` FROM players WHERE id = $1`, playerID))
		if err != nil {
			return err
		}
		items, err := pieces(ctx, tx, playerID)
		if err != nil {
			return err
		}
		j, err := fn(p, rec, items)
		if err != nil {
			return err
		}
		if j.Ryo > 0 {
			if err := spend(ctx, tx, playerID, game.Purse{Ryo: j.Ryo}, j.Act, item); err != nil {
				return err
			}
		}
		if j.Add {
			res, err := tx.ExecContext(ctx, `INSERT INTO player_items (player_id, item_id) VALUES ($1, $2) ON CONFLICT DO NOTHING`, playerID, item)
			if err != nil {
				return err
			}
			if n, _ := res.RowsAffected(); n == 0 {
				return ErrOwned
			}
		}
		if j.Drop {
			res, err := tx.ExecContext(ctx, `DELETE FROM player_items WHERE player_id = $1 AND item_id = $2`, playerID, item)
			if err != nil {
				return err
			}
			if n, _ := res.RowsAffected(); n == 0 {
				return ErrNotFound
			}
		}
		mats, err := json.Marshal(j.Mats)
		if err != nil {
			return err
		}
		if _, err := tx.ExecContext(ctx, `INSERT INTO workshop_log (player_id, act, item_id, step, ryo, mats) VALUES ($1, $2, $3, $4, $5, $6)`, playerID, j.Act, item, j.Step, j.Ryo, mats); err != nil {
			return err
		}
		return saveRecord(ctx, tx, playerID, rec)
	})
}

func pieces(ctx context.Context, tx *sql.Tx, playerID int64) (map[string]bool, error) {
	rows, err := tx.QueryContext(ctx, `SELECT item_id FROM player_items WHERE player_id = $1`, playerID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := map[string]bool{}
	for rows.Next() {
		var id string
		if err := rows.Scan(&id); err != nil {
			return nil, err
		}
		out[id] = true
	}
	return out, rows.Err()
}

// Workshop does the same on one computer.
func (s *Save) Workshop(_ context.Context, playerID int64, item string, fn Work) error {
	return s.with(playerID, func(p *savePlayer) error {
		if p.Items == nil {
			p.Items = map[string]bool{}
		}
		j, err := fn(p.view(playerID), p.record(), p.Items)
		if err != nil {
			return err
		}
		if err := p.spend(game.Purse{Ryo: j.Ryo}); err != nil {
			return err
		}
		if j.Add && p.Items[item] {
			return ErrOwned
		}
		if j.Drop && !p.Items[item] {
			return ErrNotFound
		}
		if j.Add {
			p.Items[item] = true
		}
		if j.Drop {
			delete(p.Items, item)
		}
		return nil
	})
}
