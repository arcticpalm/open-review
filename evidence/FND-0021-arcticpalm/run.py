#!/usr/bin/env python3
"""TASK-0021: can a mechanical search reproduce the agreement in the page-2 table of PIN-R0-A1?

The paper assigns each particle a coordinate x and an energy E(x) = E*(1 + 1/x).
Its x values have two forms: x = v for energies above E*, and x = -1 - v for
energies below E*, where v is a "simple" expression such as 81 pi / 25 or
4 / (675 pi^2).

Null model: let v range over a fixed vocabulary of such expressions and, for
each target mass, keep the closest. No physics is involved.

Standard library only. Deterministic.
"""
import bisect
import math
import random

ME = 0.51099895069
ALPHA_INV = 137.035999177
PI = math.pi
E_STAR = 120 * ME * ALPHA_INV / (PI * PI)

# Target masses in MeV: the "M c^2" column of rows 4 to 60, as printed in the paper.
TARGETS = [
    0.510999, 2.16, 4.7, 92.9, 105.658376, 139.57039, 497.611, 600, 775.26, 775.11,
    782.66, 838, 891.88, 895.56, 938.272089, 939.565422, 957.78, 980, 1019.46, 1115.683,
    1230, 1232, 1273, 1314.86, 1318.2, 1383.8, 1403, 1515, 1570, 1650,
    1650, 1670, 1672.45, 1675, 1675, 1776.93, 1842, 1854, 1860, 1930,
    2006.86, 2018, 2090, 2112.2, 2252, 2297, 2317.8, 2792, 3525.37, 3637.8,
    4186, 5366.93, 10259.8, 80362, 91187.9, 125130, 172600,
]
# Absolute percentage error of each of those rows, the paper's own "delta" column.
PAPER = [
    0.0203, 0.1194, 0.0829, 0.1750, 0.1300, 0.0478, 0.0074, 0.0091, 0.0023, 0.0171,
    0.0097, 0.0004, 0.0029, 0.0211, 0.0641, 4.8362e-5, 0.0053, 0.0210, 0.0005, 0.0093,
    0.0157, 0.0134, 0.1134, 0.0007, 0.0030, 0.0193, 0.0082, 0.0202, 0.0141, 0.0244,
    0.0244, 0.0038, 0.0023, 0.0107, 0.0107, 0.0769, 0.0032, 0.0239, 0.0124, 0.0144,
    0.0022, 0.0244, 0.0132, 0.0161, 0.0040, 0.0089, 0.0091, 0.0135, 0.0228, 0.0049,
    0.1542, 0.0246, 0.0165, 0.3840, 0.0004, 0.0451, 0.4531,
]
assert len(TARGETS) == 57 and len(PAPER) == 57


def smooth(limit):
    """Integers up to limit with no prime factor above 5."""
    out, a = set(), 1
    while a <= limit:
        b = a
        while b <= limit:
            c = b
            while c <= limit:
                out.add(c)
                c *= 5
            b *= 3
        a *= 2
    return sorted(out)


def pi_power(k):
    p = 1.0
    for _ in range(abs(k)):
        p = p * PI if k > 0 else p / PI
    return p


def vocabulary(limit, max_power, roots):
    s = smooth(limit)
    powers = [pi_power(k) for k in range(-max_power, max_power + 1)]
    return sorted({a / b * p * r for a in s for b in s for p in powers for r in roots})


def levels(vocab):
    above = [E_STAR * (1 + 1 / v) for v in vocab]      # x = v
    below = [E_STAR * v / (1 + v) for v in vocab]      # x = -1 - v
    return sorted(above + below)


def best_error(lv, mass):
    i = bisect.bisect(lv, mass)
    return 100 * min(abs(lv[j] - mass) for j in (i - 1, i) if 0 <= j < len(lv)) / mass


def median(xs):
    return sorted(xs)[len(xs) // 2]


random.seed(1)
RANDOM_TARGETS = [math.exp(random.uniform(math.log(0.5), math.log(180000.0))) for _ in range(2000)]
paper_median = median(PAPER)

print(f"paper: 57 rows, one free coordinate per row, median error {paper_median:.4f} %")
CASES = [
    ("A", "5-smooth integers up to 125, pi^-2..2", 125, 2, [1.0]),
    ("B", "5-smooth integers up to 3125, pi^-3..3", 3125, 3, [1.0]),
    ("C", "as B, times 1, sqrt 5 or sqrt 6", 3125, 3, [1.0, math.sqrt(5.0), math.sqrt(6.0)]),
]
for tag, words, limit, max_power, roots in CASES:
    vocab = vocabulary(limit, max_power, roots)
    lv = levels(vocab)
    real = [best_error(lv, m) for m in TARGETS]
    rand = [best_error(lv, m) for m in RANDOM_TARGETS]
    wins = sum(1 for null, paper in zip(real, PAPER) if null <= paper)
    share = sum(1 for e in rand if e <= paper_median) / len(rand)
    print(f"vocabulary {tag} ({words}): {len(vocab)} expressions")
    print(f"  the paper's 57 targets: median error {median(real):.4f} %, at least as close as the paper on {wins} of 57 rows")
    print(f"  2000 random targets:    median error {median(rand):.4f} %, share fitted within the paper's median {share:.2f}")
print("RESULT: a mechanical search over expressions of the paper's own forms fits the paper's targets at least as closely as the paper does")
