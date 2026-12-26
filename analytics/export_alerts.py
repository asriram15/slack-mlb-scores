"""Generate a sparse Node lookup for the regular-season Statcast alert model."""
import json
from pathlib import Path

from empirical import load_model
from holdout import CUTOFF

DESTINATION = Path(__file__).resolve().parents[1] / 'src' / 'li-alerts.json'


def build():
    model = load_model()
    values = {}
    for half in range(20):
        for lead in range(-24, 25):
            for outs in range(3):
                for bases in range(8):
                    li = model.estimate(half // 2 + 1, half % 2, lead, outs, bases)
                    if li >= CUTOFF:
                        assert abs(lead) < 24
                        values[f'{half},{lead},{outs},{bases}'] = li
    return dict(cutoff=CUTOFF, values=values)


if __name__ == '__main__':
    DESTINATION.write_text(json.dumps(build(), indent=2) + '\n')
