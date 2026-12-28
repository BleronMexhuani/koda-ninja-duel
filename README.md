# Koda: Path of the Storm

A turn-based 3D ninja dueling game with a Go server. It runs in the browser on computers and phones, and as an app on Windows. Players fight each other live, 1 vs 1 or 2 vs 2, follow a story of 46 fights in seven chapters, climb an endless tower and hunt marked bosses. There are 195 techniques to learn and 715 things in the wardrobe. Every battle is worked out on the server, so results and rewards can't be faked from the browser.

The people, clothes, hair, weapons, arena and landscapes are made in Blender by the Python scripts in `art/`. The browser draws them with three.js, without a build step.

## Running it

**A server**, with Docker:

```bash
docker compose up --build        # http://localhost:8080
```

Without Docker you need Go 1.24 and PostgreSQL:

```bash
make db        # only the database, in Docker; or point DATABASE_URL at your own
make run       # DATABASE_URL defaults to postgres://koda:koda@localhost:5432/koda
```

The server creates and updates its tables when it starts.

**The Windows app** is one file and needs no database and no account:

```bash
make pc                                    # bin/Koda.exe
make pc SERVER=https://your-server         # the same, with the address for online play built in
```

It opens its own window with the Chrome or Edge that is installed. Playing alone needs no connection, and progress is kept in `save.json`. For online play only the duel travels, the art comes from the player's own computer. The app takes invite links too, `https://server/c/CODE` or the older `https://server/#join=CODE`.

### Settings

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | required | PostgreSQL connection string |
| `PORT` | `8080` | HTTP port |
| `HOST` | all | Address to listen on, `127.0.0.1` behind a proxy on the same machine |
| `COOKIE_SECURE` | `false` | `true` when served over HTTPS. Links in previews are then `https` too |
| `TRUST_PROXY` | `false` | `true` behind a proxy of your own: takes the visitor's address from `X-Forwarded-For` and the protocol from `X-Forwarded-Proto` |
| `GUESTS` | open | `closed`: nobody plays without a name and a password |
| `PAYMENTS` | off | `test`: gems without paying, only for trying the shop out |
| `CRYPTO` | off | A settings file for payments on a blockchain. Unfinished, leave it out |

`cmd/koda-unlock` opens everything for one existing account. It works on the database, so only whoever runs the server can use it.

## Arriving

The page shows the form and a painting first, and fetches the game while the visitor types. A new player goes straight into a fight with Hana, who teaches by doing: the weapon is free and gives energy, techniques cost it and Charge gives it back, and a guard takes the weight out of a big blow. It can be skipped and doesn't come back. Afterwards the village always shows one next step.

**Challenge links.** A private room has a link, `/c/CODE`. Its preview in a messenger shows the name of the host and nothing else about them. Whoever opens it chooses a name and a password and is in the room, and the duel starts by itself once both are there. Newcomers who have not chosen their natures yet are lent four techniques for it. The room stays open as long as the host keeps the game open, three hours at most.

**Sharing a victory.** The button on the result makes a picture in the browser and opens a private room, so the link on the picture leads to a fight. The picture leaves the computer only when the player shares or saves it.

## How a fight works

- **Turns.** Everybody fills a gauge as fast as they are, and whoever fills it first acts.
- **Who begins.** The faster ninja. In a duel everybody else stands behind Guard and Bulwark until their own first turn. Nobody loses more than two turns in a row, whatever holds them.
- **Energy.** The pool is 100 at level 1 and grows by 6 a level up to 200. A fight begins with a full one, and 8 come back every turn. The weapon attack costs nothing. Charge gives a good part of it back.
- **Natures.** Fire beats wind, wind beats storm, storm beats earth, earth beats water, water beats fire. A player chooses two after the first lesson. Changing one later costs 40 tokens, and a Jonin masters a third.
- **Loadout.** Up to 8 techniques. They have three ranks, some have other forms, and 8 can be awakened.
- **Conditions.** 43 of them. The game explains each one when you point at it or hold it.
- **Pouch and companions.** Two kinds of supplies, and a pet that joins in every third turn.

**Duels.** Quick match or a private room. Everybody has 175 health and the full energy pool, whatever their level, and 30 seconds a turn. After two missed turns a bot takes over. Bots take free seats of a public room after 40 seconds.

| Duel | Win | Loss | Rating |
|---|---|---|---|
| Public, only people | 140 ryo, 1 token, 90 XP | 40 ryo, 30 XP | Elo, K = 32 |
| Private, or with bots | 40 ryo, 30 XP | nothing | unchanged |

**Also there:** chapters with vows for extra pay, one contract a day, a tower from level 2, hunts, allies who jump in, friends, a Workshop that forges weapons and pieces from what opponents leave behind, two exams for Chunin and Jonin, training points, daily and weekly tasks, 30 achievements, and a wardrobe with 8 companions and 11 complete characters. Level *n* needs 100 × *n* XP for the next, and health in the story is 100 + 10 × level.

**Autoplay.** In missions a player can write a small JavaScript that picks the technique each turn.

**Shop.** Ryo and tokens are earned by playing, gems are the third currency. Membership gives a daily gift, 25% more ryo and XP outside duels, more hunts and more saved loadouts. Nothing of it counts in a duel.

## Structure

```
cmd/server/          the server: settings, database, HTTP
cmd/koda-pc/         the Windows app, the same game with a save file
cmd/koda-unlock/     opens everything for one account
internal/game/       the rules: techniques, opponents, story, levels, battle, computer opponents
internal/store/      where players are kept: PostgreSQL for the server, one file for the app
internal/api/        HTTP routes, sign-in, limits, live duels (arena.go), links and previews (page.go, invite.go)
internal/chain/      reads payments from a blockchain, off by default
contracts/           the matching contracts, unfinished
migrations/          the database, one numbered file after the other
web/static/          the browser client
  door.js            signing in and loading, the only script the first screen needs
  app.js             the game behind it: stage, settings, the way into the village
  hub.js, village.js, workshop.js   menus, village and Workshop; first.js: next steps for new players
  battle.js, coach.js, card.js   the fight, Hana's lesson, the picture of a victory
  engine.js          3D stage: fighters, camera, playback of what the server sends
  look.js, world.js  puts a ninja together; arena, light and weather
  moves.js, arts.js and others   the scene of every technique
  parts/, models/, img/          made by the scripts in art/
  vendor/            three.js (MIT)
art/                 Blender and Python scripts for everything you see
scripts/             lighter.mjs: light copies for phones; smoke.sh: a check through the API
```

**The server decides.** The browser sends only the technique it picked. The server checks that it is equipped, affordable and rested, works out both sides, and returns an ordered list of events that the browser plays. A battle is locked in the database while a turn is worked out, so a double click can't play it twice, and a reward is paid in the transaction that ends the battle. Every change of ryo is written to `ledger`.

**Live duels** are kept in the memory of one server process. The browser asks for news (`GET /api/arena/news`), and the server answers when something happens or after 20 seconds, which gets through every proxy. A restart ends running duels, and several servers would need shared rooms.

**Accounts.** Passwords are hashed with PBKDF2-HMAC-SHA256, 600,000 iterations and a salt each. Of a session the database knows only the SHA-256 hash. Cookies are `HttpOnly` and `SameSite=Lax`. Signing in, guests and room codes are limited per address, and requests that change something must be JSON.

**Files.** Code is served under a path with its version (`/v/…/`), art with `?v=…`. Both may be kept by the browser forever, only the page itself is asked for each time. Phones and small graphics chips get lighter copies from `parts/lite/`. There are five picture levels, from Lowest to Ultra. The game measures the graphics card and picks one, and the player can change it.

The routes are listed in one place, `internal/api/server.go`.

## Tests

```bash
make test                                                   # vet and all tests; those of the database are skipped
TEST_DATABASE_URL=postgres://… go test -p 1 ./...           # with an empty database of their own
scripts/smoke.sh http://localhost:8080                      # through the API of a running server
```

The rule tests play many seeded fights to check that every battle ends, values stay in range and missions can be won, so `internal/game` takes several minutes. `web` checks that the browser and the server agree on rules and files.

## Adding content

- **A technique:** add it to `Techniques` in `internal/game/catalog.go` with its damage and effects, stage it in `MOVES` in `web/static/moves.js`, and add a still to `web/static/img/t/`.
- **One of the newer techniques:** `internal/game/arts.go` holds the rules, `web/static/arts.js` the scene, built from the set pieces in `web/static/kit.js`.
- **An opponent:** add it to `Enemies` with a look made of wardrobe parts, and to `Missions`.
- **An outfit from existing cuts:** add a line to `art/robes.py` and run it. It writes `internal/game/robes.go` and `web/static/robes.js`. New cuts and add-ons go into `art/pieces.py`.
- **A weapon or back item from existing parts:** add a line to `art/armoury.py` and run it. It writes `internal/game/armoury.go` and `web/static/armoury.js`. New parts go into `art/forge.py` and `art/packs.py`.
- **A wardrobe piece:** build it in `art/wardrobe.py`, `art/outfits.py` or `art/hair.py`, and add it to `Wardrobe` in `internal/game/wardrobe.go`.
- **An achievement:** append to `Goals` in `internal/game/goals.go`.
- **A new script for the browser:** import it where it is needed and add its name to `GAME` in `web/static/door.js`, so it is fetched early. `go test ./web` tells when one is missing.
- **A schema change:** put a file with the next free number into `migrations/`. It runs once on the next start. Only add things: the server may already have players.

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
