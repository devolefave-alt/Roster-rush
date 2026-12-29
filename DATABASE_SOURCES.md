# Roster Rush player database

Last assembled: 2026-12-28

## File format

`players.json` is UTF-8 JSON: an array of records with `name`, `league`, and `era`. It is consumed directly by `index.html`. Names are deduplicated within each league using normalized spelling (case, accents, punctuation, and spaces ignored); same-name players in different leagues are retained.

## Source notes and method

- **MLB — debut-filtered Lahman player register.** Names are imported from the Lahman/SABR 2025 `People.csv` only where the `debut` field is populated. This is a game-debut filter, rather than a draft/roster filter. The release covers 1871–2025 and includes the recognized historical major leagues and Negro Leagues. Sources: https://sabr.org/lahman-database/ and https://github.com/cbwinslow/lahman-database-csv
- **NHL — official career appearance register.** The NHL list is rebuilt from the official NHL Records API all-time skater and goalie career-stat tables that combine regular-season and playoff appearances, keeping only each player's all-franchise career row and discarding team-split duplicates. The old third-party register produced more than 20,000 names despite NHL reporting fewer than 9,000 players to have appeared in a regular-season or playoff game; it has been retired because it inflated the NHL denominator. Official source endpoints: https://records.nhl.com/site/api/skater-career-scoring-regular-plus-playoffs and https://records.nhl.com/site/api/goalie_career_stats_incl_playoffs. Current ESPN-reported roster additions supplement newly listed players.
- **NFL — nflverse player register plus legacy historical names.** The refreshed register uses nflverse's one-row-per-player dataset (26,513 rows in the 2026-12-28 release), which its maintainers describe as covering players on NFL rosters from 1974 onward and additional roster data from 1999 onward. Players who never made a roster are out of scope; pre-1974 coverage is supplemented by the prior curated all-time names. Sources: https://github.com/nflverse/nflverse-data/releases/tag/players and https://nflreadr.nflverse.com/articles/dictionary_players.html
- **NBA — all-time player index plus legacy names.** The refreshed register uses Bradley Analytics' A–Z index, which states coverage of 5,194 NBA players from 1946–47 through 2026–27. It is a secondary statistical index, not an official league register. Source: https://www.bradley-analytics.com/players


- **Current roster supplement — ESPN-reported snapshot dated 2026-12-28.** `current_players.json` contains names missing from the historical register after normalization, drawn from all 124 current NBA, NFL, MLB, and NHL franchise roster feeds in the public [LAST LEGEND active-roster snapshot](https://github.com/AlexRosen23/LASTLEGEND/blob/gh-pages/data/active_rosters_v24.json). The source snapshot lists NBA 529, NFL 2615, MLB 1201, and NHL 876 distinct rostered players. It includes players ESPN lists on team rosters, including injured/inactive designations; it is not independent official league verification. Unique additions after deduplication: NFL 99, NBA 2, MLB 311, NHL 306. The game loads both JSON files and deduplicates defensively.


## Coverage caveat

This is a broad multi-source database, but it is **not certified exhaustive for every player in all four leagues**. The current-roster supplement improves coverage of players listed on teams in the 2026 season. MLB uses a debut-filtered historical player register; NHL uses a broad historical player register with documented limitations. NFL historical coverage is strongest from 1974 onward and has a smaller pre-1974 curated supplement; the NBA index claims coverage from 1946–47 onward. Neither third-party source is independently certified as a complete official appearance register. Current team-roster coverage is a dated snapshot and can change with transactions. A missing historical name is a data gap, not evidence that the athlete never played.

## Counts

| League | Players |
|---|---:|
| NFL | 25,522 |
| NBA | 5,165 |
| MLB | 20,894 |
| NHL | 20,267 |
| **Total** | **71,848** |
