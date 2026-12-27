package api

import (
	"context"
	"errors"
	"math/big"
	"net/http"
	"strings"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/chain"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// Wallets is the order book for payments from a wallet.
type Wallets interface {
	NewCryptoOrder(ctx context.Context, playerID int64, p game.Pack, q *chain.Quote) (*store.Order, error)
	CryptoOrder(ctx context.Context, playerID int64, id string) (*store.Order, error)
	Waiting(ctx context.Context) (from int64, last time.Time, any bool, err error)
	Receive(ctx context.Context, p chain.Payment, token func(string) (string, bool), worth func(int, string, *big.Int) (bool, error)) (*store.Order, bool, error)
}

var _ Wallets = (*store.Store)(nil)

func (s *Server) wallets() (Wallets, bool) {
	w, ok := s.st.(Wallets)
	return w, ok && s.cfg.Chain != nil && !s.cfg.Solo
}

// cryptoInfo is what the shop has to know to talk to a wallet.
func (s *Server) cryptoInfo() any {
	if _, ok := s.wallets(); !ok {
		return nil
	}
	c, coins := s.cfg.Chain, []map[string]any{}
	for _, x := range c.Coins {
		coins = append(coins, map[string]any{"symbol": x.Symbol, "name": x.Name, "address": x.Address, "decimals": x.Decimals, "digits": x.Digits})
	}
	return map[string]any{"name": c.Name, "chainId": c.ChainID, "rpc": c.Wallet, "explorer": c.Explorer, "till": c.Till, "test": c.Test, "confirm": c.Confirm, "coins": coins}
}

// orderCrypto opens an order at today's price in a coin.
func (s *Server) orderCrypto(w http.ResponseWriter, r *http.Request, p *store.Player, pack game.Pack, coin string) {
	book, open := s.wallets()
	if !open {
		writeErr(w, http.StatusConflict, "crypto is not accepted here yet")
		return
	}
	q, err := s.cfg.Chain.Quote(r.Context(), pack.Cents, coin)
	switch {
	case errors.Is(err, chain.ErrCoin):
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	case err != nil:
		s.log.Warn("no quote", "coin", coin, "err", err)
		writeErr(w, http.StatusServiceUnavailable, chain.ErrPrices.Error())
		return
	}
	o, err := book.NewCryptoOrder(r.Context(), p.ID, pack, q)
	if errors.Is(err, store.ErrTooMany) {
		writeErr(w, http.StatusTooManyRequests, err.Error())
		return
	}
	if err != nil {
		s.internal(w, err)
		return
	}
	writeJSON(w, http.StatusCreated, map[string]any{"order": o, "pay": "crypto", "key": "0x" + strings.ReplaceAll(o.ID, "-", "") + strings.Repeat("0", 32)})
}

// orderState tells a waiting page whether the payment has arrived.
func (s *Server) orderState(w http.ResponseWriter, r *http.Request, p *store.Player) {
	book, open := s.wallets()
	id := r.PathValue("id")
	if !open || !uuidRe.MatchString(id) {
		writeErr(w, http.StatusNotFound, "no such order")
		return
	}
	o, err := book.CryptoOrder(r.Context(), p.ID, id)
	switch {
	case errors.Is(err, store.ErrNotFound):
		writeErr(w, http.StatusNotFound, "no such order")
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, map[string]any{"order": o})
	}
}

// blocksAtOnce is how much of the chain is read in one question; public nodes refuse more.
const blocksAtOnce = 900

// Watch looks for payments until the server stops. It is the only way gems are handed
// out for crypto, so it doesn't matter whether the page that paid is still open.
func (s *Server) Watch(ctx context.Context) {
	book, open := s.wallets()
	if !open {
		return
	}
	next := int64(-1) // the block to read from; -1: ask the order book
	for ctx.Err() == nil {
		wait := time.Minute
		from, last, some, err := book.Waiting(ctx)
		if err == nil && some {
			if time.Since(last) < time.Hour {
				wait = 4 * time.Second
			}
			if next < 0 || next < from {
				next = from
			}
			next, err = s.collect(ctx, book, next)
		} else if err == nil {
			next = -1
		}
		if err != nil && ctx.Err() == nil {
			s.log.Warn("reading payments", "err", err)
			wait = max(wait, 20*time.Second)
		}
		select {
		case <-ctx.Done():
		case <-time.After(wait):
		}
	}
}

// collect books everything from a block on, and returns the block to go on from.
func (s *Server) collect(ctx context.Context, book Wallets, from int64) (int64, error) {
	c := s.cfg.Chain
	tip, err := c.Tip(ctx)
	if err != nil {
		return from, err
	}
	token := func(symbol string) (string, bool) {
		for _, x := range c.Coins {
			if x.Symbol == symbol {
				return x.Address, true
			}
		}
		return "", false
	}
	worth := func(cents int, symbol string, units *big.Int) (bool, error) {
		q, err := c.Quote(ctx, cents, symbol)
		if err != nil {
			return false, err
		}
		return new(big.Int).Mul(units, big.NewInt(100)).Cmp(new(big.Int).Mul(q.Units, big.NewInt(95))) >= 0, nil
	}
	for from <= tip {
		to := min(tip, from+blocksAtOnce-1)
		list, err := c.Payments(ctx, from, to)
		if err != nil {
			return from, err
		}
		for _, p := range list {
			o, first, err := book.Receive(ctx, p, token, worth)
			switch {
			case errors.Is(err, store.ErrNotFound):
				s.log.Warn("a payment without an order", "ref", p.Ref, "order", p.Order)
			case err != nil:
				return from, err
			case first:
				s.log.Info("crypto order paid", "order", o.ID, "pack", o.Pack, "gems", o.Gems, "coin", o.Coin, "ref", p.Ref)
			case o.Status != "paid":
				s.log.Warn("a payment doesn't cover its order", "order", o.ID, "ref", p.Ref, "got", o.Got, "need", o.Units, "coin", o.Coin)
			}
		}
		from = to + 1
	}
	return from, nil
}
