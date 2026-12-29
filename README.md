# Roster Rush — private friends build

## Files
- `index.html` — playable game.
- `players.json` — separate, editable player database (423 curated entries).
- `README.md` — setup and publishing notes.

The player list is embedded into `index.html` for reliable static hosting. `players.json` is the canonical editable export; after changing it, regenerate the embedded `PLAYERS` array in `index.html` (or use the simple replacement workflow described below).

## Play locally
Open `index.html` in a modern browser. No install, account, server, or internet connection is required. Scores are stored in that browser's local storage.

## Publish a private preview
Upload `index.html` to a static host such as Netlify, Cloudflare Pages, or GitHub Pages. For a private friends-only preview, enable the host's access protection / password protection. The game itself does not implement account authentication.

## What is included
- Classic (five rounds), Sudden Death, and Marathon modes.
- Daily challenge with the same five letters for a given calendar date (the daily challenge uses the default all-league / either-name setup).
- First-name, last-name, and either-name matching.
- NFL, NBA, MLB, NHL filters.
- Easy, Medium, Hard, Expert scoring modifiers.
- Local leaderboard stored on the current browser/device.
- Curated athlete database covering current and historical names.

## Important launch limitations
This is a polished static prototype, not yet a full online multiplayer product:
- Local leaderboard entries do not sync between devices.
- There is no shared room code / live simultaneous multiplayer service or local pass-and-play mode yet.
- There are no user accounts, server-side anti-cheat, moderation, or centrally managed database.
- The player list is a curated starter dataset, not a licensed or authoritative live sports feed. Review names, spelling, rights, and league coverage before commercial publication.

To make public launch-grade online play, add a backend (for example Supabase or Firebase) for accounts, persistent scores, room state, realtime updates, rate limits, and server-validated scoring. Keep `players.json` as the seed dataset and move the authoritative copy server-side. Add privacy policy, terms, accessibility review, analytics consent as applicable, and hosting/domain configuration.

## Database maintenance
`players.json` is plain JSON. Each record has `name`, `league`, and `era`. Keep names unique after punctuation/diacritic normalization. Add aliases in a future schema if you want alternate accepted spellings. Rebuild the `PLAYERS` constant in `index.html` from the JSON before redeploying.

## Scoring note
Rarity is currently an estimate based on the number of eligible matching players in the selected local pool. It is not based on real player answer rates. The difficulty selector adjusts points but does not change the database validation rules.