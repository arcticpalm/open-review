"""Print chart data from a full experiment rerun. Requires the experiment's NumPy."""
import csv
import json
from pathlib import Path
import sys

import numpy as np


def series(root):
    with (root / 'results.csv').open() as f:
        rows = list(csv.DictReader(f))

    def spans(step):
        runs = [r for r in rows if float(r['step_yr']) == step and int(r['duration_yr']) == 10000000]
        runs.sort(key=lambda r: int(r['orbit']))
        assert [int(r['orbit']) for r in runs] == list(range(33))
        return [round(float(r['unwrapped_span_deg']), 1) for r in runs]

    def windows(name):
        with np.load(root / (name + '.npz')) as run:
            index = run['ids'].tolist().index(16)
            values = run['data'][:-1, index, 0].reshape(200, -1)
            return np.round(np.c_[values.min(axis=1), values.max(axis=1)], 1).tolist()

    with np.load(root / 'demo.npz') as demo:
        assert list(demo['ids'][:2]) == [0, -1]
        short = np.round(demo['data'][:, :2, 0], 2).tolist()
    return dict(short=short, runs=[spans(.5), spans(.25)],
                edge=[windows(name) for name in ('main', 'check16', 'eighth')])


if __name__ == '__main__':
    print('const simulations = ' + json.dumps(series(Path(sys.argv[1])), separators=(',', ':')) + ';')
