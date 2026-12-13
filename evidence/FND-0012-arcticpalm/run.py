#!/usr/bin/env python3
"""TASK-0012: recompute the energy scale and geometric constants of PIN-R0-A1, page 2.

Standard library only. Inputs: CODATA 2022 values from baseline/R0.yml and the
exact SI values of h, c and e. Compares each result with the value printed in
the paper, at the paper's printed precision.
"""
import math

# Inputs
ME_MEV = 0.51099895069          # electron mass energy, CODATA 2022
ALPHA_INV = 137.035999177       # inverse fine-structure constant, CODATA 2022
H = 6.62607015e-34              # J s, exact
C = 299792458.0                 # m/s, exact
E = 1.602176634e-19             # C, exact

# Values printed on page 2 of the paper
PAPER = {
    "E_star_MeV": "851.404967499694",
    "R_fm": "0.46353260",
    "omega_per_s": "1.29351185e24",
    "vol_m3": "1.63828462e-47",
}


def sig(x, digits):
    """x rounded to the given number of significant digits, as a float."""
    return float(f"{x:.{digits - 1}e}")


hbar_c_mev_fm = H * C / (2 * math.pi) / E * 1e9      # J m -> MeV fm
e_star = 120 * ME_MEV * ALPHA_INV / math.pi ** 2     # MeV
r_fm = 2 * hbar_c_mev_fm / e_star                    # fm
omega = 2 * C / (r_fm * 1e-15)                       # 1/s
vol = 2 * math.pi ** 2 * (r_fm * 1e-15) ** 3 / 120   # m^3
ratio = 2 * (r_fm * 1e-15) ** 3 / vol

rows = [
    ("E* (MeV)", e_star, PAPER["E_star_MeV"], 15),
    ("R (fm)", r_fm, PAPER["R_fm"], 8),
    ("omega (1/s)", omega, PAPER["omega_per_s"], 9),
    ("Vol (m^3)", vol, PAPER["vol_m3"], 9),
]
print(f"hbar*c = {hbar_c_mev_fm:.7f} MeV fm")
all_match = True
for name, value, printed, digits in rows:
    match = sig(value, digits) == sig(float(printed), digits)
    all_match = all_match and match
    rel = (value - float(printed)) / float(printed)
    rel_text = f"{rel:+.1e}" if abs(rel) >= 1e-12 else "below 1e-12"   # keeps the output identical across machines
    print(f"{name:12s} recomputed {value:.{digits - 1}e}   paper {printed}   relative difference {rel_text}   "
          f"matches to {digits} significant digits: {'yes' if match else 'NO'}")
print(f"2R^3/Vol     recomputed {ratio:.12f}   120/pi^2 = {120 / math.pi ** 2:.12f}")
print("RESULT: all four printed values reproduce" if all_match else "RESULT: at least one printed value does not reproduce")
