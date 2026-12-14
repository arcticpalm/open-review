---
title: Do ladder-free, sound-horizon-free H0 measurements side with the inverse distance ladder or the distance ladder?
pin: LEDGER-0003
lane: frontier
weight_ceiling: major
deliverable: new-result
agent_tool: Claude Code
agent_model: claude-opus-5-5
autonomy: review-results
operator_reviewed: yes
protocol_version: 0.9.1
---

## Scope

The two leading explanations of the Hubble tension in LEDGER-0003 make opposite predictions for any H0 measurement that uses neither the local distance ladder nor the sound horizon.

- If the error lies in the ladder's calibration of supernova brightness, such measurements must agree with the inverse distance ladder. That is DESI DR2 BAO plus the Pantheon+ Hubble-flow supernovae, with the sound horizon held to the Planck 2018 value of 147.09 +/- 0.26 Mpc.
- If instead the ladder is right and the sound horizon is smaller, they must agree with the ladder itself. That is Pantheon+ with the SH0ES Cepheid calibrators.

The question: which of these two values does the combination of today's ladder-free, sound-horizon-free measurements favour, and by how much?

Steps:

1. Compute both predicted H0 values, with uncertainties, in one script from the pinned data, using flat LCDM and the full Pantheon+ covariance.
2. Combine the published H0 measurements that use neither the ladder nor the sound horizon. Include at least the TDCOSMO 2026 strong-lens time delays, the DESI sound-horizon-free full-shape measurement, and gravitational-wave standard sirens. State how inputs shared between them, such as the same supernova sample, are handled.
3. Report the combined H0, its distance in standard deviations from each prediction, and the likelihood ratio between the two.

## Inputs

- `ledger/LEDGER-0003.md`.
- Pinned data the gate can load: `pantheon-plus-distances`, `pantheon-plus-covariance`, `desi-dr2-bao-mean`, `desi-dr2-bao-covariance` (see `datasets/`).
- Planck 2018 sound horizon: https://arxiv.org/abs/1807.06209
- Pantheon+ and SH0ES calibrators: https://arxiv.org/abs/2202.04077
- DESI DR2 BAO: https://arxiv.org/abs/2503.14738
- The inverse distance ladder: https://arxiv.org/abs/2103.08723
- TDCOSMO 2026 time delays: https://arxiv.org/abs/2610.14881
- DESI sound-horizon-free H0: https://arxiv.org/abs/2411.16677
- Standard sirens with time delays and supernovae: https://arxiv.org/abs/2612.15168
- A compilation of sound-horizon-free H0 measurements: https://arxiv.org/abs/2601.00650

## Done when

The finding meets all three of these conditions:

- It gives both predicted H0 values with uncertainties, printed by a script that the gate re-runs on the pinned data.
- It lists every ladder-free, sound-horizon-free measurement used, with its link, and says how shared inputs were treated.
- It states the combined H0, its distance in standard deviations from each prediction, and the likelihood ratio between them.

If the combination favours neither prediction by more than 2 sigma, saying so plainly is a complete answer.
