#!/usr/bin/env python3
"""Shared NHL Records API loader with safe franchise-row deduplication."""
from __future__ import annotations
import json
import math
import re
import unicodedata
import urllib.parse
import urllib.request
from collections import defaultdict

BASE = "https://records.nhl.com/site/api"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/1.0 (public research project)"}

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

def row_name(row):
    first = row.get("first_name") or row.get("firstName") or ""
    last = row.get("last_name") or row.get("lastName") or ""
    return (str(first) + " " + str(last)).strip() or row.get("full_name") or row.get("player_name") or row.get("name") or ""

def fetch_rows(endpoint):
    rows, start, total = [], 0, None
    while total is None or start < total:
        query = urllib.parse.urlencode({"start": start, "limit": 1000})
        request = urllib.request.Request(f"{BASE}/{endpoint}?{query}", headers=HEADERS)
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
        batch = payload.get("data", [])
        if not isinstance(batch, list):
            raise RuntimeError(f"Invalid NHL Records response for {endpoint}")
        total = int(payload.get("total", len(batch)))
        if not batch:
            break
        rows.extend(batch)
        start += len(batch)
        if start > 30000:
            raise RuntimeError(f"NHL Records endpoint {endpoint} exceeded safety limit")
    return rows

def collapse_player_rows(rows, kind):
    groups = defaultdict(list)
    for row in rows:
        name = row_name(row).strip()
        key = str(row.get("player_id") or row.get("playerId") or normalize(name))
        if not key or not name:
            continue
        groups[key].append(row)

    output = []
    numeric_fields = (
        "games_played", "gamesPlayed", "goals", "assists", "points",
        "wins", "losses", "shutouts", "saves", "shots_against",
        "goals_against", "seasons_played", "seasonsPlayed",
    )
    for player_rows in groups.values():
        all_franchise = [
            row for row in player_rows
            if row.get("franchise_id", row.get("franchiseId")) in (None, "", "null", 0, "0")
        ]
        if all_franchise:
            # Prefer the aggregate career row; if duplicated, keep the one
            # with the greatest game total.
            merged = max(all_franchise, key=lambda row: number(row, "games_played", "gamesPlayed"))
        else:
            # Some combined regular-season/playoff endpoints expose only
            # franchise splits. Sum distinct franchise rows instead of
            # discarding them (which caused the 5,358-player undercount).
            merged = dict(player_rows[0])
            for field in numeric_fields:
                values = [number(row, field) for row in player_rows]
                if any(field in row for row in player_rows):
                    merged[field] = sum(values)
            first_values = [number(row, "first_season_for_game_type", "firstSeasonForGameType") for row in player_rows]
            first_values = [value for value in first_values if value > 0]
            last_values = [number(row, "last_season_for_game_type", "lastSeasonForGameType") for row in player_rows]
            last_values = [value for value in last_values if value > 0]
            if first_values:
                merged["first_season_for_game_type"] = min(first_values)
            if last_values:
                merged["last_season_for_game_type"] = max(last_values)
        name = row_name(merged).strip() or row_name(player_rows[0]).strip()
        if not name:
            continue
        first_season = int(number(merged, "first_season_for_game_type", "firstSeasonForGameType"))
        last_season = int(number(merged, "last_season_for_game_type", "lastSeasonForGameType"))
        era = first_season // 10000 if first_season else 0
        seasons = int(number(merged, "seasons_played", "seasonsPlayed"))
        if not seasons and first_season and last_season:
            seasons = max(0, last_season // 10000 - first_season // 10000 + 1)
        games = number(merged, "games_played", "gamesPlayed")
        if kind == "skater":
            production = (
                math.log1p(number(merged, "points"))
                + math.log1p(number(merged, "goals")) * 0.35
                + math.log1p(number(merged, "assists")) * 0.25
            )
        else:
            production = (
                math.log1p(number(merged, "wins")) * 0.9
                + math.log1p(number(merged, "shutouts")) * 1.2
                + math.log1p(number(merged, "saves")) * 0.03
            )
        player_id = merged.get("player_id") or merged.get("playerId") or player_rows[0].get("player_id") or player_rows[0].get("playerId") or ""
        output.append({
            "name": name, "playerId": str(player_id), "era": era, "games": games, "seasons": seasons,
            "production": production, "positionGroup": kind,
        })
    return output

def fetch_nhl_career_profiles(minimum=7500):
    """Fetch every career participant from the NHL Stats REST API.

    The Records leaderboard endpoints omit many low-stat players. The Stats
    REST summary endpoints with isAggregate=true include one career aggregate
    per player and are therefore the correct denominator for the name game.
    """
    profiles, source_rows = {}, {}
    base = "https://api.nhle.com/stats/rest/en"
    for kind, endpoint, name_fields, stat_fields in (
        ("skater", "skater/summary", ("skaterFullName", "playerName", "fullName"),
         ("gamesPlayed", "goals", "assists", "points")),
        ("goalie", "goalie/summary", ("goalieFullName", "playerName", "fullName"),
         ("gamesPlayed", "wins", "shutouts", "saves")),
    ):
        for game_type in (2, 3):
            query = urllib.parse.urlencode({
                "isAggregate": "true", "isGame": "false", "start": 0,
                "limit": -1, "cayenneExp": f"gameTypeId={game_type}",
            })
            request = urllib.request.Request(f"{base}/{endpoint}?{query}", headers=HEADERS)
            with urllib.request.urlopen(request, timeout=180) as response:
                payload = json.loads(response.read().decode("utf-8"))
            rows = payload.get("data", [])
            if not isinstance(rows, list) or not rows:
                raise RuntimeError(f"NHL Stats REST returned no {kind} rows for game type {game_type}")
            source_rows[f"{kind}_{game_type}"] = len(rows)
            for row in rows:
                name = next((row.get(field) for field in name_fields if row.get(field)), "")
                player_id = str(row.get("playerId") or row.get("player_id") or "")
                key = player_id or normalize(name)
                if not key or not name:
                    continue
                p = profiles.setdefault(key, {
                    "name": str(name).strip(), "playerId": player_id,
                    "era": 0, "games": 0.0, "seasons": 0,
                    "production": 0.0, "positionGroup": kind,
                    "_stats": {},
                })
                p["games"] += number(row, "gamesPlayed", "games_played")
                for field in stat_fields[1:]:
                    p["_stats"][field] = p["_stats"].get(field, 0.0) + number(row, field)
                first_season = int(number(row, "firstSeasonForGameType", "first_season_for_game_type"))
                if first_season:
                    year = first_season // 10000
                    if not p["era"] or year < p["era"]:
                        p["era"] = year
                p["seasons"] = max(p["seasons"], int(number(row, "seasonsPlayed", "seasons_played")))
    by_name = {}
    for p in profiles.values():
        if p["positionGroup"] == "skater":
            stats = p.pop("_stats", {})
            production = (
                math.log1p(stats.get("points", 0.0))
                + math.log1p(stats.get("goals", 0.0)) * 0.35
                + math.log1p(stats.get("assists", 0.0)) * 0.25
            )
        else:
            stats = p.pop("_stats", {})
            production = (
                math.log1p(stats.get("wins", 0.0)) * 0.9
                + math.log1p(stats.get("shutouts", 0.0)) * 1.2
                + math.log1p(stats.get("saves", 0.0)) * 0.03
            )
        p["production"] = production
        key = normalize(p["name"])
        if key and (key not in by_name or p["games"] > by_name[key]["games"]):
            by_name[key] = p
    if len(by_name) < minimum:
        raise RuntimeError(
            f"NHL Stats REST career summary unexpectedly small: "
            f"{len(by_name)} distinct players; rows={source_rows}"
        )
    return by_name, source_rows
