package api

import (
	"context"
	cryptorand "crypto/rand"
	"encoding/json"
	"errors"
	"log/slog"
	"math"
	"math/rand/v2"
	"net/http"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// The arena keeps live duels in memory. Players ask for news and get an answer as
// soon as there is some, which works through every proxy and tunnel. Results are written to the database when a duel ends.

const (
	turnTime     = 30 * time.Second
	perEventTime = 3200 * time.Millisecond // room for the client to animate a move
	botDelay     = 900 * time.Millisecond
	fillAfter    = 40 * time.Second // how long a public room waits for people before bots sit down
	soloFill     = 2 * time.Second  // the same when nobody else can come
	roomIdle     = 15 * time.Minute
	goneAfter    = 30 * time.Second // a waiting player who asks for nothing this long has closed the page
	earlyTurns   = 4                // whoever walks out before this round leaves nothing to win
	pairLimit    = 5                // duels a day against the same person that count for the ranking
	maxMissed    = 2                // turns a player may sleep through before a bot takes over
	pollTime     = 20 * time.Second // how long a request for news waits, well below what proxies allow
	keepNews     = 64               // messages a seat remembers for a player who lost the connection for a moment
	hereFor      = 75 * time.Second // someone who asked for anything this recently counts as online
)

type settleFunc func(ctx context.Context, mode, winner string, ranked bool, turns int, seats []store.DuelSeat) error

type arena struct {
	mu     sync.Mutex
	rooms  map[string]*room
	where  map[int64]*room     // player -> room
	here   map[int64]time.Time // player -> last request
	settle settleFunc
	log    *slog.Logger
	closed bool
	pairs  map[[2]int64]int // how often two people met today
	day    string
	past   map[string]pastRoom // rooms that are gone, for links that are opened late

	turn, anim, bot, fill time.Duration // overridable in tests
}

type seat struct {
	side     string
	playerID int64
	name     string
	look     game.Look
	level    int
	rating   int
	moves    []game.MoveSlot
	paths    game.Paths
	body     game.Body
	pouch    []string
	member   bool
	grade    int
	title    string
	lent     bool // plays with borrowed techniques
	bot      bool // nobody behind it, or its player left or fell asleep
	left     bool
	missed   int
	again    bool // wants a rematch
	did      game.Counters
	news     []json.RawMessage // the latest messages, newest last
	told     int               // how many there were in all
	bell     chan struct{}     // closed when something happens; nil while nobody waits for it
	asked    time.Time         // when its player last asked for news
}

type room struct {
	code     string
	mode     string
	private  bool
	host     int64
	opener   string  // who made it
	seats    []*seat // game.DuelSides order; nil when free
	duel     *game.Duel
	state    string // "lobby", "play" or "over"
	withBots bool
	deadline time.Time
	fillAt   time.Time // when bots take the free seats of a public room
	step     int       // bumps on every change of turn, so stale timers do nothing
	touched  time.Time
}

func newArena(settle settleFunc, log *slog.Logger) *arena {
	a := &arena{rooms: map[string]*room{}, where: map[int64]*room{}, here: map[int64]time.Time{}, past: map[string]pastRoom{}, settle: settle, log: log, turn: turnTime, anim: perEventTime, bot: botDelay, fill: fillAfter}
	go func() {
		for range time.Tick(time.Minute) {
			if !a.sweep() {
				return
			}
		}
	}()
	return a
}

// close ends every stream so the server can shut down.
func (a *arena) close() {
	a.mu.Lock()
	defer a.mu.Unlock()
	a.closed = true
	for _, r := range a.rooms {
		a.drop(r)
	}
}

func (a *arena) sweep() bool {
	a.mu.Lock()
	defer a.mu.Unlock()
	for _, r := range a.rooms {
		if r.state != "play" && time.Since(r.touched) > roomIdle && !r.waitedFor() {
			a.drop(r)
		}
	}
	for id, t := range a.here {
		if time.Since(t) > hereFor {
			delete(a.here, id)
		}
	}
	for code, p := range a.past {
		if time.Since(p.at) > pastFor {
			delete(a.past, code)
		}
	}
	return !a.closed
}

func (a *arena) drop(r *room) {
	a.remember(r)
	delete(a.rooms, r.code)
	r.step++
	for _, s := range r.seats {
		if s == nil {
			continue
		}
		if a.where[s.playerID] == r {
			delete(a.where, s.playerID)
		}
		s.ring()
	}
}

// ---------- views ----------

type seatView struct {
	Side   string    `json:"side"`
	Name   string    `json:"name"`
	Look   game.Look `json:"look"`
	Level  int       `json:"level"`
	Rating int       `json:"rating"`
	Member bool      `json:"member,omitempty"`
	Grade  int       `json:"grade,omitempty"`
	Title  string    `json:"title,omitempty"`
	Bot    bool      `json:"bot"`
	Host   bool      `json:"host"`
	Online bool      `json:"online"`
	Again  bool      `json:"again,omitempty"`
	Left   bool      `json:"left,omitempty"`
	Lent   bool      `json:"lent,omitempty"`
}

type roomView struct {
	Code     string      `json:"code"`
	Mode     string      `json:"mode"`
	Private  bool        `json:"private"`
	State    string      `json:"state"`
	You      string      `json:"you"`
	Host     bool        `json:"host"`
	Seats    []*seatView `json:"seats"`
	Duel     *game.Duel  `json:"duel,omitempty"`
	TimeLeft int64       `json:"timeLeft,omitempty"` // ms
	FillIn   int64       `json:"fillIn,omitempty"`   // ms until bots take the free seats
}

func (r *room) view(playerID int64) roomView {
	v := roomView{Code: r.code, Mode: r.mode, Private: r.private, State: r.state, Host: r.host == playerID, Duel: r.duel}
	for _, s := range r.seats {
		if s == nil {
			v.Seats = append(v.Seats, nil)
			continue
		}
		if s.playerID == playerID && !s.left {
			v.You = s.side
		}
		v.Seats = append(v.Seats, &seatView{Side: s.side, Name: s.name, Look: s.look, Level: s.level, Rating: s.rating, Member: s.member, Grade: s.grade, Title: s.title,
			Bot: s.bot, Host: s.playerID != 0 && s.playerID == r.host, Online: s.bell != nil || time.Since(s.asked) < 5*time.Second, Again: s.again, Left: s.left, Lent: s.lent})
	}
	if r.state == "lobby" && !r.fillAt.IsZero() {
		v.FillIn = max(1, time.Until(r.fillAt).Milliseconds())
	}
	if r.state == "play" {
		v.TimeLeft = max(0, time.Until(r.deadline).Milliseconds())
	}
	return v
}

func (r *room) seatOf(playerID int64) *seat {
	for _, s := range r.seats {
		if s != nil && s.playerID == playerID && !s.left {
			return s
		}
	}
	return nil
}

// tell leaves one message for a seat and wakes whoever waits for it.
func (s *seat) tell(kind string, v map[string]any) {
	v["type"] = kind
	b, err := json.Marshal(v)
	if err != nil {
		return
	}
	s.news = append(s.news, b)
	if n := len(s.news) - keepNews; n > 0 {
		s.news = slices.Delete(s.news, 0, n)
	}
	s.told++
	s.ring()
}

func (s *seat) ring() {
	if s.bell != nil {
		close(s.bell)
		s.bell = nil
	}
}

// since returns what a seat was told after message n, or false if that is not
// known any more and the player needs the whole picture again.
func (s *seat) since(n int) ([]json.RawMessage, bool) {
	missing := s.told - n
	if missing < 0 || missing > len(s.news) {
		return nil, false
	}
	return append([]json.RawMessage{}, s.news[len(s.news)-missing:]...), true // never null, the browser counts on a list
}

func (r *room) broadcast(kind string, extra map[string]any) {
	r.touched = time.Now()
	for _, s := range r.seats {
		if s == nil || s.playerID == 0 || s.left {
			continue
		}
		m := map[string]any{"room": r.view(s.playerID)}
		for k, v := range extra {
			m[k] = v
		}
		s.tell(kind, m)
	}
}

func (a *arena) has(playerID int64) bool {
	a.mu.Lock()
	defer a.mu.Unlock()
	return a.where[playerID] != nil
}

// ---------- lobby ----------

var (
	errInRoom   = errors.New("you are already in a room")
	errNoRoom   = errors.New("no open room with that code")
	errRoomFull = errors.New("that room is full")
	errNotHost  = errors.New("only the host can do that")
	errLobby    = errors.New("the duel has already started")
	errNotIn    = errors.New("you are not in a room")
)

const codeLetters = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

func (a *arena) newCode() string {
	for {
		b := make([]byte, 5)
		_, _ = cryptorand.Read(b)
		for i := range b {
			b[i] = codeLetters[int(b[i])%len(codeLetters)]
		}
		if _, old := a.past[string(b)]; a.rooms[string(b)] == nil && !old {
			return string(b)
		}
	}
}

func (a *arena) create(mode string, private bool, s *seat) (*room, error) {
	if a.where[s.playerID] != nil {
		return nil, errInRoom
	}
	r := &room{code: a.newCode(), mode: mode, private: private, host: s.playerID, opener: s.name, state: "lobby", seats: make([]*seat, len(game.DuelSides(mode))), touched: time.Now()}
	a.rooms[r.code] = r
	a.sit(r, 0, s)
	return r, nil
}

func (a *arena) sit(r *room, i int, s *seat) {
	s.side, s.asked = game.DuelSides(r.mode)[i], time.Now()
	r.seats[i] = s
	if s.playerID != 0 {
		a.where[s.playerID] = r
	}
}

func (a *arena) join(r *room, s *seat) error {
	if a.where[s.playerID] != nil {
		return errInRoom
	}
	if r.state != "lobby" {
		return errLobby
	}
	for i, x := range r.seats {
		if x == nil {
			a.sit(r, i, s)
			r.broadcast("room", nil)
			return nil
		}
	}
	return errRoomFull
}

func (r *room) full() bool {
	for _, s := range r.seats {
		if s == nil {
			return false
		}
	}
	return true
}

// tidy frees the seats of a public lobby whose players have closed the page, so
// nobody is sent into a duel against an empty chair. The caller holds the lock.
func (a *arena) tidy(r *room) {
	if r.private || r.state != "lobby" {
		return
	}
	left, gone := 0, false
	for i, s := range r.seats {
		switch {
		case s == nil || s.playerID == 0:
		case s.bell == nil && time.Since(s.asked) > goneAfter:
			r.seats[i], gone = nil, true
			delete(a.where, s.playerID)
		default:
			if left++; left == 1 {
				r.host = s.playerID
			}
		}
	}
	switch {
	case gone && left == 0:
		a.drop(r)
	case gone:
		r.broadcast("room", nil)
	}
}

// quick joins the longest-waiting public room of a mode, or opens one.
func (a *arena) quick(mode string, s *seat) (*room, error) {
	if a.where[s.playerID] != nil {
		return nil, errInRoom
	}
	var best *room
	for _, r := range a.rooms {
		a.tidy(r)
	}
	for _, r := range a.rooms {
		if !r.private && r.state == "lobby" && r.mode == mode && !r.full() && (best == nil || r.touched.Before(best.touched)) {
			best = r
		}
	}
	if best == nil {
		r, err := a.create(mode, false, s)
		if err == nil {
			a.fillLater(r)
		}
		return r, err
	}
	if err := a.join(best, s); err != nil {
		return nil, err
	}
	if best.full() {
		return best, a.start(best)
	}
	return best, nil
}

// fillLater starts a public room with bots if nobody else has come by then, so
// nobody waits for long. The caller holds the lock.
func (a *arena) fillLater(r *room) {
	r.fillAt = time.Now().Add(a.fill)
	time.AfterFunc(a.fill, func() {
		a.mu.Lock()
		defer a.mu.Unlock()
		if a.rooms[r.code] != r || r.state != "lobby" {
			return
		}
		if err := a.start(r); err != nil {
			a.log.Error("fill room", "err", err)
		}
	})
}

var botNames = []string{"Ash Echo", "Reed Echo", "Pine Echo", "Rain Echo"}

// botStyles are borrowed from the opponents of the missions.
var botStyles = []struct {
	who string
	kit []string
}{
	{"bandit", []string{"strike", "shuriken", "guard", "mountainfist", "windblade", "meditate", "bloodoath", "stonefang"}},
	{"acolyte", []string{"strike", "guard", "frostlance", "springrain", "stonefang", "shuriken", "purify", "glaciertomb"}},
	{"kunoichi", []string{"strike", "smoke", "moonslash", "umbrella", "meditate", "papercranes", "viperkiss", "swallowcut"}},
	{"yuki", []string{"strike", "frostlance", "glaciertomb", "tidewyrm", "bolt", "guard", "purify", "shuriken"}},
	{"varga", []string{"bolt", "skydrums", "guard", "thunderhawk", "strike", "meditate", "tidewyrm", "thunderstep"}},
	{"doku", []string{"strike", "viperkiss", "fireball", "quagmire", "shadowbind", "inkseal", "meditate", "magmajaws"}},
	{"kuro", []string{"strike", "crowveil", "butterflydream", "crowstorm", "puppetstrings", "phoenix", "emberheart", "meditate"}},
}

// botSeat makes a bot for seat i that looks like nobody already sitting there.
func botSeat(i int, taken []*seat, rng *rand.Rand) *seat {
	free := slices.Clone(botStyles)
	for _, t := range taken {
		if t != nil {
			look := t.look
			free = slices.DeleteFunc(free, func(b struct {
				who string
				kit []string
			}) bool {
				return game.Enemies[b.who].Look == look
			})
		}
	}
	style := free[rng.IntN(len(free))] // more styles than seats
	s := &seat{name: botNames[i%len(botNames)], look: game.Enemies[style.who].Look, level: 1, rating: 1000, bot: true, pouch: game.DefaultPouch}
	for _, id := range style.kit {
		s.moves = append(s.moves, game.MoveSlot{ID: id, Rank: 1})
	}
	return s
}

// start begins the duel, filling free seats with bots.
func (a *arena) start(r *room) error {
	if r.state != "lobby" {
		return errLobby
	}
	rng := newRNG()
	entries := make([]game.DuelEntry, len(r.seats))
	for i := range r.seats {
		if r.seats[i] == nil {
			a.sit(r, i, botSeat(i, r.seats, rng))
			r.withBots = true
		}
		s := r.seats[i]
		entries[i] = game.DuelEntry{Name: s.name, Look: s.look, Moves: s.moves, Paths: s.paths, Body: s.body, Pouch: s.pouch, Member: s.member, Grade: s.grade, Title: s.title}
	}
	d, events, err := game.NewDuel(r.mode, entries, rng)
	if err != nil {
		return err
	}
	r.duel, r.state = d, "play"
	a.arm(r, len(events)+1)
	r.broadcast("start", map[string]any{"events": events})
	return nil
}

// ---------- play ----------

// arm schedules what happens if the active player does nothing. The caller
// holds the lock.
func (a *arena) arm(r *room, animated int) {
	r.step++
	step := r.step
	wait := time.Duration(animated) * a.anim
	var cur *seat
	for _, s := range r.seats {
		if s.side == r.duel.Active {
			cur = s
		}
	}
	if cur.bot {
		wait += a.bot
	} else {
		wait += a.turn
	}
	r.deadline = time.Now().Add(wait)
	time.AfterFunc(wait, func() {
		a.mu.Lock()
		if r.step != step || r.state != "play" {
			a.mu.Unlock()
			return
		}
		if !cur.bot {
			if cur.missed++; cur.missed >= maxMissed {
				cur.bot = true
			}
		}
		id, target := r.duel.BotMove(cur.side)
		events, err := r.duel.Move(cur.side, id, target)
		if err != nil {
			a.log.Error("bot move", "err", err, "move", id)
			events, _ = r.duel.Move(cur.side, game.Focus, "")
		}
		done := a.after(r, events)
		a.mu.Unlock()
		done()
	})
}

// after broadcasts events and either arms the next turn or closes the duel.
// The returned func does the database work and must run without the lock.
func (a *arena) after(r *room, events []game.Event) func() {
	for _, s := range r.seats {
		if s.playerID != 0 && !s.bot {
			if s.did == nil {
				s.did = game.Counters{}
			}
			s.did.Add(game.Tally(events, s.side))
		}
	}
	if r.duel.Phase != "over" {
		moves := 0
		for _, e := range events {
			if e.Kind != "turnStart" || len(e.Ticks) > 0 {
				moves++
			}
		}
		a.arm(r, moves)
		r.broadcast("events", map[string]any{"events": events})
		return func() {}
	}
	r.state = "over"
	r.step++
	ranked := !r.private && !r.withBots && !a.tooOften(r)
	seats := settlement(r, ranked)
	r.broadcast("events", map[string]any{"events": events})
	return func() {
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		err := a.settle(ctx, r.mode, r.duel.Winner, ranked, r.duel.Turn, seats)
		if err != nil {
			a.log.Error("settle duel", "err", err)
		}
		a.mu.Lock()
		defer a.mu.Unlock()
		for i, s := range r.seats {
			if s.playerID == 0 || s.left {
				continue
			}
			if err != nil {
				s.tell("reward", map[string]any{"error": "The result could not be saved, so nothing was paid out."})
			} else {
				p := seats[i]
				s.tell("reward", map[string]any{"reward": map[string]any{"won": p.Won, "ryo": p.Ryo, "tokens": p.Tokens, "xp": p.XP, "rating": p.Rating, "rank": p.Rank, "ranked": ranked}})
			}
		}
	}
}

// tooOften counts the meetings of people on different teams. The caller holds the lock.
func (a *arena) tooOften(r *room) bool {
	if day := time.Now().UTC().Format(time.DateOnly); day != a.day {
		a.day, a.pairs = day, map[[2]int64]int{}
	}
	often := false
	for _, x := range r.seats {
		for _, y := range r.seats {
			if x.playerID == 0 || y.playerID == 0 || x.playerID >= y.playerID || x.side[:1] == y.side[:1] {
				continue
			}
			k := [2]int64{x.playerID, y.playerID}
			a.pairs[k]++
			often = often || a.pairs[k] > pairLimit
		}
	}
	return often
}

// again asks for a rematch. It begins when everybody who is still here wants
// one, and never counts for the ranking.
func (a *arena) again(playerID int64) error {
	a.mu.Lock()
	defer a.mu.Unlock()
	r := a.where[playerID]
	if r == nil {
		return errNotIn
	}
	if r.state != "over" {
		return errLobby
	}
	r.seatOf(playerID).again = true
	people, ready := 0, 0
	for _, s := range r.seats {
		if s.playerID == 0 || s.left {
			continue
		}
		people++
		if s.again {
			ready++
		}
	}
	if ready < people {
		r.broadcast("room", nil)
		return nil
	}
	r.state, r.private, r.withBots, r.duel, r.fillAt = "lobby", true, false, nil, time.Time{}
	for i, s := range r.seats {
		if s.playerID == 0 || s.left {
			r.seats[i] = nil
			continue
		}
		s.again, s.bot, s.missed, s.did = false, false, 0, nil
	}
	return a.start(r)
}

// back takes the seat over from the bot that kept it warm.
func (a *arena) back(playerID int64) error {
	a.mu.Lock()
	defer a.mu.Unlock()
	r := a.where[playerID]
	if r == nil {
		return errNotIn
	}
	if s := r.seatOf(playerID); s.bot {
		s.bot, s.missed = false, 0
		r.broadcast("room", nil)
	}
	return nil
}

// settlement works out who earned what. Only public duels between people move
// ratings; private and bot duels pay less so they can't be farmed.
func settlement(r *room, ranked bool) []store.DuelSeat {
	sum, n := map[string]float64{}, map[string]float64{}
	for _, s := range r.seats {
		sum[s.side[:1]] += float64(s.rating)
		n[s.side[:1]]++
	}
	expectA := 1 / (1 + math.Pow(10, (sum["b"]/n["b"]-sum["a"]/n["a"])/400))
	early := false // nobody earns anything from a duel that hardly began
	for _, s := range r.seats {
		early = early || s.left && r.duel.Turn < earlyTurns
	}
	short := r.duel.Turn < earlyTurns // over in a moment: it pays, but it says nothing about who is better
	out := make([]store.DuelSeat, len(r.seats))
	for i, s := range r.seats {
		won := s.side[:1] == r.duel.Winner
		p := store.DuelSeat{PlayerID: s.playerID, Name: s.name, Side: s.side, Won: won, Did: game.Counters{}}
		p.Did.Add(s.did)
		if !early {
			p.Did.Add(game.DuelCounters(r.mode, won && !s.left, ranked, r.duel.Turn))
		}
		switch {
		case early:
		case won && ranked:
			p.Ryo, p.XP, p.Tokens = 140, 90, 1
		case won:
			p.Ryo, p.XP = 40, 30
		case ranked && !s.left:
			p.Ryo, p.XP = 40, 30
		}
		if ranked {
			expect, score := expectA, 0.0
			if s.side[:1] == "b" {
				expect = 1 - expectA
			}
			if won {
				score = 1
			}
			p.Rating = int(math.Round(32 * (score - expect)))
		}
		if s.left { // walking out forfeits the payout, even if the partner wins
			p.Ryo, p.XP, p.Tokens, p.Rating = 0, 0, 0, min(p.Rating, 0)
		} else if early || short {
			p.Rating = 0
		} else if s.bot { // it slept, and a bot finished the duel
			p.Rating = min(p.Rating, 0)
		}
		p.Counts = ranked && !short && !s.left && !s.bot
		out[i] = p
	}
	return out
}

func (a *arena) move(playerID int64, id, target string) error {
	a.mu.Lock()
	r := a.where[playerID]
	if r == nil || r.state != "play" {
		a.mu.Unlock()
		return errNotIn
	}
	s := r.seatOf(playerID)
	events, err := r.duel.Move(s.side, id, target)
	if err != nil {
		a.mu.Unlock()
		return err
	}
	s.missed, s.bot = 0, false
	done := a.after(r, events)
	a.mu.Unlock()
	done()
	return nil
}

func (a *arena) leave(playerID int64) error {
	a.mu.Lock()
	r := a.where[playerID]
	if r == nil {
		a.mu.Unlock()
		return errNotIn
	}
	s := r.seatOf(playerID)
	delete(a.where, playerID)
	s.ring()
	done := func() {}
	if r.state == "lobby" {
		for i, x := range r.seats {
			if x == s {
				r.seats[i] = nil
			}
		}
	} else {
		s.left, s.bot = true, true
		if r.state == "play" {
			if ev := r.duel.Concede(s.side); len(ev) > 0 {
				done = a.after(r, ev)
			}
		}
	}
	people := 0
	for _, x := range r.seats {
		if x != nil && x.playerID != 0 && !x.left {
			if people == 0 && r.host == playerID {
				r.host = x.playerID
			}
			people++
		}
	}
	if people == 0 {
		a.drop(r)
	} else {
		r.broadcast("room", nil)
	}
	a.mu.Unlock()
	done()
	return nil
}

// ---------- HTTP ----------

// seatFor makes a seat out of a player. In a duel among friends somebody who has
// not chosen a way yet borrows a few techniques.
func (s *Server) seatFor(ctx context.Context, p *store.Player, friendly bool) (*seat, error) {
	moves, err := s.st.Loadout(ctx, p.ID)
	if err != nil {
		return nil, err
	}
	rec, err := s.st.Record(ctx, p.ID)
	if err != nil {
		return nil, err
	}
	kit, lent := rec.Kit(moves), false
	if friendly && len(rec.Natures) == 0 {
		kit, lent = borrow(kit)
	}
	return &seat{lent: lent, playerID: p.ID, paths: rec.Training(), body: rec.Body(), pouch: rec.Carried(), name: p.Username, look: rec.Dress(p.Look), level: p.Level, rating: p.Rating, moves: kit, member: p.Member, grade: rec.Grade(), title: p.Title}, nil
}

// arenaEnter handles the three ways into a room.
func (s *Server) arenaEnter(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Mode    string `json:"mode"`
		Private bool   `json:"private"`
		Code    string `json:"code"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	if body.Code == "" && body.Mode != "1v1" && body.Mode != "2v2" {
		writeErr(w, http.StatusBadRequest, "mode must be 1v1 or 2v2")
		return
	}
	if body.Code != "" && !s.linkLim.allow(clientIP(r, s.cfg.TrustProxy)) { // codes are short, so nobody may try many
		w.Header().Set("Retry-After", "30")
		writeErr(w, http.StatusTooManyRequests, "too many attempts, wait a moment and try again")
		return
	}
	me, err := s.seatFor(r.Context(), p, body.Private || body.Code != "")
	if err != nil {
		s.internal(w, err)
		return
	}
	if len(me.moves) == 0 {
		writeErr(w, http.StatusConflict, "equip at least one technique first")
		return
	}
	a := s.arena
	a.mu.Lock()
	defer a.mu.Unlock()
	var rm *room
	switch {
	case body.Code != "":
		rm = a.rooms[strings.ToUpper(strings.TrimSpace(body.Code))]
		if rm == nil {
			writeErr(w, http.StatusNotFound, errNoRoom.Error())
			return
		}
		err = a.join(rm, me)
	case body.Private:
		rm, err = a.create(body.Mode, true, me)
	default:
		rm, err = a.quick(body.Mode, me)
	}
	if err != nil {
		writeErr(w, http.StatusConflict, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"room": rm.view(p.ID)})
}

func (s *Server) arenaAgain(w http.ResponseWriter, r *http.Request, p *store.Player) {
	s.arenaDo(w, s.arena.again(p.ID))
}

func (s *Server) arenaBack(w http.ResponseWriter, r *http.Request, p *store.Player) {
	s.arenaDo(w, s.arena.back(p.ID))
}

func (s *Server) arenaDo(w http.ResponseWriter, err error) {
	if err != nil {
		writeErr(w, http.StatusConflict, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

func (s *Server) arenaStart(w http.ResponseWriter, r *http.Request, p *store.Player) {
	a := s.arena
	a.mu.Lock()
	defer a.mu.Unlock()
	rm := a.where[p.ID]
	err := errNotIn
	if rm != nil {
		if err = errNotHost; rm.host == p.ID {
			err = a.start(rm)
		}
	}
	if err != nil {
		writeErr(w, http.StatusConflict, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// arenaSwitch moves a player to a free seat, so friends can pick teams.
func (s *Server) arenaSwitch(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Side string `json:"side"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	a := s.arena
	a.mu.Lock()
	defer a.mu.Unlock()
	rm := a.where[p.ID]
	if rm == nil || rm.state != "lobby" {
		writeErr(w, http.StatusConflict, errNotIn.Error())
		return
	}
	me := rm.seatOf(p.ID)
	for i, side := range game.DuelSides(rm.mode) {
		if side == body.Side && rm.seats[i] == nil {
			for j, x := range rm.seats {
				if x == me {
					rm.seats[j] = nil
				}
			}
			rm.seats[i], me.side = me, side
			rm.broadcast("room", nil)
			writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
			return
		}
	}
	writeErr(w, http.StatusConflict, "that seat is taken")
}

func (s *Server) arenaMove(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Move   string `json:"move"`
		Target string `json:"target"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	if err := s.arena.move(p.ID, body.Move, body.Target); err != nil {
		writeErr(w, http.StatusConflict, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

func (s *Server) arenaLeave(w http.ResponseWriter, r *http.Request, p *store.Player) {
	if err := s.arena.leave(p.ID); err != nil {
		writeErr(w, http.StatusConflict, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// see notes that a player is around.
func (a *arena) see(playerID int64) {
	a.mu.Lock()
	defer a.mu.Unlock()
	a.here[playerID] = time.Now()
}

// crowd counts the people online, and those waiting for an opponent in public rooms.
func (a *arena) crowd() (online int, waiting map[string]int) {
	a.mu.Lock()
	defer a.mu.Unlock()
	for _, t := range a.here {
		if time.Since(t) <= hereFor {
			online++
		}
	}
	waiting = map[string]int{"1v1": 0, "2v2": 0}
	for _, r := range a.rooms {
		if r.private || r.state != "lobby" {
			continue
		}
		for _, s := range r.seats {
			if s != nil && s.playerID != 0 {
				waiting[r.mode]++
			}
		}
	}
	return online, waiting
}

func (s *Server) arenaCrowd(w http.ResponseWriter, r *http.Request, p *store.Player) {
	online, waiting := s.arena.crowd()
	writeJSON(w, http.StatusOK, map[string]any{"online": online, "waiting": waiting})
}

// arenaNews answers with everything that happened in the player's room since
// message ?since=. Without news it waits a while for some. A player who is new to
// the room, or was away for too long, gets the whole room as a "sync" message.
func (s *Server) arenaNews(w http.ResponseWriter, r *http.Request, p *store.Player) {
	rc := http.NewResponseController(w)
	_ = rc.SetReadDeadline(time.Time{}) // the server's read timeout would end the wait early
	_ = rc.SetWriteDeadline(time.Now().Add(pollTime + 10*time.Second))
	since, err := strconv.Atoi(r.URL.Query().Get("since"))
	known := err == nil
	a, late := s.arena, time.NewTimer(pollTime)
	defer late.Stop()
	for waiting := true; ; {
		a.mu.Lock()
		rm := a.where[p.ID]
		if rm == nil {
			a.mu.Unlock()
			w.WriteHeader(http.StatusNoContent)
			return
		}
		me := rm.seatOf(p.ID)
		me.asked = time.Now()
		news, ok := me.since(since)
		if !ok || !known || r.URL.Query().Get("room") != rm.code {
			if !me.left { // whoever opens the page again is back at the table
				me.bot, me.missed = false, 0
			}
			b, _ := json.Marshal(map[string]any{"type": "sync", "room": rm.view(p.ID)})
			news = []json.RawMessage{b}
		}
		if len(news) > 0 || !waiting {
			told, code := me.told, rm.code
			a.mu.Unlock()
			writeJSON(w, http.StatusOK, map[string]any{"room": code, "since": told, "news": news})
			return
		}
		if me.bell == nil {
			me.bell = make(chan struct{})
		}
		bell := me.bell
		a.mu.Unlock()
		select {
		case <-bell:
		case <-late.C:
			waiting = false
		case <-r.Context().Done():
			return
		}
	}
}
