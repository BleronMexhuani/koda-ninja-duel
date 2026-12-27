package store

import (
	"context"
	"database/sql"
	"errors"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// ErrNotMember is returned for what only members can do.
var ErrNotMember = errors.New("that is for members of the Storm Circle")

// Swap turns gems into ryo or tokens.
func (s *Store) Swap(ctx context.Context, playerID int64, x game.Swap) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		if err := spend(ctx, tx, playerID, game.Purse{Gems: x.Gems}, "swap gems", x.ID); err != nil {
			return err
		}
		return earn(ctx, tx, playerID, x.Gets, "swap gems", x.ID)
	})
}

// Join pays for a membership. Time that is left is kept.
func (s *Store) Join(ctx context.Context, playerID int64, p game.Plan) (time.Time, error) {
	var until time.Time
	err := s.tx(ctx, func(tx *sql.Tx) error {
		if err := spend(ctx, tx, playerID, game.Purse{Gems: p.Gems}, "membership", p.ID); err != nil {
			return err
		}
		return tx.QueryRowContext(ctx, `UPDATE players SET member_until = GREATEST(now(), COALESCE(member_until, now())) + make_interval(days => $2)
			WHERE id = $1 RETURNING member_until`, playerID, p.Days).Scan(&until)
	})
	return until, err
}

// Stipend pays a member's daily gift.
func (s *Store) Stipend(ctx context.Context, playerID int64) (got game.Purse, err error) {
	err = s.tx(ctx, func(tx *sql.Tx) error {
		rec, err := lockRecord(ctx, tx, playerID)
		if err != nil {
			return err
		}
		var member bool
		if err := tx.QueryRowContext(ctx, `SELECT COALESCE(member_until > now(), FALSE) FROM players WHERE id = $1`, playerID).Scan(&member); err != nil {
			return err
		}
		if !member {
			return ErrNotMember
		}
		if got, err = rec.TakeStipend(); err != nil {
			return err
		}
		if err := saveRecord(ctx, tx, playerID, rec); err != nil {
			return err
		}
		return earn(ctx, tx, playerID, got, "member gift", rec.Day)
	})
	return got, err
}

// Keep stores a loadout to come back to.
func (s *Store) Keep(ctx context.Context, p *Player, n int, ids []string) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		rec, err := lockRecord(ctx, tx, p.ID)
		if err != nil {
			return err
		}
		if err := rec.Keep(n, ids, p.Member); err != nil {
			return err
		}
		return saveRecord(ctx, tx, p.ID, rec)
	})
}

// ---------- orders ----------

// Order is a pack of gems somebody wants to pay for.
type Order struct {
	ID       string `json:"id"`
	PlayerID int64  `json:"-"`
	Pack     string `json:"pack"`
	Gems     int    `json:"gems"`
	Cents    int    `json:"cents"`
	Currency string `json:"currency"`
	Status   string `json:"status"`

	Coin  string     `json:"coin,omitempty"` // paid from a wallet: with what, how much of its smallest unit, and until when that price holds
	Units string     `json:"units,omitempty"`
	Until *time.Time `json:"until,omitempty"`
	Got   string     `json:"got,omitempty"` // what has arrived
}

// NewOrder writes an order down at today's price. Nothing is paid out yet.
func (s *Store) NewOrder(ctx context.Context, playerID int64, p game.Pack, provider string) (*Order, error) {
	o := &Order{PlayerID: playerID, Pack: p.ID, Gems: p.Gems, Cents: p.Cents, Currency: game.Currency, Status: "open"}
	err := s.DB.QueryRowContext(ctx, `INSERT INTO orders (player_id, pack, gems, cents, currency, provider) VALUES ($1, $2, $3, $4, $5, $6) RETURNING id`,
		playerID, p.ID, p.Gems, p.Cents, game.Currency, provider).Scan(&o.ID)
	return o, err
}

// PayOrder marks an order as paid and hands the gems over. Payment companies
// report the same payment more than once, so only the first report counts:
// first says whether this was it. ref is their own number for the payment.
func (s *Store) PayOrder(ctx context.Context, id, provider, ref string) (o *Order, first bool, err error) {
	o = &Order{ID: id}
	err = s.tx(ctx, func(tx *sql.Tx) error {
		err := tx.QueryRowContext(ctx, `SELECT player_id, pack, gems, cents, currency, status FROM orders WHERE id = $1 AND provider = $2 FOR UPDATE`, id, provider).
			Scan(&o.PlayerID, &o.Pack, &o.Gems, &o.Cents, &o.Currency, &o.Status)
		if errors.Is(err, sql.ErrNoRows) {
			return ErrNotFound
		}
		if err != nil || o.Status == "paid" {
			return err
		}
		if _, err := tx.ExecContext(ctx, `UPDATE orders SET status = 'paid', provider_ref = $2, paid_at = now() WHERE id = $1`, id, ref); err != nil {
			return err
		}
		o.Status, first = "paid", true
		return earn(ctx, tx, o.PlayerID, game.Purse{Gems: o.Gems}, "bought gems", id)
	})
	return o, first, err
}

// ---------- the same on one computer ----------

func (s *Save) Swap(_ context.Context, playerID int64, x game.Swap) error {
	return s.with(playerID, func(p *savePlayer) error {
		if err := p.spend(game.Purse{Gems: x.Gems}); err != nil {
			return err
		}
		p.earn(x.Gets)
		return nil
	})
}

func (s *Save) Join(_ context.Context, playerID int64, x game.Plan) (until time.Time, err error) {
	err = s.with(playerID, func(p *savePlayer) error {
		if err := p.spend(game.Purse{Gems: x.Gems}); err != nil {
			return err
		}
		until = time.Now()
		if p.MemberUntil != nil && p.MemberUntil.After(until) {
			until = *p.MemberUntil
		}
		until = until.AddDate(0, 0, x.Days)
		p.MemberUntil = &until
		return nil
	})
	return until, err
}

func (s *Save) Stipend(_ context.Context, playerID int64) (got game.Purse, err error) {
	err = s.with(playerID, func(p *savePlayer) (err error) {
		if !p.view(playerID).Member {
			return ErrNotMember
		}
		if got, err = p.record().TakeStipend(); err == nil {
			p.earn(got)
		}
		return err
	})
	return got, err
}

func (s *Save) Keep(_ context.Context, v *Player, n int, ids []string) error {
	return s.with(v.ID, func(p *savePlayer) error { return p.record().Keep(n, ids, v.Member) })
}
