package store

import (
	"context"
	"crypto/rand"
	"database/sql"
	"encoding/json"
	"errors"

	"github.com/lib/pq"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// Whoever changes who is in a clan locks the clan first. A fight that ends locks
// the player first and never the clan, so the two can't wait for each other.

// ClanMate is a member as the others see them.
type ClanMate struct {
	Username string `json:"username"`
	Level    int    `json:"level"`
	Member   bool   `json:"member,omitempty"`
	Grade    int    `json:"grade,omitempty"`
	Role     int    `json:"role"`
	Damage   int    `json:"damage"` // to the boss of this week
	You      bool   `json:"you,omitempty"`
}

// ClanCard is a clan as others see it.
type ClanCard struct {
	ID      int64      `json:"id"`
	Name    string     `json:"name"`
	Crest   game.Crest `json:"crest"`
	Members int        `json:"members"`
	Stage   int        `json:"stage"` // of this week's boss
	Asked   bool       `json:"asked,omitempty"`
}

// ClanView is everything a player sees of their own clan. Code and Requests are
// for officers only.
type ClanView struct {
	ClanCard
	Role     int        `json:"role"`
	Code     string     `json:"code,omitempty"`
	Mates    []ClanMate `json:"mates"`
	Requests []ClanMate `json:"requests"`
	HP       int        `json:"hp"`
	Place    int        `json:"place"` // among all clans, by how far the boss has been pushed back
	Clans    int        `json:"clans"`
}

// ClanWeek is what a player did against the boss this week.
type ClanWeek struct {
	Damage int        `json:"damage"`
	Tries  int        `json:"tries"` // left today
	Paid   int        `json:"paid"`
	Other  bool       `json:"other"` // they fought for another clan this week
	Waits  game.Purse `json:"waits"` // for stages that fell, this week or the last
	Stages int        `json:"stages"`
}

const codeLetters = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

func clanCode() string {
	b := make([]byte, 7)
	_, _ = rand.Read(b)
	for i := range b {
		b[i] = codeLetters[int(b[i])%len(codeLetters)]
	}
	return string(b)
}

func breaks(err error, constraint string) bool {
	var e *pq.Error
	return errors.As(err, &e) && e.Code == "23505" && e.Constraint == constraint
}

// lockClan holds a clan and tells the role of a player in it.
func lockClan(ctx context.Context, tx *sql.Tx, playerID int64) (clan int64, role int, err error) {
	for range 3 { // they may be moved to another clan before the lock is there
		err = tx.QueryRowContext(ctx, `SELECT clan_id FROM clan_members WHERE player_id = $1`, playerID).Scan(&clan)
		if errors.Is(err, sql.ErrNoRows) {
			return 0, 0, game.ErrNoClan
		}
		if err != nil {
			return 0, 0, err
		}
		if _, err = tx.ExecContext(ctx, `SELECT 1 FROM clans WHERE id = $1 FOR UPDATE`, clan); err != nil {
			return 0, 0, err
		}
		err = tx.QueryRowContext(ctx, `SELECT role FROM clan_members WHERE player_id = $1 AND clan_id = $2`, playerID, clan).Scan(&role)
		if !errors.Is(err, sql.ErrNoRows) {
			return clan, role, err
		}
	}
	return 0, 0, game.ErrNoClan
}

// inClan runs fn while the clan is held, if the player has at least a role in it.
func (s *Store) inClan(ctx context.Context, playerID int64, least int, fn func(tx *sql.Tx, clan int64, role int) error) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		clan, role, err := lockClan(ctx, tx, playerID)
		if err != nil {
			return err
		}
		if role < least {
			return game.ErrClanRole
		}
		return fn(tx, clan, role)
	})
}

// enlist puts a player into a clan that is held.
func enlist(ctx context.Context, tx *sql.Tx, clan, playerID int64, role int) error {
	var n int
	if err := tx.QueryRowContext(ctx, `SELECT count(*) FROM clan_members WHERE clan_id = $1`, clan).Scan(&n); err != nil {
		return err
	}
	if n >= game.ClanMost {
		return game.ErrClanFull
	}
	res, err := tx.ExecContext(ctx, `INSERT INTO clan_members (player_id, clan_id, role) VALUES ($1, $2, $3) ON CONFLICT (player_id) DO NOTHING`, playerID, clan, role)
	if err != nil {
		return err
	}
	if n, _ := res.RowsAffected(); n == 0 {
		return game.ErrInClan
	}
	_, err = tx.ExecContext(ctx, `DELETE FROM clan_requests WHERE player_id = $1`, playerID)
	return err
}

// FoundClan makes a new clan and its founder the leader.
func (s *Store) FoundClan(ctx context.Context, playerID int64, name string, crest game.Crest) error {
	name, err := game.ClanName(name)
	if err = errors.Join(err, crest.Check()); err != nil {
		return err
	}
	look, _ := json.Marshal(crest)
	err = s.tx(ctx, func(tx *sql.Tx) error {
		if _, err := lockRecord(ctx, tx, playerID); err != nil {
			return err
		}
		var in bool
		if err := tx.QueryRowContext(ctx, `SELECT EXISTS (SELECT 1 FROM clan_members WHERE player_id = $1)`, playerID).Scan(&in); err != nil {
			return err
		}
		if in {
			return game.ErrInClan
		}
		if err := spend(ctx, tx, playerID, game.Purse{Ryo: game.ClanPrice}, "founded a clan", name); err != nil {
			return err
		}
		var id int64
		if err := tx.QueryRowContext(ctx, `INSERT INTO clans (name, crest, code) VALUES ($1, $2, $3) RETURNING id`, name, look, clanCode()).Scan(&id); err != nil {
			return err
		}
		return enlist(ctx, tx, id, playerID, game.ClanLeader)
	})
	if breaks(err, "clans_name") {
		return game.ErrClanTaken
	}
	return err
}

// JoinClan lets somebody in who has the code.
func (s *Store) JoinClan(ctx context.Context, playerID int64, code string) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		var clan int64
		err := tx.QueryRowContext(ctx, `SELECT id FROM clans WHERE code = $1 FOR UPDATE`, code).Scan(&clan)
		if errors.Is(err, sql.ErrNoRows) {
			return game.ErrClanGone
		}
		if err != nil {
			return err
		}
		return enlist(ctx, tx, clan, playerID, game.ClanMember)
	})
}

// AskClan leaves a request, or takes it back.
func (s *Store) AskClan(ctx context.Context, playerID, clan int64, ask bool) error {
	if !ask {
		_, err := s.DB.ExecContext(ctx, `DELETE FROM clan_requests WHERE player_id = $1 AND clan_id = $2`, playerID, clan)
		return err
	}
	return s.tx(ctx, func(tx *sql.Tx) error {
		if _, err := lockRecord(ctx, tx, playerID); err != nil { // so that nobody asks more clans than allowed
			return err
		}
		var in, there bool
		var mine, waiting int
		if err := tx.QueryRowContext(ctx, `SELECT EXISTS (SELECT 1 FROM clan_members WHERE player_id = $1), EXISTS (SELECT 1 FROM clans WHERE id = $2),
				(SELECT count(*) FROM clan_requests WHERE player_id = $1 AND clan_id <> $2), (SELECT count(*) FROM clan_requests WHERE clan_id = $2 AND player_id <> $1)`, playerID, clan).Scan(&in, &there, &mine, &waiting); err != nil {
			return err
		}
		switch {
		case in:
			return game.ErrInClan
		case !there:
			return game.ErrClanGone
		case mine >= game.ClanAsks:
			return game.ErrClanAsks
		case waiting >= game.ClanWaiting:
			return game.ErrClanAsked
		}
		_, err := tx.ExecContext(ctx, `INSERT INTO clan_requests (clan_id, player_id) VALUES ($1, $2) ON CONFLICT DO NOTHING`, clan, playerID)
		return err
	})
}

// AnswerClan lets somebody in who asked, or not.
func (s *Store) AnswerClan(ctx context.Context, playerID int64, name string, yes bool) error {
	return s.inClan(ctx, playerID, game.ClanOfficer, func(tx *sql.Tx, clan int64, _ int) error {
		var who int64
		err := tx.QueryRowContext(ctx, `DELETE FROM clan_requests r USING players p WHERE p.id = r.player_id AND r.clan_id = $1 AND p.username = $2 RETURNING r.player_id`, clan, name).Scan(&who)
		if errors.Is(err, sql.ErrNoRows) {
			return game.ErrNoAsk
		}
		if err != nil || !yes {
			return err
		}
		return enlist(ctx, tx, clan, who, game.ClanMember)
	})
}

// LeaveClan goes. The leader's place falls to the officer, or else the member, who
// has been there the longest. A clan nobody is left in is gone.
func (s *Store) LeaveClan(ctx context.Context, playerID int64) error {
	return s.inClan(ctx, playerID, game.ClanMember, func(tx *sql.Tx, clan int64, role int) error {
		if _, err := tx.ExecContext(ctx, `DELETE FROM clan_members WHERE player_id = $1`, playerID); err != nil {
			return err
		}
		if role == game.ClanLeader {
			if _, err := tx.ExecContext(ctx, `UPDATE clan_members SET role = 2 WHERE player_id = (SELECT player_id FROM clan_members WHERE clan_id = $1 ORDER BY role DESC, joined_at, player_id LIMIT 1)`, clan); err != nil {
				return err
			}
		}
		_, err := tx.ExecContext(ctx, `DELETE FROM clans WHERE id = $1 AND NOT EXISTS (SELECT 1 FROM clan_members WHERE clan_id = $1)`, clan)
		return err
	})
}

// mate finds somebody in a clan that is held.
func mate(ctx context.Context, tx *sql.Tx, clan int64, name string) (id int64, role int, err error) {
	err = tx.QueryRowContext(ctx, `SELECT m.player_id, m.role FROM clan_members m JOIN players p ON p.id = m.player_id WHERE m.clan_id = $1 AND p.username = $2`, clan, name).Scan(&id, &role)
	if errors.Is(err, sql.ErrNoRows) {
		err = game.ErrNotMate
	}
	return id, role, err
}

// KickMate sends somebody with a lower role away.
func (s *Store) KickMate(ctx context.Context, playerID int64, name string) error {
	return s.inClan(ctx, playerID, game.ClanOfficer, func(tx *sql.Tx, clan int64, role int) error {
		who, theirs, err := mate(ctx, tx, clan, name)
		if err != nil {
			return err
		}
		if theirs >= role {
			return game.ErrClanRole
		}
		_, err = tx.ExecContext(ctx, `DELETE FROM clan_members WHERE player_id = $1`, who)
		return err
	})
}

// SetRole makes somebody an officer or a member again. Handing over the lead makes
// the old leader an officer.
func (s *Store) SetRole(ctx context.Context, playerID int64, name string, to int) error {
	return s.inClan(ctx, playerID, game.ClanLeader, func(tx *sql.Tx, clan int64, _ int) error {
		who, _, err := mate(ctx, tx, clan, name)
		if err != nil {
			return err
		}
		if who == playerID || to < game.ClanMember || to > game.ClanLeader {
			return game.ErrClanRole
		}
		if to == game.ClanLeader {
			if _, err := tx.ExecContext(ctx, `UPDATE clan_members SET role = 1 WHERE player_id = $1`, playerID); err != nil {
				return err
			}
		}
		_, err = tx.ExecContext(ctx, `UPDATE clan_members SET role = $2 WHERE player_id = $1`, who, to)
		return err
	})
}

// SetCrest draws another one.
func (s *Store) SetCrest(ctx context.Context, playerID int64, crest game.Crest) error {
	if err := crest.Check(); err != nil {
		return err
	}
	look, _ := json.Marshal(crest)
	return s.inClan(ctx, playerID, game.ClanLeader, func(tx *sql.Tx, clan int64, _ int) error {
		_, err := tx.ExecContext(ctx, `UPDATE clans SET crest = $2 WHERE id = $1`, clan, look)
		return err
	})
}

// NewClanCode makes the old code worthless.
func (s *Store) NewClanCode(ctx context.Context, playerID int64) error {
	return s.inClan(ctx, playerID, game.ClanOfficer, func(tx *sql.Tx, clan int64, _ int) error {
		_, err := tx.ExecContext(ctx, `UPDATE clans SET code = $2 WHERE id = $1`, clan, clanCode())
		return err
	})
}

// ---------- the boss ----------

// StartClanFight begins a fight against the boss and uses up one of today's tries.
func (s *Store) StartClanFight(ctx context.Context, playerID int64, build func(p *game.Progress, stage, hp int) (*game.State, error)) (string, error) {
	var stage, hp int
	return s.startBattle(ctx, playerID, func(tx *sql.Tx) error {
		at := now()
		week, day := game.TrialWeek(at), game.Today(at)
		var clan int64
		err := tx.QueryRowContext(ctx, `SELECT clan_id FROM clan_members WHERE player_id = $1`, playerID).Scan(&clan)
		if errors.Is(err, sql.ErrNoRows) {
			return game.ErrNoClan
		}
		if err != nil {
			return err
		}
		var fought int64
		var tries int
		// the player's row is held, so two starts come one after the other
		if err := tx.QueryRowContext(ctx, `INSERT INTO clan_hits AS h (week, player_id, clan_id, day, tries) VALUES ($1, $2, $3, $4, 1)
			ON CONFLICT (week, player_id) DO UPDATE SET tries = CASE WHEN h.day = $4 THEN h.tries + 1 ELSE 1 END, day = $4 RETURNING clan_id, tries`, week, playerID, clan, day).Scan(&fought, &tries); err != nil {
			return err
		}
		if fought != clan {
			return game.ErrOtherClan
		}
		if tries > game.ClanTries {
			return game.ErrClanTries
		}
		if _, err := tx.ExecContext(ctx, `INSERT INTO clan_bosses (clan_id, week, hp) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING`, clan, week, game.ClanStage(1)); err != nil {
			return err
		}
		return tx.QueryRowContext(ctx, `SELECT stage, hp FROM clan_bosses WHERE clan_id = $1 AND week = $2`, clan, week).Scan(&stage, &hp)
	}, func(p *game.Progress) (*game.State, error) { return build(p, stage, hp) })
}

// strikeBoss takes the damage of a finished fight from the boss, however many
// others hit it meanwhile, and pays what the player reached with it.
func strikeBoss(ctx context.Context, tx *sql.Tx, playerID int64, c *game.ClanResult) error {
	var clan int64
	var total, paid int
	var in bool
	err := tx.QueryRowContext(ctx, `SELECT h.clan_id, h.damage, h.paid, EXISTS (SELECT 1 FROM clan_members m WHERE m.player_id = h.player_id AND m.clan_id = h.clan_id)
		FROM clan_hits h WHERE h.week = $1 AND h.player_id = $2 FOR UPDATE OF h`, c.Week, playerID).Scan(&clan, &total, &paid, &in)
	if err != nil {
		return err
	}
	if !in {
		c.Out, c.Total = true, total
		return nil
	}
	var stage, hp int
	if err := tx.QueryRowContext(ctx, `SELECT stage, hp FROM clan_bosses WHERE clan_id = $1 AND week = $2 FOR UPDATE`, clan, c.Week).Scan(&stage, &hp); err != nil {
		return err
	}
	for hp -= c.Damage; hp <= 0; hp += game.ClanStage(stage) { // what is left over hits the next stage
		stage++
		c.Felled++
	}
	c.Total = total + c.Damage
	upTo, sum := game.ClanPay(c.Total, paid)
	c.Steps, c.Paid = upTo-paid, sum
	if _, err := tx.ExecContext(ctx, `UPDATE clan_bosses SET stage = $3, hp = $4 WHERE clan_id = $1 AND week = $2`, clan, c.Week, stage, hp); err != nil {
		return err
	}
	if _, err := tx.ExecContext(ctx, `UPDATE clan_hits SET damage = $3, paid = $4 WHERE week = $1 AND player_id = $2`, c.Week, playerID, c.Total, upTo); err != nil || c.Steps == 0 {
		return err
	}
	return earn(ctx, tx, playerID, sum, "clan boss", game.ClanFightID(c.Week))
}

// ClaimClan pays for the stages that fell, this week and the last, to whoever took
// part. It goes by the clan they fought for, also after they have left it.
func (s *Store) ClaimClan(ctx context.Context, playerID int64) (got game.Purse, err error) {
	err = s.tx(ctx, func(tx *sql.Tx) error {
		if _, err := lockRecord(ctx, tx, playerID); err != nil {
			return err
		}
		if got, _, err = bounties(ctx, tx, playerID); err != nil {
			return err
		}
		if got == (game.Purse{}) {
			return game.ErrNothing
		}
		week := game.TrialWeek(now())
		if _, err := tx.ExecContext(ctx, `UPDATE clan_hits h SET stages = GREATEST(h.stages, b.stage - 1) FROM clan_bosses b
			WHERE b.clan_id = h.clan_id AND b.week = h.week AND h.player_id = $1 AND h.week BETWEEN $2 AND $3 AND h.damage >= $4`, playerID, week-1, week, game.ClanSteps[0].Damage); err != nil {
			return err
		}
		return earn(ctx, tx, playerID, got, "clan stages", game.ClanFightID(week))
	})
	return got, err
}

// bounties adds up what waits. When rows are to be paid, the boss is held as well,
// so that a stage can't fall between counting and paying.
func bounties(ctx context.Context, q querier, playerID int64) (sum game.Purse, n int, err error) {
	hold := ""
	if _, ok := q.(*sql.Tx); ok {
		hold = " FOR UPDATE OF b, h"
	}
	week := game.TrialWeek(now())
	rows, err := q.QueryContext(ctx, `SELECT h.stages, b.stage - 1 FROM clan_hits h JOIN clan_bosses b ON b.clan_id = h.clan_id AND b.week = h.week
		WHERE h.player_id = $1 AND h.week BETWEEN $2 AND $3 AND h.damage >= $4 ORDER BY h.week`+hold, playerID, week-1, week, game.ClanSteps[0].Damage)
	if err != nil {
		return sum, 0, err
	}
	defer rows.Close()
	for rows.Next() {
		var from, to int
		if err := rows.Scan(&from, &to); err != nil {
			return sum, 0, err
		}
		p := game.ClanBountySum(from, to)
		sum.Ryo += p.Ryo
		sum.Tokens += p.Tokens
		n += max(0, min(to, game.ClanBounties)-from)
	}
	return sum, n, rows.Err()
}

// ---------- views ----------

const clanCards = `SELECT c.id, c.name, c.crest, (SELECT count(*) FROM clan_members m WHERE m.clan_id = c.id) AS members, COALESCE(b.stage, 1), EXISTS (SELECT 1 FROM clan_requests r WHERE r.clan_id = c.id AND r.player_id = $1)
	FROM clans c LEFT JOIN clan_bosses b ON b.clan_id = c.id AND b.week = $2 `

func scanCard(row interface{ Scan(...any) error }) (c ClanCard, err error) {
	var look []byte
	if err = row.Scan(&c.ID, &c.Name, &look, &c.Members, &c.Stage, &c.Asked); err == nil {
		err = json.Unmarshal(look, &c.Crest)
	}
	return c, err
}

// Clans lists clans by how far they pushed the boss back this week. find is a part
// of the name, or empty.
func (s *Store) Clans(ctx context.Context, playerID int64, find string) ([]ClanCard, error) {
	rows, err := s.DB.QueryContext(ctx, clanCards+`WHERE $3 = '' OR strpos(lower(c.name), lower($3)) > 0 ORDER BY COALESCE(b.stage, 1) DESC, COALESCE(b.hp, 1 << 30), members DESC, c.id LIMIT 20`, playerID, game.TrialWeek(now()), find)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []ClanCard{}
	for rows.Next() {
		c, err := scanCard(rows)
		if err != nil {
			return nil, err
		}
		out = append(out, c)
	}
	return out, rows.Err()
}

// ClanOf is the clan of a player, or nil.
func (s *Store) ClanOf(ctx context.Context, playerID int64) (*ClanView, error) {
	week := game.TrialWeek(now())
	v := &ClanView{Mates: []ClanMate{}, Requests: []ClanMate{}, HP: game.ClanStage(1)}
	var clan int64
	var code string
	err := s.DB.QueryRowContext(ctx, `SELECT m.clan_id, m.role, c.code FROM clan_members m JOIN clans c ON c.id = m.clan_id WHERE m.player_id = $1`, playerID).Scan(&clan, &v.Role, &code)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	if v.ClanCard, err = scanCard(s.DB.QueryRowContext(ctx, clanCards+`WHERE c.id = $3`, playerID, week, clan)); err != nil {
		if errors.Is(err, sql.ErrNoRows) { // it was dissolved a moment ago
			return nil, nil
		}
		return nil, err
	}
	if err := s.DB.QueryRowContext(ctx, `SELECT hp FROM clan_bosses WHERE clan_id = $1 AND week = $2`, clan, week).Scan(&v.HP); err != nil && !errors.Is(err, sql.ErrNoRows) {
		return nil, err
	}
	if err := s.DB.QueryRowContext(ctx, `SELECT count(*), 1 + count(*) FILTER (WHERE (COALESCE(b.stage, 1), -COALESCE(b.hp, $3)) > ($2, -$4::int))
		FROM clans c LEFT JOIN clan_bosses b ON b.clan_id = c.id AND b.week = $1`, week, v.Stage, game.ClanStage(1), v.HP).Scan(&v.Clans, &v.Place); err != nil {
		return nil, err
	}
	if v.Mates, err = s.mates(ctx, `SELECT p.username, p.xp, COALESCE(p.member_until > now(), FALSE), p.progress, m.role, COALESCE(h.damage, 0), p.id = $2 FROM clan_members m JOIN players p ON p.id = m.player_id
		LEFT JOIN clan_hits h ON h.player_id = p.id AND h.week = $3 AND h.clan_id = m.clan_id WHERE m.clan_id = $1 ORDER BY 6 DESC, m.role DESC, m.joined_at, p.id`, clan, playerID, week); err != nil {
		return nil, err
	}
	if v.Role >= game.ClanOfficer {
		v.Code = code
		v.Requests, err = s.mates(ctx, `SELECT p.username, p.xp, COALESCE(p.member_until > now(), FALSE), p.progress, 0, 0, FALSE FROM clan_requests r JOIN players p ON p.id = r.player_id WHERE r.clan_id = $1 ORDER BY r.created_at, p.id`, clan)
	}
	return v, err
}

func (s *Store) mates(ctx context.Context, query string, args ...any) ([]ClanMate, error) {
	rows, err := s.DB.QueryContext(ctx, query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []ClanMate{}
	for rows.Next() {
		var m ClanMate
		var xp int
		var body []byte
		if err := rows.Scan(&m.Username, &xp, &m.Member, &body, &m.Role, &m.Damage, &m.You); err != nil {
			return nil, err
		}
		rec, err := readRecord(body)
		if err != nil {
			return nil, err
		}
		m.Grade = rec.Grade()
		m.Level, _, _ = game.LevelFromXP(xp)
		out = append(out, m)
	}
	return out, rows.Err()
}

// ClanWeek is how a player stands with the boss of this week.
func (s *Store) ClanWeek(ctx context.Context, playerID int64) (ClanWeek, error) {
	v := ClanWeek{Tries: game.ClanTries}
	at := now()
	var used int
	err := s.DB.QueryRowContext(ctx, `SELECT h.damage, h.paid, CASE WHEN h.day = $3 THEN h.tries ELSE 0 END, COALESCE((SELECT m.clan_id FROM clan_members m WHERE m.player_id = h.player_id), h.clan_id) <> h.clan_id
		FROM clan_hits h WHERE h.week = $1 AND h.player_id = $2`, game.TrialWeek(at), playerID, game.Today(at)).Scan(&v.Damage, &v.Paid, &used, &v.Other)
	if err != nil && !errors.Is(err, sql.ErrNoRows) {
		return v, err
	}
	v.Tries = max(0, game.ClanTries-used)
	v.Waits, v.Stages, err = bounties(ctx, s.DB, playerID)
	return v, err
}
