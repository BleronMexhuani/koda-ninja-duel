# Koda: Path of the Storm

A turn-based 3D ninja dueling game with a Go backend, as an app for Windows and for the browser. Players fight each other live, 1 vs 1 or 2 vs 2, follow a story of 46 fights in seven chapters, climb an endless tower and hunt marked bosses. They buy 54 techniques, each with its own staging and its own effect on the opponent, and dress their ninja from 106 pieces, pets included. It runs on computers and phones, in five picture levels from Lowest to Ultra. Every battle is resolved on the server, so results and rewards can't be faked from the browser.

The people, clothes, hair, weapons, arena and landscapes are made in Blender by the Python scripts in `art/`. The browser renders them with three.js: skinned characters with separate fingers and facial expressions, cloth physics, a moving camera, and a staged performance for every technique.

## Quick start

**As an app on a Windows PC.** One file, no database and no account:

```bash
make pc        # builds bin/Koda.exe
```

Double-click `Koda.exe`. It opens its own full-screen window (it uses the Chrome or Edge that is already installed) and runs on the fast graphics card. Playing alone needs no connection, and progress is saved in `%AppData%\Koda\save.json`.

**Play online** on the Fight page connects to a shared game server, to meet other people or a friend. The art still comes from the player's own computer, only the duel travels. Build the server's address in with `make pc SERVER=https://your-server`; a player can also paste an invite link from any other server, and the app remembers it. The online fighter is separate from the one for playing alone.

**As a server**, with Docker:

```bash
docker compose up --build
```

Open http://localhost:8080 and press play. Players start as guests and can keep their progress later by setting a name and password.

Without Docker you need Go 1.24+ and PostgreSQL 13+:

```bash
make db        # or point DATABASE_URL at your own Postgres
make run       # DATABASE_URL defaults to postgres://koda:koda@localhost:5432/koda
```

The server creates its tables on startup.

## How the game works

**Turns.** Every technique costs or gives energy, and strong ones rest for a few turns. A fight begins with a full pool (100 energy at level 1, 6 more with every level, 200 for everybody in duels), and 8 energy come back at the start of every turn. Attacks crit 10% of the time for 1.5×. Charge (+55 energy, enough for most techniques) is always available and needs no slot. You take up to 8 techniques into a fight. Nobody loses more than two turns in a row, whatever holds them.

**Nature.** Fire beats wind, wind beats storm, storm beats earth, earth beats water, water beats fire. A fighter takes on the nature of the last technique they used.

**Combinations.** Some techniques react to a condition the target already has: steel and earth shatter a frozen target, storm runs through a soaked one, fire makes poison explode, wind spreads a fire, and water turns it to blinding steam.

**Conditions.** 43 of them, from Burn and Black Flame to Sleep, Fear and Crow Veil. The game explains each one when you point at it or tap it.

**Duels.** Pick 1 vs 1 or 2 vs 2 for a ranked match, or open a private room and share its five-letter code. The host can fill free seats with bots. The faster ninja begins, and everybody else stands ready behind Guard and Bulwark until their own first turn. Everyone has 175 health whatever their level, and each turn lasts 30 seconds. A bot takes over for anyone who misses two turns in a row.

| Duel | Win | Loss | Rating |
|---|---|---|---|
| Public, all human | 140 ryo, 1 token, 90 XP | 40 ryo, 30 XP | Elo, K = 32 |
| Private, or with bots | 40 ryo, 30 XP | nothing | unchanged |

**Story.** Losses still pay a quarter of the XP.

| Rank | Mission | Opponent | Reward | First clear | Level |
|---|---|---|---|---|---|
| D | Trouble on the Old Road | Gorou, Road bandit | 110 ryo, 60 XP | +100 | 1 |
| C | The Ash Acolyte | Sen, Ash acolyte | 150 ryo, 90 XP | +150 | 1 |
| C | Reeds at Dusk | Mirei, Reed-marsh kunoichi | 210 ryo, 130 XP | +220 | 2 |
| B | The White Pass | Yuki, Widow of the white pass | 290 ryo, 180 XP | +300 | 3 |
| B | Storm over the Pass | Varga, Storm-monk of the pass | 360 ryo, 220 XP | +400 | 4 |
| A | Medicine | Doku, Apothecary of the black marsh | 440 ryo, 290 XP | +550 | 5 |
| A | The Thunder Sage | Ikaru, The Thunder Sage | 620 ryo + 1 tokens, 400 XP | +800 | 6 |
| S | The Red Gate | Onimaru, General of the red gate | 780 ryo + 2 tokens, 520 XP | +1000 | 7 |
| S | What the Crows Saw | Kuro, The Crow Sage | 900 ryo + 2 tokens, 650 XP | +1500 | 8 |

**Tower.** Opens at level 2 and never ends. Wounds carry over between floors, and every fifth floor has a keeper who pays tokens the first time.

**Hunts.** Stronger versions of opponents you have beaten, three times a day. They pay tokens.

**Rewards.** A daily gift that grows for seven days, three daily tasks, and 22 achievements. Some achievements unlock clothes and techniques that can't be had any other way.

**Wardrobe.** Faces, hairstyles, outfits, headgear, back pieces and weapons, plus free colours. There are over 200 weapons and over 200 back items. The kind of a weapon decides what Strike does and how it is swung; most pieces also give a small bonus.

**Levels.** Level *n* needs 100 × *n* XP to reach level *n + 1*. Health in the story is 100 + 10 × level.

**Techniques.** The shop performs every technique on your own ninja before you buy it. Ranks II and III add 12% damage and healing each.

**Body**

| Technique | Nature | Energy | Price | What it does |
|---|---|---|---|---|
| Shuriken Volley | steel | 15 | starter | 3 × 5–6 damage, Bleed 2 (30%), breaks storms, slips past guard |
| Strike | steel | +10 | starter | 2 × 6–8 damage |
| Viper Kiss | void | 30 | 550 ryo | 3 × 5–6 damage, Poison 4 |
| Mirage Rush | steel | 55 | 1500 ryo | 5 × 7–8 damage, Blind (50%), breaks storms |
| Thousand Blades | steel | 55 | 1600 ryo | 6 × 5–7 damage, Bleed 3, slips past guard |
| Moonlit Cut | spirit | 70 | 3400 ryo | 36–40 damage, Exposed 2, heals from damage, ignores guard |

**Nature**

| Technique | Nature | Energy | Price | What it does |
|---|---|---|---|---|
| Fireball | fire | 35 | 250 ryo | 21–26 damage, Burn 2 |
| Wind Blade | wind | 25 | 450 ryo | 15–19 damage, Bleed 2, breaks guards |
| Void Orbs | void | 25 | 650 ryo | 3 × 5–7 damage, Weakened (40%), heals from damage |
| Frost Lance | water | 33 | 700 ryo | 3 × 6–8 damage, Chilled 2, Frozen (20%), slips past guard |
| Thunder Step | storm | 30 | 750 ryo | 15–19 damage, Haste 2, can't be dodged, breaks storms |
| Quagmire | earth | 35 | 850 ryo | 13–16 damage to every opponent, Chilled 3, Exposed 2, can't be dodged |
| Lightning Strike | storm | 35 | 950 ryo | 18–23 damage, Stun (25%), drains 15 energy |
| Stone Fang | earth | 45 | 1000 ryo | 19–24 damage to every opponent, Bleed 2, breaks storms, breaks guards |
| Cyclone | wind | 40 | 1100 ryo | 15–19 damage to every opponent, Weakened 2, can't be dodged, breaks guards |
| Ink Seal | void | 30 | 1200 ryo | 14–17 damage, Sealed 2 |
| Thunder Palm | storm | 40 | 1700 ryo | 26–32 damage, Stun (35%), breaks storms |
| Phoenix Dive | fire | 70 | 1800 ryo | 32–38 damage, Burn 3, ignores guard |
| Shadow Bind | void | 50 | 1900 ryo | 12–16 damage, Stun (70%), Weakened 2, can't be dodged |
| Mountain Fist | earth | 55 | 2000 ryo | 31–37 damage, Stun (35%), breaks storms |
| Tide Wyrm | water | 60 | 2200 ryo | 30–36 damage to every opponent, Soaked 3, drains 10 energy |
| Dune Grave | earth | 55 | 2300 ryo | 26–32 damage, Sealed 2, breaks guards |
| Glacier Tomb | water | 60 | 2400 ryo | 20–25 damage, Frozen |
| Thunder Hawk | storm | 65 | 2600 ryo | 34–40 damage, Exposed 2, drains 20 energy |
| Starfall | fire | 70 | 3000 ryo | 4 × 8–10 damage to every opponent, Burn 2 |
| Void Lotus | void | 80 | 4500 ryo | 44–50 damage, Weakened 2, breaks storms, ignores guard |
| Black Sun | fire | 65 | 60 tokens | 20–25 damage, Black Flame 3, can't be dodged, ignores guard |
| Static Field | storm | 40 | 1300 ryo | 19–23 damage to every opponent, Static 3, can't be dodged |
| Violet Rain | void | 45 | 1450 ryo | 4 × 5–6 damage to every opponent, Poison 3, Open Wound, can't be dodged |
| Thorn Garden | earth | 40 | 1500 ryo | 17–21 damage to every opponent, Rooted 2, Bleed 2, can't be dodged |
| Falling Leaf | wind | 40 | 1600 ryo | 20–24 damage, Weakened, blows away the target's good conditions, can't be dodged |
| Ink Torrent | void | 50 | 2350 ryo | 24–29 damage to every opponent, Withered 2, drains 8 energy |
| Ash Colossus | fire | 75 | 4200 ryo | 37–42 damage to every opponent, Burn 3, Open Wound 2, breaks guards |

**Genjutsu**

| Technique | Nature | Energy | Price | What it does |
|---|---|---|---|---|
| Crow Veil | illusion | 25 | 4500 ryo | Crow Veil 2 |
| Fox Lantern | illusion | 40 | 5000 ryo | Asleep 2, Exposed 2, can't be dodged |
| Puppet Strings | illusion | 45 | 5500 ryo | 17–21 damage, Confused 3 |
| Crow Storm | illusion | 50 | 7000 ryo | 5 × 6–7 damage, Blind 2 |
| Mirror Eye | illusion | 25 | 8000 ryo | Mirror |
| Nightmare Gate | illusion | 55 | 10000 ryo | 26–31 damage to every opponent, Fear 3 |
| Thousand Nights | illusion | 75 | 20000 ryo | 4 × 6–8 damage, Fear 2, Weakened 2, Asleep, can't be dodged, ignores guard |

**Support**

| Technique | Nature | Energy | Price | What it does |
|---|---|---|---|---|
| Guard | steel | +15 | starter | Guard |
| Meditate | spirit | +14 | starter | heals 14, clears conditions |
| Smoke Bomb | wind | 20 | 300 ryo | Smoke |
| Purify | spirit | 25 | 600 ryo | heals 16 for the team, Steady 2, clears conditions |
| Ember Heart | fire | 25 | 800 ryo | Fury 3, clears conditions |
| Spring Rain | spirit | 40 | 900 ryo | heals 22 for the team, Renewal 3 |
| Blood Oath | void | +45 | 1300 ryo | Fury 2, costs 12 health |
| Dance of Leaves | wind | 25 | 1000 ryo | Evasion 3 |
| Storm Vein | storm | 30 | 1100 ryo | Keen 3, Haste |
| Still Water | water | 25 | 1200 ryo | heals 11, Still Water 3, clears conditions |
| Golem's Embrace | earth | 45 | 1900 ryo | heals 18, Thorns 3, clears conditions |
| Borrowed Hour | spirit | 15 | 2000 ryo | heals 12, Haste 3, other techniques are ready 2 turns sooner |
| Dawn Guardian | spirit | 55 | 3200 ryo | heals 28 for the team, Fury 2, Steady 2, clears conditions |
| Violet Warlord | spirit | 50 | 75 tokens | Spirit Armour 3 |

**Strategy scripts.** In missions, the Autoplay panel runs your own JavaScript at the start of each turn and returns a technique id.

## Architecture

```
cmd/server/          the shared server: config, DB connection, migrations, HTTP server
cmd/koda-pc/         the Windows app: the same game with a local save file, in its own window
internal/game/       rules: techniques, enemies, missions, levels, battle engine, enemy AI
internal/store/      where players are kept: PostgreSQL for the server, one save file for the app
internal/api/        HTTP routes, auth, rate limiting, JSON handlers
migrations/          SQL schema, embedded and applied on startup
web/static/          browser client (no build step)
  engine.js          3D stage: fighters, camera, playback of battle events
  look.js            puts a ninja together from face, hair, clothes and colours
  world.js           arena, light, weather and time of day
  moves.js           choreography for every technique
  lens.js            contact shadows and depth of field for the Ultra level
  blend.js           smooth change from one movement to the next
  fx.js, sfx.js      particles and shaders, synthesized sound effects
  app.js, ui.js      start-up, shared helpers
  hub.js, battle.js  menus, fight screen
  parts/, img/       exported from art/
  vendor/            three.js (MIT)
art/                 Blender and Python scripts for people, clothes, hair, animations, arena and skies
scripts/smoke.sh     end-to-end API check against a running server
```

**Server-authoritative battles.** The browser sends only the technique it picked. The server checks it is equipped, affordable and off cooldown, resolves the player's move, runs the enemy AI, and returns an ordered list of events (`turnStart`, `move` with per-hit results, `skip`, `end`). Each event carries a snapshot of both fighters. The client animates the events and never decides outcomes. Battle state is stored as JSONB and locked with `SELECT … FOR UPDATE`, so double-clicks or parallel requests can't resolve a turn twice. Rewards are paid in the same transaction that closes the battle.

**Live duels.** Rooms live in memory in one server process, and the browser asks for news of its room (`/api/arena/news`): the server answers as soon as something happens, or after 20 seconds. Unlike an endless stream this gets through every proxy and tunnel. A finished duel is settled in one database transaction. Restarting the server ends running duels, and running more than one server instance would need shared room state.

**Accounts.** Passwords are hashed with PBKDF2-HMAC-SHA256 (600,000 iterations, per-user salt) from Go's standard library. Sessions are random 256-bit tokens; only their SHA-256 hash is stored. Cookies are `HttpOnly` and `SameSite=Lax`. Login and registration are rate-limited per IP, and state-changing requests must be JSON, which blocks cross-site form posts.

**Economy.** Every ryo change is written to a `ledger` table. Purchases use a conditional `UPDATE … WHERE ryo >= price`, so balances can't go negative.

**Picture levels.** The game measures the graphics card and picks a level from 0 (Lowest) to 4 (Ultra); the player can change it. Ultra adds finer hair, rounder faces, real leaves and needles, stone with depth, contact shadows and depth of field. Phones and small graphics chips load lighter copies from `parts/lite/`.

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
| PUT | `/api/loadout` | `{slots: [ids…]}` | 1–8 owned techniques, in key order |
| POST | `/api/battles` | `{mission}` | A mission id, `tower:<floor>` or `hunt:<enemy>`; forfeits any running battle |
| GET | `/api/battles/active` | | Resume after a reload |
| POST | `/api/battles/{id}/turn` | `{move}` | Returns events, and the reward when it ends |
| POST | `/api/battles/{id}/forfeit` | `{}` | Counts as a loss |
| POST | `/api/wardrobe/{id}/buy` | `{}` | For example `hair:braid` |
| PUT | `/api/look` | the whole look | Only pieces the player owns |
| POST | `/api/claim` | `{kind, id}` | `gift`, `daily` or `goal` |
| POST | `/api/arena/enter` | `{mode, private, code}` | Quick match, new private room, or join by code |
| POST | `/api/arena/start` | `{}` | Host only; fills free seats with bots |
| POST | `/api/arena/switch` | `{side}` | Change seat in a 2 vs 2 lobby |
| POST | `/api/arena/move` | `{move, target}` | |
| POST | `/api/arena/leave` | `{}` | |
| GET | `/api/arena/news?room=&since=` | | What happened in the room since that message, waits up to 20 s; 204 when not in a room |
| GET | `/api/arena` | | How many people are online, and how many wait for an opponent |
| GET | `/api/leaderboard` | | Top 20 by rating |
| GET | `/api/health` | | Database check |

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | required | PostgreSQL connection string |
| `PORT` | `8080` | HTTP port |
| `HOST` | all | Address to listen on, `127.0.0.1` behind a tunnel or proxy on the same machine |
| `COOKIE_SECURE` | `false` | Set `true` when served over HTTPS |
| `TRUST_PROXY` | `false` | Use `X-Forwarded-For` for rate limiting behind a reverse proxy |

For a quick round with friends, a temporary public link is enough. It lasts as long as both programs run, and the address is new every time:

```bash
HOST=127.0.0.1 PORT=8090 COOKIE_SECURE=true TRUST_PROXY=true DATABASE_URL=… go run ./cmd/server
cloudflared tunnel --url http://127.0.0.1:8090
```

## Tests

```bash
make test                                      # unit tests: battle engine, balance, auth
scripts/smoke.sh http://localhost:8080          # end-to-end against a running server
```

The battle tests play 200 seeded fights per mission to check every battle finishes, values stay in range, and each mission is winnable.

## Adding content

- **A technique:** add it to `Techniques` in `internal/game/catalog.go` with its damage and effects, stage it in `MOVES` in `web/static/moves.js`, and add a still to `web/static/img/t/`.
- **One of the newer techniques:** `internal/game/arts.go` holds the rules, `web/static/arts.js` the scene, built from the set pieces in `web/static/kit.js`.
- **An opponent:** add it to `Enemies` with a look made of wardrobe parts, and to `Missions`.
- **An outfit from existing cuts:** add a line to `art/robes.py` and run it. It writes `internal/game/robes.go` and `web/static/robes.js`. New cuts and add-ons go into `art/pieces.py`.
- **A weapon or back item from existing parts:** add a line to `art/armoury.py` and run it. It writes `internal/game/armoury.go` and `web/static/armoury.js`. New parts go into `art/forge.py` and `art/packs.py`.
- **A wardrobe piece:** build it in `art/wardrobe.py`, `art/outfits.py` or `art/hair.py`, and add it to `Wardrobe` in `internal/game/wardrobe.go`.
- **An achievement:** append to `Goals` in `goals.go`.
- **A schema change:** add `migrations/004_….sql`. It runs once on the next start.

The dense hair for the Ultra level is a second set: `python art/hair.py web/static/parts hd`.

Rebuild the art with Blender 5.3 or newer. The faces start from MakeHuman bodies, so `people.py` needs the MPFB extension with the MakeHuman system assets (CC0). The other Python scripts need numpy and Pillow.

```bash
blender -b -P art/people.py -- art/cache                                  # bodies
python art/faces.py web/static/parts                                      # faces
python art/hair.py web/static/parts                                       # hairstyles
blender -b --factory-startup -P art/wardrobe.py -- web/static/parts       # clothes, headgear, weapons
blender -b --factory-startup -P art/animations.py -- web/static/models/anims.glb
blender -b --factory-startup -P art/world.py -- web/static/parts          # arena and props
blender -b --factory-startup -P art/spirits.py -- web/static/parts        # giants, relics, dragon, hawk, viper
blender -b --factory-startup -P art/pets.py -- web/static/parts           # pets
blender -b --factory-startup -P art/arsenal.py -- web/static/parts        # objects the newer techniques use
blender -b --factory-startup -P art/sky.py -- web/static/img              # landscapes
node scripts/lighter.mjs                                                  # light copies of faces, hair and arena for phones
```
