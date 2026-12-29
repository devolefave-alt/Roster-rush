# Roster Rush player database

Last assembled: 2026-12-28

## File format

`players.json` is UTF-8 JSON: an array of records with `name`, `league`, and `era`. It is consumed directly by `index.html`. Names are deduplicated within each league using normalized spelling (case, accents, punctuation, and spaces ignored); same-name players in different leagues are retained.

## Source notes and method

- **MLB — debut-filtered Lahman player register.** Names are imported from the Lahman/SABR 2025 `People.csv` only where the `debut` field is populated. This is a game-debut filter, rather than a draft/roster filter. The release covers 1871–2025 and includes the recognized historical major leagues and Negro Leagues. Sources: https://sabr.org/lahman-database/ and https://github.com/cbwinslow/lahman-database-csv
- **NHL — historical player register.** Names are imported from the `@nhl-api/players` register. Its README describes the file as a list of players to have stepped on NHL ice and states an expected count of 16,892, while warning that omissions or duplicates may exist. The current source file yielded 20,238 name records and 19,682 distinct imported names after normalization; because this exceeds the README's stated count, treat the NHL set as broad but not independently audited for false positives. Source: https://github.com/vineyardbovines/nhl-api (MIT license).
- **NFL — curated all-time expansion.** Retains the prior game database and adds a broad set of historical names from the NFL 100 All-Time Team and Pro Football Reference historical lists. This is not a complete appearance register. Sources: https://www.nfl.com/100/all-time-team/ and https://www.pro-football-reference.com/awards/nfl-100-all-time-team.htm
- **NBA — curated NBA/ABA expansion.** Retains the prior game database and adds a broad set of historical NBA/ABA names cross-checked against the Basketball-Reference all-player index and historical player/Hall of Fame references. This is not a complete appearance register. References: https://www.basketball-reference.com/players/ and https://aidb.si/d/nba-players

## Coverage caveat

This is a substantial expansion built from public historical references, but it is **not certified exhaustive for every player in all four leagues**. MLB uses a debut-filtered historical player register; NHL uses a near-complete player register as described by its maintainers. NFL and NBA are still curated lists rather than fully appearance-derived registers. A missing name in either league is a data gap, not evidence that the athlete never played.

## Counts

| League | Players |
|---|---:|
| NFL | 379 |
| NBA | 297 |
| MLB | 20583 |
| NHL | 19961 |
| **Total** | **41220** |
