"""Replay leverage-only notification policies on June 2026 plate appearances."""
import csv
from collections import Counter
from math import inf
from statistics import median

from holdout import CUTOFF, HERE, load_sample, predict
from empirical import load_model


def half(row):
    return row['game'], row['inning'], row['bottom']


def notifications(rows, increase=inf):
    """Use each offensive half-inning as a rally. Compare with the last sent LI."""
    if increase <= 0:
        raise ValueError('The increase must be positive')
    last = {}
    for row in rows:
        li = row['estimated_li']
        if li < CUTOFF:
            continue
        key = half(row)
        if key not in last or li >= last[key] + increase:
            last[key] = li
            yield row


def first_pa(rows):
    starts = {}
    for row in rows:
        starts.setdefault(half(row), row['pa'])
    return starts


def summarize(games, rows, alerts):
    high = first_pa(r for r in rows if r['reference_li'] >= 2)
    sent = first_pa(alerts)
    counts = Counter(r['game'] for r in alerts)
    distribution = [counts[game] for game in games]
    return dict(total=len(alerts), repeats=len(alerts)-len(sent),
                average=round(len(alerts)/len(games), 2), median=median(distribution),
                maximum=max(distribution), silent=distribution.count(0),
                high_halves=len(high), covered=len(high.keys() & sent.keys()),
                by_first_high=sum(sent.get(k, inf) <= pa for k, pa in high.items()))


def main():
    games, inputs = load_sample()
    rows = list(predict(inputs, load_model().estimate))
    policies = {'every_pa': [r for r in rows if r['estimated_li'] >= CUTOFF],
                'once_per_half': list(notifications(rows))}
    for step in (0.5, 1, 1.5, 2, 2.5, 3):
        policies[f'rise_{step}'] = list(notifications(rows, step))
    counts = {}
    for name, alerts in policies.items():
        counts[name] = Counter(r['game'] for r in alerts)
        print(name, summarize(games, rows, alerts))
    with (HERE.parent/'docs'/'june26_notifications.csv').open('w', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['date', 'away', 'home', 'game', *policies])
        for game, info in games.items():
            writer.writerow([info['date'], info['away'], info['home'], game,
                             *(c[game] for c in counts.values())])


if __name__ == '__main__':
    main()
