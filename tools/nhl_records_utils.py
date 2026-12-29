#!/usr/bin/env python3
"""Complete NHL appearance register and career evidence from official NHL Stats REST."""
from __future__ import annotations
import json, math, re, unicodedata, urllib.error, urllib.parse, urllib.request
from collections import defaultdict

BASE = "https://api.nhle.com/stats/rest/en"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/1.5 (public research project)"}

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

def fetch_stats_rows(endpoint, game_type, kind):
    query = urllib.parse.urlencode({
        "isAggregate": "false",
        "isGame": "false",
        "start": 0,
        "limit": -1,
        "sort": '[{"property":"gamesPlayed","direction":"DESC"},{"property":"playerId","direction":"ASC"}]',
        "cayenneExp": f"gameTypeId={game_type} and seasonId>=19171918 and seasonId<=20262027",
    })
    url = f"{BASE}/{endpoint}?{query}"
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:700]
        raise RuntimeError(f"NHL Stats REST {endpoint} gameType={game_type} HTTP {exc.code}: {detail}; URL={url}") from exc
    rows = payload.get("data", [])
    if not isinstance(rows, list) or not rows:
        raise RuntimeError(f"NHL Stats REST returned no {kind} rows for gameType={game_type}")
    return rows

def fetch_nhl_career_profiles(minimum=7500):
    """Sum player-season/team rows across regular seasons and playoffs by NHL player ID."""
    profiles, source_rows = {}, {}
    for kind, endpoint, name_fields, stat_fields in (
        ("skater", "skater/summary", ("skaterFullName", "playerName", "fullName"),
         ("goals", "assists", "points")),
        ("goalie", "goalie/summary", ("goalieFullName", "playerName", "fullName"),
         ("wins", "shutouts", "saves")),
    ):
        for game_type in (2, 3):
            rows = fetch_stats_rows(endpoint, game_type, kind)
            source_rows[f"{kind}_{game_type}"] = len(rows)
            seen_rows = set()
            for row in rows:
                name = next((row.get(field) for field in name_fields if row.get(field)), "")
                player_id = str(row.get("playerId") or row.get("player_id") or "")
                key = player_id or normalize(name)
                if not key or not name:
                    continue
                season = int(number(row, "seasonId", "season_id"))
                team = str(row.get("teamAbbrev") or row.get("teamAbbrevs") or "")
                dedupe = (kind, game_type, key, season, team)
                if dedupe in seen_rows:
                    continue
                seen_rows.add(dedupe)
                p = profiles.setdefault((kind, key), {
                    "name": str(name).strip(), "playerId": player_id,
                    "era": 0, "games": 0.0, "seasons": set(),
                    "stats": defaultdict(float), "positionGroup": kind,
                })
                p["games"] += number(row, "gamesPlayed", "games_played")
                if season:
                    p["seasons"].add(season)
                    year = season // 10000
                    if not p["era"] or year < p["era"]:
                        p["era"] = year
                for field in stat_fields:
                    p["stats"][field] += number(row, field)
    by_name = {}
    for p in profiles.values():
        stats = p.pop("stats")
        p["seasons"] = len(p["seasons"])
        if p["positionGroup"] == "skater":
            p["production"] = (
                math.log1p(stats["points"])
                + math.log1p(stats["goals"]) * 0.35
                + math.log1p(stats["assists"]) * 0.25
            )
        else:
            p["production"] = (
                math.log1p(stats["wins"]) * 0.9
                + math.log1p(stats["shutouts"]) * 1.2
                + math.log1p(stats["saves"]) * 0.03
            )
        key = normalize(p["name"])
        if key and (key not in by_name or p["games"] > by_name[key]["games"]):
            by_name[key] = p
    if len(by_name) < minimum:
        raise RuntimeError(f"NHL Stats REST career summaries unexpectedly small: {len(by_name)}; rows={source_rows}")
    return by_name, source_rows

def fetch_nhl_player_register(minimum=7500):
    profiles, source_rows = fetch_nhl_career_profiles(minimum=minimum)
    register = [{"name": p["name"], "playerId": p.get("playerId", "")} for p in profiles.values()]
    return register, source_rows
