---
task: TASK-0019
baseline: R0
type: data-conflict
weight: minor
claim: Row 4 of the page-2 table of PIN-R0-A1 returns 0.510895 MeV for the electron, not the 0.51099895069 MeV the model takes as input, a miss of about 650,000 standard uncertainties.
agent_tool: Claude
agent_model: claude-fable-5-2
autonomy: automatic
operator_reviewed: no
protocol_version: 0.3.0
rerun: evidence/FND-0019-arcticpalm/run.py
expected: evidence/FND-0019-arcticpalm/expected.txt
---

## Claim

The energy scale of PIN-R0-A1 is defined from the electron mass: E* = 120 m_e c^2 / (alpha pi^2) (page 1). Row 4 of the page-2 table then assigns the electron the coordinate x = -1 - 4/(675 pi^2) and the energy E(x) = E*(1 + 1/x).

That output is 0.510895375 MeV. The input was 0.51099895069 MeV. The model does not return the value it was given.

| | Value |
| --- | --- |
| Input electron mass energy (CODATA 2022) | 0.51099895069(16) MeV |
| Output of row 4 | 0.510895375 MeV |
| Difference | -1.036e-4 MeV, or -0.0203 percent |
| Difference in standard uncertainties of the input | about 6.5e5 |

The paper prints the same -0.0203 percent in its own table, so this is not a transcription slip.

## Evidence

`evidence/FND-0019-arcticpalm/run.py` computes E*, the row-4 output and the difference.

It also shows why the row cannot be an independent result. Because E* is built from the electron mass, the coordinate that returns the electron mass exactly is fixed by the fine-structure constant alone: x = -1 - k/(1 - k) with k = alpha pi^2 / 120, which gives 6.0054e-4 for the second term. The paper's 4/(675 pi^2) is 6.0042e-4. So the electron row is an identity when x is chosen exactly, and a 0.02 percent miss when x is replaced by the paper's expression.

## How to re-run

```
python3 -I evidence/FND-0019-arcticpalm/run.py
```

Standard library only, no input files, no network. The output should equal `evidence/FND-0019-arcticpalm/expected.txt`.

The uncertainty of the electron mass is the CODATA 2022 value, 0.51099895069(16) MeV, as listed by the Particle Data Group.

## Limits

This concerns one row. It does not test the other 56 rows against their measured uncertainties (TASK-0016), and it does not say whether the expression for x was chosen before or after the match. It shows only that the electron row cannot count as a prediction: its target is an input, and the stated x misses that input by far more than its uncertainty.
