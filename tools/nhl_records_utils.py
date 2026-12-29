#!/usr/bin/env python3
"""Official NHL Stats REST season-level career aggregation."""
from __future__ import annotations
import json, math, re, unicodedata, urllib.error, urllib.parse, urllib.request

BASE = "https://api.nhle.com/stats/rest/en"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/2.1 (public research project)"}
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
    """Fetch the all-time aggregate with NHL's current canonical request shape."""
    base_params = {
        "isAggregate": "true",
        "isGame": "false",
        "sort": "playerId",
        "dir": "ASC",
        "cayenneExp": (
            f"seasonId<={LAST_SEASON} and seasonId>={FIRST_SEASON} "
            f"and gameTypeId={game_type}"
        ),
    }
    rows, start, total = [], 0, None
    limit = 100
    while total is None or start < total:
        params = dict(base_params)
        params.update({"start": str(start), "limit": str(limit)})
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
        batch = payload.get("data", [])
        if not isinstance(batch, list):
            raise RuntimeError(f"Invalid NHL Stats REST payload for {kind} gameTypeId={game_type}")
        total = int(payload.get("total", len(batch)))
        if total >= 10000:
            raise RuntimeError(
                f"NHL Stats REST aggregate reached the 10,000-row cap for {kind} gameTypeId={game_type}; "
                "split the season range before using this result"
            )
        if not batch:
            break
        rows.extend(batch)
        start += len(batch)
        if start > 10000:
            raise RuntimeError(f"NHL Stats REST {endpoint} exceeded safety row limit")
    if not rows or len(rows) < total:
        raise RuntimeError(
            f"NHL Stats REST incomplete for {kind} gameTypeId={game_type}: "
            f"received {len(rows)} of {total} rows"
        )
    return rows

def fetch_nhl_career_profiles(minimum=7500):
    """Aggregate every NHL regular-season and playoff appearance by official player ID."""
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
                    season_year = first_season // 10000
                    if not profile["era"] or season_year < profile["era"]:
                        profile["era"] = season_year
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
        raise RuntimeError(
            f"NHL all-time career crosswalk unexpectedly small: "
            f"{len(by_name)} distinct players; rows={source_rows}"
        )
    return by_name, source_rows


def fetch_nhl_player_register(minimum=15000):
    """Fetch the NHL's public player-ID directory, including historical and active IDs."""
    url = "https://search.d3.nhle.com/api/v1/search/player?culture=en-us&limit=50000&q=*"
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            payload = json.loads(response.read().decode("utf-8"))
        rows = payload.get("data", payload.get("players", [])) if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            raise RuntimeError("NHL player directory returned an unexpected schema")
        output, seen = [], set()
        def text_value(value):
            if isinstance(value, dict):
                return str(value.get("default") or next(iter(value.values()), "")).strip()
            return str(value or "").strip()
        for row in rows:
            name = text_value(row.get("name") or row.get("fullName") or row.get("playerName"))
            if not name:
                name = " ".join((text_value(row.get("firstName")), text_value(row.get("lastName")))).strip()
            key = normalize(name)
            if not key or key in seen:
                continue
            seen.add(key)
            output.append({
                "name": name,
                "playerId": str(row.get("playerId") or row.get("id") or ""),
                "positionGroup": text_value(row.get("positionCode") or row.get("position")),
                "active": bool(row.get("active") or row.get("isActive")),
            })
        if len(output) >= minimum:
            return output, len(rows)
        raise RuntimeError(f"only {len(output)} unique NHL names from {len(rows)} rows")
    except Exception as exc:
        # Conservative fallback to players with official career-stat records.
        profiles, source_rows = fetch_nhl_career_profiles(minimum=5000)
        register = [{"name": p["name"], "playerId": p.get("playerId", "")} for p in profiles.values()]
        if len(register) < 5000:
            raise RuntimeError(f"NHL public player directory failed ({exc}); Records fallback incomplete")
        return register, {"directory_fallback": str(exc), **source_rows}
