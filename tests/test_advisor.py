import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from advisor import recommend_heroes, smoothed_winrate


class AdvisorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.heroes = [
            {"id": 1, "localized_name": "Anti-Mage", "short_name": "antimage", "roles": ["Carry", "Escape"]},
            {"id": 2, "localized_name": "Axe", "short_name": "axe", "roles": ["Initiator", "Durable"]},
            {"id": 3, "localized_name": "Crystal Maiden", "short_name": "crystal_maiden", "roles": ["Support", "Disabler"]},
            {"id": 4, "localized_name": "Medusa", "short_name": "medusa", "roles": ["Carry"]},
        ]

    def test_smoothed_winrate_penalizes_small_sample(self) -> None:
        small = smoothed_winrate(1, 1, prior=0.5, strength=8.0)
        large = smoothed_winrate(30, 50, prior=0.5, strength=8.0)
        self.assertGreater(large, small)

    def test_excludes_picked_heroes(self) -> None:
        recs = recommend_heroes(
            heroes=self.heroes,
            enemy_ids=[4],
            ally_ids=[2],
            matchups_by_enemy={4: [{"hero_id": 1, "games_played": 200, "wins": 60}]},
            player_stats=None,
            limit=5,
        )
        ids = {item["hero_id"] for item in recs}
        self.assertNotIn(4, ids)
        self.assertNotIn(2, ids)
        self.assertEqual(recs[0]["hero_id"], 1)

    def test_role_filter_and_personal_pool(self) -> None:
        recs = recommend_heroes(
            heroes=self.heroes,
            enemy_ids=[4],
            ally_ids=[],
            matchups_by_enemy={
                4: [
                    {"hero_id": 1, "games_played": 200, "wins": 90},
                    {"hero_id": 3, "games_played": 200, "wins": 95},
                ]
            },
            player_stats=[
                {"hero_id": 1, "games": 20, "win": 13},
                {"hero_id": 3, "games": 2, "win": 2},
            ],
            preferred_role="pos1",
            min_player_games=3,
        )
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["hero_id"], 1)
        self.assertEqual(recs[0]["personal_games"], 20)


if __name__ == "__main__":
    unittest.main()
