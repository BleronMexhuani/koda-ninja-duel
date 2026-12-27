// Command server runs the Koda vs Varga game backend and serves the web client.
package main

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/api"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/chain"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
	"github.com/BleronMexhuani/koda-ninja-duel/web"
)

func main() {
	log := slog.New(slog.NewTextHandler(os.Stdout, nil))
	if err := run(log); err != nil {
		log.Error("server stopped", "err", err)
		os.Exit(1)
	}
}

func run(log *slog.Logger) error {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	dbURL := os.Getenv("DATABASE_URL")
	if dbURL == "" {
		return errors.New("DATABASE_URL is not set, e.g. postgres://koda:koda@localhost:5432/koda?sslmode=disable")
	}
	st, err := store.Open(ctx, dbURL)
	if err != nil {
		return err
	}
	defer st.DB.Close()
	if err := st.Migrate(ctx); err != nil {
		return err
	}
	go func() {
		for {
			select {
			case <-ctx.Done():
				return
			case <-time.After(time.Hour):
				if err := st.PurgeSessions(ctx); err != nil {
					log.Warn("purge sessions", "err", err)
				}
			}
		}
	}()

	cfg := api.Config{
		SecureCookies: os.Getenv("COOKIE_SECURE") == "true",
		TrustProxy:    os.Getenv("TRUST_PROXY") == "true",
		Payments:      os.Getenv("PAYMENTS"),
		NoGuests:      os.Getenv("GUESTS") == "closed",
	}
	switch cfg.Payments {
	case "":
	case "test":
		log.Warn("PAYMENTS=test: anybody with an account gets gems without paying. Only for trying the shop out")
	default:
		return fmt.Errorf("PAYMENTS=%q is not known, leave it out or use \"test\"", cfg.Payments)
	}
	if file := os.Getenv("CRYPTO"); file != "" {
		if cfg.Chain, err = chain.Open(ctx, file); err != nil {
			return fmt.Errorf("CRYPTO: %w", err)
		}
		to, _ := cfg.Chain.Treasury(ctx)
		log.Info("crypto is accepted", "network", cfg.Chain.Name, "treasury", to, "test", cfg.Chain.Test)
	}
	handler := api.New(st, cfg, web.Static(), log)
	go handler.Watch(ctx)
	addr := os.Getenv("HOST") + ":" + envOr("PORT", "8080") // HOST=127.0.0.1 behind a tunnel or proxy on the same machine
	srv := &http.Server{
		Addr:              addr,
		Handler:           handler,
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       15 * time.Second,
		WriteTimeout:      30 * time.Second,
		IdleTimeout:       60 * time.Second,
	}
	srv.RegisterOnShutdown(handler.Close)
	errc := make(chan error, 1)
	go func() {
		log.Info("listening", "addr", addr)
		errc <- srv.ListenAndServe()
	}()
	select {
	case err := <-errc:
		return err
	case <-ctx.Done():
	}
	log.Info("shutting down")
	shutdown, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	return srv.Shutdown(shutdown)
}

func envOr(k, def string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return def
}
