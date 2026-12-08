import unittest

from permit_analysis import summarize
from permit_data import load_rows


class AnalysisTests(unittest.TestCase):
    def test_final_national_counts_match_published_us_rows(self):
        metrics, _ = summarize(load_rows())
        totals = {row['year']: row['total_units'] for row in metrics['annual_us']}
        self.assertEqual((totals[2024], totals[2025]), (1478000, 1431616))
        self.assertAlmostEqual(metrics['national_yoy_pct'], -3.1383, places=3)

    def test_two_decompositions_reconcile_without_counting_us_twice(self):
        metrics, states = summarize(load_rows())
        self.assertEqual(len(states), 51)
        self.assertEqual(len({row['fips'] for row in states}), 51)
        self.assertEqual(sum(row['yoy_units'] for row in states), -46384)
        self.assertEqual(sum(row['yoy_units'] for row in metrics['structure_changes']), -46384)
        self.assertEqual(metrics['domestic_contribution_residual_units'], 0)

    def test_rank_is_volume_change_and_ties_have_a_stable_key(self):
        _, states = summarize(load_rows())
        self.assertEqual(states, sorted(states, key=lambda r: (-r['yoy_units'], r['fips'])))
        self.assertEqual((states[0]['geography'], states[0]['yoy_units']), ('Florida', 4971))
        self.assertEqual((states[-1]['geography'], states[-1]['yoy_units']), ('Texas', -15539))

    def test_mix_uses_national_unit_denominator(self):
        metrics, _ = summarize(load_rows())
        last = metrics['annual_us'][-1]
        self.assertAlmostEqual(last['share_5_plus_pct'], 100 * 463972 / 1431616)
