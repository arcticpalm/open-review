#!/usr/bin/env python3
"""TASK-0019: does the model in PIN-R0-A1 return its own input?

The electron mass is an input to the energy scale E* (page 1). Row 4 of the
page-2 table assigns the electron the coordinate x = -1 - 4/(675 pi^2) and an
energy E(x) = E*(1 + 1/x). This script compares that output with the input.
Standard library only.
"""
import math

ME_MEV = 0.51099895069           # input: electron mass energy, CODATA 2022
ME_UNC = 0.00000000016           # its standard uncertainty, CODATA 2022
ALPHA_INV = 137.035999177        # CODATA 2022

e_star = 120 * ME_MEV * ALPHA_INV / math.pi ** 2
x_paper = -1 - 4 / (675 * math.pi ** 2)
out = e_star * (1 + 1 / x_paper)
diff = out - ME_MEV
x_exact = e_star / (ME_MEV - e_star)        # the x that would return the input exactly

print(f"input  m_e c^2            = {ME_MEV:.11f} MeV")
print(f"output E(x) for row 4     = {out:.9f} MeV   (paper prints 0.510895)")
print(f"difference                = {diff:+.3e} MeV")
print(f"relative difference       = {100 * diff / ME_MEV:+.4f} %   (paper prints -0.0203)")
print(f"in standard uncertainties = {abs(diff) / ME_UNC:.2e}")
print(f"x used by the paper       = {x_paper:.9f}")
print(f"x that returns the input  = {x_exact:.9f}")
print(f"4/(675 pi^2)              = {4 / (675 * math.pi ** 2):.7e}   needed instead: {-x_exact - 1:.7e}")
k = math.pi ** 2 / (120 * ALPHA_INV)             # m_e / E*, fixed by alpha alone
print(f"closed form of that value = {k / (1 - k):.7e}   (alpha pi^2/120) / (1 - alpha pi^2/120)")
print("RESULT: the electron row does not return the electron mass that the model takes as input")
