#!/usr/bin/env python3
"""Fetch complete NHL career summaries from the official NHL Stats REST API."""
from __future__ import annotations
import json
import math
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.nhle.com/stats/rest/en"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/1.2 (public research project)"}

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

def fetch_summary(endpoint, game_type, kind):
    rows, start, total = [], 0, None
    while total is None or start < total:
        query = urllib.parse.urlencode({
            "isAggregate": "true",
            "isGame": "false",
            "start": start,
            "limit": 100,
            "cayenneExp": f"gameTypeId={game_type} and seasonId<=20262027 and seasonId>=19171918",
        })
        url = f"{BASE}/{endpoint}?{query}"
        request = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:700]
            raise RuntimeError(f"NHL Stats REST {endpoint} gameType={game_type} HTTP {exc.code}: {detail}; URL={url}") from exc
        batch = payload.get("data", [])
        if not isinstance(batch, list):
            raise RuntimeError(f"Invalid NHL Stats REST payload for {kind} gameType={game_type}")
        total = int(payload.get("total", len(batch)))
        if not batch:
            break
        rows.extend(batch)
        start += len(batch)
        if start > 30000:
            raise RuntimeError(f"NHL Stats REST {endpoint} exceeded safety row limit")
    if not rows:
        raise RuntimeError(f"NHL Stats REST returned no {kind} rows for gameType={game_type}")
    return rows

def fetch_nhl_career_profiles(minimum=5000):
    """Fetch official all-time NHL career participants from Records API tables.

    Records API tables include all-franchise aggregate rows where available;
    otherwise collapse_player_rows sums the player's distinct franchise splits.
    """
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
