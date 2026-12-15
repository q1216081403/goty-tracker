"""Match Wikipedia game pages to CC0 Wikidata labels and release facts."""
import json
import re
import sys
import time
from urllib.parse import quote

from sync import DATA, ROOT, fetch, key, read, write

path = ROOT / "wikidata.json"
data = read(path, {})
games = {}
for season in read(DATA / "index.json", {})["seasons"]:
    for stored in season["games"]:
        current = games.get(stored["id"])
        if not current or current["wins"] < stored["wins"]:
            games[stored["id"]] = stored

limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(games)
failures = 0
for game in sorted(games.values(), key=lambda g: -g["wins"])[:limit]:
    identity = game["id"]
    if identity in data or all(game.get(field) for field in ("zh", "tw", "release", "cover")):
        continue
    try:
        slug = quote(game["title"].replace(" ", "_"), safe=":_")
        wiki = fetch("https://en.wikipedia.org/wiki/" + slug)
        entry = wiki.select_one('a[href*="wikidata.org/wiki/Special:EntityPage/Q"]')
        if not entry:
            continue
        entity = re.search(r"/(Q\d+)", entry["href"])[1]
        api = f"https://www.wikidata.org/wiki/Special:EntityData/{entity}.json"
        item = json.loads(fetch(api).get_text())["entities"][entity]
        claims = item.get("claims", {})
        years = [int(c["mainsnak"]["datavalue"]["value"]["time"][1:5])
                 for c in claims.get("P577", []) if c.get("rank") != "deprecated"
                 and c["mainsnak"].get("datavalue") and c["mainsnak"]["datavalue"]["value"]["time"].startswith("+")]
        english = item.get("sitelinks", {}).get("enwiki", {}).get("title", "")
        english = re.sub(r" \([^)]*(?:video game|game)\)$", "", english)
        if key(english) != identity or not years or not game["season"] - 7 <= min(years) <= game["season"] + 2:
            continue
        result = {"wikidata": f"https://www.wikidata.org/wiki/{entity}", "release": min(years)}
        labels = item.get("labels", {})
        simplified = labels.get("zh-cn") or labels.get("zh-hans")
        traditional = labels.get("zh-tw") or labels.get("zh-hant")
        for field, label in (("zh", simplified), ("tw", traditional)):
            if label and any("\u3400" <= character <= "\u9fff" for character in label["value"]):
                result[field] = label["value"]
        steam = [c["mainsnak"]["datavalue"]["value"] for c in claims.get("P1733", [])
                 if c.get("rank") != "deprecated" and c["mainsnak"].get("datavalue")]
        if len(set(steam)) == 1 and steam[0].isdigit():
            result["cover"] = f"https://cdn.akamai.steamstatic.com/steam/apps/{steam[0]}/header.jpg"
        data[identity] = result
        write(path, data)
        failures = 0
    except Exception as error:
        if getattr(getattr(error, "response", None), "status_code", None) in (403, 429, 503):
            print(error, file=sys.stderr)
            failures += 1
            if failures >= 3:
                break
    finally:
        time.sleep(0.6)
print(f"Wikidata matches: {len(data)}")
