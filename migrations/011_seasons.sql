-- Seasons of the duel ranking. rating belongs to rating_season (0: from before the first one);
-- the server carries it over when a later season has begun. title is the one a player wears.
ALTER TABLE players
    ADD COLUMN rating_season INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN title         TEXT    NOT NULL DEFAULT '';

-- How somebody did in a season. peak is the highest rating they held after a duel that counted.
CREATE TABLE season_records (
    season     INTEGER     NOT NULL,
    player_id  BIGINT      NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    rating     INTEGER     NOT NULL CHECK (rating >= 0),
    peak       INTEGER     NOT NULL DEFAULT 0,
    duels      INTEGER     NOT NULL DEFAULT 0,
    wins       INTEGER     NOT NULL DEFAULT 0,
    claimed_at TIMESTAMPTZ,
    PRIMARY KEY (season, player_id)
);
CREATE INDEX season_records_order ON season_records (season, rating DESC, peak DESC, wins DESC, player_id);
CREATE INDEX season_records_player ON season_records (player_id);

-- How often two players met in ranked duels on a day. Each time counts less.
CREATE TABLE duel_meetings (
    day  DATE    NOT NULL,
    low  BIGINT  NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    high BIGINT  NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    met  INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (day, low, high),
    CHECK (low < high)
);

-- The best try of every player at the trial of a week, and how many of its rewards were collected.
CREATE TABLE trial_scores (
    week      INTEGER     NOT NULL,
    player_id BIGINT      NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    score     INTEGER     NOT NULL DEFAULT 0 CHECK (score >= 0),
    turns     INTEGER     NOT NULL DEFAULT 0,
    health    INTEGER     NOT NULL DEFAULT 0,
    energy    INTEGER     NOT NULL DEFAULT 0,
    tries     INTEGER     NOT NULL DEFAULT 0,
    paid      INTEGER     NOT NULL DEFAULT 0,
    scored_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (week, player_id)
);
CREATE INDEX trial_scores_order ON trial_scores (week, score DESC, scored_at, player_id);
CREATE INDEX trial_scores_player ON trial_scores (player_id);
