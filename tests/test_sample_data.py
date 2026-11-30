import unittest

from src.sample_data import RAW_COLUMNS, make_synthetic_run


class SampleDataTests(unittest.TestCase):
    def test_synthetic_run_has_expected_schema_and_flow_slope(self):
        frame = make_synthetic_run()
        self.assertEqual(list(frame.columns), RAW_COLUMNS)

        total_load = frame[["LC401", "LC402", "LC403", "LC404"]].sum(axis=1)
        start = total_load[frame["TIME"] == 5.0].iloc[0]
        end = total_load[frame["TIME"] == 15.0].iloc[0]
        self.assertAlmostEqual((end - start) / 10.0, 0.40)

    def test_pressure_is_applied_only_during_synthetic_flow(self):
        frame = make_synthetic_run()
        self.assertEqual(frame.loc[frame["TIME"] == 0.0, "PT402"].iloc[0], 0.0)
        self.assertEqual(frame.loc[frame["TIME"] == 10.0, "PT402"].iloc[0], 100.0)


if __name__ == "__main__":
    unittest.main()

