-- Whose fighter a player may call into a mission.
CREATE TABLE friends (
    player_id  BIGINT      NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    friend_id  BIGINT      NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (player_id, friend_id),
    CHECK (player_id <> friend_id)
);
