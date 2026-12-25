"""Run from the repo root with python3 -B analytics/benchmark.py."""
import csv
import json
import subprocess
from pathlib import Path
from statistics import mean
from leverage import estimate
from validate import evaluate


def score(rows):
    data = []
    states = []
    for row in rows:
        inn, bottom, lead, outs, bases = (int(row[k]) for k in
            ('inning', 'bottom', 'home_lead', 'outs', 'bases'))
        prediction = estimate(inn, bottom, lead, outs, bases)
        data.append(dict(row, estimated_li=prediction, flag=str(int(prediction >= 2))))
        states.append(dict(game=row['game'], pa=int(row['pa']), inning=inn, outs=outs,
                           deficit=-lead if bottom else lead, second=bool(bases&2),
                           third=bool(bases&4), high=float(row['reference_li'])>=2))
    replay = subprocess.check_output(['node', 'analytics/replay.js', '-'],
                                     input=json.dumps(states), text=True)
    print('Original rule', evaluate(csv.DictReader(replay.splitlines())))
    return data


def threshold_summary(rows, threshold):
    """Change the bot cutoff while keeping the FanGraphs label at 2.0."""
    return evaluate(dict(r, flag=str(int(r['estimated_li'] >= threshold))) for r in rows)


def report(rows):
    results = evaluate(rows)
    errors = [r['estimated_li']-float(r['reference_li']) for r in rows]
    print(results, 'RMSE', mean(e*e for e in errors)**.5, 'bias', mean(errors))


if __name__ == '__main__':
    with Path(__file__).with_name('stl_lad_2024.csv').open() as source:
        rows = score(csv.DictReader(source))
    for day in sorted({r['game'] for r in rows}):
        print(day, end=' ')
        report([r for r in rows if r['game']==day])
    print('All', end=' ')
    report(rows)
    print('High leverage', end=' ')
    report([r for r in rows if float(r['reference_li']) >= 2])
    for r in sorted(rows, key=lambda r: -abs(r['estimated_li']-float(r['reference_li'])))[:3]:
        print(r)

    print('Candidate cutoff | caught | missed | extra | recall')
    for threshold in (2.0, 1.9, 1.8, 1.75, 1.6, 1.5):
        stats = threshold_summary(rows, threshold)
        print(threshold, stats['tp'], stats['fn'], stats['fp'], stats['recall'], sep=' | ')
