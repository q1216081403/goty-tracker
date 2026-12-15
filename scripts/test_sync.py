"""Regression checks for reference seasons, ranking ties and invalid source updates."""
import unittest
from unittest.mock import patch

from sync import DATA, ROOT, rank, read, season, validate


class SyncTests(unittest.TestCase):
    def test_reference_seasons(self):
        for year, stamp, expected in [(2025, "decbebff1ff015ce", (517, 736)), (2026, "ea083f4e432aa378", (120, 156))]:
            data = read(ROOT / "snapshots" / f"era-{year}" / f"{stamp}.json", {})
            self.assertEqual((data["games"][0]["wins"], data["total"]), expected)
            self.assertTrue(any(g["wins"] == 1 for g in data["games"]))

    def test_tied_ranks_skip_the_next_position(self):
        games = [{"wins": wins} for wins in [1, 4, 4]]
        rank(games, lambda game: game["wins"], "rank")
        self.assertEqual([g["rank"] for g in games], [3, 1, 1])

    def test_shrink_preserves_previous_record(self):
        old = read(DATA / "seasons/era-2026.json", {})
        small = {"title": "A game", "id": "a-game", "wins": 1,
                 "awards": [{"outlet": "Source", "url": "https://example.com/award", "tie": False}]}
        with patch("sync.fetch"), patch("sync.parse_era", return_value=(1, [small])):
            with self.assertRaisesRegex(ValueError, "shrank"):
                season("era", 2026, old, "2026-12-16T00:00:00+00:00")
        self.assertGreaterEqual(old["total"], 156)

    def test_empty_result_rejected(self):
        with self.assertRaisesRegex(ValueError, "Empty"):
            validate(0, [], "era")


if __name__ == "__main__":
    unittest.main()

