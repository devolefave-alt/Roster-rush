#!/usr/bin/env python3
"""Official NHL player directory and Records API career-evidence helpers."""
from __future__ import annotations

import json
import math
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict

RECORDS_BASE = "https://records.nhl.com/site/api"
SEARCH_URL = "https://search.d3.nhle.com/api/v1/search/player"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/2.2 (public research project)"}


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
    return (
        " ".join((str(first), str(last))).strip()
        or str(row.get("full_name") or row.get("fullName") or row.get("player_name") or row.get("name") or "")
    )


def fetch_records(endpoint):
    rows, start, total = [], 0, None
    while total is None or start < total:
        params = urllib.parse.urlencode({"start": start, "limit": 1000})
        url = f"{RECORDS_BASE}/{endpoint}?{params}"
        request = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:700]
            raise RuntimeError(f"NHL Records API {endpoint} HTTP {exc.code}: {detail}") from exc
        batch = payload.get("data", [])
        if not isinstance(batch, list):
            raise RuntimeError(f"Invalid NHL Records API payload for {endpoint}")
        total = int(payload.get("total", len(batch)))
        if not batch:
            break
        rows.extend(batch)
        start += len(batch)
        if start > 30000:
            raise RuntimeError(f"NHL Records endpoint {endpoint} exceeded safety row limit")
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
            merged = max(all_franchise, key=lambda row: number(row, "games_played", "gamesPlayed"))
        else:
            merged = dict(player_rows[0])
            seen_franchises = set()
            for row in player_rows:
                franchise = row.get("franchise_id", row.get("franchiseId"))
                franchise_key = str(franchise or row.get("team_id") or row.get("teamId") or "")
                if franchise_key in seen_franchises:
                    continue
                seen_franchises.add(franchise_key)
                for field in numeric_fields:
                    if field in row:
                        merged[field] = number(merged, field) + number(row, field)
        name = row_name(merged).strip()
        first_season = (
            merged.get("first_season_for_game_type")
            or merged.get("firstSeasonForGameType")
            or merged.get("first_season")
            or merged.get("firstSeason")
            or 0
        )
        last_season = (
            merged.get("last_season_for_game_type")
            or merged.get("lastSeasonForGameType")
            or merged.get("last_season")
            or merged.get("lastSeason")
            or 0
        )
        try:
            era = int(str(first_season)[:4])
        except (TypeError, ValueError):
            era = 0
        seasons = int(number(merged, "seasons_played", "seasonsPlayed"))
        if not seasons and first_season and last_season:
            try:
                seasons = max(0, int(str(last_season)[:4]) - era + 1)
            except (TypeError, ValueError):
                seasons = 0
        output.append({
            "name": name,
            "playerId": str(merged.get("player_id") or merged.get("playerId") or ""),
            "era": era,
            "games": number(merged, "games_played", "gamesPlayed"),
            "seasons": seasons,
            "positionGroup": kind,
            "production": 0.0,
            "rawStats": {field: number(merged, field) for field in numeric_fields},
        })
    return output


def fetch_nhl_career_profiles(minimum=5000):
    """Fetch verified NHL career participants from official combined career tables."""
    profiles, source_rows = {}, {}
    for kind, endpoint in (
        ("skater", "skater-career-scoring-regular-plus-playoffs"),
        ("goalie", "goalie_career_stats_incl_playoffs"),
    ):
        rows = fetch_records(endpoint)
        source_rows[kind] = len(rows)
        for profile in collapse_player_rows(rows, kind):
            stats = profile.pop("rawStats", {})
            if kind == "skater":
                profile["production"] = (
                    math.log1p(stats.get("points", 0.0))
                    + math.log1p(stats.get("goals", 0.0)) * 0.35
                    + math.log1p(stats.get("assists", 0.0)) * 0.25
                )
            else:
                profile["production"] = (
                    math.log1p(stats.get("wins", 0.0)) * 0.9
                    + math.log1p(stats.get("shutouts", 0.0)) * 1.2
                    + math.log1p(stats.get("saves", 0.0)) * 0.03
                )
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


def fetch_nhl_player_register(minimum=7500):
    """Fetch NHL player IDs and retain only players with a recorded NHL season."""
    params = urllib.parse.urlencode({"culture": "en-us", "limit": "50000", "q": "*"})
    request = urllib.request.Request(f"{SEARCH_URL}?{params}", headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:700]
        raise RuntimeError(f"NHL public player directory HTTP {exc.code}: {detail}") from exc
    rows = payload.get("data", payload.get("players", [])) if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise RuntimeError("NHL public player directory returned an unexpected schema")
    output, seen = [], set()
    for row in rows:
        last_season = row.get("lastSeasonId") or row.get("last_season_id")
        if not last_season:
            continue
        name = str(row.get("name") or row.get("fullName") or row.get("playerName") or "").strip()
        if not name:
            name = " ".join((str(row.get("firstName") or ""), str(row.get("lastName") or ""))).strip()
        key = normalize(name)
        if not key or key in seen:
            continue
        seen.add(key)
        output.append({
            "name": name,
            "playerId": str(row.get("playerId") or row.get("id") or ""),
            "positionGroup": str(row.get("positionCode") or row.get("position") or ""),
            "lastSeasonId": str(last_season),
        })
    if len(output) < minimum:
        raise RuntimeError(
            f"NHL public player directory returned only {len(output)} players with NHL game history "
            f"from {len(rows)} total player IDs; expected at least {minimum}"
        )
    return output, {"directory_rows": len(rows), "played_nhl": len(output)}
