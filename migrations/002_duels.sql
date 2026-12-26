-- Characters a player owns and the one they fight as.
ALTER TABLE players ADD COLUMN skin TEXT NOT NULL DEFAULT 'koda';
CREATE TABLE player_skins (
    player_id   BIGINT      NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    skin_id     TEXT        NOT NULL,
    acquired_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (player_id, skin_id)
);

-- Player-versus-player record.
ALTER TABLE players
    ADD COLUMN rating      INTEGER NOT NULL DEFAULT 1000 CHECK (rating >= 0),
    ADD COLUMN duel_wins   INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN duel_losses INTEGER NOT NULL DEFAULT 0;
CREATE INDEX players_rating ON players (rating DESC);

CREATE TABLE duels (
    id         BIGSERIAL PRIMARY KEY,
    mode       TEXT        NOT NULL CHECK (mode IN ('1v1', '2v2')),
    ranked     BOOLEAN     NOT NULL,
    winner     TEXT        NOT NULL CHECK (winner IN ('a', 'b')),
    turns      INTEGER     NOT NULL,
    fighters   JSONB       NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
