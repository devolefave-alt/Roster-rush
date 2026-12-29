#!/usr/bin/env python3
"""Free NHL public player directory and NHL Records career tables."""
from __future__ import annotations
import json, math, re, unicodedata, urllib.error, urllib.parse, urllib.request
from collections import defaultdict

RECORDS_BASE = "https://records.nhl.com/site/api"
SEARCH_URL = "https://search.d3.nhle.com/api/v1/search/player"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/2.5 (public research project)"}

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

def fetch_records(endpoint):
    rows, start, total = [], 0, None
    while total is None or start < total:
        query = urllib.parse.urlencode({"start": start, "limit": 1000})
        request = urllib.request.Request(f"{RECORDS_BASE}/{endpoint}?{query}", headers=HEADERS)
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
        aggregate_rows = [
            row for row in player_rows
            if row.get("franchise_id", row.get("franchiseId")) in (None, "", "null", 0, "0")
        ]
        if aggregate_rows:
            merged = max(aggregate_rows, key=lambda row: number(row, "games_played", "gamesPlayed"))
        else:
            merged = dict(player_rows[0])
            for field in numeric_fields:
                values = [number(row, field) for row in player_rows]
                if any(field in row for row in player_rows):
                    merged[field] = sum(values)
            first = [number(row, "first_season_for_game_type", "firstSeasonForGameType") for row in player_rows]
            last = [number(row, "last_season_for_game_type", "lastSeasonForGameType") for row in player_rows]
            first = [v for v in first if v > 0]
            last = [v for v in last if v > 0]
            if first: merged["first_season_for_game_type"] = min(first)
            if last: merged["last_season_for_game_type"] = max(last)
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
            production = math.log1p(number(merged, "points")) + math.log1p(number(merged, "goals")) * .35 + math.log1p(number(merged, "assists")) * .25
        else:
            production = math.log1p(number(merged, "wins")) * .9 + math.log1p(number(merged, "shutouts")) * 1.2 + math.log1p(number(merged, "saves")) * .03
        player_id = merged.get("player_id") or merged.get("playerId") or player_rows[0].get("player_id") or player_rows[0].get("playerId") or ""
        output.append({
            "name": name, "playerId": str(player_id), "era": era,
            "games": games, "seasons": seasons, "production": production,
            "positionGroup": kind,
        })
    return output

def fetch_nhl_career_profiles(minimum=5000):
    """Fetch career participants from free NHL Records skater and goalie career tables."""
    profiles, source_rows = {}, {}
    for kind, endpoint in (
        ("skater", "skater-career-scoring-regular-plus-playoffs"),
        ("goalie", "goalie_career_stats_incl_playoffs"),
    ):
        rows = fetch_records(endpoint)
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
            f"Official NHL Records career tables unexpectedly small: "
            f"{len(profiles)} distinct players; rows={source_rows}"
        )
    return profiles, source_rows

def fetch_nhl_player_register(minimum=7500):
    """Fetch NHL public player IDs; retain profiles with a recorded NHL season."""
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
        first_season = row.get("firstSeasonId") or row.get("first_season_id") or row.get("firstSeasonForGameType")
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
            "firstSeasonId": str(first_season or ""),
            "lastSeasonId": str(last_season),
        })
    if len(output) < minimum:
        raise RuntimeError(
            f"NHL public player directory returned only {len(output)} players with NHL game history "
            f"from {len(rows)} total player IDs; expected at least {minimum}"
        )
    return output, {"directory_rows": len(rows), "played_nhl": len(output)}
