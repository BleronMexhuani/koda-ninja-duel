package store

import (
	"context"
	"database/sql"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// Change is what a deal does to a player besides their record.
type Change struct {
	Pay, Get  game.Purse
	Drop, Add []string // techniques
}

// Deal changes a player's record, purse and techniques in one go, or not at all.
// fn sees the player as they are now and may change the record it is given.
func (s *Store) Deal(ctx context.Context, playerID int64, reason, ref string, fn func(p *Player, rec *game.Progress, owned map[string]Owned) (Change, error)) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		rec, err := lockRecord(ctx, tx, playerID)
		if err != nil {
			return err
		}
		p, err := scanPlayer(tx.QueryRowContext(ctx, `SELECT `+playerCols+` FROM players WHERE id = $1`, playerID))
		if err != nil {
			return err
		}
		owned, err := techniques(ctx, tx, playerID)
		if err != nil {
			return err
		}
		c, err := fn(p, rec, owned)
		if err != nil {
			return err
		}
		if c.Pay != (game.Purse{}) {
			if err := spend(ctx, tx, playerID, c.Pay, reason, ref); err != nil {
				return err
			}
		}
		if c.Get != (game.Purse{}) {
			if err := earn(ctx, tx, playerID, c.Get, reason, ref); err != nil {
				return err
			}
		}
		for _, id := range c.Drop {
			if _, err := tx.ExecContext(ctx, `DELETE FROM player_techniques WHERE player_id = $1 AND technique_id = $2`, playerID, id); err != nil {
				return err
			}
		}
		for _, id := range c.Add {
			if err := teach(ctx, tx, playerID, id); err != nil {
				return err
			}
		}
		return saveRecord(ctx, tx, playerID, rec)
	})
}

// Deal does the same on one computer.
func (s *Save) Deal(_ context.Context, playerID int64, _, _ string, fn func(p *Player, rec *game.Progress, owned map[string]Owned) (Change, error)) error {
	return s.with(playerID, func(p *savePlayer) error {
		c, err := fn(p.view(playerID), p.record(), p.owned())
		if err != nil {
			return err
		}
		if err := p.spend(c.Pay); err != nil {
			return err
		}
		p.earn(c.Get)
		for _, id := range c.Drop {
			delete(p.Techniques, id)
		}
		for _, id := range c.Add {
			p.teach(id)
		}
		return nil
	})
}
