from collections import Counter, defaultdict
import unittest

from empirical import Model, collect


def pitch(pa, **kwargs):
    data = dict(game_pk='123', game_date='2023-07-10', game_type='R',
                home_team='LAD', away_team='STL', at_bat_number=pa,
                inning='1', inning_topbot='Top', outs_when_up=0, pitch_number=1,
                on_1b='', on_2b='', on_3b='', home_score=0, away_score=0,
                post_home_score=0, post_away_score=0)
    return dict(data, **kwargs)


class Empirical(unittest.TestCase):
    def test_transitions(self):
        rows = [pitch(1), pitch(2, on_1b='123.0'), pitch(2, pitch_number=2, on_2b='123'),
                pitch(3, on_1b='567', away_score=1, outs_when_up=1, post_away_score=1),
                pitch(4, inning_topbot='Bot', away_score=1)]
        counts, states, stats = defaultdict(Counter), Counter(), Counter()
        collect(reversed(rows), counts, states, stats, set())
        self.assertEqual(counts[0,0][0,1,0], 1)
        self.assertEqual(counts[0,1][1,1,1], 1)
        self.assertEqual(counts[1,1][3,0,0], 1)
        self.assertEqual(sum(states.values()), 4)

    def test_holdout_and_walkoffs(self):
        rows = [pitch(1, game_date='2024-03-29'), pitch(2, game_type='S'),
                pitch(3, inning=9, inning_topbot='Bot'),
                pitch(4, inning=9, inning_topbot='Bot', post_home_score=1)]
        counts, states, stats = defaultdict(Counter), Counter(), Counter()
        collect(rows, counts, states, stats, set())
        self.assertFalse(counts)
        self.assertEqual(stats['held_out_pitches'], 1)
        self.assertEqual(stats['walkoff_risk'], 2)
        self.assertEqual(sum(states.values()), 2)

    def test_missing_state(self):
        with self.assertRaisesRegex(ValueError, 'No observations'):
            Model({}, {})

    def test_empirical_normalization(self):
        counts = {(o,b): {(o+1,b,0):9, (o,0,1):1} for o in range(3) for b in range(8)}
        model = Model(counts, {(0,0,0,0):100})
        self.assertAlmostEqual(model.estimate(1,False,0,0,0), 1.)
        self.assertAlmostEqual(sum(model.runs(0,0)), 1.)
        self.assertAlmostEqual(model.win(17,0,3,0), .5, places=4)
        self.assertEqual(model.win(17,1,0,0), 1.)
        self.assertEqual(model.win(17,-1,3,0), 0.)
        self.assertGreater(model.estimate(9,True,0,0,0), 1.)
