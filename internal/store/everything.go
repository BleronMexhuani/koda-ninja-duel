package store

import (
	"context"
	"database/sql"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// Everything gives one account all there is in the game, and fills its purse up
// to the amounts in want. What the account already has stays.
func (s *Store) Everything(ctx context.Context, playerID int64, want game.Purse) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		rec, err := lockRecord(ctx, tx, playerID)
		if err != nil {
			return err
		}
		rec.Everything()
		if err := saveRecord(ctx, tx, playerID, rec); err != nil {
			return err
		}
		for _, t := range game.ShopTechniques() {
			if err := teach(ctx, tx, playerID, t.ID); err != nil {
				return err
			}
		}
		if _, err := tx.ExecContext(ctx, `UPDATE player_techniques SET rank = $2 WHERE player_id = $1`, playerID, game.MaxRank); err != nil {
			return err
		}
		for _, it := range game.Wardrobe {
			if _, err := tx.ExecContext(ctx, `INSERT INTO player_items (player_id, item_id) VALUES ($1, $2) ON CONFLICT DO NOTHING`, playerID, it.ID); err != nil {
				return err
			}
		}
		for _, m := range game.Missions {
			if _, err := tx.ExecContext(ctx, `INSERT INTO mission_progress (player_id, mission_id, clears, first_cleared_at) VALUES ($1, $2, 1, now()) ON CONFLICT DO NOTHING`, playerID, m.ID); err != nil {
				return err
			}
		}
		if _, err := tx.ExecContext(ctx, `UPDATE players SET xp = GREATEST(xp, $2), member_until = GREATEST(member_until, $3) WHERE id = $1`,
			playerID, game.XPForLevel(game.TopLevel()), time.Now().AddDate(10, 0, 0)); err != nil {
			return err
		}
		var has game.Purse
		if err := tx.QueryRowContext(ctx, `SELECT ryo, tokens, gems FROM players WHERE id = $1`, playerID).Scan(&has.Ryo, &has.Tokens, &has.Gems); err != nil {
			return err
		}
		return earn(ctx, tx, playerID, game.Purse{Ryo: max(0, want.Ryo-has.Ryo), Tokens: max(0, want.Tokens-has.Tokens), Gems: max(0, want.Gems-has.Gems)}, "owner's test fighter", "")
	})
}
