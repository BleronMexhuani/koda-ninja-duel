package store

import (
	"context"
	"database/sql"
	"errors"
	"slices"
	"time"

	"github.com/lib/pq"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

const (
	boardTop  = 10 // the best of a ranking
	boardNear = 3  // and as many above and below whoever asks
)

// BoardRow is one line of a ranking.
type BoardRow struct {
	Place    int    `json:"place"`
	Username string `json:"username"`
	Level    int    `json:"level"`
	Member   bool   `json:"member,omitempty"`
	Grade    int    `json:"grade,omitempty"`
	Title    string `json:"title,omitempty"`
	You      bool   `json:"you,omitempty"`

	Rating int `json:"rating,omitempty"`
	Rank   int `json:"rank"`
	Wins   int `json:"wins,omitempty"`
	Duels  int `json:"duels,omitempty"`

	Score  int `json:"score,omitempty"`
	Turns  int `json:"turns,omitempty"`
	Health int `json:"health,omitempty"`
}

// SeasonPast is a season that is over and whose reward still waits.
type SeasonPast struct {
	No     int       `json:"no"`
	Name   string    `json:"name"`
	Rank   int       `json:"rank"`
	Peak   int       `json:"peak"`
	Place  int       `json:"place,omitempty"`
	Reward game.Rank `json:"reward"`
}

// Title is one a player may wear.
type Title struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	Rank int    `json:"rank"`
}

// SeasonView is the ranking of the season that is running, seen by one player.
type SeasonView struct {
	Season  game.Season  `json:"season"`
	Players int          `json:"players"`
	Rows    []BoardRow   `json:"rows"` // the best, and those around the player
	Duels   int          `json:"duels"`
	Wins    int          `json:"wins"`
	Peak    int          `json:"peak"`
	Past    []SeasonPast `json:"past"`
	Titles  []Title      `json:"titles"`
	Title   string       `json:"title,omitempty"` // the one worn
}

func now() time.Time { return game.Clock().UTC() }

// meet counts a ranked duel for every pair of opponents and says what it is still worth.
func meet(ctx context.Context, tx *sql.Tx, seats []DuelSeat) (float64, error) {
	most := 0
	for _, x := range seats {
		for _, y := range seats {
			if x.PlayerID == 0 || y.PlayerID == 0 || x.PlayerID >= y.PlayerID || x.Side[:1] == y.Side[:1] {
				continue
			}
			var met int
			if err := tx.QueryRowContext(ctx, `INSERT INTO duel_meetings (day, low, high) VALUES ($1, $2, $3)
				ON CONFLICT (day, low, high) DO UPDATE SET met = duel_meetings.met + 1 RETURNING met`, game.Today(now()), x.PlayerID, y.PlayerID).Scan(&met); err != nil {
				return 0, err
			}
			most = max(most, met)
		}
	}
	return game.PairShare(most), nil
}

// rate moves a player's rating and writes the duel down for the season. The
// player's row is locked. What really changed is left in the seat.
func rate(ctx context.Context, tx *sql.Tx, p *DuelSeat, share float64) error {
	season := game.SeasonAt(now()).No
	var rating, from int
	if err := tx.QueryRowContext(ctx, `SELECT rating, rating_season FROM players WHERE id = $1`, p.PlayerID).Scan(&rating, &from); err != nil {
		return err
	}
	was := game.CarryRating(rating, from, season)
	after := max(0, was+game.Shrink(p.Rating, share))
	p.Rating = after - was
	if _, err := tx.ExecContext(ctx, `UPDATE players SET rating = $2, rating_season = $3 WHERE id = $1`, p.PlayerID, after, season); err != nil {
		return err
	}
	duels, wins, peak := 0, 0, 0
	if p.Counts && share > 0 {
		duels, peak = 1, after
		if p.Won {
			wins = 1
		}
	}
	if to := game.RankAt(after); to > game.RankAt(was) {
		p.Rank = game.Ranks[to].Name
	}
	_, err := tx.ExecContext(ctx, `INSERT INTO season_records AS r (season, player_id, rating, peak, duels, wins) VALUES ($1, $2, $3, $4, $5, $6)
		ON CONFLICT (season, player_id) DO UPDATE SET rating = EXCLUDED.rating, peak = GREATEST(r.peak, EXCLUDED.peak), duels = r.duels + EXCLUDED.duels, wins = r.wins + EXCLUDED.wins`,
		season, p.PlayerID, after, peak, duels, wins)
	return err
}

// lockPlayers holds the rows of everybody in a duel, always in the same order.
func lockPlayers(ctx context.Context, tx *sql.Tx, ids []int64) error {
	slices.Sort(ids)
	_, err := tx.ExecContext(ctx, `SELECT id FROM players WHERE id = ANY($1) ORDER BY id FOR UPDATE`, pq.Array(ids))
	return err
}

// boardOf reads the best of a ranking and those around a player. board selects
// player_id, place and three numbers a, b and c; its one argument is $1.
func boardOf(ctx context.Context, q querier, playerID int64, board string, of int, fill func(r *BoardRow, a, b, c int)) ([]BoardRow, error) {
	rows, err := q.QueryContext(ctx, `WITH board AS (`+board+`), me AS (SELECT place FROM board WHERE player_id = $2)
		SELECT b.place, b.player_id = $2, b.a, b.b, b.c, p.username, p.xp, p.title, COALESCE(p.member_until > now(), FALSE), p.progress
		FROM board b JOIN players p ON p.id = b.player_id
		WHERE b.place <= $3 OR b.place BETWEEN (SELECT place FROM me) - $4 AND (SELECT place FROM me) + $4 ORDER BY b.place`, of, playerID, boardTop, boardNear)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []BoardRow{}
	for rows.Next() {
		var r BoardRow
		var a, b, c, xp int
		var body []byte
		if err := rows.Scan(&r.Place, &r.You, &a, &b, &c, &r.Username, &xp, &r.Title, &r.Member, &body); err != nil {
			return nil, err
		}
		rec, err := readRecord(body)
		if err != nil {
			return nil, err
		}
		r.Grade, r.Title = rec.Grade(), game.TitleName(r.Title)
		r.Level, _, _ = game.LevelFromXP(xp)
		fill(&r, a, b, c)
		out = append(out, r)
	}
	return out, rows.Err()
}

// Season is the ranking of the running season with everything a player has to do with it.
func (s *Store) Season(ctx context.Context, playerID int64) (*SeasonView, error) {
	v := &SeasonView{Season: game.SeasonAt(now()), Titles: []Title{}}
	var err error
	if v.Rows, err = boardOf(ctx, s.DB, playerID, `SELECT r.player_id, r.rating AS a, r.wins AS b, r.duels AS c, row_number() OVER (ORDER BY r.rating DESC, r.peak DESC, r.wins DESC, r.player_id) AS place
			FROM season_records r JOIN players p ON p.id = r.player_id WHERE r.season = $1 AND r.duels > 0 AND NOT p.guest`, v.Season.No, func(r *BoardRow, a, b, c int) {
		r.Rating, r.Wins, r.Duels, r.Rank = a, b, c, game.RankAt(a)
	}); err != nil {
		return nil, err
	}
	if err := s.DB.QueryRowContext(ctx, `SELECT count(*) FROM season_records r JOIN players p ON p.id = r.player_id WHERE r.season = $1 AND r.duels > 0 AND NOT p.guest`, v.Season.No).Scan(&v.Players); err != nil {
		return nil, err
	}
	err = s.DB.QueryRowContext(ctx, `SELECT duels, wins, peak FROM season_records WHERE season = $1 AND player_id = $2`, v.Season.No, playerID).Scan(&v.Duels, &v.Wins, &v.Peak)
	if err != nil && !errors.Is(err, sql.ErrNoRows) {
		return nil, err
	}
	if err := s.DB.QueryRowContext(ctx, `SELECT title FROM players WHERE id = $1`, playerID).Scan(&v.Title); err != nil {
		return nil, err
	}
	if v.Past, err = s.past(ctx, playerID, v.Season.No); err != nil {
		return nil, err
	}
	rows, err := s.DB.QueryContext(ctx, `SELECT season, peak FROM season_records WHERE player_id = $1 AND claimed_at IS NOT NULL ORDER BY season DESC`, playerID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	for rows.Next() {
		var season, peak int
		if err := rows.Scan(&season, &peak); err != nil {
			return nil, err
		}
		if n := game.RankAt(peak); game.Ranks[n].Title {
			id := game.TitleID(season, n)
			v.Titles = append(v.Titles, Title{id, game.TitleName(id), n})
		}
	}
	return v, rows.Err()
}

// past lists the seasons whose reward a player has earned and not collected.
func (s *Store) past(ctx context.Context, playerID int64, season int) ([]SeasonPast, error) {
	rows, err := s.DB.QueryContext(ctx, `SELECT r.season, r.peak, CASE WHEN p.guest THEN 0 ELSE 1 + (SELECT count(*) FROM season_records o JOIN players q ON q.id = o.player_id
			WHERE o.season = r.season AND o.duels > 0 AND NOT q.guest AND (o.rating, o.peak, o.wins, -o.player_id) > (r.rating, r.peak, r.wins, -r.player_id)) END
		FROM season_records r JOIN players p ON p.id = r.player_id WHERE r.player_id = $1 AND r.season < $2 AND r.duels >= $3 AND r.claimed_at IS NULL ORDER BY r.season`, playerID, season, game.SeasonDuels)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []SeasonPast{}
	for rows.Next() {
		var x SeasonPast
		if err := rows.Scan(&x.No, &x.Peak, &x.Place); err != nil {
			return nil, err
		}
		x.Name, x.Rank = game.SeasonNo(x.No).Name, game.RankAt(x.Peak)
		x.Reward = game.Ranks[x.Rank]
		out = append(out, x)
	}
	return out, rows.Err()
}

// SeasonWaiting says whether the reward of a past season waits for a player.
func (s *Store) SeasonWaiting(ctx context.Context, playerID int64) (yes bool, err error) {
	err = s.DB.QueryRowContext(ctx, `SELECT EXISTS (SELECT 1 FROM season_records WHERE player_id = $1 AND season < $2 AND duels >= $3 AND claimed_at IS NULL)`,
		playerID, game.SeasonAt(now()).No, game.SeasonDuels).Scan(&yes)
	return yes, err
}

// ClaimSeason pays the reward of a season that is over, once. Whoever wears no
// title yet puts the new one on.
func (s *Store) ClaimSeason(ctx context.Context, playerID int64, season int) (got game.Purse, title string, err error) {
	err = s.tx(ctx, func(tx *sql.Tx) error {
		if _, err := lockRecord(ctx, tx, playerID); err != nil {
			return err
		}
		var peak int
		err := tx.QueryRowContext(ctx, `UPDATE season_records SET claimed_at = now() WHERE player_id = $1 AND season = $2 AND season < $3 AND duels >= $4 AND claimed_at IS NULL RETURNING peak`,
			playerID, season, game.SeasonAt(now()).No, game.SeasonDuels).Scan(&peak)
		if errors.Is(err, sql.ErrNoRows) {
			return game.ErrNothing
		}
		if err != nil {
			return err
		}
		n := game.RankAt(peak)
		got = game.Ranks[n].Purse
		if id := game.TitleID(season, n); game.Ranks[n].Title {
			title = game.TitleName(id)
			if _, err := tx.ExecContext(ctx, `UPDATE players SET title = $2 WHERE id = $1 AND title = ''`, playerID, id); err != nil {
				return err
			}
		}
		return earn(ctx, tx, playerID, got, "season reward", game.SeasonNo(season).Name)
	})
	return got, title, err
}

// SetTitle puts a title on, or takes it off with "".
func (s *Store) SetTitle(ctx context.Context, playerID int64, id string) error {
	if id != "" {
		season, rank, ok := game.ParseTitle(id)
		if !ok {
			return game.ErrTitle
		}
		var peak int
		err := s.DB.QueryRowContext(ctx, `SELECT peak FROM season_records WHERE player_id = $1 AND season = $2 AND claimed_at IS NOT NULL`, playerID, season).Scan(&peak)
		if errors.Is(err, sql.ErrNoRows) || err == nil && game.RankAt(peak) != rank {
			return game.ErrTitle
		}
		if err != nil {
			return err
		}
	}
	_, err := s.DB.ExecContext(ctx, `UPDATE players SET title = $2 WHERE id = $1`, playerID, id)
	return err
}
