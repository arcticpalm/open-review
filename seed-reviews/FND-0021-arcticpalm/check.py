"""Independent calculation from the two printed columns of PIN-R0-A1, page 2."""
import csv
import math
import random
from fractions import Fraction
from statistics import median

import numpy as np


def smooth(n):
    for prime in (2, 3, 5):
        while n % prime == 0:
            n //= prime
    return n == 1


def spectrum(limit, power, roots):
    # Reduce rational coefficients exactly before introducing irrationals.
    nums = [n for n in range(1, limit + 1) if smooth(n)]
    fractions = {Fraction(n, d) for n in nums for d in nums}
    values = np.array([float(q) * math.pi**k * math.sqrt(r)
                       for q in fractions for k in range(-power, power + 1) for r in roots])
    scale = 120 * 0.51099895069 * 137.035999177 / math.pi**2
    # The vocabulary is closed under reciprocal for A and B. For C use both original branches.
    coordinates = np.concatenate((values, -1 - values))
    return scale * (1 + 1 / coordinates)


def best(levels, targets):
    # Exhaustive comparison, independent of sorting and binary search.
    return [100 * np.min(np.abs(levels - t)) / t for t in targets]


def coverage(levels, low, high, threshold):
    """Log-uniform probability via the union of target intervals around each level."""
    tol = threshold / 100
    end = low
    length = 0
    for value in sorted(levels):
        start = max(end, value / (1 + tol))
        stop = min(high, value / (1 - tol))
        if stop > start:
            length += math.log(stop / start)
            end = stop
    return length / math.log(high / low)


def run():
    with open('table.csv', newline='') as f:
        rows = list(csv.DictReader(f))
    assert [int(r['row']) for r in rows] == list(range(4, 61))
    targets = [float(row['mass_MeV']) for row in rows]
    paper = [float(row['absolute_percent_error']) for row in rows]
    threshold = median(paper)
    print(f'Paper: {len(targets)} rows, {len(set(targets))} distinct masses, median {threshold:.4f}%')
    for name, limit, power, roots in [('A', 125, 2, [1]), ('B', 3125, 3, [1]), ('C', 3125, 3, [1, 5, 6])]:
        levels = spectrum(limit, power, roots)
        errors = best(levels, targets)
        wins = sum(int(e <= p) for e, p in zip(errors, paper))
        print(f'{name}: {len(levels)//2} expressions, median {median(errors):.6f}%, wins {wins}/57')
        selected = [targets.index(m) for m in sorted(set(targets)) if m != targets[0]]
        print(f'  Unique, excluding electron: n={len(selected)}, '
              f'search {median([errors[i] for i in selected]):.6f}%, '
              f'paper {median([paper[i] for i in selected]):.6f}%')
        for low, high in [(0.5, 180000), (100, 10000)]:
            rng = random.Random(1)
            sample = [math.exp(rng.uniform(math.log(low), math.log(high))) for _ in range(2000)]
            fits = sorted(best(levels, sample))
            hits = sum(int(e <= threshold) for e in fits)
            p = coverage(levels, low, high, threshold)
            # For 57 independent draws, the median passes iff at least 29 draws pass.
            tail = sum(math.comb(57, i) * p**i * (1-p)**(57-i) for i in range(29, 58))
            print(f'  {low}..{high} MeV: hits {hits}/2000, median {median(fits):.6f}%, '
                  f'upper middle {fits[1000]:.6f}%, P(one hit) {p:.6f}, P(median hit) {tail:.8g}')


if __name__ == '__main__':
    run()
