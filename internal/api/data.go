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

	Techniques(ctx context.Context, playerID int64) (map[string]store.Owned, error)
	Loadout(ctx context.Context, playerID int64) ([]game.MoveSlot, error)
	Buy(ctx context.Context, playerID int64, t game.Technique) error
	Upgrade(ctx context.Context, playerID int64, t game.Technique) (int, error)
	SetLoadout(ctx context.Context, playerID int64, ids []string) error
	Items(ctx context.Context, playerID int64) (map[string]bool, error)
	BuyItem(ctx context.Context, playerID int64, it game.Item) error
	SetLook(ctx context.Context, playerID int64, l game.Look) error

	Clears(ctx context.Context, playerID int64) (map[string]store.Clears, error)
	Record(ctx context.Context, playerID int64) (*game.Progress, error)
	Claim(ctx context.Context, playerID int64, kind, id string) (ryo, tokens int, err error)
	Train(ctx context.Context, p *store.Player, split map[string]int) error

	StartBattle(ctx context.Context, playerID int64, build func(p *game.Progress) (*game.State, error)) (string, error)
	ActiveBattle(ctx context.Context, playerID int64) (*store.BattleRow, error)
	WithBattle(ctx context.Context, playerID int64, battleID string,
		fn func(b *store.BattleRow, rec *game.Progress, firstClear bool, xpBefore int) (*store.Settlement, error)) error
	SettleDuel(ctx context.Context, mode, winner string, ranked bool, turns int, seats []store.DuelSeat) error
	Leaderboard(ctx context.Context, limit int) ([]store.LeaderRow, error)
}

var (
	_ Data = (*store.Store)(nil)
	_ Data = (*store.Save)(nil)
)
