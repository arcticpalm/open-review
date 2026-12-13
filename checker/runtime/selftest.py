"""Proves the whole path works: pinned data in, real numbers out, no network.

It runs in the same container as a finding's script. It fits one number from raw
public data, the matter density of a flat universe from the Pantheon+ supernovae
with their full covariance, and reads two more sources.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid
from scipy.optimize import minimize_scalar

DATA = sys.argv[1] if len(sys.argv) > 1 else "/data"

sn = pd.read_csv(os.path.join(DATA, "pantheon-plus-distances", "pantheon_plus_shoes.dat"), sep=r"\s+")
raw = np.loadtxt(os.path.join(DATA, "pantheon-plus-covariance", "pantheon_plus_shoes_stat_sys.cov"))
n = int(raw[0])
cov = raw[1:].reshape(n, n)
print(f"supernova light curves        {len(sn)}")
print(f"covariance                    {n} x {n}")

# Hubble-flow supernovae only: no Cepheid calibrators, redshift above 0.01.
use = ((sn["zHD"] > 0.01) & (sn["IS_CALIBRATOR"] == 0)).to_numpy()
z, zhel, m = sn["zHD"].to_numpy()[use], sn["zHEL"].to_numpy()[use], sn["m_b_corr"].to_numpy()[use]
inv = np.linalg.inv(cov[np.ix_(use, use)])
ones = np.ones(use.sum())
print(f"used in the fit               {use.sum()}")

grid = np.linspace(0.0, z.max() * 1.001, 20001)


def chi2(om):
    # flat universe, matter plus a cosmological constant; the absolute brightness is marginalised
    dc = cumulative_trapezoid(1.0 / np.sqrt(om * (1 + grid) ** 3 + 1 - om), grid, initial=0.0)
    mu = 5 * np.log10((1 + zhel) * np.interp(z, grid, dc))
    d = m - mu
    return d @ inv @ d - (ones @ inv @ d) ** 2 / (ones @ inv @ ones)


fit = minimize_scalar(chi2, bounds=(0.05, 0.95), method="bounded", options={"xatol": 1e-7})
best = fit.x
lo = minimize_scalar(lambda om: (chi2(om) - fit.fun - 1) ** 2, bounds=(0.05, best), method="bounded", options={"xatol": 1e-7}).x
hi = minimize_scalar(lambda om: (chi2(om) - fit.fun - 1) ** 2, bounds=(best, 0.95), method="bounded", options={"xatol": 1e-7}).x
print(f"matter density, best fit      {best:.3f}")
print(f"one-sigma range               {lo:.3f} to {hi:.3f}")
print(f"chi-squared                   {fit.fun:.1f}")

bao = np.loadtxt(os.path.join(DATA, "desi-dr2-bao-mean", "desi_dr2_bao_mean.txt"), usecols=(0, 1))
bcov = np.loadtxt(os.path.join(DATA, "desi-dr2-bao-covariance", "desi_dr2_bao_cov.txt"))
print(f"DESI DR2 BAO points           {len(bao)}, covariance {bcov.shape[0]} x {bcov.shape[1]}")

import warnings

warnings.simplefilter("ignore")
import pdg

api = pdg.connect()
print(f"neutron lifetime, PDG         {api.get_particle_by_name('n').lifetime:.1f} s")
print(f"W boson mass, PDG             {api.get_particle_by_name('W+').mass:.4f} GeV")
