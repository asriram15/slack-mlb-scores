"""Compare one row per matched plate appearance, before notification cooldowns."""
import csv
import math
import sys


def evaluate(rows):
    seen = set()
    tp = fp = fn = tn = 0
    errors = []
    for row in rows:
        key = (row['game'], row['pa'])
        if not all(key) or key in seen:
            raise ValueError(f'Missing or duplicate appearance {key}')
        seen.add(key)
        has_estimate = row.get('estimated_li') not in ('', None)
        if 'high' in row:
            if row['high'] not in ('0', '1') or has_estimate or row.get('reference_li') not in ('', None):
                raise ValueError('Use binary labels alone or numeric LI values alone')
            expected = row['high'] == '1'
        else:
            ref = float(row['reference_li'])
            if not math.isfinite(ref) or ref < 0:
                raise ValueError(f'Invalid LI {key}')
            expected = ref >= 2
        if row['flag'] not in ('0', '1'):
            raise ValueError(f'Invalid observation {key}')
        flagged = row['flag'] == '1'
        if expected and flagged:
            tp += 1
        elif flagged:
            fp += 1
        elif expected:
            fn += 1
        else:
            tn += 1
        if has_estimate:
            estimate = float(row['estimated_li'])
            if not math.isfinite(estimate) or estimate < 0:
                raise ValueError(f'Invalid estimate {key}')
            errors.append(abs(estimate - ref))
    if not seen:
        raise ValueError('No matched appearances')
    return dict(tp=tp, fp=fp, fn=fn, tn=tn,
                precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None,
                estimates=len(errors), mae=sum(errors)/len(errors) if errors else None)


if __name__ == '__main__':
    with open(sys.argv[1], newline='') as source:
        print(evaluate(csv.DictReader(source)))
