import unittest
from leverage import outcomes, runs, win, estimate


class LeverageTests(unittest.TestCase):
    def test_transition_mass(self):
        for outs in range(3):
            for bases in range(8):
                events = outcomes(outs, bases)
                self.assertAlmostEqual(sum(p for p, *_ in events), 1)
                self.assertAlmostEqual(sum(runs(outs, bases)), 1)
                for p, o, b, r in events:
                    self.assertGreater(p, 0)
                    self.assertEqual(bin(bases).count('1') + 1,
                                     bin(b).count('1') + r + o - outs)

    def test_endings(self):
        self.assertEqual(win(16, 1, 3, 0), 1)
        self.assertEqual(win(17, -1, 3, 0), 0)
        self.assertEqual(win(17, 1, 0, 7), 1)
        self.assertAlmostEqual(win(17, 0, 3, 0), .5, places=4)

    def test_situations(self):
        self.assertGreater(estimate(9, True, -1, 2, 7), 2)
        self.assertLess(estimate(9, False, 6, 2, 0), .1)

    def test_lower_cutoff_preserves_reference_threshold(self):
        from benchmark import threshold_summary
        rows = [dict(game='A', pa=str(i), estimated_li=1.9, reference_li=ref)
                for i, ref in enumerate([2.0, 1.95])]
        self.assertEqual(threshold_summary(rows, 2)['fn'], 1)
        stats = threshold_summary(rows, 1.9)
        self.assertEqual((stats['tp'], stats['fp'], stats['fn']), (1, 1, 0))
