# Roster Rush — Sports Name Challenge

## Files
- `index.html` — playable game; loads the player database from `players.json`.
- `players.json` — historical player-name database (71,130 records).
- `current_players.json` — dated current-roster additions from all four leagues.
- `DATABASE_SOURCES.md` — source notes, methodology, and coverage limitations.

## Play locally
Open `index.html` in a modern browser. Keep `players.json` beside it so the game can load the database. No install, account, or application server is required. Scores are stored in that browser's local storage.

## Publish
This is a static site and can be hosted on a free static-site plan. The published site must include `index.html`, `players.json`, and `current_players.json` at the same path. Render's static site service publishes the repository root.

## Game features
- Classic, Sudden Death, and Marathon modes.
- Daily challenge.
- First-name, last-name, and either-name matching.
- NFL, NBA, MLB, and NHL filters.
- Easy, Medium, Hard, and Expert scoring modifiers.
- Athlete-recognition scoring: less-recognized athletes earn larger obscurity bonuses; curated recognition anchors include stars and lesser-known role players across all four leagues.
- Local leaderboard stored in the current browser.

## Database
The current database contains 71,848 unique name records across the four leagues:
- NFL: 25,522
- NBA: 5,165
- MLB: 20,894
- NHL: 20,267

NFL coverage uses the nflverse roster register (1974 onward) plus earlier curated names; NBA coverage uses an all-time index spanning 1946–47 through 2026–27. MLB and NHL use broad historical registers, and a dated current-roster supplement catches names not present in those sources. The combined dataset is broad but not certified exhaustive. See [DATABASE_SOURCES.md](DATABASE_SOURCES.md) for source limits.

Each JSON record has `name`, `league`, and `era`. Names are deduplicated within each league using normalized spelling.

## Current limitations
- Leaderboard entries are local to one browser/device and do not sync.
- There is no shared room code, simultaneous multiplayer, user accounts, or server-side anti-cheat.
- The database is not a licensed or authoritative live sports feed. Review names, spelling, rights, and league coverage before commercial publication.

## Scoring note
Each correct answer earns a letter-pool base score (affected by difficulty) plus an obscurity bonus derived from the athlete recognition index. The index is a curated set of recognition anchors scored from 0–100: widely recognized athletes receive little or no bonus, while less-recognized athletes receive more. For example, Barry Bonds is scored at 100 and Bruce Bowen at 24, so Bowen earns a substantially larger obscurity bonus. Athletes not yet included in the curated index receive a provisional neutral recognition score of 55; the interface labels these scores as provisional. The index is an editorial estimate, not a measured survey or live search-popularity ranking. See `recognition.json` for scores and methodology.
