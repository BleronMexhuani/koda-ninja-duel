package store

import (
	"context"
	"database/sql"
	"errors"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// TrialView is the trial of the week as one player sees it.
type TrialView struct {
	Week    int        `json:"week"`
	Players int        `json:"players"`
	Rows    []BoardRow `json:"rows"` // the best, and those around the player
	Score   int        `json:"score"`
	Tries   int        `json:"tries"`
	Paid    int        `json:"paid"`           // how many rewards have been reached
	Last    *BoardRow  `json:"last,omitempty"` // who was best the week before
}

// scoreTrial writes down a finished try and pays what it reached for the first
// time. The player's row is locked, so two tries can't be paid for the same step.
func scoreTrial(ctx context.Context, tx *sql.Tx, playerID int64, t *game.TrialScore) error {
	var best, paid int
	err := tx.QueryRowContext(ctx, `SELECT score, paid FROM trial_scores WHERE week = $1 AND player_id = $2`, t.Week, playerID).Scan(&best, &paid)
	if err != nil && !errors.Is(err, sql.ErrNoRows) {
		return err
	}
	upTo, sum := game.TrialPay(t.Score, paid)
	t.Best, t.Steps, t.Paid = t.Score > best, upTo-paid, sum
	if t.Best {
		_, err = tx.ExecContext(ctx, `INSERT INTO trial_scores (week, player_id, score, turns, health, energy, tries, paid) VALUES ($1, $2, $3, $4, $5, $6, 1, $7)
			ON CONFLICT (week, player_id) DO UPDATE SET score = $3, turns = $4, health = $5, energy = $6, tries = trial_scores.tries + 1, paid = $7, scored_at = now()`,
			t.Week, playerID, t.Score, t.Turns, t.Health, t.Energy, upTo)
	} else {
		_, err = tx.ExecContext(ctx, `INSERT INTO trial_scores (week, player_id, tries) VALUES ($1, $2, 1)
			ON CONFLICT (week, player_id) DO UPDATE SET tries = trial_scores.tries + 1`, t.Week, playerID)
	}
	if err != nil || t.Steps == 0 {
		return err
	}
	return earn(ctx, tx, playerID, sum, "trial reward", game.TrialID(t.Week))
}

const trialBoard = `SELECT t.player_id, t.score AS a, t.turns AS b, t.health AS c, row_number() OVER (ORDER BY t.score DESC, t.scored_at, t.player_id) AS place
	FROM trial_scores t JOIN players p ON p.id = t.player_id WHERE t.week = $1 AND t.score > 0 AND NOT p.guest`

// Trial is the ranking of this week's trial.
func (s *Store) Trial(ctx context.Context, playerID int64) (*TrialView, error) {
	v := &TrialView{Week: game.TrialWeek(now())}
	fill := func(r *BoardRow, a, b, c int) { r.Score, r.Turns, r.Health = a, b, c }
	var err error
	if v.Rows, err = boardOf(ctx, s.DB, playerID, trialBoard, v.Week, fill); err != nil {
		return nil, err
	}
	if err := s.DB.QueryRowContext(ctx, `SELECT count(*) FROM trial_scores t JOIN players p ON p.id = t.player_id WHERE t.week = $1 AND t.score > 0 AND NOT p.guest`, v.Week).Scan(&v.Players); err != nil {
		return nil, err
	}
	if v.Score, v.Tries, v.Paid, err = s.TrialBest(ctx, playerID); err != nil {
		return nil, err
	}
	last, err := boardOf(ctx, s.DB, 0, trialBoard, v.Week-1, fill)
	if err == nil && len(last) > 0 {
		v.Last = &last[0]
	}
	return v, err
}

// TrialBest is how far a player has come this week.
func (s *Store) TrialBest(ctx context.Context, playerID int64) (score, tries, paid int, err error) {
	err = s.DB.QueryRowContext(ctx, `SELECT score, tries, paid FROM trial_scores WHERE week = $1 AND player_id = $2`, game.TrialWeek(now()), playerID).Scan(&score, &tries, &paid)
	if errors.Is(err, sql.ErrNoRows) {
		err = nil
	}
	return score, tries, paid, err
}
