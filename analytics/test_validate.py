import unittest
from validate import evaluate


class Comparison(unittest.TestCase):
    def test_threshold_and_errors(self):
        rows = [dict(game='example', pa=str(i), reference_li=li, flag=flag, estimated_li=2)
                for i, (li, flag) in enumerate([(2, '1'), (3, '0'), (1, '1'), (0, '0')])]
        self.assertEqual(evaluate(rows), dict(tp=1, fn=1, fp=1, tn=1, precision=.5,
                                              recall=.5, estimates=4, mae=1))
        with self.assertRaises(ValueError):
            evaluate(rows + rows)

    def test_no_positives(self):
        result = evaluate([dict(game='example', pa='1', reference_li=1, flag='0')])
        for metric in ('precision', 'recall', 'mae'):
            self.assertIsNone(result[metric])

    def test_numeric_zero_is_an_estimate(self):
        example = dict(game='A', pa='1', reference_li=0, estimated_li=0, flag='0')
        self.assertEqual(evaluate([example])['mae'], 0)
        with self.assertRaises(ValueError):
            evaluate([dict(example, high='0')])
