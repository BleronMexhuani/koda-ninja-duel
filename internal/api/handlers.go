package api

import (
	"context"
	cryptorand "crypto/rand"
	"encoding/binary"
	"errors"
	"fmt"
	"math/rand/v2"
	"net/http"
	"regexp"
	"slices"
	"strings"

	"github.com/BleronMexhuani/koda-ninja-duel/internal/game"
	"github.com/BleronMexhuani/koda-ninja-duel/internal/store"
)

// ---------- auth ----------

type credentials struct {
	Username string `json:"username"`
	Password string `json:"password"`
}

func (s *Server) register(w http.ResponseWriter, r *http.Request) {
	var c credentials
	if err := readJSON(r, &c); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	c.Username = strings.TrimSpace(c.Username)
	if err := validateCredentials(c.Username, c.Password); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	hash, err := hashPassword(c.Password)
	if err != nil {
		s.internal(w, err)
		return
	}
	p, err := s.st.CreatePlayer(r.Context(), c.Username, hash, false)
	if errors.Is(err, store.ErrUsernameTaken) {
		writeErr(w, http.StatusConflict, err.Error())
		return
	}
	if err != nil {
		s.internal(w, err)
		return
	}
	s.startSession(w, r, p)
}

// guestNames are followed by four digits.
var guestNames = []string{"Ronin", "Wanderer", "Drifter", "Stray", "Nameless", "Pilgrim"}

// guest lets somebody play at once. They can choose a name and password later.
func (s *Server) guest(w http.ResponseWriter, r *http.Request) {
	if s.cfg.NoGuests {
		writeErr(w, http.StatusForbidden, "you need a name and a password to play here")
		return
	}
	if c, err := r.Cookie(cookieName); err == nil && c.Value != "" { // a fighter who is already here is never replaced
		if p, err := s.st.PlayerBySession(r.Context(), tokenHash(c.Value)); err == nil {
			writeJSON(w, http.StatusOK, map[string]any{"player": p})
			return
		}
	}
	rng := newRNG()
	for range 12 {
		name := fmt.Sprintf("%s_%04d", guestNames[rng.IntN(len(guestNames))], rng.IntN(10000))
		p, err := s.st.CreatePlayer(r.Context(), name, "", true)
		if errors.Is(err, store.ErrUsernameTaken) {
			continue
		}
		if err != nil {
			s.internal(w, err)
			return
		}
		s.startSession(w, r, p)
		return
	}
	writeErr(w, http.StatusServiceUnavailable, "too many guests right now, try again in a moment")
}

// keep turns a guest into an account with a name and a password.
func (s *Server) keep(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var c credentials
	if err := readJSON(r, &c); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	c.Username = strings.TrimSpace(c.Username)
	var hash string // stays empty on the player's own computer, where nobody logs in
	if s.cfg.Solo && c.Password == "" {
		if !usernameRe.MatchString(c.Username) {
			writeErr(w, http.StatusBadRequest, "a name is 3–20 letters, numbers or underscores")
			return
		}
	} else {
		if err := validateCredentials(c.Username, c.Password); err != nil {
			writeErr(w, http.StatusBadRequest, err.Error())
			return
		}
		var err error
		if hash, err = hashPassword(c.Password); err != nil {
			s.internal(w, err)
			return
		}
	}
	p, err := s.st.NameGuest(r.Context(), p.ID, c.Username, hash)
	switch {
	case errors.Is(err, store.ErrUsernameTaken):
		writeErr(w, http.StatusConflict, err.Error())
	case errors.Is(err, store.ErrNotFound):
		writeErr(w, http.StatusConflict, "this fighter already has a name")
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, map[string]any{"player": p})
	}
}

// train stores how a player splits their nature points.
func (s *Server) train(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Split map[string]int `json:"split"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	switch err := s.st.Train(r.Context(), p, body.Split); {
	case errors.Is(err, game.ErrPoints):
		writeErr(w, http.StatusConflict, err.Error())
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
	}
}

// shape stores how a player splits the points of their body.
func (s *Server) shape(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Split map[string]int `json:"split"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	s.kept(w, s.st.Shape(r.Context(), p, body.Split))
}

// pack stores what a player carries into fights.
func (s *Server) pack(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Items []string `json:"items"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	s.kept(w, s.st.Pack(r.Context(), p, body.Items))
}

func (s *Server) kept(w http.ResponseWriter, err error) {
	switch {
	case errors.Is(err, game.ErrPoints), errors.Is(err, game.ErrPouch):
		writeErr(w, http.StatusConflict, err.Error())
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
	}
}

func (s *Server) login(w http.ResponseWriter, r *http.Request) {
	var c credentials
	if err := readJSON(r, &c); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	p, err := s.st.PlayerByUsername(r.Context(), strings.TrimSpace(c.Username))
	if err != nil && !errors.Is(err, store.ErrNotFound) {
		s.internal(w, err)
		return
	}
	if p == nil || p.Guest { // guests have no password
		checkPassword(dummyHash, c.Password)
		writeErr(w, http.StatusUnauthorized, "wrong username or password")
		return
	}
	if !checkPassword(p.PasswordHash(), c.Password) {
		writeErr(w, http.StatusUnauthorized, "wrong username or password")
		return
	}
	s.startSession(w, r, p)
}

// openSession logs a player in on this browser.
func (s *Server) openSession(w http.ResponseWriter, r *http.Request, p *store.Player) error {
	token, hash, err := newToken()
	if err != nil {
		return err
	}
	if err := s.st.CreateSession(r.Context(), hash, p.ID, sessionTTL); err != nil {
		return err
	}
	s.setSessionCookie(w, token, int(sessionTTL.Seconds()))
	return nil
}

func (s *Server) startSession(w http.ResponseWriter, r *http.Request, p *store.Player) {
	if err := s.openSession(w, r, p); err != nil {
		s.internal(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"player": p})
}

func (s *Server) logout(w http.ResponseWriter, r *http.Request) {
	if c, err := r.Cookie(cookieName); err == nil && c.Value != "" {
		if err := s.st.DeleteSession(r.Context(), tokenHash(c.Value)); err != nil {
			s.internal(w, err)
			return
		}
	}
	s.setSessionCookie(w, "", -1)
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// ---------- profile ----------

type techniqueView struct {
	game.Technique
	Owned       bool       `json:"owned"`
	Rank        int        `json:"rank"`
	Slot        *int       `json:"slot"`
	UpgradeCost int        `json:"upgradeCost"`
	Ask         game.Purse `json:"ask"` // what it costs this player
	Or          game.Purse `json:"or"`  // and what it can be had for instead
	Awake       bool       `json:"awake,omitempty"`
	Locked      bool       `json:"locked"`
	LockReason  string     `json:"lockReason,omitempty"`
	Closed      bool       `json:"closed,omitempty"` // needs a nature the player doesn't master
	Forms       []string   `json:"forms"`            // every form it can take
	Learned     []string   `json:"learned,omitempty"`
	Form        string     `json:"form,omitempty"` // the one in use
	FormCost    int        `json:"formCost"`
}

type missionView struct {
	game.Mission
	EnemyInfo  game.Enemy  `json:"enemyInfo"`
	Unlocked   bool        `json:"unlocked"`
	LockReason string      `json:"lockReason,omitempty"`
	Clears     int         `json:"clears"`
	BestTurns  *int        `json:"bestTurns"`
	Vows       []vowView   `json:"vows,omitempty"`
	Drops      []game.Drop `json:"drops,omitempty"` // what a win can leave for the Workshop
	Done       bool        `json:"done,omitempty"`  // today's contract, already finished
}

type vowView struct {
	game.Vow
	Kept bool `json:"kept"`
}

func missionName(id string) string {
	if m, ok := game.MissionByID(id); ok {
		return m.Name
	}
	return id
}

// standing is what a player has reached, for deciding what is still locked.
type standing struct {
	level  int
	clears map[string]store.Clears
	rec    *game.Progress
}

func (s *Server) standing(ctx context.Context, p *store.Player) (standing, error) {
	clears, err := s.st.Clears(ctx, p.ID)
	if err != nil {
		return standing{}, err
	}
	rec, err := s.st.Record(ctx, p.ID)
	return standing{p.Level, clears, rec}, err
}

func (s standing) lock(level int, mission, goal string) string {
	if s.level < level {
		return fmt.Sprintf("Reach level %d", level)
	}
	if mission != "" && s.clears[mission].Clears == 0 {
		return fmt.Sprintf("Clear “%s”", missionName(mission))
	}
	if goal != "" && !s.rec.Reached(goal) {
		g, _ := game.GoalByID(goal)
		return fmt.Sprintf("Earn “%s”: %s", g.Name, g.Text)
	}
	return ""
}

// item says why a piece of the wardrobe can't be bought yet, or "".
func (s standing) item(it game.Item) string {
	if it.Nature != "" {
		if reason := s.rec.NatureLock([]string{it.Nature}); reason != "" {
			return reason
		}
	}
	return s.lock(it.ReqLevel, "", it.ReqGoal)
}

func (s standing) mission(m game.Mission) missionView {
	foe, _ := m.Foe()
	v := missionView{Mission: m, EnemyInfo: foe, Drops: m.Drops(), Clears: s.clears[m.ID].Clears, BestTurns: s.clears[m.ID].BestTurns}
	v.LockReason = s.lock(m.ReqLevel, m.ReqMission, "")
	v.Unlocked = v.LockReason == ""
	for i, w := range m.Vows() {
		v.Vows = append(v.Vows, vowView{w, s.rec.Vows[m.ID]&(1<<i) != 0})
	}
	return v
}

// contract is the one a player can take today.
func (s standing) contract(level int) missionView {
	m, _ := game.MissionByID(game.ContractFor(s.rec.Day, level))
	v := s.mission(m)
	v.Done = s.rec.Signed
	return v
}

type itemView struct {
	game.Item
	Owned      bool   `json:"owned"`
	LockReason string `json:"lockReason,omitempty"`
}

type goalView struct {
	game.Goal
	Have    int  `json:"have"`
	Claimed bool `json:"claimed"`
}

func (s *Server) me(w http.ResponseWriter, r *http.Request, p *store.Player) {
	ctx := r.Context()
	if c, err := r.Cookie(cookieName); err == nil && c.Value != "" { // whoever keeps playing stays logged in
		if ok, err := s.st.RenewSession(ctx, tokenHash(c.Value), sessionTTL); err == nil && ok {
			s.setSessionCookie(w, c.Value, int(sessionTTL.Seconds()))
		}
	}
	owned, err := s.st.Techniques(ctx, p.ID)
	if err != nil {
		s.internal(w, err)
		return
	}
	at, err := s.standing(ctx, p)
	if err != nil {
		s.internal(w, err)
		return
	}
	items, err := s.st.Items(ctx, p.ID)
	if err != nil {
		s.internal(w, err)
		return
	}
	techs := []techniqueView{}
	for _, t := range game.ShopTechniques() {
		v := techniqueView{Technique: game.Awake(t.ID, at.rec.Awake[t.ID]), Ask: t.Ask(p.Member), Or: t.Or(), Awake: at.rec.Awake[t.ID], Forms: game.FormsOf(t.ID), FormCost: game.FormCost(t), Learned: at.rec.Forms[t.ID], Form: at.rec.Form[t.ID]}
		if o, ok := owned[t.ID]; ok {
			v.Owned, v.Rank, v.Slot = true, o.Rank, o.Slot
			if o.Rank < game.MaxRank {
				v.UpgradeCost = game.UpgradeCost(t, o.Rank)
			}
		} else if reason := at.rec.NatureLock(t.Needs()); reason != "" {
			v.Locked, v.LockReason, v.Closed = true, reason, true
		} else if reason := at.lock(t.ReqLevel, t.ReqMission, t.ReqGoal); reason != "" {
			v.Locked, v.LockReason = true, reason
		}
		techs = append(techs, v)
	}
	missions := []missionView{}
	for _, m := range game.Missions {
		missions = append(missions, at.mission(m))
	}
	hunts := []missionView{}
	for _, h := range game.Hunts {
		m, _ := game.HuntFor(h.Enemy)
		hunts = append(hunts, at.mission(m))
	}
	wardrobe := []itemView{}
	for _, it := range game.Wardrobe {
		v := itemView{Item: it, Owned: it.Free() || items[it.ID]}
		if !v.Owned {
			v.LockReason = at.item(it)
		}
		wardrobe = append(wardrobe, v)
	}
	rec := at.rec
	goals, daily := []goalView{}, []goalView{}
	for _, g := range game.Goals {
		goals = append(goals, goalView{g, min(g.Need, rec.Stats[g.Stat]), rec.Claimed[g.ID]})
	}
	for _, g := range game.DailyGoals(p.ID, rec.Day) {
		daily = append(daily, goalView{g, min(g.Need, rec.Today[g.Stat]), rec.Done[g.ID]})
	}
	weekly := []goalView{}
	for _, g := range game.Weekly {
		weekly = append(weekly, goalView{g, min(g.Need, rec.Tasks), rec.Chests[g.ID]})
	}
	var back *game.Purse
	if rec.Back {
		back = &game.BackGift
	}
	day := rec.Streak
	if !rec.Gift {
		day++
	}
	giftRyo, giftTokens := game.GiftFor(day)

	type activeView struct {
		ID      string `json:"id"`
		Mission string `json:"mission"`
		Enemy   string `json:"enemy"`
	}
	var active *activeView
	if b, err := s.st.ActiveBattle(ctx, p.ID); err == nil {
		active = &activeView{ID: b.ID, Mission: b.MissionID, Enemy: b.State.E.Name}
	} else if !errors.Is(err, store.ErrNotFound) {
		s.internal(w, err)
		return
	}
	allies, err := s.allyState(ctx, p, at)
	if err != nil {
		s.internal(w, err)
		return
	}
	season, err := s.seasonBrief(ctx, p)
	if err != nil {
		s.internal(w, err)
		return
	}
	p.Look = rec.Dress(p.Look)
	writeJSON(w, http.StatusOK, map[string]any{
		"season": season, "workshop": workshop(at, items),
		"player": p, "techniques": techs, "missions": missions, "activeBattle": active, "inRoom": s.arena.has(p.ID), "solo": s.cfg.Solo,
		"wardrobe": wardrobe, "legends": game.Legends, "goals": goals, "daily": daily,
		"gift":   map[string]any{"taken": rec.Gift, "day": day, "ryo": giftRyo, "tokens": giftTokens, "grace": rec.Grace},
		"weekly": weekly, "back": back,
		"tower":    map[string]any{"next": at.mission(game.TowerFloor(rec.Floor + 1)), "hp": rec.TowerHP, "best": rec.Paid},
		"contract": at.contract(p.Level), "chapters": game.Chapters,
		"hunts":  map[string]any{"list": hunts, "left": max(0, game.HuntLimit(p.Member)-rec.Hunts)},
		"paths":  map[string]any{"points": game.PointsFor(p.Level), "split": rec.Paths, "list": game.PathList, "mastery": game.Mastery, "duel": game.DuelPoints},
		"body":   map[string]any{"points": game.PointsFor(p.Level), "split": rec.Attrs, "list": game.AttrList, "presets": game.Presets, "most": game.AttrMost, "duel": game.DuelPoints},
		"pouch":  map[string]any{"size": game.PouchSize, "list": game.PouchList, "packed": rec.Carried()},
		"allies": allies, "pets": game.Pets, "treasury": s.treasury(p, rec),
		"natures": s.natures(rec), "exams": s.exams(at), "grade": rec.Grade(), "forms": game.Forms, "formRank": game.FormRank, "awakenings": game.Awakenings, "awakenRank": game.AwakenRank,
		"stats": rec.Stats, "conditions": game.Conditions, "allTechniques": game.Techniques,
		"maxSlots": game.MaxSlots, "maxRank": game.MaxRank,
	})
}

// ---------- goals & wardrobe ----------

func (s *Server) claim(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Kind string `json:"kind"`
		ID   string `json:"id"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	got, err := s.st.Claim(r.Context(), p.ID, body.Kind, body.ID)
	switch {
	case errors.Is(err, game.ErrNothing):
		writeErr(w, http.StatusConflict, err.Error())
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, got)
	}
}

func (s *Server) buyItem(w http.ResponseWriter, r *http.Request, p *store.Player) {
	it, ok := game.ItemByID(r.PathValue("id"))
	if !ok || it.Free() || it.Craft {
		writeErr(w, http.StatusNotFound, "that is not for sale")
		return
	}
	at, err := s.standing(r.Context(), p)
	if err != nil {
		s.internal(w, err)
		return
	}
	if reason := at.item(it); reason != "" {
		writeErr(w, http.StatusForbidden, "locked: "+reason)
		return
	}
	s.bought(w, s.st.BuyItem(r.Context(), p.ID, it))
}

func (s *Server) setLook(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var look game.Look
	if err := readJSON(r, &look); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	items, err := s.st.Items(r.Context(), p.ID)
	if err != nil {
		s.internal(w, err)
		return
	}
	if err := look.Check(items, p.Look); err != nil {
		writeErr(w, http.StatusForbidden, err.Error())
		return
	}
	look.Honed, look.Bound = 0, 0 // only the Workshop decides that
	if err := s.st.SetLook(r.Context(), p.ID, look); errors.Is(err, game.ErrLook) {
		writeErr(w, http.StatusForbidden, err.Error())
		return
	} else if err != nil {
		s.internal(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// bought answers a purchase.
func (s *Server) bought(w http.ResponseWriter, err error) {
	switch {
	case errors.Is(err, store.ErrNoFunds), errors.Is(err, store.ErrNoTokens), errors.Is(err, store.ErrNoGems), errors.Is(err, store.ErrOwned):
		writeErr(w, http.StatusConflict, err.Error())
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
	}
}

// ---------- shop & loadout ----------

func (s *Server) buy(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Technique string `json:"technique"`
		Gems      bool   `json:"gems"` // pay the other price
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	t, ok := game.Techniques[body.Technique]
	if !ok || !t.Shop || t.Starter {
		writeErr(w, http.StatusNotFound, "that technique is not for sale")
		return
	}
	at, err := s.standing(r.Context(), p)
	if err != nil {
		s.internal(w, err)
		return
	}
	reason := at.rec.NatureLock(t.Needs())
	if reason == "" {
		reason = at.lock(t.ReqLevel, t.ReqMission, t.ReqGoal)
	}
	if reason != "" {
		writeErr(w, http.StatusForbidden, "locked: "+reason)
		return
	}
	ask := t.Ask(p.Member)
	if body.Gems && t.Or() != (game.Purse{}) {
		ask = t.Or()
	}
	s.bought(w, s.st.Buy(r.Context(), p.ID, t, ask))
}

func (s *Server) upgrade(w http.ResponseWriter, r *http.Request, p *store.Player) {
	t, ok := game.Techniques[r.PathValue("id")]
	if !ok || !t.Shop {
		writeErr(w, http.StatusNotFound, "no such technique")
		return
	}
	rank, err := s.st.Upgrade(r.Context(), p.ID, t)
	switch {
	case errors.Is(err, store.ErrNotFound):
		writeErr(w, http.StatusNotFound, "you don't own that technique")
	case errors.Is(err, store.ErrNoFunds), errors.Is(err, store.ErrMaxRank):
		writeErr(w, http.StatusConflict, err.Error())
	case err != nil:
		s.internal(w, err)
	default:
		writeJSON(w, http.StatusOK, map[string]int{"rank": rank})
	}
}

func (s *Server) setLoadout(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Slots []string `json:"slots"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	body.Slots = slices.DeleteFunc(body.Slots, func(id string) bool { return id == game.Strike }) // always there, never in a slot
	if len(body.Slots) == 0 || len(body.Slots) > game.MaxSlots {
		writeErr(w, http.StatusBadRequest, fmt.Sprintf("equip between 1 and %d techniques", game.MaxSlots))
		return
	}
	seen := map[string]bool{}
	for _, id := range body.Slots {
		if seen[id] {
			writeErr(w, http.StatusBadRequest, "each technique can only be equipped once")
			return
		}
		seen[id] = true
	}
	if err := s.st.SetLoadout(r.Context(), p.ID, body.Slots); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// ---------- battles ----------

var uuidRe = regexp.MustCompile(`^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`)

func newRNG() *rand.Rand {
	var b [16]byte
	_, _ = cryptorand.Read(b[:])
	return rand.New(rand.NewPCG(binary.LittleEndian.Uint64(b[:8]), binary.LittleEndian.Uint64(b[8:])))
}

type battleView struct {
	ID      string      `json:"id"`
	Mission string      `json:"mission"`
	State   *game.State `json:"state"`
}

func (s *Server) startBattle(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Mission string `json:"mission"`
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	m, ok := game.MissionByID(body.Mission)
	if _, shared := s.seasons(); !ok || (m.Mode == "trial" || m.Mode == "clan") && !shared {
		writeErr(w, http.StatusNotFound, "no such mission")
		return
	}
	ctx := r.Context()
	at, err := s.standing(ctx, p)
	if err != nil {
		s.internal(w, err)
		return
	}
	if reason := at.lock(m.ReqLevel, m.ReqMission, ""); reason != "" {
		writeErr(w, http.StatusForbidden, "locked: "+reason)
		return
	}
	loadout, err := s.st.Loadout(ctx, p.ID)
	if err != nil {
		s.internal(w, err)
		return
	}
	if old, err := s.st.ActiveBattle(ctx, p.ID); err == nil && old.MissionID == m.ID && old.State.Moves == 0 {
		// the answer to the first request got lost on the way: this is the same fight
		writeJSON(w, http.StatusOK, map[string]any{"battle": battleView{old.ID, m.Name, &old.State}, "events": []game.Event{}})
		return
	}
	allies, err := s.allies(ctx, p, at)
	if err != nil {
		s.internal(w, err)
		return
	}
	var b *game.Battle
	var refused error
	build := func(rec *game.Progress) (*game.State, error) {
		hero := game.Hero{Name: p.Username, Level: p.Level, Look: rec.Dress(p.Look), Moves: rec.Kit(loadout), Paths: rec.Training(), Body: rec.Body(), Pouch: rec.Carried(), Member: p.Member, Grade: rec.Grade(), Pupil: at.clears["lesson"].Clears == 0}
		if refused = rec.Enter(m, p.Member); refused == nil {
			switch m.Mode {
			case "tower":
				hero.HP = rec.TowerHP
			case "exam":
				hero.HP = rec.Exam.HP
			case "trial":
				week, _ := game.TrialNo(m.ID)
				hero = game.TrialOf(week).Lend(hero)
			}
			if b, refused = game.NewBattle(m, hero, newRNG()); refused == nil && !hero.Lent && rec.Calls < game.CallsPerDay {
				if a := standby(allies, rec.Ally); m.Welcomes(a.ID) {
					b.S.Ally = a
				}
			}
		}
		if refused != nil {
			return nil, refused
		}
		return b.S, nil
	}
	var id string
	if clans, ok := s.clans(); ok && m.Mode == "clan" {
		id, err = clans.StartClanFight(ctx, p.ID, func(rec *game.Progress, stage, hp int) (*game.State, error) {
			m = m.AtStage(stage, hp, p.Level)
			return build(rec)
		})
		if err != nil && refused == nil && clanRefused(w, err) {
			return
		}
	} else {
		id, err = s.st.StartBattle(ctx, p.ID, build)
	}
	if refused != nil {
		writeErr(w, http.StatusConflict, refused.Error())
		return
	}
	if err != nil {
		s.internal(w, err)
		return
	}
	writeJSON(w, http.StatusCreated, map[string]any{"battle": battleView{id, m.Name, b.S}, "events": b.Events})
}

func (s *Server) activeBattle(w http.ResponseWriter, r *http.Request, p *store.Player) {
	b, err := s.st.ActiveBattle(r.Context(), p.ID)
	if errors.Is(err, store.ErrNotFound) {
		writeErr(w, http.StatusNotFound, "no battle in progress")
		return
	}
	if err != nil {
		s.internal(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"battle": battleView{b.ID, missionName(b.MissionID), &b.State}})
}

var errMoved = errors.New("that move had already arrived")

func (s *Server) turn(w http.ResponseWriter, r *http.Request, p *store.Player) {
	var body struct {
		Move string `json:"move"`
		At   *int   `json:"at"` // how many moves the player had made; an old answer is not played twice
	}
	if err := readJSON(r, &body); err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}
	s.advance(w, r, p, func(b *game.Battle, _ *game.Progress) error {
		if body.At != nil && *body.At != b.S.Moves {
			return errMoved
		}
		return b.PlayerMove(body.Move)
	})
}

func (s *Server) forfeit(w http.ResponseWriter, r *http.Request, p *store.Player) {
	s.advance(w, r, p, func(b *game.Battle, _ *game.Progress) error { b.Forfeit(); return nil })
}

// advance loads the battle, applies fn, settles rewards if it ended, and
// returns the events for the client to animate.
func (s *Server) advance(w http.ResponseWriter, r *http.Request, p *store.Player, fn func(*game.Battle, *game.Progress) error) (ok bool) {
	var (
		events  []game.Event
		reward  *game.Reward
		state   *game.State
		name    string
		moveErr error
	)
	id := r.PathValue("id")
	if !uuidRe.MatchString(id) {
		writeErr(w, http.StatusNotFound, "that battle is not running")
		return false
	}
	err := s.st.WithBattle(r.Context(), p.ID, id, func(row *store.BattleRow, rec *game.Progress, firstClear bool, xpBefore int) (*store.Settlement, error) {
		b := game.Load(&row.State, newRNG())
		if err := fn(b, rec); err != nil {
			moveErr = err
			return nil, err
		}
		events, state, name = b.Events, b.S, missionName(row.MissionID)
		rec.Count(game.Tally(events, "p"))
		if b.S.Phase != "over" {
			return nil, nil
		}
		m, _ := game.MissionByID(row.MissionID)
		rw := rec.Settle(m, b.S, firstClear, xpBefore)
		if p.Member {
			rw.Boost(xpBefore)
		}
		if rw.Won {
			rw.Loot = rec.Loot(m, newRNG())
		}
		reward = &rw
		if week, ok := game.TrialNo(row.MissionID); ok {
			reward.Trial = game.ScoreTrial(week, b.S)
		}
		if week, ok := game.ClanFightNo(row.MissionID); ok {
			reward.Clan = &game.ClanResult{Week: week, Damage: b.S.Damage()}
		}
		return &store.Settlement{Won: rw.Won, Ryo: rw.Ryo, Tokens: rw.Tokens, Gems: rw.Gems, XP: rw.XP, Turns: b.S.Turn, Trial: reward.Trial, Clan: reward.Clan}, nil
	})
	switch {
	case moveErr != nil:
		writeErr(w, http.StatusConflict, moveErr.Error())
		return false
	case errors.Is(err, store.ErrNotFound):
		writeErr(w, http.StatusNotFound, "that battle is not running")
		return false
	case err != nil:
		s.internal(w, err)
		return false
	}
	resp := map[string]any{"battle": battleView{id, name, state}, "events": events}
	if reward != nil {
		resp["reward"] = reward
		if fresh, err := s.st.PlayerByID(r.Context(), p.ID); err == nil {
			resp["player"] = fresh
		}
	}
	writeJSON(w, http.StatusOK, resp)
	return true
}

func (s *Server) leaderboard(w http.ResponseWriter, r *http.Request, p *store.Player) {
	rows, err := s.st.Leaderboard(r.Context(), 20)
	if err != nil {
		s.internal(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"rows": rows, "you": p.Username})
}
