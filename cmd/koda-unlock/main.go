// Command koda-unlock opens everything in the game for one account that exists
// already. It works on the database, so only whoever runs the server can use it.
//
//	DATABASE_URL=... koda-unlock -name Somebody -ryo 1000000 -gems 1000000 -tokens 1000000
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"os"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run() error {
	name := flag.String("name", "", "username of the account")
	var want game.Purse
	flag.IntVar(&want.Ryo, "ryo", 1_000_000, "fill the ryo up to this")
	flag.IntVar(&want.Gems, "gems", 1_000_000, "fill the gems up to this")
	flag.IntVar(&want.Tokens, "tokens", 1_000_000, "fill the tokens up to this")
	flag.Parse()
	if *name == "" || os.Getenv("DATABASE_URL") == "" {
		return errors.New("say who with -name, and where with DATABASE_URL")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	st, err := store.Open(ctx, os.Getenv("DATABASE_URL"))
	if err != nil {
		return err
	}
	defer st.DB.Close()
	p, err := st.PlayerByUsername(ctx, *name)
	if err != nil {
		return err
	}
	if err := st.Everything(ctx, p.ID, want); err != nil {
		return err
	}
	if p, err = st.PlayerByID(ctx, p.ID); err != nil {
		return err
	}
	fmt.Printf("%s: level %d, %d ryo, %d gems, %d tokens, everything open\n", p.Username, p.Level, p.Ryo, p.Gems, p.Tokens)
	return nil
}
