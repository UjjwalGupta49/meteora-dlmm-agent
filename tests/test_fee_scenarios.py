import json
import tempfile
import unittest
from pathlib import Path

from evals.run_evals import run_fee_scenario_cases, score_fee_scenario_case
from sim.fee_scenarios import fee_scenario

CASES_DIR = Path(__file__).resolve().parents[1] / 'evals' / 'cases' / 'fee_scenarios'


class FeeScenarioTests(unittest.TestCase):
    def test_simple_fees_no_reinvest(self):
        result = fee_scenario(10_000, 0.007, 30, reinvest_fees=False)

        self.assertEqual(result['starting_capital_usd'], 10_000.0)
        self.assertEqual(result['daily_fee_estimate_usd'], 70.0)
        self.assertEqual(result['simple_fee_estimate_usd'], 2_100.0)
        self.assertEqual(result['ending_capital_usd'], 12_100.0)
        self.assertEqual(result['compounded_fee_estimate_usd'], 2_327.76)

    def test_reinvested_fees(self):
        result = fee_scenario(10_000, 0.007, 30, reinvest_fees=True)

        self.assertEqual(result['starting_capital_usd'], 10_000.0)
        self.assertEqual(result['simple_fee_estimate_usd'], 2_100.0)
        self.assertEqual(result['ending_capital_usd'], 12_327.76)
        self.assertEqual(result['compounded_fee_estimate_usd'], 2_327.76)

    def test_rejects_negative_inputs(self):
        for kwargs, message in (
            ({'capital_usd': -1, 'daily_fee_rate': 0.01, 'days': 1, 'reinvest_fees': False},
             'capital_usd must be non-negative'),
            ({'capital_usd': 100, 'daily_fee_rate': -0.01, 'days': 1, 'reinvest_fees': False},
             'daily_fee_rate must be non-negative'),
            ({'capital_usd': 100, 'daily_fee_rate': 0.01, 'days': -1, 'reinvest_fees': False},
             'days must be non-negative'),
        ):
            with self.assertRaisesRegex(ValueError, message):
                fee_scenario(**kwargs)

    def test_eval_fixture_regression(self):
        report = run_fee_scenario_cases(CASES_DIR)

        self.assertEqual(report['failed'], 0, report['failures'])
        self.assertGreater(report['cases'], 0)

    def test_empty_cases_directory_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            report = run_fee_scenario_cases(Path(td))

        self.assertEqual(report['cases'], 0)
        self.assertEqual(report['passed'], 0)
        self.assertEqual(report['failed'], 1)
        self.assertEqual(report['metrics']['pass_rate'], 0.0)
        self.assertEqual(report['failures'][0]['failures'], ['no_fee_scenario_cases'])

    def test_wrong_expected_value_is_rejected(self):
        fixture = json.loads((CASES_DIR / 'simple_10k_7pct_30d.json').read_text())
        tampered = {
            **fixture,
            'expected': {**fixture['expected'], 'ending_capital_usd': 99_999.0},
        }

        result = score_fee_scenario_case(tampered)

        self.assertFalse(result['passed'])
        self.assertIn('mismatch:ending_capital_usd', result['failures'])

    def _fixture(self):
        return json.loads((CASES_DIR / 'simple_10k_7pct_30d.json').read_text())

    def test_missing_expected_fails_closed(self):
        fixture = self._fixture()
        del fixture['expected']

        result = score_fee_scenario_case(fixture)

        self.assertFalse(result['passed'])
        self.assertEqual(result['failures'], ['invalid_expected'])

    def test_empty_expected_fails_closed(self):
        fixture = {**self._fixture(), 'expected': {}}

        result = score_fee_scenario_case(fixture)

        self.assertFalse(result['passed'])
        self.assertEqual(result['failures'], ['invalid_expected'])

    def test_non_object_expected_fails_closed(self):
        fixture = {**self._fixture(), 'expected': []}

        result = score_fee_scenario_case(fixture)

        self.assertFalse(result['passed'])
        self.assertEqual(result['failures'], ['invalid_expected'])

    def test_unknown_expected_key_fails(self):
        fixture = {
            **self._fixture(),
            'expected': {**self._fixture()['expected'], 'bogus_field': 1},
        }

        result = score_fee_scenario_case(fixture)

        self.assertFalse(result['passed'])
        self.assertEqual(result['failures'], ['unknown_expected:bogus_field'])


if __name__ == '__main__':
    unittest.main()
