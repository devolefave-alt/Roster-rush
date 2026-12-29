#!/usr/bin/env python3
"""Official NHL Stats REST career aggregates for all NHL game participants."""
from __future__ import annotations
import json, math, re, unicodedata, urllib.error, urllib.parse, urllib.request

BASE = "https://api.nhle.com/stats/rest/en"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/2.2 (public research project)"}
FIRST_SEASON = 19171918
LAST_SEASON = 20262027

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
    rows, start, total = [], 0, None
    while total is None or start < total:
        params = {
            "isAggregate": "true",
            "isGame": "false",
            "start": start,
            "limit": 100,
            "cayenneExp": (
                f"gameTypeId={game_type} and seasonId<={LAST_SEASON} "
                f"and seasonId>={FIRST_SEASON}"
            ),
        }
        url = f"{BASE}/{endpoint}?{urllib.parse.urlencode(params)}"
        request = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:700]
            raise RuntimeError(
                f"NHL Stats REST {endpoint} gameTypeId={game_type} "
                f"HTTP {exc.code}: {detail}; URL={url}"
            ) from exc
        batch = payload.get("data", [])
        if not isinstance(batch, list):
            raise RuntimeError(f"Invalid NHL Stats REST payload for {kind} gameTypeId={game_type}")
        total = int(payload.get("total", len(batch)))
        if not batch:
            break
        rows.extend(batch)
        start += len(batch)
        if start > 30000:
            raise RuntimeError(f"NHL Stats REST {endpoint} exceeded safety row limit")
    if not rows or len(rows) < total:
        raise RuntimeError(
            f"NHL Stats REST incomplete for {kind} gameTypeId={game_type}: "
            f"received {len(rows)} of {total} rows"
        )
    return rows

def fetch_stats_rows(endpoint, game_type, kind):
    """Fetch all-time aggregate rows for one NHL game type."""
    rows, start_at, total = [], 0, None
    while total is None or start_at < total:
        params = {
            "isAggregate": "true",
            "isGame": "false",
            "sort": "playerId",
            "dir": "ASC",
            "start": start_at,
            "limit": 1000,
            # This exact order is required by NHL Cayenne: gameTypeId first,
            # then upper season bound, then lower season bound.
            "cayenneExp": (
                f"gameTypeId={game_type} and seasonId<=20262027 "
                f"and seasonId>=19171918"
            ),
        }
        url = f"{BASE}/{endpoint}?{urllib.parse.urlencode(params)}"
        request = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:800]
            raise RuntimeError(
                f"NHL Stats REST {endpoint} gameTypeId={game_type} HTTP {exc.code}: {detail}"
            ) from exc
        batch = payload.get("data", [])
        if not isinstance(batch, list):
            raise RuntimeError(f"Invalid NHL Stats REST payload for {kind} gameTypeId={game_type}")
        total = int(payload.get("total", len(batch)))
        if not batch:
            break
        rows.extend(batch)
        start_at += len(batch)
        if start_at > 30000:
            raise RuntimeError(f"NHL Stats REST {endpoint} exceeded 30,000-row safety limit")
    if not rows or len(rows) < total:
        raise RuntimeError(
            f"NHL Stats REST incomplete for {kind} gameTypeId={game_type}: "
            f"received {len(rows)} of {total} rows"
        )
    return rows

def fetch_nhl_career_profiles(minimum=7500):
    """Aggregate NHL regular-season and playoff career summaries by official player ID."""
    profiles, source_rows = {}, {}
    for kind, endpoint, name_field, stat_fields in (
        ("skater", "skater/summary", "skaterFullName", ("goals", "assists", "points")),
        ("goalie", "goalie/summary", "goalieFullName", ("wins", "shutouts", "saves")),
    ):
        for game_type in (2, 3):
            rows = fetch_stats_rows(endpoint, game_type, kind)
            source_rows[f"{kind}_{game_type}"] = len(rows)
            for row in rows:
                name = str(row.get(name_field) or row.get("fullName") or row.get("playerName") or "").strip()
                player_id = str(row.get("playerId") or row.get("player_id") or "").strip()
                key = player_id or normalize(name)
                if not key or not name:
                    continue
                profile = profiles.setdefault(key, {
                    "name": name, "playerId": player_id, "era": 0,
                    "games": 0.0, "seasons": 0, "production": 0.0,
                    "positionGroup": kind, "_stats": {},
                })
                profile["games"] += number(row, "gamesPlayed", "games_played")
                for field in stat_fields:
                    profile["_stats"][field] = profile["_stats"].get(field, 0.0) + number(row, field)
                first_season = int(number(row, "firstSeasonForGameType", "first_season_for_game_type"))
                if first_season:
                    year = first_season // 10000
                    if not profile["era"] or year < profile["era"]:
                        profile["era"] = year
                profile["seasons"] = max(
                    profile["seasons"],
                    int(number(row, "seasonsPlayed", "seasons_played")),
                )
    by_name = {}
    for profile in profiles.values():
        stats = profile.pop("_stats", {})
        if profile["positionGroup"] == "skater":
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
        if key and (key not in by_name or profile["games"] > by_name[key]["games"]):
            by_name[key] = profile
    if len(by_name) < minimum:
        raise RuntimeError(f"NHL Stats REST returned only {len(by_name)} unique players; expected at least {minimum}")
    return by_name, source_rows

def fetch_nhl_player_register(minimum=7500):
    """Return NHL players with at least one official regular-season or playoff appearance."""
    profiles, source_rows = fetch_nhl_career_profiles(minimum=minimum)
    return list(profiles.values()), source_rows
