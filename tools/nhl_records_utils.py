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
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise RuntimeError(f"NHL Records API {endpoint} HTTP {exc.code}: {detail}") from exc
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
        player_id = row.get("player_id") or row.get("playerId")
        key = str(player_id or normalize(name))
        if key and name:
            groups[key].append(row)

    numeric_fields = (
        "games_played", "gamesPlayed", "goals", "assists", "points",
        "wins", "losses", "shutouts", "saves", "shots_against",
        "goals_against", "seasons_played", "seasonsPlayed",
    )
    output = []
    for player_rows in groups.values():
        all_franchise = [
            row for row in player_rows
            if row.get("franchise_id", row.get("franchiseId")) in (None, "", "null", 0, "0")
        ]
        if all_franchise:
            # Prefer the aggregate career row, not its franchise splits.
            merged = max(all_franchise, key=lambda row: number(row, "games_played", "gamesPlayed"))
        else:
            # If the endpoint only exposes franchise splits, sum one row per
            # franchise to preserve traded players' full career totals.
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
            "name": name, "playerId": str(player_id), "era": era,
            "games": games, "seasons": seasons, "production": production,
            "positionGroup": kind,
        })
    return output

def fetch_nhl_player_register(minimum=7500):
    """Fetch the official NHL Records player master list for historical names."""
    rows = fetch_rows("player")
    output, seen = [], set()
    for row in rows:
        if str(row.get("is_deleted", "")).strip().casefold() in {"true", "1", "yes", "y"}:
            continue
        name = row_name(row).strip() or str(row.get("full_name") or "").strip()
        key = normalize(name)
        if not key or key in seen:
            continue
        seen.add(key)
        output.append({
            "name": name,
            "playerId": str(row.get("id") or row.get("player_id") or ""),
        })
    if len(output) < minimum:
        raise RuntimeError(
            f"Official NHL Records player register unexpectedly small: {len(output)} names from {len(rows)} rows"
        )
    return output, len(rows)

def fetch_nhl_career_profiles(minimum=5000):
    """Fetch all-time NHL career participants from official combined career tables."""
    profiles, source_rows = {}, {}
    endpoints = (
        ("skater", "skater-career-scoring-regular-plus-playoffs"),
        ("goalie", "goalie_career_stats_incl_playoffs"),
    )
    for kind, endpoint in endpoints:
        rows = fetch_rows(endpoint)
        source_rows[kind] = len(rows)
        for profile in collapse_player_rows(rows, kind):
            key = normalize(profile["name"])
            if not key:
                continue
            existing = profiles.get(key)
            if existing is None or profile["games"] > existing["games"]:
                profiles[key] = profile
    if len(profiles) < minimum:
        raise RuntimeError(
            f"Official NHL combined career tables unexpectedly small: "
            f"{len(profiles)} distinct players; rows={source_rows}"
        )
    return profiles, source_rows
