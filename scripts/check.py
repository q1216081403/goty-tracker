"""Validate published award evidence and all calculated rows."""
import math

from sync import DATA, ROOT, rank, read, validate
read(ROOT / "metadata.json", {})
read(ROOT / "steam.json", {})
read(ROOT / "wikidata.json", {})

index = read(DATA / "index.json", {})
assert index["seasons"], "No leaderboard data"
keys = set()
for summary in index["seasons"]:
    scope, year, total = (summary[k] for k in ("scope", "year", "total"))
    code = f"{scope}-{year}"
    assert code not in keys
    keys.add(code)
    detail = read(DATA / "seasons" / f"{code}.json", {})
    assert detail["total"] == total
    validate(total, detail["games"], scope)
    rank(detail["games"], lambda g: g["wins"], "expected")
    assert len(summary["games"]) == len(detail["games"])
    for game, evidence in zip(summary["games"], detail["games"], strict=True):
        assert game["id"] == evidence["id"]
        assert game["wins"] == len(evidence["awards"])
        assert game["rank"] == evidence["expected"]
        assert math.isclose(game["rate"], game["wins"] * 100 / total, abs_tol=0.000051)
        assert all(row["outlet"] for row in evidence["awards"])
assert {f"meta-{year}" for year in range(2014, 2025)} | {"era-2025", "era-2026"} <= keys
assert not keys.intersection({"meta-2025", "meta-2026"})
print(f"Verified {len(keys)} source-year records")


