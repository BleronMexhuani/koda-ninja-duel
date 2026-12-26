-- Up to eight techniques in battle.
ALTER TABLE player_techniques DROP CONSTRAINT player_techniques_slot_check;
ALTER TABLE player_techniques ADD CONSTRAINT player_techniques_slot_check CHECK (slot BETWEEN 0 AND 7);

-- Jade tokens, a player's own look, and the record behind goals, the tower and hunts.
ALTER TABLE players
    ADD COLUMN tokens   INTEGER NOT NULL DEFAULT 0 CHECK (tokens >= 0),
    ADD COLUMN look     JSONB,
    ADD COLUMN progress JSONB   NOT NULL DEFAULT '{}';
ALTER TABLE ledger ADD COLUMN tokens INTEGER NOT NULL DEFAULT 0;

CREATE TABLE player_items (
    player_id   BIGINT      NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    item_id     TEXT        NOT NULL,
    acquired_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (player_id, item_id)
);

-- Whole characters became single pieces of clothing. Whoever bought one keeps what it wore.
INSERT INTO player_items (player_id, item_id, acquired_at)
SELECT s.player_id, m.item_id, s.acquired_at
FROM player_skins s
JOIN (VALUES ('bandit', 'outfit:rogue'), ('bandit', 'weapon:odachi'),
             ('acolyte', 'outfit:monk'), ('acolyte', 'weapon:staff'),
             ('kunoichi', 'outfit:shinobi'), ('kunoichi', 'gear:halfmask'),
             ('varga', 'outfit:monk'), ('varga', 'gear:straw'), ('varga', 'weapon:ringstaff'),
             ('ikaru', 'outfit:monk'), ('ikaru', 'back:drums'), ('ikaru', 'weapon:ringstaff')) AS m (skin_id, item_id)
  ON m.skin_id = s.skin_id
ON CONFLICT DO NOTHING;
DROP TABLE player_skins;
ALTER TABLE players DROP COLUMN skin;
