import unittest

from src.config import load_channel_map, load_defaults, load_test_labels


class ConfigTests(unittest.TestCase):
    def test_default_fluid_is_room_temperature_di_water(self):
        fluid = load_defaults()["fluid"]
        self.assertEqual(fluid["name"], "deionized_water")
        self.assertEqual(fluid["temperature_c"], 22.0)

    def test_april_and_january_pressure_mappings_are_conservative(self):
        campaigns = load_channel_map()["campaigns"]
        self.assertEqual(campaigns["april_2025_oxidizer"]["upstream_pressure_channel"], "PT402")
        self.assertEqual(campaigns["january_2026_nomad_ox"]["upstream_pressure_candidates"], ["PT403", "PT302"])
        self.assertEqual(campaigns["january_2026_nomad_ox"]["status"], "unverified")

    def test_january_test_article_label_is_confirmed(self):
        label = load_test_labels()["labels"]["2026-01-13"]
        self.assertEqual(label["test_article"], "Nomad oxidizer injector")


if __name__ == "__main__":
    unittest.main()

