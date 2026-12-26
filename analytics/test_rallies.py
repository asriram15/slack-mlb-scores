import json
import unittest

from export_alerts import DESTINATION, build
from rallies import load_model, load_sample, notifications, predict, summarize


class RallyTests(unittest.TestCase):
    def test_node_lookup_matches_statcast_model(self):
        lookup = json.loads(DESTINATION.read_text())
        expected = build()
        self.assertEqual(lookup['cutoff'], expected['cutoff'])
        self.assertEqual(lookup['values'].keys(), expected['values'].keys())
        for key, value in expected['values'].items():
            self.assertAlmostEqual(lookup['values'][key], value, places=10, msg=key)

    def test_compare_with_last_notification_and_reset_on_side_change(self):
        rows = [dict(game='a', inning=8, bottom=0, estimated_li=v)
                for v in (1.84, 1.85, 1.2, 2.8, 3.35, 4.1, 4.85)]
        rows.extend([dict(rows[2], estimated_li=2, bottom=1),
                     dict(rows[2], estimated_li=2, game='b'),
                     dict(rows[2], estimated_li=2, inning=9)])
        self.assertEqual(list(notifications(rows, 1.5)), [rows[i] for i in (1,4,6,7,8,9)])

    def test_june_totals_and_coverage(self):
        games, inputs = load_sample()
        rows = list(predict(inputs, load_model().estimate))
        for step, count in [(1, 195), (1.5, 170), (2, 155)]:
            results = summarize(games, rows, list(notifications(rows, step)))
            self.assertEqual(results['total'], count)
            self.assertEqual(results['by_first_high'], 117)
            self.assertEqual(results['high_halves'], 118)
