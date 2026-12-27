package store

import (
	"context"
	"database/sql"
	"errors"
	"math/big"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/chain"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

const cryptoPay = "crypto"

// ErrTooMany is returned when somebody opens order after order without paying.
var ErrTooMany = errors.New("you have many unpaid orders, pay one of them or wait an hour")

// NewCryptoOrder writes down an order and what it costs in a coin.
func (s *Store) NewCryptoOrder(ctx context.Context, playerID int64, p game.Pack, q *chain.Quote) (*Order, error) {
	var open int
	if err := s.DB.QueryRowContext(ctx, `SELECT count(*) FROM orders WHERE player_id = $1 AND provider = $2 AND status = 'open' AND created_at > now() - interval '1 hour'`, playerID, cryptoPay).Scan(&open); err != nil {
		return nil, err
	}
	if open >= 20 {
		return nil, ErrTooMany
	}
	o := &Order{PlayerID: playerID, Pack: p.ID, Gems: p.Gems, Cents: p.Cents, Currency: game.Currency, Status: "open", Coin: q.Coin.Symbol, Units: q.Units.String(), Until: &q.Until}
	err := s.DB.QueryRowContext(ctx, `INSERT INTO orders (player_id, pack, gems, cents, currency, provider, coin, units, quote_until, from_block)
		VALUES ($1, $2, $3, $4, $5, $6, $7, $8::numeric, $9, $10) RETURNING id`,
		playerID, p.ID, p.Gems, p.Cents, game.Currency, cryptoPay, o.Coin, o.Units, q.Until, q.Block).Scan(&o.ID)
	return o, err
}

// CryptoOrder is one order of a player, with what has arrived for it so far.
func (s *Store) CryptoOrder(ctx context.Context, playerID int64, id string) (*Order, error) {
	o := &Order{ID: id, PlayerID: playerID}
	err := s.DB.QueryRowContext(ctx, `SELECT pack, gems, cents, currency, status, coin, units::text, quote_until,
			(SELECT COALESCE(sum(units), 0)::text FROM crypto_payments WHERE order_id = o.id AND counts)
		FROM orders o WHERE id = $1 AND player_id = $2 AND provider = $3`, id, playerID, cryptoPay).
		Scan(&o.Pack, &o.Gems, &o.Cents, &o.Currency, &o.Status, &o.Coin, &o.Units, &o.Until, &o.Got)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, ErrNotFound
	}
	return o, err
}

// Waiting says from which block on payments may be missing, and when the last order was opened.
func (s *Store) Waiting(ctx context.Context) (from int64, last time.Time, any bool, err error) {
	var f sql.NullInt64
	var l sql.NullTime
	err = s.DB.QueryRowContext(ctx, `SELECT min(from_block), max(created_at) FROM orders WHERE provider = $1 AND status = 'open' AND created_at > now() - interval '7 days'`, cryptoPay).Scan(&f, &l)
	return f.Int64, l.Time, f.Valid, err
}

// Receive books a payment the chain reports, and hands the gems over once an order is paid in full.
// worth says whether an amount that arrived after the quote ran out still covers the price.
// The same payment may be reported any number of times.
func (s *Store) Receive(ctx context.Context, p chain.Payment, token func(symbol string) (address string, ok bool), worth func(cents int, symbol string, units *big.Int) (bool, error)) (o *Order, first bool, err error) {
	o = &Order{ID: p.Order}
	err = s.tx(ctx, func(tx *sql.Tx) error {
		var need string
		err := tx.QueryRowContext(ctx, `SELECT player_id, pack, gems, cents, currency, status, coin, units::text, quote_until FROM orders WHERE id = $1 AND provider = $2 FOR UPDATE`, p.Order, cryptoPay).
			Scan(&o.PlayerID, &o.Pack, &o.Gems, &o.Cents, &o.Currency, &o.Status, &o.Coin, &need, &o.Until)
		if errors.Is(err, sql.ErrNoRows) {
			return ErrNotFound
		}
		if err != nil {
			return err
		}
		want, known := token(o.Coin)
		counts := known && want == p.Token
		if _, err := tx.ExecContext(ctx, `INSERT INTO crypto_payments (ref, order_id, payer, token, units, counts) VALUES ($1, $2, $3, $4, $5::numeric, $6) ON CONFLICT (ref) DO NOTHING`,
			p.Ref, p.Order, p.Payer, p.Token, p.Units.String(), counts); err != nil {
			return err
		}
		if o.Status == "paid" || !counts {
			return nil
		}
		if err := tx.QueryRowContext(ctx, `SELECT sum(units)::text FROM crypto_payments WHERE order_id = $1 AND counts`, p.Order).Scan(&o.Got); err != nil {
			return err
		}
		got, ok1 := new(big.Int).SetString(o.Got, 10)
		full, ok2 := new(big.Int).SetString(need, 10)
		if !ok1 || !ok2 {
			return errors.New("unreadable amount")
		}
		o.Units = need
		if got.Cmp(full) < 0 {
			return nil // the rest may still come
		}
		if time.Now().After(o.Until.Add(time.Hour)) { // long after: is it still worth the price?
			fine, err := worth(o.Cents, o.Coin, got)
			if err != nil || !fine {
				return err
			}
		}
		if _, err := tx.ExecContext(ctx, `UPDATE orders SET status = 'paid', provider_ref = $2, paid_at = now() WHERE id = $1`, p.Order, p.Ref); err != nil {
			return err
		}
		o.Status, first = "paid", true
		return earn(ctx, tx, o.PlayerID, game.Purse{Gems: o.Gems}, "bought gems", p.Order)
	})
	return o, first, err
}
