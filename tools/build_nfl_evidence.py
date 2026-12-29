#!/usr/bin/env python3
"""Build NFL career-evidence scores from all-era PFR-derived career totals.

This is a transparent career-achievement proxy, not a survey of public awareness.
It uses no paid APIs or credentials and preserves other leagues' existing scores.
"""
from __future__ import annotations
import csv, io, json, math, re, unicodedata, urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://raw.githubusercontent.com/NossaGTS/pfyscraper/main/data/player_stats.csv"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/1.1 (public research project)"}

def norm(value):
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", value)

def number(row, key):
    try:
        value = row.get(key, "")
        if value in ("", None, "NA", "nan", "NaN"):
            return 0.0
        return float(value)
    except (TypeError, ValueError):
        return 0.0

def group_position(value):
    p = str(value or "").upper().replace(" ", "")
    if p in {"QB"}: return "QB"
    if p in {"RB", "HB", "FB"}: return "RB"
    if p in {"WR"}: return "WR"
    if p in {"TE"}: return "TE"
    if p in {"C", "G", "OG", "OT", "T", "OL", "LG", "RG", "LT", "RT"}: return "OL"
    if p in {"DE", "DT", "NT", "DL", "EDGE"}: return "DL"
    if p in {"LB", "ILB", "OLB", "MLB"}: return "LB"
    if p in {"CB", "S", "FS", "SS", "DB"}: return "DB"
    if p in {"K", "P", "LS"}: return "ST"
    return "OTHER"

def percentile(values):
    if len(values) < 2:
        return {key: 50.0 for key in values}
    ordered = sorted((value, key) for key, value in values.items())
    out, n, i = {}, len(ordered), 0
    while i < n:
        j = i + 1
        while j < n and ordered[j][0] == ordered[i][0]:
            j += 1
        rank = 100.0 * ((i + j - 1) / 2.0) / (n - 1)
        for _, key in ordered[i:j]:
            out[key] = rank
        i = j
    return out

def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default

def main():
    request = urllib.request.Request(SOURCE, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=180) as response:
        raw = response.read()
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig", errors="replace"))))
    if len(rows) < 20000:
        raise RuntimeError(f"NFL career-stat source unexpectedly small: {len(rows)} rows")
    required = {"name", "position", "career_begin", "career_end", "games_reg", "games_post"}
    missing = required.difference(rows[0].keys())
    if missing:
        raise RuntimeError(f"NFL career-stat schema missing columns: {sorted(missing)}")

    profiles = {}
    # Add the broader PFR-derived player register as a longevity-only fallback
    # for historical players whose detailed career-stat row is absent.
    register_url = "https://raw.githubusercontent.com/NossaGTS/pfyscraper/main/data/player_list.csv"
    register_request = urllib.request.Request(register_url, headers=HEADERS)
    with urllib.request.urlopen(register_request, timeout=180) as response:
        register_rows = list(csv.DictReader(io.StringIO(response.read().decode("utf-8-sig", errors="replace"))))
    if len(register_rows) < 20000:
        raise RuntimeError(f"NFL historical player register unexpectedly small: {len(register_rows)}")
    for row in register_rows:
        name = (row.get("name") or "").strip()
        key = norm(name)
        if not key:
            continue
        begin, end = number(row, "career_begin"), number(row, "career_end")
        position = group_position(row.get("position"))
        seasons = max(0, int(end - begin + 1)) if begin and end and end >= begin else 0
        profiles[key] = {
            "name": name, "position": position, "era": int(begin or 0),
            "games": 0.0, "seasons": seasons, "production": 0.0,
            "awards": 0.0, "hof": 0, "registerOnly": True,
        }

    for row in rows:
        name = (row.get("name") or "").strip()
        key = norm(name)
        if not key:
            continue
        position = group_position(row.get("position"))
        begin, end = number(row, "career_begin"), number(row, "career_end")
        games = number(row, "games_reg") + number(row, "games_post")
        seasons = max(0, int(end - begin + 1)) if begin and end and end >= begin else 0

        # Position-specific career production prevents QB volume statistics from
        # overwhelming linemen, defensive players, receivers, and specialists.
        passing = (
            number(row, "pass_yds_reg") + number(row, "pass_yds_post")
        ) / 1000.0 + 2.5 * (
            number(row, "pass_td_reg") + number(row, "pass_td_post")
        ) + 0.025 * (
            number(row, "pass_cmp_reg") + number(row, "pass_cmp_post")
        )
        rushing = (
            number(row, "rush_yds_reg") + number(row, "rush_yds_post")
        ) / 250.0 + 2.5 * (
            number(row, "rush_td_reg") + number(row, "rush_td_post")
        )
        receiving = (
            number(row, "rec_yds_reg") + number(row, "rec_yds_post")
        ) / 250.0 + 2.5 * (
            number(row, "rec_td_reg") + number(row, "rec_td_post")
        ) + 0.04 * (
            number(row, "rec_reg") + number(row, "rec_post")
        )
        defense = (
            2.0 * (number(row, "sacks_reg") + number(row, "sacks_post"))
            + 4.0 * (number(row, "def_int_reg") + number(row, "def_int_post"))
            + 0.035 * (number(row, "tackles_combined_reg") + number(row, "tackles_combined_post"))
            + 3.0 * (number(row, "fumbles_forced_reg") + number(row, "fumbles_forced_post"))
            + 1.5 * (number(row, "pass_defended_reg") + number(row, "pass_defended_post"))
            + 3.0 * (number(row, "def_int_td_reg") + number(row, "def_int_td_post"))
        )
        if position == "QB":
            production = passing + 0.35 * rushing
        elif position == "RB":
            production = rushing + 0.45 * receiving
        elif position in {"WR", "TE"}:
            production = receiving + 0.15 * rushing
        elif position in {"DL", "LB", "DB"}:
            production = defense
        else:
            # The source does not provide comparable career box-score measures
            # for OL and kickers/punters; score these groups on career longevity.
            production = 0.0

        # Merge duplicate rows for a player by retaining the stronger career
        # totals rather than adding duplicate source records together.
        p = profiles.setdefault(key, {
            "name": name, "position": position, "era": int(begin or 0),
            "games": 0.0, "seasons": 0, "production": 0.0,
            "awards": 0.0, "hof": 0, "registerOnly": False,
        })
        p["name"] = name
        p["position"] = position
        p["games"] = max(p["games"], games)
        p["seasons"] = max(p["seasons"], seasons)
        p["production"] = max(p["production"], production)
        p["registerOnly"] = False
        if not p["era"] or (begin and begin < p["era"]):
            p["era"] = int(begin or 0)

    # Add independent NFL honors / Hall of Fame evidence for drafted players
    # from 1980 onward. Max rather than sum avoids double-counting players
    # drafted more than once.
    draft_url = "https://github.com/nflverse/nflverse-data/releases/download/draft_picks/draft_picks.csv"
    draft_request = urllib.request.Request(draft_url, headers=HEADERS)
    with urllib.request.urlopen(draft_request, timeout=180) as response:
        draft_rows = list(csv.DictReader(io.StringIO(response.read().decode("utf-8-sig", errors="replace"))))
    if len(draft_rows) < 8000:
        raise RuntimeError(f"NFL draft-honors source unexpectedly small: {len(draft_rows)} rows")
    for row in draft_rows:
        key = norm(row.get("pfr_player_name"))
        if key not in profiles:
            continue
        profile_row = profiles[key]
        honors = number(row, "allpro") * 6.0 + number(row, "probowls") * 1.5
        profile_row["awards"] = max(profile_row.get("awards", 0.0), honors)
        hof = str(row.get("hof", "")).strip().lower() in {"true", "1", "yes", "y"}
        profile_row["hof"] = max(profile_row.get("hof", 0), int(hof))

    # Create position- and era-adjusted percentiles, then blend with the
    # all-era position percentile so small cohorts do not dominate.
    raw_values, position_groups, era_groups = {}, defaultdict(dict), defaultdict(dict)
    for key, p in profiles.items():
        raw = math.log1p(max(0.0, p["production"])) * 1.25
        raw += math.log1p(p["games"]) * 0.55 + math.log1p(p["seasons"]) * 0.35
        raw += math.log1p(p.get("awards", 0.0)) * 0.85 + p.get("hof", 0) * 2.5
        raw_values[key] = raw
        position_groups[p["position"]][key] = raw
        cohort = (p["era"] // 10) * 10 if p["era"] >= 1920 else 0
        era_groups[(p["position"], cohort)][key] = raw
    position_percentiles = {group: percentile(values) for group, values in position_groups.items()}
    league_percentile = percentile(raw_values)
    scores = {}
    for key, p in profiles.items():
        pos_score = position_percentiles[p["position"]][key]
        cohort = (p["era"] // 10) * 10 if p["era"] >= 1920 else 0
        cohort_values = era_groups[(p["position"], cohort)]
        era_score = percentile(cohort_values)[key] if len(cohort_values) >= 20 else pos_score
        score = round(0.50 * era_score + 0.25 * pos_score + 0.25 * league_percentile[key])
        scores[key] = {
            "score": score,
            "confidence": "low" if p.get("registerOnly") or p["position"] in {"OL", "ST", "OTHER"} else "medium",
            "source": "pfr-career-totals-v1",
            "calibration": "50% position-and-era percentile + 25% all-era position percentile + 25% full-league percentile",
            "positionGroup": p["position"],
            "era": p["era"],
            "evidence": {
                "games": round(p["games"], 1),
                "seasons": p["seasons"],
                "positionAdjustedProduction": round(p["production"], 2),
                "awards": round(p.get("awards", 0.0), 2),
                "hof": p.get("hof", 0),
            },
        }

    master = load_json(ROOT / "players.json", []) + load_json(ROOT / "current_players.json", [])
    nfl_master = [person for person in master if person.get("league") == "NFL"]
    matched = {}
    for person in nfl_master:
        key = norm(person.get("name"))
        if key in scores:
            matched["NFL:" + key] = scores[key]
    if len(matched) < 18000:
        raise RuntimeError(f"NFL roster match unexpectedly low: {len(matched)} of {len(nfl_master)}")

    evidence_path = ROOT / "career_evidence.json"
    evidence = load_json(evidence_path, {"version": 1, "players": {}, "coverage": {}})
    evidence_players = evidence.setdefault("players", {})
    # Retain valid NFL profiles contributed by nflverse for modern active
    # players and by the broad register pipeline when PFR career totals are
    # unavailable. Position-adjusted PFR scores replace only exact matches.
    evidence_players.update(matched)
    evidence["players"] = evidence_players
    coverage = evidence.setdefault("coverage", {})
    union_nfl = {key for key in evidence_players if key.startswith("NFL:")}
    coverage["NFL"] = {
        "matched": len(union_nfl), "position_adjusted": len(matched),
        "players": len(nfl_master),
        "percent": round(100.0 * len(union_nfl) / max(1, len(nfl_master)), 2),
    }
    evidence["generatedAt"] = datetime.now(timezone.utc).isoformat()
    evidence["method"] = (
        "NFL all-era PFR-derived career totals; position-adjusted production and "
        "longevity percentiles blended within broad 10-year career-start cohorts"
    )
    evidence.setdefault("sources", {})["nfl_career_stats"] = SOURCE
    evidence["sources"]["nfl_draft_honors"] = draft_url
    evidence["sources"]["nfl_player_register"] = register_url
    evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    recognition_path = ROOT / "recognition.json"
    recognition = load_json(recognition_path, {"version": 3, "players": {}, "defaultRecognitionScore": 55})
    recognition_players = recognition.setdefault("players", {})
    anchors_data = load_json(ROOT / "recognition_anchors.json", {"players": {}})
    anchors = {norm(name): score for name, score in anchors_data.get("players", {}).items()}
    for key, record in matched.items():
        name_key = key.split(":", 1)[1]
        # Keep reviewed manual calibration anchors where available, but do not
        # pretend the career proxy itself measures public name awareness.
        anchor = anchors.get(name_key)
        score = round(0.25 * record["score"] + 0.75 * anchor) if isinstance(anchor, (int, float)) else record["score"]
        recognition_players[key] = {
            "score": score,
            "confidence": "medium" if isinstance(anchor, (int, float)) else record["confidence"],
            "source": record["source"],
            "calibration": "75% reviewed recognition anchor + 25% career evidence" if isinstance(anchor, (int, float)) else record["calibration"],
        }
    recognition["version"] = 4
    recognition["methodology"] = (
        "NFL scores use an all-era PFR-derived career-evidence proxy adjusted by position and era. "
        "This is not a direct public-awareness survey. Other leagues retain their prior scores."
    )
    recognition["playerCount"] = len(master)
    recognition["scoredPlayerCount"] = len(recognition_players)
    recognition["coveragePercent"] = round(100.0 * len(recognition_players) / max(1, len(master)), 2)
    recognition_path.write_text(json.dumps(recognition, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    group_counts = defaultdict(int)
    for record in matched.values():
        group_counts[record["positionGroup"]] += 1
    print(json.dumps({
        "nfl_coverage": coverage["NFL"],
        "source_rows": len(rows),
        "source_players": len(profiles),
        "matched_position_groups": dict(sorted(group_counts.items())),
        "recognition_scored_total": len(recognition_players),
    }, indent=2))

if __name__ == "__main__":
    main()
