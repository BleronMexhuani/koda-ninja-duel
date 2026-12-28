-- The attack with the weapon is always at hand now and needs no slot any more.
UPDATE player_techniques SET slot = NULL WHERE technique_id = 'strike';
