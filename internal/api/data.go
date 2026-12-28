package api

import (
	"context"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// Data is where players and their fights are kept: a PostgreSQL database for a
// server many people share, or one file for the PC app.
type Data interface {
	Ping(ctx context.Context) error

	CreatePlayer(ctx context.Context, username, hash string, guest bool) (*store.Player, error)
	NameGuest(ctx context.Context, playerID int64, username, hash string) (*store.Player, error)
	PlayerByID(ctx context.Context, id int64) (*store.Player, error)
	PlayerByUsername(ctx context.Context, username string) (*store.Player, error)
	CreateSession(ctx context.Context, tokenHash []byte, playerID int64, ttl time.Duration) error
	PlayerBySession(ctx context.Context, tokenHash []byte) (*store.Player, error)
	DeleteSession(ctx context.Context, tokenHash []byte) error
	RenewSession(ctx context.Context, tokenHash []byte, ttl time.Duration) (bool, error)

	Techniques(ctx context.Context, playerID int64) (map[string]store.Owned, error)
	Loadout(ctx context.Context, playerID int64) ([]game.MoveSlot, error)
	Buy(ctx context.Context, playerID int64, t game.Technique, cost game.Purse) error
	Upgrade(ctx context.Context, playerID int64, t game.Technique) (int, error)
	SetLoadout(ctx context.Context, playerID int64, ids []string) error
	Items(ctx context.Context, playerID int64) (map[string]bool, error)
	BuyItem(ctx context.Context, playerID int64, it game.Item) error
	SetLook(ctx context.Context, playerID int64, l game.Look) error
	Workshop(ctx context.Context, playerID int64, item string, fn store.Work) error

	Clears(ctx context.Context, playerID int64) (map[string]store.Clears, error)
	Record(ctx context.Context, playerID int64) (*game.Progress, error)
	Claim(ctx context.Context, playerID int64, kind, id string) (game.Purse, error)
	Train(ctx context.Context, p *store.Player, split map[string]int) error
	Shape(ctx context.Context, p *store.Player, split map[string]int) error
	Pack(ctx context.Context, p *store.Player, ids []string) error
	Deal(ctx context.Context, playerID int64, reason, ref string, fn func(p *store.Player, rec *game.Progress, owned map[string]store.Owned) (store.Change, error)) error

	Swap(ctx context.Context, playerID int64, x game.Swap) error
	Join(ctx context.Context, playerID int64, p game.Plan) (time.Time, error)
	Stipend(ctx context.Context, playerID int64) (game.Purse, error)
	Keep(ctx context.Context, p *store.Player, n int, ids []string) error

	StartBattle(ctx context.Context, playerID int64, build func(p *game.Progress) (*game.State, error)) (string, error)
	ActiveBattle(ctx context.Context, playerID int64) (*store.BattleRow, error)
	WithBattle(ctx context.Context, playerID int64, battleID string,
		fn func(b *store.BattleRow, rec *game.Progress, firstClear bool, xpBefore int) (*store.Settlement, error)) error
	SettleDuel(ctx context.Context, mode, winner string, ranked bool, turns int, seats []store.DuelSeat) error
	Friends(ctx context.Context, playerID int64) ([]store.Friend, error)
	Befriend(ctx context.Context, playerID int64, name string) error
	Unfriend(ctx context.Context, playerID int64, name string) error
	Standby(ctx context.Context, playerID int64, ally string) error
	Thank(ctx context.Context, name, caller string) error
	Leaderboard(ctx context.Context, limit int) ([]store.LeaderRow, error)
}

// Orders is where orders for real money are kept. Only a server with accounts
// has them; the game on one computer sells nothing.
type Orders interface {
	NewOrder(ctx context.Context, playerID int64, p game.Pack, provider string) (*store.Order, error)
	PayOrder(ctx context.Context, id, provider, ref string) (o *store.Order, first bool, err error)
}

var (
	_ Orders = (*store.Store)(nil)

	_ Data = (*store.Store)(nil)
	_ Data = (*store.Save)(nil)
)
