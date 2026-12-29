#!/usr/bin/env python3
"""Complete NHL career register and evidence from NHL Stats API-derived AIDb tables."""
from __future__ import annotations
import csv, io, math, re, unicodedata, urllib.request

SKATER_URL = "https://aidb.si/d/nhl-skater-career.csv"
GOALIE_URL = "https://aidb.si/d/nhl-goalie-career.csv"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/2.3 (NHL Stats API sourced; public game database)"}

def normalize(value):
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", value)

def number(row, *keys):
    for key in keys:
        try:
            value = row.get(key)
            if value not in (None, "", "NA", "nan", "NaN"):
                return float(value)
        except (TypeError, ValueError):
            pass
    return 0.0

def fetch_csv(url, minimum, kind):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=180) as response:
        content = response.read().decode("utf-8-sig", errors="replace")
    rows = list(csv.DictReader(io.StringIO(content)))
    if len(rows) < minimum:
        raise RuntimeError(f"NHL {kind} career dataset unexpectedly small: {len(rows)} rows from {url}")
    return rows

def fetch_nhl_career_profiles(minimum=8400):
    """Load one career row per skater/goalie, sourced from the NHL Stats API."""
    skaters = fetch_csv(SKATER_URL, 7500, "skater")
    goalies = fetch_csv(GOALIE_URL, 850, "goalie")
    profiles, source_rows = {}, {"skater": len(skaters), "goalie": len(goalies)}
    for kind, rows in (("skater", skaters), ("goalie", goalies)):
        for row in rows:
            name = str(row.get("player") or row.get("skater") or row.get("goaltender") or row.get("player_name") or "").strip()
            key = normalize(name)
            if not key:
                continue
            player_id = str(row.get("player_id") or row.get("playerId") or "").strip()
            if kind == "skater":
                games = number(row, "games", "gp", "games_played")
                goals = number(row, "goals")
                assists = number(row, "assists")
                points = number(row, "points", "pts") or goals + assists
                production = (
                    math.log1p(points) + math.log1p(goals) * 0.35
                    + math.log1p(assists) * 0.25
                )
            else:
                games = number(row, "games", "gp", "games_played")
                wins = number(row, "wins")
                shutouts = number(row, "shutouts", "so")
                saves = number(row, "saves")
                production = (
                    math.log1p(wins) * 0.9 + math.log1p(shutouts) * 1.2
                    + math.log1p(saves) * 0.03
                )
            era_value = str(row.get("first_season") or row.get("firstSeason") or row.get("debut") or "")
            digits = re.sub(r"[^0-9]", "", era_value)
            era = int(digits[:4]) if len(digits) >= 4 else 0
            seasons = int(number(row, "seasons", "seasons_played", "seasonsPlayed"))
            profile = {
                "name": name, "playerId": player_id, "era": era,
                "games": games, "seasons": seasons, "production": production,
                "positionGroup": kind,
            }
            existing = profiles.get(key)
            if existing is None or profile["games"] > existing["games"]:
                profiles[key] = profile
    if len(profiles) < minimum:
        raise RuntimeError(
            f"NHL career source crosswalk unexpectedly small: {len(profiles)} distinct players; "
            f"source rows={source_rows}"
        )
    return profiles, source_rows

def fetch_nhl_player_register(minimum=8400):
    profiles, source_rows = fetch_nhl_career_profiles(minimum=minimum)
    register = [{"name": p["name"], "playerId": p.get("playerId", "")} for p in profiles.values()]
    return register, source_rows
