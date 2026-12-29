# Player Recognition Index (PRI) and career evidence

## Important distinction

The target is public recognizability, not player quality. There is no complete free historical public-awareness survey covering all 71,848 names in the game database. The current score is therefore a **career-evidence proxy**, not a direct measure of how many casual fans know a name. It should not be described as a definitive popularity score.

## Evidence model

The reproducible evidence layer combines career production, games and seasons played, major awards and honors, All-Star selections, and Hall of Fame induction where the source provides it. Scores are normalized within broad 10-year career-era cohorts and the full league, then blended 65% era cohort / 35% full-league percentile.

For names with reviewed recognition anchors, the displayed recognition estimate is calibrated as 75% reviewed anchor + 25% career-evidence percentile. Other matched names use the evidence percentile alone. This keeps a strong career-stat profile from automatically becoming a household-name score. Anchor-calibrated scores are marked medium confidence; unanchored career-evidence scores carry the source confidence.

## League sources

- **MLB:** Lahman/SABR tables (People, AwardsPlayers, AllstarFull, HallOfFame, Batting, Pitching), joined internally by Lahman playerID. Broad historical coverage. https://sabr.org/lahman-database/ and https://github.com/cbwinslow/lahman-database-csv
- **NBA:** Basketball-Reference-derived public CSVs for player totals, All-Star selections, end-of-season teams, award shares, and career information. This is a community mirror, not an official NBA release. https://github.com/sumitrodatta/bball-reference-datasets
- **NHL:** Official NHL Records API all-time regular-season career tables: `skater-career-scoring-regular-season` for skaters and `goalie-career-stats` for goalies. The pipeline also adds career All-Star game appearances from the skater/goaltender All-Star career endpoints and Hockey Hall of Fame induction flags from `hof/players`. These records are joined to the game database by normalized full name. https://records.nhl.com/site/api/skater-career-scoring-regular-season, https://records.nhl.com/site/api/goalie-career-stats, https://records.nhl.com/site/api/all-star-skater-career-stats, https://records.nhl.com/site/api/all-star-goaltender-career-stats, and https://records.nhl.com/site/api/hof/players
- **NFL:** A Pro Football Reference-derived historical player register and career-statistics table provide career spans and all-era career production. nflverse/PFR draft-pick data adds Hall of Fame, All-Pro, Pro Bowl, and Approximate Value signals for drafted players in the modern draft dataset. These PFR-derived files are community-maintained scrapes, not official NFL records; some defensive statistics are incomplete or historically inconsistent. https://github.com/NossaGTS/pfyscraper and https://github.com/nflverse/nflverse-data/releases/tag/draft_picks

## Matching and confidence

Source records are matched to the player master by normalized full name within league. MLB and NBA source tables use source IDs internally for table joins; final linking to the master is name-based. NHL and NFL career sources also use normalized full-name matching in the current build. Name collisions, aliases, spelling variants, and inconsistent historical naming can cause misses or false matches. The generated `career_evidence.json` reports matched-player counts and percentages by league; unscored players retain the provisional default rather than receiving invented evidence.

## What this first pass does not claim

It does not measure social reach, search interest, media mentions, household-name status, or casual-fan survey recognition. NHL career tables cover players with recorded NHL career statistics, while the game master currently contains a broader third-party NHL name list; that explains why NHL evidence coverage is lower than the other leagues and warrants a future roster-source audit. NFL career data is now all-era, but the honors supplement is not a complete official historical awards register. The game therefore treats the score as a transparent evidence proxy, not a definitive public-awareness ranking.

## Next upgrades

Add stable ID crosswalks; audit the NHL master-name source against official NHL career and current-roster records; improve historical NFL award/Hall of Fame coverage; and validate the recognition anchors against a blinded panel of names from every league and era before calling this a definitive PRI.
