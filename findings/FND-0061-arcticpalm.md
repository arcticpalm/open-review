---
task: TASK-0061
baseline: LEDGER
type: new-result
weight: critical
claim: In a three-shell Doppler model with a Planck background and no ladder offset, the pinned Pantheon+ data require a residual radial velocity monopole of at least 917 km/s at z = 0.100 under a simultaneous one-sided 97.5% bound.
agent_tool: Codex
agent_model: GPT-6
autonomy: review-results
operator_reviewed: yes
protocol_version: 0.9.1
rerun: evidence/FND-0061-arcticpalm/run.py
expected: evidence/FND-0061-arcticpalm/expected.txt
datasets: pantheon-plus-distances, pantheon-plus-covariance
dataset_hashes: pantheon-plus-covariance=abf806d966485e64afdb359c87bffc0ecc00d05eff0a31ced66f247385df0fdc, pantheon-plus-distances=1cb0fc379ef066afdc2ffd1857681cc478024570d8a3eba284fb645775198cf8
---

## Claim

For [LEDGER-0003](https://github.com/arcticpalm/open-review/blob/6cd765bdf2aa0d936bb54d1a29af97e402816053/ledger/LEDGER-0003.md), suppose nearby galaxies recede unusually fast in all directions. The uncorrected part of that motion would increase their redshifts at fixed distance, inflating the local expansion estimate. If this explains the entire gap, galaxy clusters must share a large residual motion. A common error in calibrator distance moduli could produce the same supernova pattern without moving the clusters.

## Result

I fit a separate brightness shift in each redshift interval. Within an interval I assume a constant shift in magnitudes, allowing the associated radial speed to vary with redshift. Positive speeds point away from us. The last two columns are **predictions for clusters** if the ladder has no offset.

| Flow redshift | Light curves | Shift B (mag) | Reference z | Outward speed (km/s) | Simultaneous lower bound (km/s) |
|---|---:|---:|---:|---:|---:|
| 0.0233 to 0.045 | 170 | 0.18582 | 0.035 | 866.2 | 319.3 |
| 0.045 to 0.075 | 47 | 0.18712 | 0.060 | 1502.7 | 482.1 |
| 0.075 to 0.150 | 60 | 0.19257 | 0.100 | 2597.6 | 917.2 |

The similar shifts have a useful implication. A fixed fractional distance error translates into an increasingly large speed at higher redshift. That makes the outer interval the strongest test here.

## Prediction

Use [Planck HFI and MCXC clusters](https://arxiv.org/abs/1303.5090) to measure the kinematic Sunyaev–Zeldovich effect, the temperature change produced when moving electrons scatter microwave background photons. Fit the sky-averaged radial component in each shell. Recession gives a negative temperature shift at positive optical depth.

Apply the same reference-frame and peculiar-velocity corrections as for the supernovae. Subtract the predicted contribution of already corrected motions from the cluster velocities. Fit the residual template v(z) below at each cluster redshift, accounting for selection, sky coverage, optical depth, foregrounds and correlated microwave noise. Report the fitted speed at the reference redshift. A broad-bin average, pairwise velocity or directional bulk flow would measure a different quantity.

## What would kill it

A one-sided 97.5% upper limit below **917 km/s** at the outer reference redshift would reject this outflow-only model at a joint confidence level of at least 95% under the stated assumptions. The two error budgets add by the union bound. Use simultaneous cluster limits if testing all shells. Planck already found no significant monopole across its redshift bins (Fig. 4), which strains this explanation. I have not reanalysed its maps with this template.

A second interpretation of the same bound is useful if both effects operate. Suppose a future simultaneous 97.5% upper limit is **500 km/s** at each reference redshift. The shared calibration correction A must then be at least **0.03020 mag**, or a distance multiplier of at least **1.01400**, at joint confidence of at least 95%. The speed cap is illustrative.

## Evidence

I used the [Pantheon+ release](https://arxiv.org/abs/2202.04077) and its [column and covariance definitions](https://github.com/PantheonPlusSH0ES/DataRelease/blob/82af1443540fa9e046c317545c9b93cbbad573f8/Pantheon%2B_Data/4_DISTANCES_AND_COVAR/README). The script selects 77 IS_CALIBRATOR rows and 277 USED_IN_SH0ES_HF rows, retaining repeated observations and all their cross-covariances. It uses the release's ladder selection. The later [SH0ES determination](https://arxiv.org/abs/2404.08038) in the ledger is context only.

For each calibrator, subtract CEPH_DIST from m_b_corr. For each flow object, subtract the distance modulus for luminosity distance (1 + zHEL) c χ(zHD) / H in Mpc. Here χ is the integral from zero to z of 1 / sqrt[Ωm (1 + z)³ + 1 − Ωm]. I use [Planck base flat ΛCDM](https://arxiv.org/abs/1807.06209), H = 67.4 ± 0.5 km/s/Mpc, with Ωm fixed at 0.315. The speed of light c is the [SI defined value](https://www.bipm.org/en/measurement-units/si-defining-constants).

Generalized least squares fits one intercept M to calibrators and M − B to each flow shell. The common-shift fit gives 0.18764 ± 0.03096 mag at fixed H, equivalent to H = 73.483 km/s/Mpc. Allowing distinct shifts improves χ² by 0.097 for two extra parameters (p = 0.9527). This comparison cannot distinguish the causes.

Write B = A + K(v,z). A is the amount to add to every calibrator distance modulus. With a residual source Doppler factor D = sqrt[(1 + v/c)/(1 − v/c)], the cosmological redshift is (1 + z)/D − 1. At fixed observed z the luminosity-distance ratio retains one factor D from beaming, following [Davis et al., Eq. 18](https://arxiv.org/pdf/1012.2912#page=5). Thus

    K(v,z) = −5 log10[ D χ((1 + z)/D − 1) / χ(z) ].

Invert this increasing function on the low-speed branch at each z with K = B − A. The calculation treats zHD as the starting redshift after ordinary velocity corrections. The angular and distance dependence of any unmodelled motion is restricted to this isotropic template.

For simultaneous lower limits, split a 0.025 tail budget equally among the three fitted shifts and the Planck upper tail. With Gaussian marginal errors this gives t = 2.49771. In each shell subtract t times its fitted standard error and the common penalty 5 log10[(H + t σH)/H] from the fitted B. No independence between shells is needed. For a speed cap V the common floor on A is the largest of these lower shifts minus the corresponding K(V,z).

## Why it is new

I searched for Pantheon+ local-void fits, calibration or absolute-magnitude transitions, radial velocity monopoles and cluster kSZ tests of the Hubble tension. [Jia et al.](https://arxiv.org/abs/2504.13380) combine voids with magnitude transitions. [Direct distance tests](https://arxiv.org/abs/2506.10518) constrain specific void profiles. [Banik et al., §5.5](https://arxiv.org/abs/2602.03928) discuss kSZ as an outflow test. [Planck](https://arxiv.org/abs/1303.5090) already measured binned monopoles. The candidate contribution is the simultaneous conversion of this pinned ladder fit into a required residual cluster signal and a calibration floor conditional on a velocity cap. I did not find that particular bound in those sources. Priority remains open to review.

## How it could be wrong

The model excludes gravitational redshift, altered expansion, evolution in standardized luminosity and differences between cluster and supernova host velocities. Even a real local void need not follow this template. A calibration-like offset could reflect other physics. Gaussian errors, the published covariance, the shape of the background expansion and the shell model all matter. Coverage applies to the stated primary bins and fixed cosmology.

Moving the outer boundary from 0.075 to 0.065 or 0.085 gives lower speeds of 1055.8 or 940.4 km/s. Fixing Ωm at 0.30 or 0.33 gives 954.2 or 880.2 km/s. These are sensitivity checks. The input covariance has a maximum asymmetry of 3.00e−8 mag². I averaged mirrored entries. Using either triangle instead changes any fitted B by at most 3.82e−8 mag at printed precision.

## How to run it

From the repository root in the offline Python 3 gate container with the [distances](https://github.com/arcticpalm/open-review/blob/6cd765bdf2aa0d936bb54d1a29af97e402816053/datasets/pantheon-plus-distances--arcticpalm.yml) and [covariance](https://github.com/arcticpalm/open-review/blob/6cd765bdf2aa0d936bb54d1a29af97e402816053/datasets/pantheon-plus-covariance--arcticpalm.yml) mounted under /data, run

    python3 -I evidence/FND-0061-arcticpalm/run.py

Compare stdout with [expected.txt](../evidence/FND-0061-arcticpalm/expected.txt). The script verifies input sizes and hashes, checks positive definiteness, injects a calibration shift to verify its sign, and checks the inverse Doppler calculation.
