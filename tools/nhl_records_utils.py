#!/usr/bin/env python3
"""Official NHL Stats REST all-time career summaries for every NHL game participant."""
from __future__ import annotations
import json
import math
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.nhle.com/stats/rest/en"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/2.4 (public NHL Stats API data)"}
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
    # This is the NHL Stats REST all-time aggregate request shape. The API
    # requires the lower season bound; it returns all seasons through current.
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
        # Defensive fallback if the API ignores limit=-1 for a future change.
        paged, start = [], 0
        while start < total:
            page_params = dict(params)
            page_params.update({"limit": "100", "start": str(start)})
            page_url = f"{BASE}/{endpoint}?{urllib.parse.urlencode(page_params)}"
            page_req = urllib.request.Request(page_url, headers=HEADERS)
            try:
                with urllib.request.urlopen(page_req, timeout=180) as response:
                    page = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:800]
                raise RuntimeError(f"NHL Stats REST pagination failed: HTTP {exc.code}: {detail}") from exc
            batch = page.get("data", [])
            if not isinstance(batch, list) or not batch:
                break
            paged.extend(batch)
            start += len(batch)
            total = int(page.get("total", total))
            if start > 30000:
                raise RuntimeError(f"NHL Stats REST {endpoint} exceeded safety row limit")
        rows = paged
    if len(rows) < total:
        raise RuntimeError(f"NHL Stats REST incomplete for {kind}: received {len(rows)} of {total}")
    return rows

def fetch_nhl_career_profiles(minimum=8500):
    """Build one all-time career profile for every skater and goaltender."""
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
            key = player_id or normalize(name)
            if not key or not name:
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
            normalized = normalize(name)
            if normalized and (
                normalized not in profiles or profile["games"] > profiles[normalized]["games"]
            ):
                profiles[normalized] = profile
    if len(profiles) < minimum:
        raise RuntimeError(
            f"NHL Stats REST all-time career universe unexpectedly small: "
            f"{len(profiles)} distinct players; source rows={source_rows}"
        )
    return profiles, source_rows

def fetch_nhl_player_register(minimum=8500):
    """Return the official all-time NHL game-participant name register."""
    profiles, source_rows = fetch_nhl_career_profiles(minimum=minimum)
    register = [{"name": p["name"], "playerId": p.get("playerId", "")} for p in profiles.values()]
    return register, source_rows
