"""Refresh game facts separately from award polling."""
import re
import sys
import time
from pathlib import Path

from sync import DATA, META, ROOT, fetch, read, write

destination = ROOT / "metadata.json"
metadata = read(destination, {})
profiles = {}
for file in DATA.glob("seasons/meta-*.json"):
    for game in read(file, {})["games"]:
        if game.get("profile"):
            profiles[game["id"]] = (game["profile"], game["wins"])
limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(profiles)
failures = 0
for title, (profile, _) in sorted(profiles.items(), key=lambda entry: -entry[1][1])[:limit]:
    if metadata.get(title, {}).get("metadataSource"):
        continue
    try:
        page = fetch(META + profile)
        facts = metadata.setdefault(title, {})
        for field, path in (("developers", "developer"), ("publishers", "publisher")):
            names = list(dict.fromkeys(a.get_text(" ", strip=True) for a in
                                       page.select(f"main .v a[href^='/{path}/']")))
            if names:
                facts.setdefault(field, names)
        for line in page.select("main .v"):
            if re.match(r"\d{1,2} \w+ \d{4}$", line.get_text(" ", strip=True)):
                facts.setdefault("release", int(line.get_text(" ", strip=True)[-4:]))
                break
        facts["metadataSource"] = META + profile
        write(destination, metadata)
        failures = 0
    except Exception as error:
        print(f"{title}: {error}", file=sys.stderr)
        failures += 1
        if failures == 3:
            break
    time.sleep(0.65)
