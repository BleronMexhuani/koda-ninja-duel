-- What a player did in the Workshop. The materials themselves are part of the player's record.
CREATE TABLE workshop_log (
    id         BIGSERIAL PRIMARY KEY,
    player_id  BIGINT      NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    act        TEXT        NOT NULL CHECK (act IN ('forge', 'craft', 'dismantle')),
    item_id    TEXT        NOT NULL,
    step       INTEGER     NOT NULL DEFAULT 0,
    ryo        INTEGER     NOT NULL DEFAULT 0,
    mats       JSONB       NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX workshop_log_player ON workshop_log (player_id, created_at DESC);
