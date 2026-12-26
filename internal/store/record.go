package store

import (
	"context"
	"database/sql"
	"encoding/json"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

func readRecord(body []byte) (*game.Progress, error) {
	p := &game.Progress{}
	if err := json.Unmarshal(body, p); err != nil {
		return nil, err
	}
	p.Roll(time.Now())
	return p, nil
}

// lockRecord reads a player's record and holds the row until the transaction ends.
func lockRecord(ctx context.Context, tx *sql.Tx, playerID int64) (*game.Progress, error) {
	var body []byte
	if err := tx.QueryRowContext(ctx, `SELECT progress FROM players WHERE id = $1 FOR UPDATE`, playerID).Scan(&body); err != nil {
		return nil, err
	}
	return readRecord(body)
}

func saveRecord(ctx context.Context, tx *sql.Tx, playerID int64, p *game.Progress) error {
	body, err := json.Marshal(p)
	if err != nil {
		return err
	}
	_, err = tx.ExecContext(ctx, `UPDATE players SET progress = $2 WHERE id = $1`, playerID, body)
	return err
}

// Record returns what a player has done so far.
func (s *Store) Record(ctx context.Context, playerID int64) (*game.Progress, error) {
	var body []byte
	if err := s.DB.QueryRowContext(ctx, `SELECT progress FROM players WHERE id = $1`, playerID).Scan(&body); err != nil {
		return nil, err
	}
	return readRecord(body)
}

// Claim pays out a gift, a daily task or an achievement.
func (s *Store) Claim(ctx context.Context, playerID int64, kind, id string) (ryo, tokens int, err error) {
	err = s.tx(ctx, func(tx *sql.Tx) error {
		p, err := lockRecord(ctx, tx, playerID)
		if err != nil {
			return err
		}
		if ryo, tokens, err = p.Claim(playerID, kind, id); err != nil {
			return err
		}
		if err := saveRecord(ctx, tx, playerID, p); err != nil {
			return err
		}
		if _, err := tx.ExecContext(ctx, `UPDATE players SET ryo = ryo + $2, tokens = tokens + $3 WHERE id = $1`, playerID, ryo, tokens); err != nil {
			return err
		}
		return book(ctx, tx, playerID, ryo, tokens, kind+" reward", id)
	})
	return ryo, tokens, err
}

// Train stores how a player splits their nature points.
func (s *Store) Train(ctx context.Context, p *Player, split map[string]int) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		rec, err := lockRecord(ctx, tx, p.ID)
		if err != nil {
			return err
		}
		if err := rec.Train(p.Level, split); err != nil {
			return err
		}
		return saveRecord(ctx, tx, p.ID, rec)
	})
}

// Items returns the wardrobe pieces a player has bought.
func (s *Store) Items(ctx context.Context, playerID int64) (map[string]bool, error) {
	rows, err := s.DB.QueryContext(ctx, `SELECT item_id FROM player_items WHERE player_id = $1`, playerID)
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

// BuyItem adds a wardrobe piece to a player's collection.
func (s *Store) BuyItem(ctx context.Context, playerID int64, it game.Item) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		res, err := tx.ExecContext(ctx, `INSERT INTO player_items (player_id, item_id) VALUES ($1, $2) ON CONFLICT DO NOTHING`, playerID, it.ID)
		if err != nil {
			return err
		}
		if n, _ := res.RowsAffected(); n == 0 {
			return ErrOwned
		}
		return spend(ctx, tx, playerID, it.Price, it.Tokens, "buy item", it.ID)
	})
}

// SetLook stores how a player appears. The caller has checked it.
func (s *Store) SetLook(ctx context.Context, playerID int64, l game.Look) error {
	body, err := json.Marshal(l)
	if err != nil {
		return err
	}
	_, err = s.DB.ExecContext(ctx, `UPDATE players SET look = $2 WHERE id = $1`, playerID, body)
	return err
}
