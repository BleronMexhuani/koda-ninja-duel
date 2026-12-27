-- Orders paid from a wallet. What an order costs in the chosen coin is fixed for a while; every payment the chain reports is kept.
ALTER TABLE orders
    ADD COLUMN coin        TEXT,
    ADD COLUMN units       NUMERIC(78, 0) CHECK (units > 0),
    ADD COLUMN quote_until TIMESTAMPTZ,
    ADD COLUMN from_block  BIGINT;
CREATE INDEX orders_waiting ON orders (created_at) WHERE provider = 'crypto' AND status = 'open';

CREATE TABLE crypto_payments (
    ref        TEXT           PRIMARY KEY, -- transaction and place of the event in it
    order_id   UUID           NOT NULL REFERENCES orders(id),
    payer      TEXT           NOT NULL,
    token      TEXT           NOT NULL,
    units      NUMERIC(78, 0) NOT NULL,
    counts     BOOLEAN        NOT NULL, -- false: paid with another coin than ordered
    created_at TIMESTAMPTZ    NOT NULL DEFAULT now()
);
CREATE INDEX crypto_payments_order ON crypto_payments (order_id);
