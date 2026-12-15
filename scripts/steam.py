"""Enrich exact title matches with imagery and names from Steam's storefront."""
import json
import sys
import time
from urllib.parse import urlencode

from sync import DATA, ROOT, fetch, key, read, write

path = ROOT / "steam.json"
metadata = read(path, {})
games = {}
for s in read(DATA / "index.json", {})["seasons"]:
    for g in s["games"]:
        existing = games.get(g["id"])
        if not existing or existing["wins"] < g["wins"]:
            games[g["id"]] = g

def search(title, language):
    query = urlencode({"term": title, "l": language, "cc": "US"})
    blob = fetch("https://store.steampowered.com/api/storesearch/?" + query)
    return json.loads(blob.get_text()).get("items", [])

def similar(value):
    return key(value.replace("™", "").replace("®", ""))

maximum = int(sys.argv[1]) if len(sys.argv) > 1 else len(games)
failures = 0
for g in sorted(games.values(), key=lambda game: -game["wins"])[:maximum]:
    identity = g["id"]
    if identity in metadata or g.get("cover"):
        continue
    try:
        results = search(g["title"], "english")
        clean = similar(g["title"])
        exact = [x for x in results if x.get("type") == "app" and similar(x["name"]) == clean]
        if len(exact) != 1:
            time.sleep(0.4)
            continue
        app = exact[0]["id"]
        item = {"cover": f"https://cdn.akamai.steamstatic.com/steam/apps/{app}/header.jpg",
                "store": f"https://store.steampowered.com/app/{app}/"}
        for field, language in (("zh","schinese"),("tw","tchinese")):
            if g.get(field):
                continue
            time.sleep(0.4)
            match = next((x for x in search(g["title"], language) if x.get("id") == app), None)
            if match and any("\u3400" <= letter <= "\u9fff" for letter in match["name"]):
                item[field] = match["name"]
        metadata[identity] = item
        write(path, metadata)
        failures = 0
    except Exception as error:
        failures += 1
        print(f"{identity}: {error}", file=sys.stderr)
        if failures >= 3:
            break
    time.sleep(0.5)
print(f"Steam matches: {len(metadata)}")
