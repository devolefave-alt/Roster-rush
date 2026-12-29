# Player Recognition Index (PRI) methodology

## What the score means
PRI is intended to estimate how readily a broad sports audience recognizes an athlete, not how good the athlete was. Higher scores mean greater recognition and a smaller game obscurity bonus. It is not a career-value ranking.

## Intended evidence model
The target model combines public awareness (25%), career accomplishments (25%), statistical prominence (20%), historical significance (15%), and career visibility (15%). Public awareness should use independently measured recognition or comparable search/media signals normalized by sport and era. Accomplishments include major awards, All-Star/All-Pro selections, championships, and Hall of Fame status. Statistical prominence should be relative to position, era, and league peers.

## Current implementation and limitation
The master player files contain names, league, and limited era labels, not standardized player-season statistics or public-awareness measurements. It would be misleading to manufacture a precise all-player ranking from those fields alone.
- recognition_anchors.json contains editorial reference points.
- tools/build_recognition_index.py maps anchors to league-qualified normalized player keys.
- recognition.json is generated and reports actual anchor coverage.
- Every other database entry remains playable with a neutral score of 55 and low confidence.
- The game displays whether a score is an editorial anchor or provisional.
- Identical names in different leagues have separate keys. If an anchor occurs in multiple leagues, confidence is marked low.

## Calibration and next data requirements
To produce a genuine full-population ranking, add structured career data keyed by stable player IDs: awards, All-Star/All-Pro selections, Hall of Fame status, seasons/games, position-adjusted statistical percentiles, and documented records. Add an independently sourced recognition signal and normalize it by league and era. Validate against a reviewed sample across all four leagues and multiple eras before raising confidence.

Potential reference sources include Pro Football Hall of Fame and Pro-Football-Reference awards/participation tables, Basketball-Reference awards and historical leaderboards, Lahman/SABR for MLB history, and the relevant hockey statistical and Hall of Fame registers. These are evidence sources, not proof of public awareness by themselves.

No paid API, subscription, or hosted service is required by this implementation. All scores are local static data.

## Reference sources
- https://www.profootballhof.com/hall-of-famers/years
- https://www.pro-football-reference.com/hof/index.htm
- https://www.basketball-reference.com/awards/
- https://www.basketball-reference.com/about/hof_prob.html
- https://sabr.org/lahman-database/
