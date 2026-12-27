-- Gems, the Storm Circle membership, and orders paid with real money.
ALTER TABLE players
    ADD COLUMN gems         INTEGER NOT NULL DEFAULT 0 CHECK (gems >= 0),
    ADD COLUMN member_until TIMESTAMPTZ;
ALTER TABLE ledger ADD COLUMN gems INTEGER NOT NULL DEFAULT 0;

-- What a player ordered, at the price of that day. Gems are paid out once, when the order turns to paid.
CREATE TABLE orders (
    id           UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    player_id    BIGINT      NOT NULL REFERENCES players(id),
    pack         TEXT        NOT NULL,
    gems         INTEGER     NOT NULL CHECK (gems > 0),
    cents        INTEGER     NOT NULL CHECK (cents > 0),
    currency     TEXT        NOT NULL DEFAULT 'EUR',
    status       TEXT        NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'paid')),
    provider     TEXT        NOT NULL,
    provider_ref TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    paid_at      TIMESTAMPTZ
);
CREATE UNIQUE INDEX orders_ref ON orders (provider, provider_ref) WHERE provider_ref IS NOT NULL;
CREATE INDEX orders_player ON orders (player_id, created_at DESC);
