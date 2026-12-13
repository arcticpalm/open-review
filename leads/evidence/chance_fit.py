#!/usr/bin/env python3
"""Evidence for LEAD-0002, LEAD-0003 and LEAD-0005. Standard library only.

    python3 leads/evidence/chance_fit.py

Checks, against PIN-R0-A1 page 2:
  1. the energy scale E* from CODATA 2022 inputs
  2. the electron and proton rows
  3. how well a small vocabulary of 'nice' x values fits random masses
"""
import bisect
import math
import random

ME = 0.51099895069          # MeV, CODATA 2022
AINV = 137.035999177        # CODATA 2022
PI = math.pi
ESTAR = 120 * ME * AINV / PI ** 2


def energy(x):
    return ESTAR * (1 + 1 / x)


def smooth(limit):
    """All 5-smooth integers up to limit."""
    out = set()
    a = 1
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


def null_test(limit, powers, targets):
    s = smooth(limit)
    xs = {a / b * PI ** k for a in s for b in s for k in powers}
    levels = sorted(
        energy(sign * x) for x in xs for sign in (1, -1)
        if abs(sign * x + 1) > 1e-12 and energy(sign * x) > 0
    )
    errs = []
    for m in targets:
        i = bisect.bisect(levels, m)
        best = min(abs(levels[j] - m) for j in (i - 1, i) if 0 <= j < len(levels))
        errs.append(100 * best / m)
    errs.sort()
    return len(xs), errs[len(errs) // 2], errs[int(0.9 * len(errs))]


# Absolute percentage errors of rows 4-60 as printed in the paper's table (column delta).
PAPER_ROWS = [
    0.0203, 0.1194, 0.0829, 0.1750, 0.1300, 0.0478, 0.0074, 0.0091, 0.0023, 0.0171,
    0.0097, 0.0004, 0.0029, 0.0211, 0.0641, 4.8e-5, 0.0053, 0.0210, 0.0005, 0.0093,
    0.0157, 0.0134, 0.1134, 0.0007, 0.0030, 0.0193, 0.0082, 0.0202, 0.0141, 0.0244,
    0.0244, 0.0038, 0.0023, 0.0107, 0.0107, 0.0769, 0.0032, 0.0239, 0.0124, 0.0144,
    0.0022, 0.0244, 0.0132, 0.0161, 0.0040, 0.0089, 0.0091, 0.0135, 0.0228, 0.0049,
    0.1542, 0.0246, 0.0165, 0.3840, 0.0004, 0.0451, 0.4531,
]


def main():
    print(f"E* = {ESTAR:.9f} MeV   (paper: 851.404967499694)")
    e_row = energy(-1 - 4 / (675 * PI ** 2))
    print(f"electron row = {e_row:.6f} MeV   input m_e = {ME:.6f} MeV   miss = {100 * (e_row - ME) / ME:+.4f}%")
    print(f"proton row   = {energy(PI ** 2):.6f} MeV   (measured 938.272089)")
    print("integer levels n=2..10:", [round(ESTAR * n / (n - 1), 2) for n in range(2, 11)])

    random.seed(1)
    targets = [math.exp(random.uniform(math.log(100), math.log(10000))) for _ in range(2000)]
    for limit, powers in ((125, range(-2, 3)), (3125, range(-3, 4))):
        n, med, p90 = null_test(limit, powers, targets)
        print(f"vocabulary: 5-smooth <= {limit}, pi^k for k in {list(powers)}: "
              f"{n} x-values, median best error {med:.5f}%, 90th percentile {p90:.5f}%")
    rows = sorted(PAPER_ROWS)
    print(f"paper table rows 4-60: median error {rows[len(rows) // 2]:.4f}%")


if __name__ == "__main__":
    main()
