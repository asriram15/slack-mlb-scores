import unittest
from holdout import load_sample, metrics, predict, replay


class HoldoutTest(unittest.TestCase):
    def test_threshold_uses_unrounded_li_and_reference_stays_fixed(self):
        _, inputs = load_sample()
        sample = [dict(inputs[0], reference_li=1.99), dict(inputs[1], reference_li=2.0)]
        values = iter([1.85, 1.8499])
        results = metrics(list(predict(sample, lambda *state: next(values))))
        self.assertEqual((results['fp'], results['fn']), (1, 1))

    def test_frozen_june_replay(self):
        games, statcast, original = replay()
        self.assertEqual(len(games), 30)
        self.assertEqual(sum(int(g['plays']) for g in games.values()), 2413)
        for rows, expected in [(statcast, (274, 70, 1, 1973)), (original, (266, 54, 9, 1989))]:
            result = metrics(rows)
            self.assertEqual(result['estimates'], 2318)
            self.assertEqual(tuple(result[k] for k in ('tp', 'fp', 'fn', 'tn')), expected)

    def test_extras_reset_only_at_half_inning_start(self):
        _, rows = load_sample()
        openers = {}
        for row in rows:
            if row['inning'] > 9:
                key = (row['game'], row['inning'], row['bottom'])
                openers.setdefault(key, (row['outs'], row['bases']))
        self.assertEqual(len(openers), 14)
        self.assertEqual(set(openers.values()), {(0, 2)})
        missed = next(r for r in rows if r['game'] == '824998' and r['play'] == 103)
        self.assertEqual((missed['outs'], missed['bases']), (2, 0))
