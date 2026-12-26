"""Learn base-out transitions from one Statcast pitch CSV per date, then replay LI."""
import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from validate import evaluate

CACHE = lru_cache(maxsize=None)
HERE = Path(__file__).parent


def held_out(row):
    return ('2024-03-28' <= row['game_date'][:10] <= '2024-03-31'
            and row['home_team'] == 'LAD' and row['away_team'] == 'STL')


def number(s):
    return int(float(s))


def snapshot(row):
    bases = sum(1 << i for i, col in enumerate(('on_1b', 'on_2b', 'on_3b'))
                if row[col].lower() not in ('', 'null', 'na', 'nan', 'none', '0', '0.0'))
    bottom = row['inning_topbot'].lower() in ('bot', 'bottom')
    return (2*(number(row['inning'])-1)+bottom,
            number(row['home_score'])-number(row['away_score']),
            number(row['outs_when_up']), bases)


def collect(rows, counts, states, stats, seen):
    """Group pitches by game, retaining the first and last pitch of each turn."""
    games = defaultdict(dict)
    for row in rows:
        if row['game_type'] != 'R' or row['game_date'][:4] not in ('2023','2024','2025'):
            continue
        if held_out(row):
            stats['held_out_pitches'] += 1
            continue
        game = games[row['game_pk']]
        pa, pitch = number(row['at_bat_number']), number(row['pitch_number'])
        first, last = game.get(pa, (row, row))
        game[pa] = (row if pitch < number(first['pitch_number']) else first,
                    row if pitch > number(last['pitch_number']) else last)
    for key, game in games.items():
        if key in seen:
            raise ValueError(f'Game repeated across files: {key}')
        seen.add(key)
        stats['games'] += 1
        for pa, (start, end) in game.items():
            half, lead, outs, bases = snapshot(start)
            states[min(half, 18+half%2), lead, outs, bases] += 1
            # Pool uncensored halves only. Bottom 9+ can end on a walk-off.
            if half >= 17 and half%2:
                stats['walkoff_risk'] += 1
                continue
            if pa+1 in game:
                nh, after, no, nb = snapshot(game[pa+1][0])
                if nh == half+1:
                    no, nb = 3, 0
            elif half == 16 and pa == max(game) and lead > 0:
                # Final top ninth when the home team already leads.
                after = number(end['post_home_score'])-number(end['post_away_score'])
                if after <= 0:
                    stats['invalid'] += 1
                    continue
                nh, no, nb = half+1, 3, 0
            else:
                stats['no_successor'] += 1
                continue
            runs = (after-lead)*(1 if half%2 else -1)
            if nh not in (half, half+1) or not outs <= no <= 3 or not 0 <= runs <= 4:
                stats['invalid'] += 1
                continue
            counts[outs, bases][no, nb, runs] += 1
            stats['transitions'] += 1


class Model:
    def __init__(self, counts, states):
        self.kernel = {}
        for o in range(3):
            for b in range(8):
                row = counts.get((o, b), {})
                total = sum(row.values())
                if not total:
                    raise ValueError(f'No observations for outs={o}, bases={b}')
                self.kernel[o,b] = [(n/total, *event) for event, n in sorted(row.items())]
        self.scale = sum(n*self.swing(*s) for s,n in states.items())/sum(states.values())
        if self.scale <= 0:
            raise ValueError('Training sample lacks win probability movement')

    @CACHE
    def runs(self, o, b, left=24):
        if o >= 3 or not left:
            return (1.,)
        dist = [0.] * 13
        for p, no, nb, scored in self.kernel[o,b]:
            for n, prob in enumerate(self.runs(no, nb, left-1)):
                dist[min(12,n+scored)] += p*prob
        return dist

    @CACHE
    def win(self, half, lead, o, b):
        if half >= 17 and lead > 0:
            return 1.
        if half >= 19 and o == 3:
            return .5 if lead == 0 else 0.
        if o == 3:
            if half == 17 and lead:
                return 0.
            return self.win(half+1, lead, 0, 2 if half >= 17 else 0)
        sign = 1 if half%2 else -1
        return sum(p*self.win(half, lead+sign*n, 3, 0)
                   for n,p in enumerate(self.runs(o,b)) if p)

    @CACHE
    def swing(self, half, lead, o, b):
        before = self.win(half, lead, o, b)
        sign = 1 if half%2 else -1
        return sum(p*abs(self.win(half, lead+sign*r, no, nb)-before)
                   for p,no,nb,r in self.kernel[o,b])

    def estimate(self, inning, bottom, home_lead, outs, bases):
        if inning < 1 or outs not in range(3) or bases not in range(8):
            raise ValueError('Invalid game state')
        half = 2*(min(10, inning)-1)+int(bottom)
        return self.swing(half, home_lead, outs, bases)/self.scale


def train(paths):
    counts, states, stats, seen = defaultdict(Counter), Counter(), Counter(), set()
    for path in paths:
        opener = gzip.open if path.suffix == '.gz' else open
        with opener(path, 'rt', newline='', encoding='utf-8-sig') as f:
            collect(csv.DictReader(f), counts, states, stats, seen)
    stats['appearances'] = sum(states.values())
    return Model(counts, states), stats, counts, states


def load_model(path=HERE/'statcast_model.json'):
    data = json.loads(Path(path).read_text())
    counts = defaultdict(Counter)
    for o,b,no,nb,r,n in data['counts']:
        counts[o,b][no,nb,r] = n
    states = {(h,d,o,b): n for h,d,o,b,n in data['states']}
    return Model(counts, states)


def benchmark(model, cutoff=1.9):
    with (HERE/'stl_lad_2024.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        value = model.estimate(*(int(row[k]) for k in
                               ('inning','bottom','home_lead','outs','bases')))
        row.update(estimated_li=value, flag=str(int(value >= cutoff)))
    return evaluate(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', nargs='+', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    paths = [p for src in args.inputs for p in
             (sorted(src.glob('*.csv.gz')) if src.is_dir() else [src])]
    if not paths:
        parser.error('No daily .csv.gz files or explicit CSV paths')
    if len(args.inputs) == 1 and args.inputs[0].resolve() == (HERE/'raw'/'mirror').resolve():
        by_date = {p.name:p for p in paths}
        by_date.update({p.name:p for p in (HERE/'raw'/'supplement').glob('*.csv.gz')})
        paths = sorted(by_date.values())
    model, stats, counts, states = train(paths)
    summary = dict(training=stats, scale=model.scale, benchmark=benchmark(model))
    print(json.dumps(summary, indent=2))
    if args.output:
        summary['counts'] = [[*s,*event,n] for s in sorted(counts)
                             for event,n in sorted(counts[s].items())]
        summary['states'] = [[*s,n] for s,n in sorted(states.items())]
        args.output.write_text(json.dumps(summary, indent=2)+'\n')


if __name__ == '__main__':
    main()
