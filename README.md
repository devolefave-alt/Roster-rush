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
- Rarity-based scoring: less-common surnames and first names earn bonus points, measured against the full combined player database across all four leagues.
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
Each correct answer earns a letter-pool base score (affected by difficulty) plus a name-rarity bonus. Rarity is estimated from how often the athlete’s first and last name components occur across the full combined player database: surname rarity is weighted more heavily, and uncommon first names add a smaller bonus. This is a reproducible database-based proxy, not real-world player recognition or answer-rate data. Rarity counts include all four leagues, regardless of the leagues selected for a round.
