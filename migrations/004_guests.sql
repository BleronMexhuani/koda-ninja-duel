-- Guests play without a name or password until they choose to keep their fighter.
ALTER TABLE players ADD COLUMN guest BOOLEAN NOT NULL DEFAULT FALSE;
CREATE INDEX players_guest_idx ON players (id) WHERE guest;
