#!/usr/bin/env python3
"""Official NHL Stats REST all-time career summaries for every skater and goalie."""
from __future__ import annotations
import json
import math
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.nhle.com/stats/rest/en"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/2.6 (official NHL Stats REST)"}
FIRST_SEASON = 19171918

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

def fetch_career_rows(endpoint, game_type, kind):
    # Validated NHL Stats REST request: one aggregated career row per player.
    params = {
        "cayenneExp": f"gameTypeId={game_type} and seasonId>={FIRST_SEASON}",
        "isAggregate": "true",
        "isGame": "false",
        "limit": "-1",
        "start": "0",
    }
    url = f"{BASE}/{endpoint}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:800]
        raise RuntimeError(
            f"NHL Stats REST {endpoint} gameTypeId={game_type} "
            f"HTTP {exc.code}: {detail}; URL={url}"
        ) from exc
    rows = payload.get("data", [])
    if not isinstance(rows, list) or not rows:
        raise RuntimeError(f"NHL Stats REST returned no {kind} career rows; URL={url}")
    total = int(payload.get("total", len(rows)))
    if len(rows) < total:
        # The documented -1 limit returns all rows. Fail closed if the API
        # changes rather than silently using a truncated player list.
        raise RuntimeError(
            f"NHL Stats REST truncated {kind} career rows: received {len(rows)} of {total}"
        )
    return rows

def fetch_nhl_career_profiles(minimum=8500):
    """Fetch every regular-season career profile for NHL skaters and goalies."""
    profiles, source_rows = {}, {}
    for kind, endpoint, name_field, stat_fields in (
        ("skater", "skater/summary", "skaterFullName", ("goals", "assists", "points")),
        ("goalie", "goalie/summary", "goalieFullName", ("wins", "shutouts", "saves")),
    ):
        rows = fetch_career_rows(endpoint, 2, kind)
        source_rows[kind] = len(rows)
        for row in rows:
            name = str(row.get(name_field) or row.get("fullName") or row.get("playerName") or "").strip()
            player_id = str(row.get("playerId") or row.get("player_id") or "").strip()
            key = normalize(name)
            if not key:
                continue
            first_season = int(number(row, "firstSeasonForGameType", "first_season_for_game_type"))
            era = first_season // 10000 if first_season else 0
            stats = {field: number(row, field) for field in stat_fields}
            if kind == "skater":
                production = (
                    math.log1p(stats["points"])
                    + math.log1p(stats["goals"]) * 0.35
                    + math.log1p(stats["assists"]) * 0.25
                )
            else:
                production = (
                    math.log1p(stats["wins"]) * 0.9
                    + math.log1p(stats["shutouts"]) * 1.2
                    + math.log1p(number(row, "saves")) * 0.03
                )
            profile = {
                "name": name,
                "playerId": player_id,
                "era": era,
                "games": number(row, "gamesPlayed", "games_played"),
                "seasons": int(number(row, "seasonsPlayed", "seasons_played")),
                "production": production,
                "positionGroup": kind,
            }
            if key not in profiles or profile["games"] > profiles[key]["games"]:
                profiles[key] = profile
    if len(profiles) < minimum:
        raise RuntimeError(
            f"NHL Stats REST career universe unexpectedly small: "
            f"{len(profiles)} distinct players; source rows={source_rows}"
        )
    return profiles, source_rows

def fetch_nhl_player_register(minimum=8500):
    """Build the NHL name register from official all-time skater/goalie careers."""
    profiles, source_rows = fetch_nhl_career_profiles(minimum=minimum)
    register = [{"name": p["name"], "playerId": p.get("playerId", "")} for p in profiles.values()]
    return register, source_rows
