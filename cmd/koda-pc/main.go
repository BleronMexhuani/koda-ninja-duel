// Command koda-pc is the game as a program for one PC. It carries the whole
// client, runs the game on this computer and opens it in a window of its own.
// Nothing has to be installed, and it works without a connection. With -server
// it plays against other people on a game server instead.
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"log/slog"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/api"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
	"github.com/BleronMexhuani/koda-ninja-duel/web"
)

// server is the address of the shared game server. Set it when building, with
// -ldflags "-X main.server=https://…", for an app that plays online by default.
var server = ""

func main() {
	o := options{}
	flag.StringVar(&o.server, "server", server, "address of a game server, to play against other people")
	flag.IntVar(&o.port, "port", 47811, "port the game uses on this computer")
	flag.BoolVar(&o.window, "window", false, "start in a window instead of full screen")
	flag.BoolVar(&o.quiet, "no-window", false, "only run the game, and open no window")
	flag.StringVar(&o.dir, "dir", "", "folder for the save file (default: the user's settings folder)")
	flag.Parse()
	if err := run(o); err != nil {
		tell("Koda can't start", err.Error())
		os.Exit(1)
	}
}

var errNoBrowser = errors.New("the game needs Microsoft Edge or Google Chrome on this computer")

type options struct {
	server, dir   string
	port          int
	window, quiet bool
}

func run(o options) error {
	if o.dir == "" {
		base, err := os.UserConfigDir()
		if err != nil {
			return err
		}
		o.dir = filepath.Join(base, "Koda")
	}
	if err := os.MkdirAll(o.dir, 0o700); err != nil {
		return err
	}
	logFile, err := os.Create(filepath.Join(o.dir, "koda.log"))
	if err != nil {
		return err
	}
	defer logFile.Close()
	log := slog.New(slog.NewTextHandler(logFile, &slog.HandlerOptions{Level: slog.LevelWarn}))

	host := fmt.Sprintf("127.0.0.1:%d", o.port)
	page := "http://" + host + "/?solo"
	if o.server != "" {
		page = "http://" + host + "/?app"
	}
	l, err := net.Listen("tcp", host)
	if err != nil {
		if !o.quiet && isKoda(host) { // the game is running already: bring up a window for it
			if w := open(page, o); w != nil {
				return w.Run()
			}
			return errNoBrowser
		}
		return fmt.Errorf("port %d on this computer is in use by another program: %w", o.port, err)
	}
	defer l.Close()

	var h http.Handler
	stop := func() {}
	if o.server != "" {
		u, err := url.Parse(o.server)
		if err != nil || u.Host == "" || (u.Scheme != "http" && u.Scheme != "https") {
			return fmt.Errorf("%q is not the address of a game server", o.server)
		}
		h = api.NewRemote(u, web.Static(), log)
	} else {
		save, err := store.OpenSave(filepath.Join(o.dir, "save.json"))
		if err != nil {
			return err
		}
		game := api.New(save, api.Config{Solo: true}, web.Static(), log)
		h, stop = game, game.Close
	}
	srv := &http.Server{Handler: mark(api.OnlyHost(host, h)), ReadHeaderTimeout: 5 * time.Second}
	srv.RegisterOnShutdown(stop)
	failed := make(chan error, 1)
	go func() { failed <- srv.Serve(l) }()

	closed := make(chan error, 1)
	if !o.quiet {
		w := open(page, o)
		if w == nil {
			return errNoBrowser
		}
		go func() { closed <- w.Run() }()
	}
	select {
	case err := <-failed:
		return err
	case err := <-closed:
		if err != nil {
			log.Warn("window", "err", err)
		}
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	_ = srv.Shutdown(ctx)
	return nil
}

const markHeader = "X-Koda-Pc"

func mark(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set(markHeader, "1")
		next.ServeHTTP(w, r)
	})
}

func isKoda(host string) bool {
	c := http.Client{Timeout: 2 * time.Second}
	r, err := c.Get("http://" + host + "/manifest.webmanifest")
	if err != nil {
		return false
	}
	r.Body.Close()
	return r.Header.Get(markHeader) != ""
}

// open prepares the game's own window: a browser without tabs or address bar,
// with its own profile and the strong graphics card.
func open(page string, o options) *exec.Cmd {
	for _, exe := range browsers() {
		if _, err := os.Stat(exe); err != nil {
			continue
		}
		args := []string{"--app=" + page, "--user-data-dir=" + filepath.Join(o.dir, "window"), "--force-high-performance-gpu",
			"--no-first-run", "--no-default-browser-check", "--disable-background-mode", "--disable-extensions", "--disable-sync",
			"--hide-crash-restore-bubble", "--autoplay-policy=no-user-gesture-required", "--disable-pinch", "--overscroll-history-navigation=0"}
		if o.window {
			args = append(args, "--window-size=1600,900")
		} else {
			args = append(args, "--start-fullscreen")
		}
		return exec.Command(exe, args...)
	}
	return nil
}
