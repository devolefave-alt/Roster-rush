# Roster Rush — Sports Name Challenge

## Files
- `index.html` — playable game; loads the player database from `players.json`.
- `players.json` — historical player-name database (60,511 records).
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
The current database contains 60,931 unique name records across the four leagues:
- NFL: 25,522
- NBA: 5,165
- MLB: 20,894
- NHL: 9,350

NFL coverage uses the nflverse roster register (1974 onward) plus earlier curated names; NBA coverage uses an all-time index spanning 1946–47 through 2026–27. MLB uses a debut-filtered historical register; NHL uses the NHL public player-ID directory filtered to players with a recorded last NHL season, plus a dated current-roster supplement. NHL has 9,350 names: 5,335 have matched career evidence and 4,007 remain at a neutral provisional score with low confidence. The combined dataset is broad but not certified exhaustive. See [DATABASE_SOURCES.md](DATABASE_SOURCES.md) for source limits.

Each JSON record has `name`, `league`, and `era`. Names are deduplicated within each league using normalized spelling.

## Current limitations
- Leaderboard entries are local to one browser/device and do not sync.
- There is no shared room code, simultaneous multiplayer, user accounts, or server-side anti-cheat.
- The database is not a licensed or authoritative live sports feed. Review names, spelling, rights, and league coverage before commercial publication.

## Scoring note
The game uses a 0–100 career-evidence proxy. MLB/NBA/NHL use career production and available honors; NFL uses all-era career totals adjusted within position groups and broad career-start eras, plus games and seasons. Higher scores indicate stronger career evidence and earn a smaller obscurity bonus. This is not a direct public-awareness survey; source coverage varies by league, offensive linemen and NFL specialists have less comparable statistical evidence, and unsupported names remain provisional. See RECOGNITION_METHODOLOGY.md and career_evidence.json.
