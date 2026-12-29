# Player Recognition Index (PRI) and career evidence

## Important distinction
The target is public recognizability, not player quality. No complete free historical public-awareness survey exists for all 71,848 names. The current model is therefore a **career-evidence proxy**, not a direct measure of how many casual fans know a name. It should not be marketed as a definitive popularity score.

## Evidence model, version 1
The reproducible evidence layer combines major career awards and honors, All-Star selections, Hall of Fame induction where available, career production, and games/seasons played. Scores are normalized by broad 10-year career-era cohorts and the full league, then blended 65% era cohort / 35% full-league percentile. Higher scores indicate stronger documented career evidence and serve as a first-pass proxy for likely recognition. For the small set of names with reviewed recognition anchors, the game score is calibrated as 75% reviewed anchor + 25% career-evidence percentile. Other matched names use the evidence percentile alone. This prevents an accomplished but less widely recognized role player from being treated as a household name solely because of awards or longevity; anchor-calibrated scores are marked medium confidence.

## Sources and coverage
- **MLB:** Lahman/SABR tables (People, AwardsPlayers, AllstarFull, HallOfFame, Batting, Pitching), joined by Lahman playerID. Broad historical coverage. https://sabr.org/lahman-database/ and https://github.com/cbwinslow/lahman-database-csv
- **NBA:** Basketball-Reference-derived public CSVs for player totals, All-Star selections, end-of-season teams, award shares, and career info. Community mirror, not an official NBA release. https://github.com/sumitrodatta/bball-reference-datasets. Newer NBA data is also documented by hoopR: https://github.com/sportsdataverse/hoopR-nba-stats-data
- **NHL:** Data-Dunkers player-season aggregate derived from the NHL skater summary endpoint. Published all-seasons file begins in 1990; pre-1990 players and goalies are not comprehensively covered by this source. https://github.com/Data-Dunkers/data/tree/main/NHL/player and https://api.nhle.com/stats/rest/en/skater/summary
- **NFL:** nflverse annual regular-plus-postseason player-season statistics from 1999 onward, aggregated across seasons for career production. This does not supply complete pre-1999 career evidence or a full award/HOF history in this first pass. https://github.com/nflverse/nflverse-data/releases/tag/stats_player and https://github.com/nflverse/nflverse-data/releases/tag/players

## Matching and confidence
Source records are matched to the player master by normalized full name within league. MLB and NBA source tables use source IDs internally for table joins; final linking to the master is name-based. Name collisions and alternate names can cause misses or false matches. Confidence is high for broad MLB/NBA historical joins, medium for partial NFL/NHL evidence, and low for the neutral fallback. Per-league coverage is reported in career_evidence.json.

## What this first pass does not claim
It does not measure social reach, search interest, media mentions, household-name status, or casual-fan survey recognition. NFL and NHL source coverage is partial. For that reason the game treats the score as an evidence proxy; players without career evidence retain a neutral provisional score of 55. The evidence data stores each athlete's raw signal components and source provenance for review.

## Next upgrades
Add stable ID crosswalks; NFL historical awards/HOF and pre-1999 seasons; NHL pre-1990, goalie, trophy and Hall of Fame data; and independent public-awareness signals. Validate against a blinded panel of names from every league and era before calling this a definitive PRI.
