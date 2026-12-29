#!/usr/bin/env python3
"""Generate league-qualified recognition lookup records from reviewed anchors.

This generator does not fabricate popularity data. Unmatched athletes remain
on the documented low-confidence neutral fallback until evidence is added.
"""
import json, re, unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def norm(value):
    value=unicodedata.normalize("NFKD",value.casefold())
    value="".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]","",value)
players=json.loads((ROOT/"players.json").read_text(encoding="utf-8"))
current=json.loads((ROOT/"current_players.json").read_text(encoding="utf-8"))
anchors=json.loads((ROOT/"recognition_anchors.json").read_text(encoding="utf-8"))["players"]
all_players=players+current
# Explicitly disambiguate duplicate-name false positives in the source registers.
LEAGUE_OVERRIDES={
    "jackie robinson":["MLB"], "willie mays":["MLB"], "randy johnson":["MLB"],
    "michael jordan":["NBA"], "tim duncan":["NBA"], "chris paul":["NBA"],
    "jim brown":["NFL"], "deion sanders":["NFL","MLB"],
    "derek fisher":["NBA"], "manny ramirez":["MLB"], "matt ryan":["NFL"]
}
scores={}; unmatched=[]
player_keys={(p["league"],norm(p["name"])) for p in all_players}
for name,score in anchors.items():
    matches=[league for league in ("NFL","NBA","MLB","NHL") if (league,norm(name)) in player_keys]
    override=LEAGUE_OVERRIDES.get(name.casefold())
    if override:
        matches=[league for league in matches if league in override]
    if not matches: unmatched.append(name); continue
    for league in matches:
        scores[f"{league}:{norm(name)}"]={"score":int(score),"confidence":"low" if len(matches)>1 else "medium","source":"editorial-anchor"}
payload={"version":2,"scale":"0-100; higher means more widely recognized and therefore a smaller obscurity bonus","methodology":"League-qualified lookup. Curated anchors are editorial estimates. Players without evidence remain provisional at 55; this is not a complete empirical popularity ranking. See RECOGNITION_METHODOLOGY.md.","defaultRecognitionScore":55,"defaultConfidence":"low","playerCount":len(all_players),"scoredPlayerCount":len(scores),"coveragePercent":round(100*len(scores)/max(1,len(all_players)),2),"players":scores,"unmatchedAnchors":unmatched}
(ROOT/"recognition.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"players":len(all_players),"scored":len(scores),"coverage_percent":payload["coveragePercent"],"unmatched_anchors":len(unmatched)},indent=2))
