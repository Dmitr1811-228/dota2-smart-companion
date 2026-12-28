import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from vision import extract_json_object, match_heroes


class VisionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = [
            {"id": 1, "localized_name": "Anti-Mage", "short_name": "antimage", "image_url": ""},
            {"id": 5, "localized_name": "Crystal Maiden", "short_name": "crystal_maiden", "image_url": ""},
            {"id": 53, "localized_name": "Nature's Prophet", "short_name": "furion", "image_url": ""},
            {"id": 94, "localized_name": "Medusa", "short_name": "medusa", "image_url": ""},
        ]

    def test_extract_json_with_markdown_fence(self) -> None:
        raw = '```json\n{"radiant": ["Anti-Mage"], "dire": ["Medusa"], "notes": "ok"}\n```'
        parsed = extract_json_object(raw)
        self.assertEqual(parsed["radiant"], ["Anti-Mage"])
        self.assertEqual(parsed["dire"], ["Medusa"])

    def test_match_heroes_aliases_and_fuzzy(self) -> None:
        matched, unmatched = match_heroes(
            ["AM", "Cristal Maiden", "NP", "Anti-Mage", "UnknownHeroXYZ"],
            self.catalog,
        )
        ids = [h["hero_id"] for h in matched]
        self.assertEqual(ids, [1, 5, 53])
        self.assertEqual(unmatched, ["UnknownHeroXYZ"])


if __name__ == "__main__":
    unittest.main()
