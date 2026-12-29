# Player Recognition Index (PRI) and career evidence

## Important distinction

The target is public recognizability, not player quality. No complete free historical public-awareness survey exists for all 71,848 names. The current model is therefore a **career-evidence proxy**, not a direct measure of how many casual fans know a name. It should not be marketed as a definitive popularity score.

## Evidence model, version 1

The reproducible evidence layer combines major career awards and honors, All-Star selections, Hall of Fame induction where available, career production, and games/seasons played. MLB/NBA/NHL scores are normalized by broad 10-year career-era cohorts and the full league, then blended 65% era cohort / 35% full-league percentile. NFL scores use position-adjusted percentiles, blended 50% position-and-era cohort / 25% all-era position group / 25% full-league percentile. Higher scores indicate stronger documented career evidence and serve as a first-pass proxy for likely recognition.

For the small set of names with reviewed recognition anchors, the game score is calibrated as 75% reviewed anchor + 25% career-evidence percentile. Other matched names use the evidence percentile alone. This prevents an accomplished but less widely recognized role player from being treated as a household name solely because of awards or longevity. Anchor-calibrated scores are marked medium confidence.

## Sources and coverage

- **MLB:** Lahman/SABR tables (People, AwardsPlayers, AllstarFull, HallOfFame, Batting, Pitching), joined by Lahman playerID. Broad historical coverage. https://sabr.org/lahman-database/ and https://github.com/cbwinslow/lahman-database-csv
- **NBA:** Basketball-Reference-derived public CSVs for player totals, All-Star selections, end-of-season teams, award shares, and career info. Community mirror, not an official NBA release. https://github.com/sumitrodatta/bball-reference-datasets
- **NHL:** Official NHL Records API all-time regular-plus-playoffs career tables: `skater-career-scoring-regular-plus-playoffs` for skaters and `goalie_career_stats_incl_playoffs` for goalies. The verified career tables currently yield about 5,358 distinct skater/goalie career profiles; this is the source-backed historical player universe, not the inflated 20,000-name third-party NHL register previously used. The current-roster supplement adds active NHL roster names, including players who have not yet appeared in an NHL game. These combined career tables include regular-season and playoff games, so playoff-only players are not excluded. The pipeline groups franchise-specific rows by NHL player ID, prefers an all-franchise aggregate when one is supplied, and otherwise sums each player's distinct franchise rows. This prevents losing multi-team careers while avoiding double-counting. It adds career All-Star game appearances, Hall of Fame induction flags, and NHL trophy-winner records joined through NHL player IDs; major individual trophies receive more weight than other award records. https://records.nhl.com/site/api/skater-career-scoring-regular-plus-playoffs, https://records.nhl.com/site/api/goalie_career_stats_incl_playoffs, https://records.nhl.com/site/api/all-star-skater-career-stats, https://records.nhl.com/site/api/all-star-goaltender-career-stats, and https://records.nhl.com/site/api/hof/players, https://records.nhl.com/site/api/award-details, and https://records.nhl.com/site/api/trophy
- **NFL:** All-era Pro Football Reference-derived career totals from the community-maintained `NossaGTS/pfyscraper` dataset, supplemented by its broader historical player register for longevity-only fallback profiles when detailed career totals are missing. The score uses position-adjusted career production (passing, rushing/receiving, or defense) plus games and seasons. NFL percentiles blend 50% position-group/era, 25% all-era position-group, and 25% full-league overall so QB volume does not automatically outrank linemen, defensive players, or specialists. nflverse/PFR draft-pick data adds Hall of Fame, All-Pro, and Pro Bowl signals for drafted players from 1980 onward, but this is not a complete independently verified NFL honors history. Offensive linemen, kickers/punters, and register-only profiles are marked low confidence where comparable production evidence is limited. These are community-maintained datasets, not official NFL releases. https://github.com/NossaGTS/pfyscraper/blob/main/data/player_stats.csv, https://github.com/NossaGTS/pfyscraper/blob/main/data/player_list.csv, and https://github.com/nflverse/nflverse-data/releases/tag/draft_picks

## Matching and confidence

Source records are matched to the player master by normalized full name within league. MLB and NBA source tables use source IDs internally for table joins; final linking to the master is name-based. NHL career tables are linked to All-Star and Hall of Fame records through NHL player IDs, then matched to the game master by normalized full name; NFL career sources use normalized full-name matching. Name collisions and alternate names can cause misses or false matches. Per-league coverage is reported in `career_evidence.json`; players without a matched evidence profile retain the neutral provisional score of 55.

## What this first pass does not claim

It does not measure social reach, search interest, media mentions, household-name status, or casual-fan survey recognition. NFL and NHL coverage is broader but still partial. The evidence data stores each athlete's raw signal components and source provenance for review.

## Next upgrades

Add stable ID crosswalks; more independently reviewed recognition anchors across leagues and eras; and independent public-awareness signals. Validate against a blinded panel of names from every league and era before calling this a definitive PRI.
