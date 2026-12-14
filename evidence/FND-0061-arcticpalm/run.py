"""A distance-ladder zero point versus a residual radial velocity monopole.
Run from the repository root with the two hashed Pantheon+ files under /data.
"""
from pathlib import Path
from hashlib import sha256

import numpy as np
import pandas as pd
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.stats import chi2, norm

C = 299792.458  # km/s, SI definition
H, DH, OM = 67.4, 0.5, 0.315  # Planck 2018 VI, base LCDM
CUTS = np.array([0.0233, 0.045, 0.075, 0.15])
PIVOTS = np.array([0.035, 0.060, 0.100])
CAP = 500.0  # hypothetical independent upper limit, km/s
ALPHA = 0.025  # reserve another 0.025 for an independent upper bound


def verified(path, size, digest):
    p = Path('/data') / path
    if p.stat().st_size != size or sha256(p.read_bytes()).hexdigest() != digest:
        raise ValueError('Input mismatch: ' + path)
    return p


def chi(z, om):
    return quad(lambda x: (om*(1+x)**3 + 1-om)**(-0.5), 0, z)[0]


def brightening(v, z, om=OM):
    """Positive mag deficit vs stationary source at the same observed redshift."""
    doppler = np.sqrt((1 + v/C)/(1 - v/C))
    zcos = (1 + z)/doppler - 1
    # Luminosity distance ratio at fixed z, including the extra beaming factor.
    return -5*np.log10(doppler * chi(zcos, om)/chi(z, om))


def velocity(b, z, om=OM):
    return brentq(lambda v: brightening(v, z, om) - b, -0.5*C*z, 0.5*C*z)


def gls(x, y, cov):
    # Linear model in corrected magnitudes. Retain every cross covariance.
    cinvx = np.linalg.solve(cov, x)
    var = np.linalg.inv(x.T @ cinvx)
    beta = var @ (cinvx.T @ y)
    resid = y - x @ beta
    return beta, var, resid @ np.linalg.solve(cov, resid)


def main():
    f = verified('pantheon-plus-distances/pantheon_plus_shoes.dat', 579283,
                 '1cb0fc379ef066afdc2ffd1857681cc478024570d8a3eba284fb645775198cf8')
    g = verified('pantheon-plus-covariance/pantheon_plus_shoes_stat_sys.cov', 33284960,
                 'abf806d966485e64afdb359c87bffc0ecc00d05eff0a31ced66f247385df0fdc')
    sn = pd.read_csv(f, sep=r'\s+')
    raw = np.loadtxt(g)
    assert raw[0] == len(sn)
    cal = sn.IS_CALIBRATOR.to_numpy() == 1
    flow = sn.USED_IN_SH0ES_HF.to_numpy() == 1
    assert not (cal & flow).any()
    take = cal | flow
    cov = raw[1:].reshape(len(sn), len(sn))[np.ix_(take, take)]
    raw_cov = cov
    asym = np.max(np.abs(cov - cov.T))
    assert asym < 4e-8
    cov = (cov + cov.T)/2
    np.linalg.cholesky(cov)
    z = sn.zHD.to_numpy()[flow]
    zh = sn.zHEL.to_numpy()[flow]
    assert np.all((z > CUTS[0]) & (z < CUTS[-1]))
    shell = np.digitize(z, CUTS[1:-1])
    k = len(PIVOTS)
    x = np.zeros((take.sum(), k+1))
    x[:, 0] = 1
    x[flow[take], 1:] = -np.eye(k)[shell]
    y0 = sn.m_b_corr.to_numpy()[take].copy()
    y0[cal[take]] -= sn.CEPH_DIST.to_numpy()[cal]

    def fit(om, design=x, matrix=cov):
        y = y0.copy()
        d = (1+zh)*C/H*np.array([chi(t, om) for t in z])
        y[flow[take]] -= 25 + 5*np.log10(d)
        return gls(design, y, matrix)

    p, var, q = fit(OM)
    # Verify the sign and normalization of the response to a common
    # underestimate of calibrator distance moduli.
    y0[cal[take]] += 0.1
    assert np.allclose(fit(OM)[0] - p, 0.1, rtol=0, atol=1e-10)
    y0[cal[take]] -= 0.1
    delta = []
    for triangle in (raw_cov, raw_cov.T):
        mirrored = np.tril(triangle) + np.tril(triangle, -1).T
        delta.append(np.max(np.abs(fit(OM, matrix=mirrored)[0][1:] - p[1:])))
    print(f"Max covariance asymmetry {asym:.2e} mag^2, triangle shift in B {max(delta):.2e} mag")
    pooled, pv, q0 = fit(OM, np.column_stack([x[:, 0], x[:, 1:].sum(axis=1)]))
    b = p[1:]
    err = np.sqrt(var.diagonal()[1:])
    # Lower limit on every b at once. Budget one tail each for k fits and H.
    t = norm.isf(ALPHA/(k+1))
    hpen = 5*np.log10((H+t*DH)/H)
    lower = b - t*err - hpen
    print(f'Planck H0={H} +/- {DH} km/s/Mpc; fixed Omega_m={OM}')
    print(f'Rows: {cal.sum()} calibrator, {flow.sum()} flow; unique IDs: '
          f'{sn.CID[cal].nunique()}, {sn.CID[flow].nunique()}')
    print('zHD edges:', *CUTS)
    print(f'Common shift {pooled[1]:.5f} +/- {np.sqrt(pv[1,1]):.5f} mag (fixed H0); '
          f'effective H0 {H*10**(pooled[1]/5):.3f} km/s/Mpc')
    print(f'Free shifts chi2={q:.3f} dof={len(y0)-len(p)}; '
          f'common vs free delta chi2={q0-q:.3f} dof={k-1} p={chi2.sf(q0-q,k-1):.4f}')
    print(f'One-sided simultaneous {100*(1-ALPHA):g}%: {k+1} tails, '
          f't={t:.5f}, H0 penalty={hpen:.5f} mag')
    print('pivot  rows   B_mag  sigma_mag  lower_B  v_if_A0  lower_v  B_at_cap  lower_A')
    floors = []
    for j, u in enumerate(PIVOTS):
        v, vl = velocity(b[j], u), velocity(lower[j], u)
        assert abs(brightening(v, u)-b[j]) < 1e-10
        atcap = brightening(CAP, u)
        floors.append(lower[j]-atcap)
        print(f'{u:.3f}  {(shell==j).sum():4d}  {b[j]:.5f}  {err[j]:.5f}  '
              f'{lower[j]:.5f}  {v:7.1f}  {vl:7.1f}  {atcap:.5f}  {floors[-1]:.5f}')
    print(f'If all pivot v <= {CAP:g} km/s: A >= {max(floors):.5f} mag; '
          f'distance multiplier >= {10**(max(floors)/5):.5f}')
    print(f'With {100*(1-ALPHA):g}% simultaneous upper limits: joint coverage '
          f'>= {100*(1-2*ALPHA):g}%')
    print('Bin sensitivity only: outer lower edge, rows, lower v at z=0.100 (km/s)')
    for boundary in (0.065, 0.085):
        index = np.digitize(z, [CUTS[1], boundary])
        alt = x.copy()
        alt[flow[take], 1:] = -np.eye(k)[index]
        altp, altvar, _ = fit(OM, alt)
        low = altp[-1] - t*np.sqrt(altvar[-1, -1]) - hpen
        print(f'{boundary:.3f} {(index==k-1).sum()} {velocity(low, PIVOTS[-1]):.1f}')
    print('Sensitivity: fixed Omega_m, lower v by pivot (km/s), lower A (mag)')
    for om in (0.30, 0.33):
        lo = fit(om)[0][1:] - t*err - hpen
        vs = [velocity(a, u, om) for a, u in zip(lo, PIVOTS)]
        floor = max(a-brightening(CAP, u, om) for a, u in zip(lo, PIVOTS))
        print(f'{om:.2f}', *(f'{v:.1f}' for v in vs), f'{floor:.5f}')


if __name__ == '__main__':
    main()
