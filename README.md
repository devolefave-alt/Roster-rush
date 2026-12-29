# Roster Rush — Sports Name Challenge

## Files
- `index.html` — playable game; loads the player database from `players.json`.
- `players.json` — historical player-name database (41,220 records).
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
- Local leaderboard stored in the current browser.

## Database
The current database contains 44,748 unique name records across the four leagues:
- NFL: 2,870
- NBA: 717
- MLB: 20,894
- NHL: 20,267

The dataset combines historical source lists with a dated current-team-roster supplement. Historical NFL and NBA coverage remains curated and the combined data is not certified exhaustive. See [DATABASE_SOURCES.md](DATABASE_SOURCES.md) for details and limitations.

Each JSON record has `name`, `league`, and `era`. Names are deduplicated within each league using normalized spelling.

## Current limitations
- Leaderboard entries are local to one browser/device and do not sync.
- There is no shared room code, simultaneous multiplayer, user accounts, or server-side anti-cheat.
- The database is not a licensed or authoritative live sports feed. Review names, spelling, rights, and league coverage before commercial publication.

## Scoring note
Rarity is an estimate based on the number of eligible matching players in the selected local pool. It is not based on real player answer rates.
