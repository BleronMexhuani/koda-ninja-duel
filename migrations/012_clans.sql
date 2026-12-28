-- Clans, and the boss they wear down together every week.
CREATE TABLE clans (
    id         BIGSERIAL   PRIMARY KEY,
    name       TEXT        NOT NULL,
    crest      JSONB       NOT NULL,
    code       TEXT        NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX clans_name ON clans (lower(name));

-- role: 0 member, 1 officer, 2 leader. Nobody is in two clans.
CREATE TABLE clan_members (
    player_id BIGINT      PRIMARY KEY REFERENCES players(id) ON DELETE CASCADE,
    clan_id   BIGINT      NOT NULL REFERENCES clans(id) ON DELETE CASCADE,
    role      SMALLINT    NOT NULL DEFAULT 0 CHECK (role BETWEEN 0 AND 2),
    joined_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX clan_members_clan ON clan_members (clan_id);
CREATE UNIQUE INDEX clan_members_leader ON clan_members (clan_id) WHERE role = 2;

CREATE TABLE clan_requests (
    clan_id    BIGINT      NOT NULL REFERENCES clans(id) ON DELETE CASCADE,
    player_id  BIGINT      NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (clan_id, player_id)
);
CREATE INDEX clan_requests_player ON clan_requests (player_id);

-- The boss of a clan in a week. clan_id refers to nothing on purpose: what somebody
-- has earned stays theirs when the clan is gone.
CREATE TABLE clan_bosses (
    clan_id BIGINT  NOT NULL,
    week    INTEGER NOT NULL,
    stage   INTEGER NOT NULL DEFAULT 1 CHECK (stage >= 1),
    hp      INTEGER NOT NULL CHECK (hp > 0),
    PRIMARY KEY (clan_id, week)
);

-- What a player did in a week, always for one clan: the one they fought for first.
-- paid counts the rewards for their own damage, stages those for stages that fell.
CREATE TABLE clan_hits (
    week      INTEGER NOT NULL,
    player_id BIGINT  NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    clan_id   BIGINT  NOT NULL,
    damage    INTEGER NOT NULL DEFAULT 0,
    day       DATE    NOT NULL,
    tries     INTEGER NOT NULL DEFAULT 0,
    paid      INTEGER NOT NULL DEFAULT 0,
    stages    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (week, player_id)
);
CREATE INDEX clan_hits_clan ON clan_hits (clan_id, week);
