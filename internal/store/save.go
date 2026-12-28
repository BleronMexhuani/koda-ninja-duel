package store

import (
	"cmp"
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"maps"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
)

// Save keeps everything in one file on the player's own computer. The PC app
// uses it to run the whole game without a database or a connection. It offers
// the same methods as Store.
type Save struct {
	mu   sync.Mutex
	path string
	d    *saveData
}

type saveData struct {
	Version  int                    `json:"version"`
	NextID   int64                  `json:"nextId"`
	Last     int64                  `json:"last,omitempty"` // who played last on this computer
	Players  map[int64]*savePlayer  `json:"players"`
	Sessions map[string]saveSession `json:"sessions"`
}

type saveSession struct {
	Player  int64     `json:"player"`
	Expires time.Time `json:"expires"`
}

type savePlayer struct {
	Player
	Hash       string               `json:"hash,omitempty"`
	Created    time.Time            `json:"created"`
	Progress   game.Progress        `json:"progress"`
	Techniques map[string]*saveTech `json:"techniques"`
	Items      map[string]bool      `json:"items"`
	Clears     map[string]Clears    `json:"clears"`
	Battle     *saveBattle          `json:"battle,omitempty"`
}

type saveTech struct {
	Rank int  `json:"rank"`
	Slot *int `json:"slot,omitempty"`
}

type saveBattle struct {
	ID    string     `json:"id"`
	State game.State `json:"state"`
}

// OpenSave reads the save file, or starts a new one. If the file is damaged,
// for example after a power cut, the copy from the change before it is used.
func OpenSave(path string) (*Save, error) {
	s := &Save{path: path}
	var first error
	for _, p := range []string{path, path + ".bak"} {
		body, err := os.ReadFile(p)
		if err == nil {
			d := &saveData{}
			if err = json.Unmarshal(body, d); err == nil && d.Players != nil {
				s.d = d
				return s, nil
			}
			err = fmt.Errorf("%s can't be read: %w", p, cmp.Or(err, errors.New("no players in it")))
		}
		if !errors.Is(err, fs.ErrNotExist) && first == nil {
			first = err
		}
	}
	if first != nil {
		return nil, first
	}
	s.d = &saveData{Version: 1, NextID: 1, Players: map[int64]*savePlayer{}, Sessions: map[string]saveSession{}}
	return s, os.MkdirAll(filepath.Dir(path), 0o700)
}

// change runs fn on a copy and keeps the copy only if fn succeeds and it is
// safely on disk, so a failed purchase or a full disk never leaves half a change.
func (s *Save) change(fn func(d *saveData) error) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	body, err := json.Marshal(s.d)
	if err != nil {
		return err
	}
	next := &saveData{}
	if err := json.Unmarshal(body, next); err != nil {
		return err
	}
	if next.Sessions == nil {
		next.Sessions = map[string]saveSession{}
	}
	if err := fn(next); err != nil {
		return err
	}
	if body, err = json.Marshal(next); err != nil {
		return err
	}
	tmp := s.path + ".new"
	f, err := os.OpenFile(tmp, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o600)
	if err != nil {
		return err
	}
	_, err = f.Write(body)
	err = cmp.Or(err, f.Sync(), f.Close())
	if err != nil {
		return err
	}
	if err := move(s.path, s.path+".bak"); err != nil && !errors.Is(err, fs.ErrNotExist) {
		return err
	}
	if err := move(tmp, s.path); err != nil {
		return err
	}
	s.d = next
	return nil
}

// move renames a file. A virus scanner may hold a fresh file for a moment, so it tries again for a while.
func move(from, to string) (err error) {
	for range 25 {
		if err = os.Rename(from, to); err == nil || errors.Is(err, fs.ErrNotExist) {
			return err
		}
		time.Sleep(20 * time.Millisecond)
	}
	return err
}

func (d *saveData) player(id int64) (*savePlayer, error) {
	p := d.Players[id]
	if p == nil {
		return nil, ErrNotFound
	}
	return p, nil
}

func (d *saveData) byName(name string) *savePlayer {
	for _, p := range d.Players {
		if strings.EqualFold(p.Username, name) {
			return p
		}
	}
	return nil
}

// with runs fn on one player inside a change.
func (s *Save) with(id int64, fn func(p *savePlayer) error) error {
	return s.change(func(d *saveData) error {
		p, err := d.player(id)
		if err != nil {
			return err
		}
		return fn(p)
	})
}

// read runs fn on one player without changing anything.
func (s *Save) read(id int64, fn func(p *savePlayer)) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	p, err := s.d.player(id)
	if err == nil {
		fn(p)
	}
	return err
}

func (p *savePlayer) view(id int64) *Player {
	v := p.Player
	v.ID, v.hash = id, p.Hash
	v.derive()
	return &v
}

func (p *savePlayer) spend(cost game.Purse) error {
	if p.Ryo < cost.Ryo || p.Tokens < cost.Tokens || p.Gems < cost.Gems {
		return short(cost)
	}
	p.earn(cost.Minus())
	return nil
}

func (p *savePlayer) earn(got game.Purse) {
	p.Ryo += got.Ryo
	p.Tokens += got.Tokens
	p.Gems += got.Gems
}

func (p *savePlayer) record() *game.Progress {
	p.Progress.Roll(time.Now())
	return &p.Progress
}

// Ping reports whether the data can be reached. A file always can.
func (s *Save) Ping(context.Context) error { return nil }

// LastPlayer is whoever played last on this computer, so the app opens where they left off.
func (s *Save) LastPlayer(ctx context.Context) (*Player, error) {
	s.mu.Lock()
	id := s.d.Last
	s.mu.Unlock()
	return s.PlayerByID(ctx, id)
}

// NameGuest gives a guest a real name and password. Everything they earned stays.
func (s *Save) NameGuest(ctx context.Context, playerID int64, username, hash string) (*Player, error) {
	err := s.change(func(d *saveData) error {
		p, err := d.player(playerID)
		if err != nil {
			return err
		}
		if !p.Guest {
			return ErrNotFound
		}
		if o := d.byName(username); o != nil && o != p {
			return ErrUsernameTaken
		}
		p.Username, p.Hash, p.Guest = username, hash, false
		p.Gems += game.WelcomeGems
		return nil
	})
	if err != nil {
		return nil, err
	}
	return s.PlayerByID(ctx, playerID)
}

// CreatePlayer makes a player with the starting purse and techniques.
func (s *Save) CreatePlayer(ctx context.Context, username, hash string, guest bool) (*Player, error) {
	var id int64
	err := s.change(func(d *saveData) error {
		if d.byName(username) != nil {
			return ErrUsernameTaken
		}
		id = d.NextID
		d.NextID++
		p := &savePlayer{Player: Player{Username: username, Ryo: game.StartingRyo, Gems: welcome(guest), Look: game.DefaultLook, Rating: 1000, Guest: guest},
			Hash: hash, Created: time.Now(), Techniques: map[string]*saveTech{}, Items: map[string]bool{}, Clears: map[string]Clears{}}
		for i, tid := range game.StarterLoadout {
			t := &saveTech{Rank: 1}
			if slot := i - 1; tid != game.Strike {
				t.Slot = &slot
			}
			p.Techniques[tid] = t
		}
		d.Players[id] = p
		return nil
	})
	if err != nil {
		return nil, err
	}
	return s.PlayerByID(ctx, id)
}

func (s *Save) PlayerByID(_ context.Context, id int64) (out *Player, err error) {
	err = s.read(id, func(p *savePlayer) { out = p.view(id) })
	return out, err
}

func (s *Save) PlayerByUsername(_ context.Context, username string) (*Player, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	for id, p := range s.d.Players {
		if strings.EqualFold(p.Username, username) {
			return p.view(id), nil
		}
	}
	return nil, ErrNotFound
}

func (s *Save) CreateSession(_ context.Context, tokenHash []byte, playerID int64, ttl time.Duration) error {
	return s.change(func(d *saveData) error {
		for k, x := range d.Sessions {
			if time.Now().After(x.Expires) {
				delete(d.Sessions, k)
			}
		}
		d.Sessions[hex.EncodeToString(tokenHash)] = saveSession{Player: playerID, Expires: time.Now().Add(ttl)}
		d.Last = playerID
		return nil
	})
}

func (s *Save) PlayerBySession(ctx context.Context, tokenHash []byte) (*Player, error) {
	s.mu.Lock()
	x, ok := s.d.Sessions[hex.EncodeToString(tokenHash)]
	s.mu.Unlock()
	if !ok || time.Now().After(x.Expires) {
		return nil, ErrNotFound
	}
	return s.PlayerByID(ctx, x.Player)
}

// RenewSession has nothing to do on this computer: sessions here do not run out.
func (s *Save) RenewSession(context.Context, []byte, time.Duration) (bool, error) { return false, nil }

// DeleteSession logs a player out, and the app then asks who is playing.
func (s *Save) DeleteSession(_ context.Context, tokenHash []byte) error {
	return s.change(func(d *saveData) error {
		delete(d.Sessions, hex.EncodeToString(tokenHash))
		d.Last = 0
		return nil
	})
}

func (p *savePlayer) owned() map[string]Owned {
	out := map[string]Owned{}
	for id, t := range p.Techniques {
		o := Owned{ID: id, Rank: t.Rank}
		if t.Slot != nil {
			v := *t.Slot
			o.Slot = &v
		}
		out[id] = o
	}
	return out
}

func (s *Save) Techniques(_ context.Context, playerID int64) (out map[string]Owned, err error) {
	err = s.read(playerID, func(p *savePlayer) { out = p.owned() })
	return out, err
}

func (s *Save) Loadout(_ context.Context, playerID int64) ([]game.MoveSlot, error) {
	var ids []string
	var out []game.MoveSlot
	err := s.read(playerID, func(p *savePlayer) {
		for id, t := range p.Techniques {
			if t.Slot != nil && id != game.Strike {
				ids = append(ids, id)
			}
		}
		slices.SortFunc(ids, func(a, b string) int { return *p.Techniques[a].Slot - *p.Techniques[b].Slot })
		if p.Techniques[game.Strike] != nil {
			ids = append([]string{game.Strike}, ids...)
		}
		for _, id := range ids {
			out = append(out, game.MoveSlot{ID: id, Rank: p.Techniques[id].Rank})
		}
	})
	return out, err
}

func (s *Save) Buy(_ context.Context, playerID int64, t game.Technique, cost game.Purse) error {
	return s.with(playerID, func(p *savePlayer) error {
		if p.Techniques[t.ID] != nil {
			return ErrOwned
		}
		if err := p.spend(cost); err != nil {
			return err
		}
		p.teach(t.ID)
		return nil
	})
}

// teach adds a technique and equips it in the first free slot, if there is one.
func (p *savePlayer) teach(id string) {
	if p.Techniques[id] != nil {
		return
	}
	used := map[int]bool{}
	for id, o := range p.Techniques {
		if o.Slot != nil && id != game.Strike {
			used[*o.Slot] = true
		}
	}
	n := &saveTech{Rank: 1}
	for i := range game.MaxSlots {
		if !used[i] {
			n.Slot = &i
			break
		}
	}
	p.Techniques[id] = n
}

func (s *Save) Upgrade(_ context.Context, playerID int64, t game.Technique) (rank int, err error) {
	err = s.with(playerID, func(p *savePlayer) error {
		o := p.Techniques[t.ID]
		if o == nil {
			return ErrNotFound
		}
		rank = o.Rank
		if rank >= game.MaxRank {
			return ErrMaxRank
		}
		if err := p.spend(game.Purse{Ryo: game.UpgradeCost(t, rank)}); err != nil {
			return err
		}
		o.Rank++
		rank = o.Rank
		return nil
	})
	return rank, err
}

func (s *Save) SetLoadout(_ context.Context, playerID int64, ids []string) error {
	return s.with(playerID, func(p *savePlayer) error {
		for _, t := range p.Techniques {
			t.Slot = nil
		}
		for i, id := range ids {
			t := p.Techniques[id]
			if t == nil {
				return fmt.Errorf("you don't own %q", id)
			}
			t.Slot = &i
		}
		return nil
	})
}

func (s *Save) Clears(_ context.Context, playerID int64) (map[string]Clears, error) {
	out := map[string]Clears{}
	err := s.read(playerID, func(p *savePlayer) { maps.Copy(out, p.Clears) })
	return out, err
}

func (s *Save) Items(_ context.Context, playerID int64) (map[string]bool, error) {
	out := map[string]bool{}
	err := s.read(playerID, func(p *savePlayer) { maps.Copy(out, p.Items) })
	return out, err
}

func (s *Save) BuyItem(_ context.Context, playerID int64, it game.Item) error {
	return s.with(playerID, func(p *savePlayer) error {
		if p.Items[it.ID] {
			return ErrOwned
		}
		if p.Items == nil {
			p.Items = map[string]bool{}
		}
		p.Items[it.ID] = true
		return p.spend(game.Purse{Ryo: it.Price, Tokens: it.Tokens})
	})
}

func (s *Save) SetLook(_ context.Context, playerID int64, l game.Look) error {
	return s.with(playerID, func(p *savePlayer) error {
		if err := l.Check(p.Items, l); err != nil {
			return err
		}
		p.Look = l
		return nil
	})
}

// Record returns what a player has done so far.
func (s *Save) Record(_ context.Context, playerID int64) (*game.Progress, error) {
	var body []byte
	if err := s.read(playerID, func(p *savePlayer) { body, _ = json.Marshal(p.Progress) }); err != nil {
		return nil, err
	}
	return readRecord(body)
}

func (s *Save) Claim(_ context.Context, playerID int64, kind, id string) (got game.Purse, err error) {
	err = s.with(playerID, func(p *savePlayer) (err error) {
		if got, err = p.record().Claim(playerID, kind, id); err != nil {
			return err
		}
		p.earn(got)
		return nil
	})
	return got, err
}

func (s *Save) Shape(_ context.Context, v *Player, split map[string]int) error {
	return s.with(v.ID, func(p *savePlayer) error { return p.record().Shape(v.Level, split) })
}

func (s *Save) Pack(_ context.Context, v *Player, ids []string) error {
	return s.with(v.ID, func(p *savePlayer) error { return p.record().Pack(ids) })
}

func (s *Save) Train(_ context.Context, v *Player, split map[string]int) error {
	return s.with(v.ID, func(p *savePlayer) error { return p.record().Train(v.Level, split) })
}

func (s *Save) StartBattle(_ context.Context, playerID int64, build func(p *game.Progress) (*game.State, error)) (string, error) {
	raw := make([]byte, 16)
	if _, err := rand.Read(raw); err != nil {
		return "", err
	}
	id := fmt.Sprintf("%x-%x-%x-%x-%x", raw[:4], raw[4:6], raw[6:8], raw[8:10], raw[10:])
	return id, s.with(playerID, func(p *savePlayer) error {
		rec := p.record()
		if p.Battle != nil { // walking away from a fight counts as a loss
			rec.Abandon(p.Battle.State.MissionID)
			p.Losses++
			p.Battle = nil
		}
		st, err := build(rec)
		if err != nil {
			return err
		}
		p.Battle = &saveBattle{ID: id, State: *st}
		return nil
	})
}

func (p *savePlayer) battle(playerID int64) (*BattleRow, error) {
	if p.Battle == nil {
		return nil, ErrNotFound
	}
	body, err := json.Marshal(p.Battle.State)
	if err != nil {
		return nil, err
	}
	b := &BattleRow{ID: p.Battle.ID, PlayerID: playerID, MissionID: p.Battle.State.MissionID, Status: "active"}
	return b, json.Unmarshal(body, &b.State)
}

func (s *Save) ActiveBattle(_ context.Context, playerID int64) (b *BattleRow, err error) {
	if e := s.read(playerID, func(p *savePlayer) { b, err = p.battle(playerID) }); e != nil {
		return nil, e
	}
	return b, err
}

func (s *Save) WithBattle(_ context.Context, playerID int64, battleID string,
	fn func(b *BattleRow, rec *game.Progress, firstClear bool, xpBefore int) (*Settlement, error)) error {
	return s.with(playerID, func(p *savePlayer) error {
		b, err := p.battle(playerID)
		if err != nil {
			return err
		}
		if b.ID != battleID {
			return ErrNotFound
		}
		set, err := fn(b, p.record(), p.Clears[b.MissionID].Clears == 0, p.XP)
		if err != nil {
			return err
		}
		if set == nil {
			p.Battle.State = b.State
			return nil
		}
		p.Battle = nil
		p.Ryo += set.Ryo
		p.Tokens += set.Tokens
		p.Gems += set.Gems
		p.XP += set.XP
		if !set.Won {
			p.Losses++
			return nil
		}
		p.Wins++
		if !strings.Contains(b.MissionID, ":") { // floors and hunts live in the record
			c := p.Clears[b.MissionID]
			c.Clears++
			if c.BestTurns == nil || *c.BestTurns > set.Turns {
				c.BestTurns = &set.Turns
			}
			if p.Clears == nil {
				p.Clears = map[string]Clears{}
			}
			p.Clears[b.MissionID] = c
		}
		return nil
	})
}

// SettleDuel pays every player of a finished duel.
func (s *Save) SettleDuel(_ context.Context, _, _ string, _ bool, _ int, seats []DuelSeat) error {
	return s.change(func(d *saveData) error {
		for _, x := range seats {
			if x.PlayerID == 0 {
				continue
			}
			p, err := d.player(x.PlayerID)
			if err != nil {
				return err
			}
			p.record().Count(x.Did)
			p.Ryo += x.Ryo
			p.Tokens += x.Tokens
			p.XP += x.XP
			p.Rating = max(0, p.Rating+x.Rating)
			if x.Won {
				p.DuelWins++
			} else {
				p.DuelLosses++
			}
		}
		return nil
	})
}

func (s *Save) Leaderboard(_ context.Context, limit int) ([]LeaderRow, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	var out []LeaderRow
	for _, p := range s.d.Players {
		r := LeaderRow{Username: p.Username, XP: p.XP, Wins: p.Wins, Rating: p.Rating, Duels: p.DuelWins, Floor: p.Progress.Paid, Member: p.view(0).Member, Grade: p.Progress.Grade()}
		for _, c := range p.Clears {
			if c.Clears > 0 {
				r.Clears++
			}
		}
		r.Level, _, _ = game.LevelFromXP(r.XP)
		out = append(out, r)
	}
	slices.SortFunc(out, func(a, b LeaderRow) int {
		return cmp.Or(b.Rating-a.Rating, b.XP-a.XP, b.Wins-a.Wins, strings.Compare(a.Username, b.Username))
	})
	return out[:min(limit, len(out))], nil
}
