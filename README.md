# Koda: Path of the Storm

A turn-based 3D ninja dueling game for the browser with a Go backend. Players fight each other live, 1 vs 1 or 2 vs 2, or take missions against five opponents. They earn ryo and experience, buy techniques and characters, and build a six-slot loadout. Every battle is resolved on the server, so results and rewards can't be faked from the browser.

The six characters, 31 animations, the mountain arena and the props are built in Blender by the Python scripts in `art/`. The browser renders them with three.js: cel shading with ink outlines, cloth physics on scarves and capes, a cinematic camera, and a staged effect for every technique.

## Quick start

With Docker:

```bash
docker compose up --build
```

Open http://localhost:8080 and create an account.

Without Docker you need Go 1.24+ and PostgreSQL 13+:

```bash
make db        # or point DATABASE_URL at your own Postgres
make run       # DATABASE_URL defaults to postgres://koda:koda@localhost:5432/koda
```

The server creates its tables on startup.

## How the game works

**Duels.** Pick 1 vs 1 or 2 vs 2 for a ranked match, or open a private room and share its five-letter code. In a 2 vs 2 room you can choose your side. The host can fill free seats with bots. Everyone has 160 HP whatever their level, turns alternate between the teams, and each turn lasts 30 seconds. A bot takes over for anyone who misses two turns in a row.

| Duel | Win | Loss | Rating |
|---|---|---|---|
| Public, all human | 140 ryo · 90 XP | 40 ryo · 30 XP | Elo, K = 32 |
| Private, or with bots | 40 ryo · 30 XP | — | unchanged |

Leaving a duel counts as a loss and pays nothing.

**Characters.** Koda is free. Gorou (400 ryo), Sen (600), Mirei (900), Varga (1800) and Ikaru (3500) can be bought. They change how you look, never how strong you are.

**Missions.** Five missions in story order. Each unlocks after the previous one and at a minimum level. Wins pay ryo and XP, plus a one-time first-clear bonus. Losses still pay a quarter of the XP.

| Rank | Mission | Opponent | Reward | First clear | Unlocks at |
|---|---|---|---|---|---|
| D | Trouble on the Old Road | Gorou, road bandit | 120 ryo · 60 XP | +100 | — |
| C | The Ash Acolyte | Sen, ash acolyte | 170 ryo · 90 XP | +150 | Clear the bandit |
| C | Reeds at Dusk | Mirei, kunoichi | 240 ryo · 130 XP | +220 | Level 2, clear the Acolyte |
| B | Storm over the Pass | Varga, storm-monk | 420 ryo · 220 XP | +400 | Level 3, clear the kunoichi |
| A | The Thunder Sage | Ikaru | 750 ryo · 400 XP | +800 | Level 5, clear Varga |

**Levels.** Level *n* needs 100 × *n* XP to reach level *n + 1*. Koda's health is 100 + 10 × level.

**Techniques.** New accounts own Strike, Shuriken Volley, Guard and Meditate, and start with 150 ryo.

| Technique | Energy | Price | Requires | Effect |
|---|---|---|---|---|
| Fireball | 35 | 250 | — | 22–27 damage, Burn for 2 turns |
| Smoke Bomb | 20 | 350 | Level 2 | Next attack against you has a 70% chance to miss |
| Wind Blade | 25 | 500 | Level 2, clear the Acolyte | 16–20, shatters Guard/Barrier |
| Phoenix Dive | 80 | 1200 | Level 4 | 42–50, ignores guard, Burn for 3 turns |
| Thunder Palm | 40 | 1800 | Level 5, clear Varga | 28–34 melee, breaks storms, 30% stun |
| Void Orbs | 20 | 650 | Level 2, clear the Acolyte | Three orbs, heals you for half the damage |
| Frost Lance | 30 | 700 | Level 2 | Three lances, the last can freeze |
| Spring Rain | 40 | 900 | Level 3 | Heals your whole team and clears Burn |
| Thunderbolt | 35 | 950 | Level 3, clear Varga | Lightning from above |
| Stone Fang | 45 | 1000 | Level 3 | Hits every opponent |
| Mirage Rush | 50 | 1500 | Level 4 | Five blows by afterimages |
| Tide Wyrm | 70 | 2200 | Level 5 | Hits every opponent and drains energy |
| Void Lotus | 100 | 4000 | Level 7 | The strongest single hit in the game |

Every technique can be previewed in the shop before buying. Focus (+20 energy) is always available and needs no slot.

Upgrading a technique to rank II or III adds 15% damage or healing per rank. Upgrade cost is ¾ of the price times the current rank (starter techniques count as 150).

**Battle rules.** Both sides gain 12 energy at the start of their turn. Guard cuts damage by 70% until your next turn. Burn deals 6 per turn. Storm-monks can spend a turn gathering a storm, then drop Thunderfall (40–48 over five bolts) unless you break it with Shuriken Volley or Thunder Palm. Direct attacks crit 10% of the time for 1.5×.

**Strategy scripts.** In missions, the Autoplay panel runs your own JavaScript at the start of each turn and returns a technique id. Switch it on to let it fight for you.

## Architecture

```
cmd/server/          entry point: config, DB connection, migrations, HTTP server
internal/game/       rules: techniques, enemies, missions, levels, battle engine, enemy AI
internal/store/      PostgreSQL access (players, sessions, techniques, battles, ledger)
internal/api/        HTTP routes, auth, rate limiting, JSON handlers
migrations/          SQL schema, embedded and applied on startup
web/static/          browser client (no build step)
  engine.js          3D stage: characters, camera, lighting, playback of battle events
  moves.js           choreography for every technique
  fx.js, sfx.js      particles and shaders, synthesized sound effects
  app.js             screens: login, duels, missions, shop, loadout, ranking, battle
  models/, img/      exported from art/
  vendor/            three.js (MIT)
art/                 Blender scripts for characters, animations, arena, props, portraits
scripts/smoke.sh     end-to-end API check against a running server
```

**Server-authoritative battles.** The browser sends only the technique it picked. The server checks it is equipped, affordable and off cooldown, resolves the player's move, runs the enemy AI, and returns an ordered list of events (`turnStart`, `move` with per-hit results, `skip`, `end`). Each event carries a snapshot of both fighters. The client animates the events and never decides outcomes. Battle state is stored as JSONB and locked with `SELECT … FOR UPDATE`, so double-clicks or parallel requests can't resolve a turn twice. Rewards are paid in the same transaction that closes the battle.

**Live duels.** Rooms live in memory in one server process, and the browser follows them over server-sent events (`/api/arena/stream`). A finished duel is settled in one database transaction. Restarting the server ends running duels, and running more than one server instance would need shared room state.

**Accounts.** Passwords are hashed with PBKDF2-HMAC-SHA256 (600,000 iterations, per-user salt) from Go's standard library. Sessions are random 256-bit tokens; only their SHA-256 hash is stored. Cookies are `HttpOnly` and `SameSite=Lax`. Login and registration are rate-limited per IP, and state-changing requests must be JSON, which blocks cross-site form posts.

**Economy.** Every ryo change is written to a `ledger` table. Purchases use a conditional `UPDATE … WHERE ryo >= price`, so balances can't go negative.

## API

All endpoints return JSON. POST and PUT bodies must be `application/json`.

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/api/auth/register` | `{username, password}` | Sets the session cookie |
| POST | `/api/auth/login` | `{username, password}` | |
| POST | `/api/auth/logout` | `{}` | |
| GET | `/api/me` | | Profile, techniques, missions, active battle |
| POST | `/api/shop/buy` | `{technique}` | |
| POST | `/api/techniques/{id}/upgrade` | `{}` | |
| PUT | `/api/loadout` | `{slots: [ids…]}` | 1–6 owned techniques, in key order |
| POST | `/api/battles` | `{mission}` | Starts a battle; forfeits any running one |
| GET | `/api/battles/active` | | Resume after a reload |
| POST | `/api/battles/{id}/turn` | `{move}` | Returns events, and the reward when it ends |
| POST | `/api/battles/{id}/forfeit` | `{}` | Counts as a loss |
| POST | `/api/skins/{id}/buy`, `/api/skins/{id}/wear` | `{}` | Characters |
| POST | `/api/arena/enter` | `{mode, private, code}` | Quick match, new private room, or join by code |
| POST | `/api/arena/start` | `{}` | Host only; fills free seats with bots |
| POST | `/api/arena/switch` | `{side}` | Change seat in a 2 vs 2 lobby |
| POST | `/api/arena/move` | `{move, target}` | |
| POST | `/api/arena/leave` | `{}` | |
| GET | `/api/arena/stream` | | Server-sent events; 204 when not in a room |
| GET | `/api/leaderboard` | | Top 20 by rating |
| GET | `/api/health` | | Database check |

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | required | PostgreSQL connection string |
| `PORT` | `8080` | HTTP port |
| `COOKIE_SECURE` | `false` | Set `true` when served over HTTPS |
| `TRUST_PROXY` | `false` | Use `X-Forwarded-For` for rate limiting behind a reverse proxy |

## Tests

```bash
make test                                      # unit tests: battle engine, balance, auth
scripts/smoke.sh http://localhost:8080          # end-to-end against a running server
```

The battle tests play 200 seeded fights per mission to check every battle finishes, values stay in range, and each mission is winnable.

## Adding content

- **A technique:** add it to `Techniques` in `internal/game/catalog.go`, resolve it in `resolve()` in `battle.go`, and stage it in `MOVES` in `web/static/moves.js`.
- **An enemy or character:** build it in `art/characters.py`, add it to `Enemies` or `Skins` in `catalog.go`, and give it glow colours in `LOOK` in `engine.js`.
- **A mission:** append to `Missions`.
- **A schema change:** add `migrations/003_….sql`. It runs once on the next start.

Rebuild the art with Blender 5.3 or newer:

```bash
blender -b --factory-startup -P art/characters.py -- web/static/models
blender -b --factory-startup -P art/animations.py -- web/static/models/anims.glb
blender -b --factory-startup -P art/world.py -- web/static/models
blender -b --factory-startup -P art/portraits.py -- web/static/img
```
