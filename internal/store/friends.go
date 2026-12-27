package store

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// Friend is a player whose fighter somebody may call.
type Friend struct {
	Username string
	Level    int
	Look     game.Look
	Member   bool
	Grade    int
	Moves    []game.MoveSlot
}

// Errors about the list of friends.
var (
	ErrNobody  = errors.New("there is no ninja with that name")
	ErrSelf    = errors.New("that is you")
	ErrFriends = errors.New("your list is full")
	ErrAlready = errors.New("they are on your list already")
)

// Friends lists the players somebody has added, the strongest first.
func (s *Store) Friends(ctx context.Context, playerID int64) ([]Friend, error) {
	rows, err := s.DB.QueryContext(ctx, `SELECT p.username, p.xp, p.look, COALESCE(p.member_until > now(), FALSE), p.progress,
			COALESCE((SELECT json_agg(json_build_object('id', t.technique_id, 'rank', t.rank) ORDER BY t.slot) FROM player_techniques t WHERE t.player_id = p.id AND t.slot IS NOT NULL), '[]')
		FROM friends f JOIN players p ON p.id = f.friend_id WHERE f.player_id = $1 ORDER BY p.xp DESC, p.id`, playerID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []Friend
	for rows.Next() {
		var f Friend
		var xp int
		var look, body, moves []byte
		if err := rows.Scan(&f.Username, &xp, &look, &f.Member, &body, &moves); err != nil {
			return nil, err
		}
		rec, err := readRecord(body)
		if err != nil {
			return nil, err
		}
		f.Look = game.DefaultLook // for whoever never changed anything
		if len(look) > 0 {
			err = json.Unmarshal(look, &f.Look)
		}
		if err := errors.Join(err, json.Unmarshal(moves, &f.Moves)); err != nil {
			return nil, err
		}
		f.Grade = rec.Grade()
		f.Level, _, _ = game.LevelFromXP(xp)
		out = append(out, f)
	}
	return out, rows.Err()
}

// Befriend puts a player on somebody's list.
func (s *Store) Befriend(ctx context.Context, playerID int64, name string) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		if _, err := lockRecord(ctx, tx, playerID); err != nil { // one at a time, so the list can't grow past its end
			return err
		}
		var id int64
		err := tx.QueryRowContext(ctx, `SELECT id FROM players WHERE lower(username) = lower($1) AND NOT guest`, name).Scan(&id)
		if errors.Is(err, sql.ErrNoRows) {
			return ErrNobody
		}
		if err != nil {
			return err
		}
		if id == playerID {
			return ErrSelf
		}
		var n int
		if err := tx.QueryRowContext(ctx, `SELECT count(*) FROM friends WHERE player_id = $1`, playerID).Scan(&n); err != nil {
			return err
		}
		if n >= game.MaxFriends {
			return ErrFriends
		}
		res, err := tx.ExecContext(ctx, `INSERT INTO friends (player_id, friend_id) VALUES ($1, $2) ON CONFLICT DO NOTHING`, playerID, id)
		if err != nil {
			return err
		}
		k, err := res.RowsAffected()
		if err == nil && k == 0 {
			return ErrAlready
		}
		return err
	})
}

// Unfriend takes a player off the list again.
func (s *Store) Unfriend(ctx context.Context, playerID int64, name string) error {
	_, err := s.DB.ExecContext(ctx, `DELETE FROM friends f USING players p WHERE p.id = f.friend_id AND f.player_id = $1 AND lower(p.username) = lower($2)`, playerID, name)
	return err
}

// Standby stores which ally waits in the next missions.
func (s *Store) Standby(ctx context.Context, playerID int64, ally string) error {
	return s.change(ctx, playerID, func(r *game.Progress) error { r.Ally = ally; return nil })
}

// Thank pays the player whose fighter was called.
func (s *Store) Thank(ctx context.Context, name, caller string) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		var id int64
		err := tx.QueryRowContext(ctx, `SELECT id FROM players WHERE lower(username) = lower($1)`, name).Scan(&id)
		if errors.Is(err, sql.ErrNoRows) {
			return nil
		}
		if err != nil {
			return err
		}
		rec, err := lockRecord(ctx, tx, id)
		if err != nil {
			return err
		}
		pay := rec.Lend()
		if err := saveRecord(ctx, tx, id, rec); err != nil {
			return err
		}
		return earn(ctx, tx, id, game.Purse{Ryo: pay}, "called as an ally", caller)
	})
}

// On one computer there is nobody else to call: only the people of the story.

func (s *Save) Friends(context.Context, int64) ([]Friend, error)      { return nil, nil }
func (s *Save) Befriend(context.Context, int64, string) error         { return ErrNobody }
func (s *Save) Unfriend(context.Context, int64, string) error         { return nil }
func (s *Save) Thank(context.Context, string, string) error           { return nil }
func (s *Save) Standby(_ context.Context, id int64, ally string) error {
	return s.with(id, func(p *savePlayer) error { p.record().Ally = ally; return nil })
}
