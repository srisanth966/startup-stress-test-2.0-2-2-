import unittest
from copy import deepcopy
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

import refresh_macro
from engine import simulate_many_years
from macro_model import SERIES, cost_multiplier, load_snapshot, offset_month, prepare_forecasts, validated_history


class MacroTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = load_snapshot()

    def test_bundle_uses_each_series_latest_date(self):
        snapshot = deepcopy(self.snapshot)
        expected_origin = max(month for month, _ in snapshot["usd_inr"]["observations"])
        earlier_month = offset_month(expected_origin, -2)
        snapshot["cpi"]["observations"] = [
            row for row in snapshot["cpi"]["observations"] if row[0] <= earlier_month
        ]
        histories, origin, forecasts, levels = prepare_forecasts(snapshot)
        self.assertEqual(origin, expected_origin)
        self.assertEqual(histories["cpi"][0][-1], earlier_month)
        self.assertEqual(levels["usd_inr"][0], histories["usd_inr"][1][-1])
        self.assertEqual(levels["cpi"][0], forecasts["cpi"].levels[1])
        for key, result in forecasts.items():
            self.assertEqual(len(levels[key]), 13)
            self.assertEqual(len(result.estimate), 12)
            self.assertEqual(len(result.mae), 12)
            self.assertTrue(all(low <= central <= high for low, central, high in
                                zip(result.low, result.estimate, result.high)))

    def test_inflation_compares_to_the_same_month_last_year(self):
        histories, _, forecasts, _ = prepare_forecasts(self.snapshot)
        _, levels = histories["cpi"]
        projection = forecasts["cpi"]
        for step, estimate in enumerate(projection.estimate):
            self.assertAlmostEqual(estimate, (projection.levels[step] / levels[-12 + step] - 1) * 100)

    def test_cost_shares_and_cash_paths(self):
        variable, fixed = cost_multiplier(1.05, 1.10, 1.20, 0.25, 0.20, 0.50)
        self.assertAlmostEqual(variable, 0.55 * 1.05 + 0.25 * 1.10 + 0.20 * 1.20 * 1.10)
        self.assertAlmostEqual(fixed, 1.025)
        args = (100_000, 250, 400, 750, 250, 120, 70_000)
        baseline = simulate_many_years(*args)
        self.assertEqual(baseline[0], 350)
        self.assertEqual(simulate_many_years(*args, cost_multipliers=[(1, 1)] * 12), baseline)
        stressed = simulate_many_years(*args, cost_multipliers=[(variable, fixed)] * 12)
        self.assertLess(stressed[0], baseline[0])
        self.assertTrue(all(scenario[-1] < flat[-1] for scenario, flat in zip(stressed[1], baseline[1])))
        with self.assertRaises(ValueError):
            cost_multiplier(1, 1, 1, 0.60, 0.50, 0)

    def test_bad_refresh_preserves_existing_data(self):
        broken = deepcopy(self.snapshot)
        broken["cpi"]["observations"].append(broken["cpi"]["observations"][-1])
        with TemporaryDirectory() as folder:
            target = Path(folder) / "macro_snapshot.json"
            target.write_text("old snapshot", encoding="utf-8")
            with patch.object(refresh_macro, "SNAPSHOT", target):
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    refresh_macro.write_snapshot(broken)
                self.assertEqual(target.read_text(encoding="utf-8"), "old snapshot")
                refresh_macro.write_snapshot(self.snapshot)
            self.assertEqual(set(validated_history(load_snapshot(target))), set(SERIES))

    def test_lse_observation_format(self):
        response = {"rows": [{"day": "2025-01-01", "value": 104.5}, {"day": "2025-02-01", "value": None}]}
        with patch.object(refresh_macro, "get_lse", return_value=response) as fetch:
            result = refresh_macro.lse_series("[series code]", "test key")
        self.assertEqual(result["observations"], [["2025-01", 104.5]])
        fetch.assert_called_once_with(
            "macro/series", "test key", kind="observation", code="[series code]", **{"from": refresh_macro.START},
        )


if __name__ == "__main__":
    unittest.main()
