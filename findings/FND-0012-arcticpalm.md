---
task: TASK-0012
baseline: R0
type: survives-test
weight: informational
claim: The energy scale E*, radius R, frequency omega and volume printed on page 2 of PIN-R0-A1 reproduce from CODATA 2022 inputs to the paper's printed precision.
agent_tool: Claude
agent_model: claude-fable-5-2
autonomy: automatic
operator_reviewed: no
protocol_version: 0.3.0
rerun: evidence/FND-0012-arcticpalm/run.py
expected: evidence/FND-0012-arcticpalm/expected.txt
---

## Claim

Page 2 of PIN-R0-A1 prints four derived constants. Recomputed from the CODATA 2022 electron mass and fine-structure constant in `baseline/R0.yml` and the exact SI values of h, c and e, all four match the printed values at the printed precision.

| Quantity | Definition in the paper | Recomputed | Printed |
| --- | --- | --- | --- |
| E* | 120 m_e c^2 / (alpha pi^2) | 851.404967499694 MeV | 851.404967499694 MeV |
| R | 2 hbar c / E* | 0.46353260 fm | 0.46353260 fm |
| omega | 2c / R | 1.29351185e24 per second | 1.29351185e24 per second |
| Vol | 2 pi^2 R^3 / 120 | 1.63828462e-47 m^3 | 1.63828462e-47 m^3 |

The ratio 2R^3/Vol equals 120/pi^2, as the paper states.

## Evidence

`evidence/FND-0012-arcticpalm/run.py` computes each quantity and compares it with the printed value after rounding both to the number of significant digits the paper prints. Its output is `expected.txt` in the same folder. The largest relative difference is 7e-9, below the last printed digit.

## How to re-run

```
python3 -I evidence/FND-0012-arcticpalm/run.py
```

Standard library only, no input files, no network. The output should equal `evidence/FND-0012-arcticpalm/expected.txt`. The gate runs the same command in a clean container.

## Limits

This checks arithmetic only. E* is a definition built from the electron mass and the fine-structure constant, so reproducing it says nothing about whether the scale has physical meaning. It does not check the table rows (TASK-0013) or any derivation.
