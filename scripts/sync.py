import argparse
import hashlib
import json
import re
import sys
import time
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from urllib import robotparser
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "site/data"
META = "https://metaawards.org"
ERA = "https://www.resetera.com"
THREADS = {
    2025: "2025-video-game-awards-season-tracking-and-discussion-thread.1348411",
    2026: "2026-video-game-awards-season-tracking-and-discussion-thread.1661068",
}
AGENT = "RiftGOTYTracker/1.0 (+https://github.com/q1216081403/goty-tracker)"
session = requests.Session()
session.headers["User-Agent"] = AGENT
robots = {}


def fetch_response(url):
    parts = urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    if origin not in robots:
        rules_url = origin + "/robots.txt"
        response = session.get(rules_url, timeout=20)
        if response.status_code not in (404, 410):
            response.raise_for_status()
        rules = robotparser.RobotFileParser(rules_url)
        rules.parse(response.text.splitlines() if response.ok else [])
        robots[origin] = rules
    if not robots[origin].can_fetch(AGENT, url):
        raise ValueError(f"robots.txt forbids {url}")
    response = session.get(url, timeout=30, allow_redirects=False)
    response.raise_for_status()
    if response.status_code != 200:
        raise ValueError(f"Unexpected HTTP {response.status_code}: {url}")
    return response


def fetch(url):
    return BeautifulSoup(fetch_response(url).content, "html.parser")


def read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write(path, item):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_bytes((json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
    temp.replace(path)


def key(value):
    value = unicodedata.normalize("NFKD", value.casefold())
    return re.sub(r"[^a-z0-9]+", "-", value.encode("ascii", "ignore").decode()).strip("-")


def award(outlet, link, country=""):
    plain = re.sub(r"\s+tie$", "", outlet, flags=re.I).strip()
    return {"outlet": plain, "url": link if urlsplit(link).scheme in ("https", "http") else "",
            "country": country, "tie": plain != outlet.strip()}


def game(title, awards, **extra):
    return {"id": key(title), "title": title, "wins": len(awards), "awards": awards, **extra}


def parse_era(soup):
    post = soup.select_one("article.message .bbWrapper")
    total_match = re.search(r"\bTotal:\s*([\d,]+)", post.get_text(" ", strip=True))
    total = int(total_match[1].replace(",", ""))
    games = []
    duplicate_awards = 0
    for block in post.select(":scope > .bbCodeSpoiler"):
        header = block.find_previous_sibling("div", style="text-align: center")
        if not header:
            continue
        lines = header.stripped_strings
        heading = next((m for line in lines if (m := re.fullmatch(r"(.+?)\s+[-–]\s+(\d+)\s*", line))), None)
        if not heading:
            continue
        developer = next(lines, "").split(" - ", 1)[0].strip("\u200b ")
        image = header.select_one(".bbImageWrapper[data-src]")
        if image is None:
            for sibling in header.next_siblings:
                if sibling is block:
                    break
                if getattr(sibling, "attrs", {}).get("data-src") and "bbImageWrapper" in sibling.get("class", []):
                    image = sibling
                    break
        body = block.select_one(".bbCodeBlock-content")
        awards = []
        seen_awards = set()
        raw_award_count = 0
        for link in body.select("a[href]"):
            raw_award_count += 1
            tail = str(link.next_sibling or "").strip()
            label = link.get_text(" ", strip=True)
            if re.match(r"^tie\b", tail, flags=re.I):
                label += " Tie"
            item = award(label, link["href"])
            identity = (key(item["outlet"]), item["url"])
            if identity in seen_awards:
                duplicate_awards += 1
                continue
            seen_awards.add(identity)
            awards.append(item)
        expected = int(heading[2])
        if raw_award_count != expected or not expected:
            raise ValueError(f"{heading[1]}: expected {expected}, found {raw_award_count} rows")
        games.append(game(heading[1], awards, developers=[developer] if developer else [],
                          cover=image["data-src"] if image else ""))
    return total - duplicate_awards, games


def parse_meta(soup):
    table = soup.select_one("#votes-table") or soup.select_one("table.awardlist")
    groups = {}
    seen = set()
    for row in table.select("tbody tr"):
        outlet, country, winner, original = row.select("td")
        labels = outlet.select(".tag")
        is_reader = any(label.get_text(" ", strip=True).casefold() == "readers" for label in labels)
        for label in labels:
            label.decompose()
        title = winner.get_text(" ", strip=True)
        info = winner.select_one("a[href]")
        profile = info["href"] if info else ""
        src = original.select_one("a[href]")
        item = award(outlet.get_text(" ", strip=True), src["href"] if src else "", country.get_text(" ", strip=True))
        if is_reader:
            item["playerChoice"] = True
        identity = (profile or title, item["outlet"].casefold(), item["country"], item["url"], is_reader)
        if identity in seen:
            continue
        seen.add(identity)
        games_key = profile or title
        groups.setdefault(games_key, (title, []))[1].append(item)
    return len(seen), [game(title, entries, profile=profile if profile.startswith("/game/") else "")
                       for profile, (title, entries) in groups.items()]


def rank(items, score, field):
    previous = None
    position = 0
    for index, item in enumerate(sorted(items, key=score, reverse=True), 1):
        value = score(item)
        if previous != value:
            position = index
            previous = value
        item[field] = position


def validate(total, games, scope):
    wins = sum(g["wins"] for g in games)
    if not games or not (max(g["wins"] for g in games) <= total <= wins):
        raise ValueError("Empty or inconsistent award totals")
    if wins > total + sum(a["tie"] for g in games for a in g["awards"]):
        raise ValueError("Unexpected count mismatch")
    if len({g["id"] for g in games}) != len(games):
        raise ValueError("Duplicate game identifiers")
    if scope == "era":
        for g in games:
            if len({(key(a["outlet"]), a["url"]) for a in g["awards"]}) != g["wins"]:
                raise ValueError(f"Duplicate source rows: {g['title']}")


def era_url(year):
    slug = THREADS.get(year)
    if slug:
        return f"{ERA}/threads/{slug}/"
    forum = fetch(ERA + "/forums/gaming-forum.7/")
    candidates = {a["href"] for a in forum.select("a[href]") if
                  re.match(rf"^/threads/{year}-video-game-awards-season-tracking-and-discussion-thread[^/]+/$", a["href"])}
    if len(candidates) != 1:
        raise ValueError(f"Awaiting discovery of a unique ResetEra thread for {year}")
    return ERA + candidates.pop()


# https://gamechoiceawards.com/archive-gdca-2022/ (ceremony year = season + 1)
GDC_AUDIENCE = {
    2014: "elite-dangerous", 2015: "life-is-strange", 2016: "battlefield-1",
    2017: "nier-automata", 2018: "beat-saber", 2019: "sky-children-of-the-light",
    2020: "ghost-of-tsushima", 2021: "valheim",
}


def normalize_gdc(year, games):
    for game_row in games:
        seen = set()
        rows = []
        for item in game_row["awards"]:
            if item["outlet"] in {"Game Developers Choice Awards", "Game Developers Choice Awards / GDC", "GDC Awards"}:
                audience = item.get("playerChoice", False) or game_row["id"] == GDC_AUDIENCE.get(year)
                if audience in seen:
                    continue
                seen.add(audience)
                item["outlet"] = "GDC Audience Award" if audience else "Game Developers Choice Awards"
                item["url"] = f"https://gamechoiceawards.com/archive-gdca-{year + 1}/"
                if audience:
                    item["playerChoice"] = True
            rows.append(item)
        game_row.update(awards=rows, wins=len(rows))
    return sum(g["wins"] for g in games)


def season(scope, year, old, now):
    url = era_url(year) if scope == "era" else f"{META}/goty/{year}/"
    total, games = (parse_era if scope == "era" else parse_meta)(fetch(url))
    if scope == "meta":
        total = normalize_gdc(year, games)
    validate(total, games, scope)
    if old and total < old["total"]:
        raise ValueError(f"Source total shrank from {old['total']} to {total}; manual review required")
    if old and {item["id"] for item in old["games"]} - {item["id"] for item in games}:
        raise ValueError("Previously published game missing; manual review required")
    rank(games, lambda g: g["wins"], "rank")
    games.sort(key=lambda g: (g["rank"], g["title"].casefold()))
    for g in games:
        g["rate"] = round(g["wins"] * 100 / total, 4)
    record = {"scope": scope, "year": year, "total": total, "source": url, "games": games}
    if old and all(old[k] == v for k, v in record.items()):
        return old
    record["updated"] = now
    return record


def public_status(status):
    return {key: value for key, value in status.items()
            if not (key.startswith("meta-") and int(key.split("-")[1]) >= 2025)}


PLAYER_AWARD = re.compile(
    r"\b(?:players?|readers?|community|users?|audience|public|popular|fans?|people|voters?)"
    r"(?:['’´]s?|s)?\s+(?:choice|awards?|vote|poll)\b", re.I
)


def choice_type(a, year):
    outlet = a["outlet"]
    if a.get("playerChoice") or PLAYER_AWARD.search(outlet):
        return "player"
    # Pending fallback for unregistered ballots. No developer classification by outlet name.
    return "media"


def build(records, status, current, now):
    from rules import review
    reviewed = review(records,choice_type,DATA,write)
    totals = sum(reviewed.values(), Counter())
    covered = totals['verified'] + totals['inherited']
    total = sum(totals.values())
    classified = total - totals['pending']
    checkpoint = read(ROOT/'global-rules.json', {})['checkpoint']
    audit = dict(checkpoint, total=total, covered=covered, direct=totals['verified'],
                 inherited=totals['inherited'], pending=totals['pending'],
                 historical=totals['historical'], preliminary=totals['preliminary'],
                 classified=classified, classificationPercent=round(100*classified/total,4),
                 directPercent=round(100*totals['verified']/total,4),
                 percent=round(100*covered/total,4))
    metadata = read(ROOT / "metadata.json", {})
    steam = read(ROOT / "steam.json", {})
    wikidata = read(ROOT / "wikidata.json", {})
    summaries = []
    for record in records:
        rules = read(DATA/f"rules-{record['scope']}-{record['year']}.json", {})
        # One record per winning game, including each tied recipient. Keep the
        # upstream annual denominator exclusively for overall win rates.
        counts = Counter(r['category'] or 'pending' for group in rules.values() for r in group)
        denominators = {k:counts[k] for k in ('media','player','developer','pending')}
        games = []
        for original in record["games"]:
            g = {k: v for k, v in original.items() if k != "awards"}
            info = metadata.get(g["id"], {})
            extras = {**wikidata.get(g["id"], {}), **steam.get(g["id"], {})}
            for k, value in extras.items():
                if value and not g.get(k):
                    g[k] = value
            g.update({k: v for k, v in info.items() if v})
            g.update(season=record["year"], scope=record["scope"], total=record["total"], updated=record["updated"])
            choices = [r['category'] or 'pending' for r in rules[g['id']]]
            for kind in ("media", "developer", "player", "pending"):
                g[kind + "Wins"] = choices.count(kind)
                g[kind + "Share"] = round(100*choices.count(kind)/counts[kind],4) if counts[kind] else None
            g["developerRows"] = [i for i, kind in enumerate(choices) if kind == "developer"]
            games.append(g)
        summaries.append({**record, "games": games, "categoryTotals": denominators})
        for kind in ("media", "developer", "player", "pending"):
            participants=[g for g in games if g[kind+"Wins"]]
            rank(participants,lambda g: g[kind+"Wins"],kind+"Rank")
    games = [game for season in summaries for game in season["games"]]
    rank(games, lambda game: game["wins"], "historic")
    rank(games, lambda game: Fraction(game["wins"], game["total"]), "historicRate")
    if status or not (DATA / "index.json").exists():
        write(DATA / "index.json", {"current": current, "status": public_status(status), "attempt": now, "audit":audit,
                                    "seasons": summaries, "bilibili": metadata.get("_bilibili", "")})
    else:
        old = read(DATA / "index.json", {})
        write(DATA / "index.json", {**old, "status": public_status(old.get("status", {})), "seasons": summaries, "audit":audit,
                                    "bilibili": metadata.get("_bilibili", "")})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bootstrap", action="store_true")
    parser.add_argument("--build-only", action="store_true")
    parser.add_argument("--refresh-archive", action="store_true")
    parser.add_argument("--year", type=int)
    args = parser.parse_args()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    current = args.year or datetime.now(timezone.utc).year
    status = {}
    tasks = [("era", current)]
    if args.refresh_archive:
        tasks = [("meta", year) for year in range(2014, 2025)]
    if args.bootstrap:
        tasks = [("meta", y) for y in range(2014, 2025)] + [("era", year) for year in THREADS] + tasks
    if not args.build_only:
        for scope, year in dict.fromkeys(tasks):
            code = f"{scope}-{year}"
            path = DATA / "seasons" / f"{code}.json"
            old = read(path, None)
            if old and args.bootstrap and year != current:
                continue
            try:
                record = season(scope, year, old, now)
                from rules import protect,bindings
                protect(record,bindings(ROOT))
                protect(record,read(ROOT/'global-rules.json', {})['annual'])
                if record != old:
                    stamp = hashlib.sha256(json.dumps(record["games"], ensure_ascii=False).encode()).hexdigest()[:16]
                    snapshot = ROOT / "snapshots" / code / f"{stamp}.json"
                    write(snapshot, record)
                    old_awards = {(g["id"], a["outlet"]) for g in old["games"] for a in g["awards"]} if old else set()
                    new_awards = {(g["id"], a["outlet"]) for g in record["games"] for a in g["awards"]}
                    log = read(DATA / "changes.json", [])
                    log.insert(0, {"leaders": {g["id"]: g["wins"] for g in record["games"]},
                                   "time": now, "scope": scope, "year": year, "initial": not old,
                                   "total": record["total"], "games": len(record["games"]),
                                   "added": list(map(list, sorted(new_awards - old_awards))) if old else [],
                                   "removed": list(map(list, sorted(old_awards - new_awards)))})
                    write(DATA / "changes.json", log[:300])
                    write(path, record)
                status[code] = {"state": "ok", "success": now}
                print(code, record["total"], len(record["games"]))
            except (requests.RequestException, ValueError, TypeError, AttributeError, IndexError) as error:
                previous = read(DATA / "index.json", {}).get("status", {}).get(code, {})
                status[code] = {"state": "failed", "success": previous.get("success") or (old or {}).get("updated")}
                print(f"{code}: {error}", file=sys.stderr)
            if args.bootstrap:
                time.sleep(0.45)
    records = [read(path, {}) for path in sorted((DATA / "seasons").glob("*.json"))]
    prior = read(DATA / "index.json", {}).get("status", {})
    build(records, {**prior, **status} if status else {}, current, now)
    return int(any(state["state"] == "failed" for state in status.values()))


if __name__ == "__main__":
    sys.exit(main())




