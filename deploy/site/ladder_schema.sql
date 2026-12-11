-- ============================================================================
-- CrawlBand + FrogCrawl Unified Hall of Fame Schema (Cloudflare D1 / SQLite)
-- Companion to worker.js (/api/ladder, /api/morgues, /api/morgues/submit)
--
-- Apply to D1:
--   npx wrangler d1 create crawlband-ladder
--   npx wrangler d1 execute crawlband-ladder --file=deploy/site/ladder_schema.sql --remote
-- ============================================================================

CREATE TABLE IF NOT EXISTS runs (
  id             TEXT PRIMARY KEY,
  game           TEXT NOT NULL CHECK (game IN ('frogcrawl', 'crawlband')),
  version        TEXT NOT NULL DEFAULT '',
  world_preset   TEXT NOT NULL DEFAULT 'curated',
  mode           TEXT NOT NULL DEFAULT 'standard',   -- standard | extended | chaos | sprint
  sprint_name    TEXT NOT NULL DEFAULT '',
  player         TEXT NOT NULL,
  species        TEXT NOT NULL DEFAULT '',
  background     TEXT NOT NULL DEFAULT '',
  personality    TEXT NOT NULL DEFAULT '',
  god            TEXT NOT NULL DEFAULT '',
  xl             INTEGER NOT NULL DEFAULT 1,
  runes          INTEGER NOT NULL DEFAULT 0,
  score          INTEGER NOT NULL DEFAULT 0,
  turns          INTEGER NOT NULL DEFAULT 0,
  duration_sec   INTEGER NOT NULL DEFAULT 0,
  outcome        TEXT NOT NULL DEFAULT 'death',      -- win | death | quit
  victory_tier   TEXT NOT NULL DEFAULT '',           -- 3-rune | extended | chaos_serpent_slayer | sprint | winner
  killer         TEXT NOT NULL DEFAULT '',
  branch         TEXT NOT NULL DEFAULT '',
  morgue_key     TEXT NOT NULL DEFAULT '',
  verified       INTEGER NOT NULL DEFAULT 0,         -- 1 = HMAC-verified WebTiles, 0 = self-submitted
  created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_runs_game_score
  ON runs (game, mode, score DESC, turns ASC);

CREATE INDEX IF NOT EXISTS idx_runs_game_preset_score
  ON runs (game, world_preset, score DESC);

CREATE INDEX IF NOT EXISTS idx_runs_recent
  ON runs (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_runs_morgue_key
  ON runs (morgue_key);
