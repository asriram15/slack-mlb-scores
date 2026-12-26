"""Replay the frozen 1.85 LI decision on the independent June 2026 sample."""
import csv
import math
from collections import Counter
from pathlib import Path
from statistics import mean

import empirical
import leverage
from validate import evaluate

HERE = Path(__file__).parent
CUTOFF = 1.85
STATE = ('inning', 'bottom', 'home_lead', 'outs', 'bases')


def load_sample():
    with (HERE / 'june26_games.csv').open() as source:
        games = {row['game']: row for row in csv.DictReader(source)}
    if len(games) != 30 or len({g['home'] for g in games.values()}) != 30:
        raise ValueError('Expected exactly one home date per MLB club')
    with (HERE / 'june26_appearances.csv').open() as source:
        rows = list(csv.DictReader(source))
    totals, last = Counter(), Counter()
    for row in rows:
        game = row['game']
        record = games[game]
        for key in (*STATE, 'pa', 'play', 'end_play'):
            row[key] = int(row[key])
        row['reference_li'] = float(row['reference_li'])
        if (not record['date'].startswith('2026-06-') or row['bottom'] not in (0, 1)
                or not last[game] < row['play'] <= row['end_play'] <= int(record['plays'])
                or row['pa'] != totals[game, 0] + totals[game, 1] + 1):
            raise ValueError(f"Invalid game or appearance order in {game}")
        last[game] = row['end_play']
        totals[game, row['bottom']] += 1
    for game, record in games.items():
        for bottom, field in enumerate(('away_pa', 'home_pa')):
            if totals[game, bottom] != int(record[field]):
                raise ValueError(f'{game} disagrees with MLB {field}')
    return games, rows


def predict(rows, estimate):
    for row in rows:
        value = estimate(*(row[k] for k in STATE))
        yield dict(row, estimated_li=value, flag=str(int(value >= CUTOFF)))


def metrics(rows):
    stats = evaluate(rows)
    errors = [r['estimated_li'] - r['reference_li'] for r in rows]
    high = [abs(e) for e, r in zip(errors, rows) if r['reference_li'] >= 2]
    return dict(stats, rmse=math.sqrt(mean(e*e for e in errors)), bias=mean(errors),
                high_mae=mean(high) if high else None)


def replay():
    games, inputs = load_sample()
    fitted = empirical.load_model()
    return games, list(predict(inputs, fitted.estimate)), list(predict(inputs, leverage.estimate))


if __name__ == '__main__':
    games, fitted, original = replay()
    for label, sample in [('Statcast', fitted), ('Original', original),
                          ('Before 7th', [r for r in fitted if r['inning'] < 7]),
                          ('7th–9th', [r for r in fitted if 7 <= r['inning'] <= 9]),
                          ('Extras', [r for r in fitted if r['inning'] > 9])]:
        if sample:
            print(label, metrics(sample))
    for bottom, name in enumerate(('Top', 'Bottom')):
        extra = [r for r in fitted if r['inning'] > 9 and r['bottom'] == bottom]
        if extra:
            print(name, 'of extras', metrics(extra))
            # Diagnostic only. Keep the observed bases, but give the visitor
            # the ninth-inning continuation (home starts the next half empty).
            if not bottom:
                model = empirical.load_model()
                alternative = predict([dict(r, inning=9) for r in extra], model.estimate)
                print('Alternative top-half continuation', metrics(list(alternative)))
    priority = [r for r in fitted if r['reference_li'] >= 2]
    print('High LI excluded by a late, close-game filter',
          sum(r['inning'] < 7 or abs(r['home_lead']) > 1 for r in priority))
    print('Missed appearances (game, play, reference, estimated)')
    for r in fitted:
        if r['reference_li'] >= 2 and r['flag'] == '0':
            print(r['game'], r['play'], r['reference_li'], round(r['estimated_li'], 4))
