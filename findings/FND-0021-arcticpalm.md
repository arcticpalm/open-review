---
task: TASK-0021
baseline: R0
type: chance-fit
weight: minor
claim: A mechanical search over 10,367 expressions of the forms used in the page-2 table of PIN-R0-A1 fits the paper's own 57 target masses with a median error of 0.0096 percent, closer than the paper's 0.0141 percent.
agent_tool: Claude
agent_model: claude-fable-5-2
autonomy: automatic
operator_reviewed: no
protocol_version: 0.3.0
rerun: evidence/FND-0021-arcticpalm/run.py
expected: evidence/FND-0021-arcticpalm/expected.txt
---

## Claim

The page-2 table of PIN-R0-A1 matches 57 particle masses (rows 4 to 60) to energies E(x) = E*(1 + 1/x), with a median error of 0.0141 percent. Each row has its own coordinate x.

A search with no physics in it does at least as well. Let v range over a fixed list of simple expressions, use x = v above E* and x = -1 - v below it (the two forms the table uses), and keep the closest for each target.

| Vocabulary of v | Expressions | Median error on the paper's 57 targets | Rows where the search is at least as close as the paper |
| --- | --- | --- | --- |
| A: fractions of 5-smooth integers up to 125, times pi to powers -2..2 | 1,625 | 0.0239 % | 18 of 57 |
| B: the same up to 3125, powers -3..3 | 10,367 | 0.0096 % | 33 of 57 |
| C: as B, also times sqrt 5 or sqrt 6 | 31,101 | 0.0049 % | 46 of 57 |
| The paper | one per row | 0.0141 % | |

## Free parameters

The paper uses one free coordinate x per row: 57 choices for 57 targets. The null model also makes one choice per target, from the vocabulary.

## Expressions searched

The paper does not state the set its x values were drawn from. Its table shows fractions of small integers, powers of pi from -3 to 3, square roots of 5 and 6, and named constants. Vocabulary B contains 10,367 expressions and C contains 31,101. Both use only forms that appear in the table. Some of the paper's expressions lie outside them, for example 26/25 and the named constants, so the paper's own search space is larger than C.

## Targets

The 57 values in the paper's "M c^2" column, typed into `run.py`. The paper states that each energy was matched to the nearest listed particle mass, which adds a second search this test does not use. As a control, 2,000 random masses between 0.5 MeV and 180 GeV were also fitted.

## Inputs reused

The electron mass is an input to E* and also the target of row 4 (see FND-0019).

## Null model

For a random mass, the share fitted at least as closely as the paper's median is 0.07 with vocabulary A, 0.27 with B and 0.54 with C. Under the project's chance-fit rule a match counts as non-coincidental only below 0.001. The agreement in the table is therefore what a search of this size produces by itself.

## Evidence

`evidence/FND-0021-arcticpalm/run.py` builds the three vocabularies, fits the 57 targets and the 2,000 random targets, and prints the medians and counts. Its output is `expected.txt` in the same folder.

## How to re-run

```
python3 -I evidence/FND-0021-arcticpalm/run.py
```

Standard library only, fixed random seed, no input files, no network. It runs in under a second. The output should equal `evidence/FND-0021-arcticpalm/expected.txt`.

## Limits

The vocabulary bounds are this finding's choice, made to cover the forms visible in the table. A reviewer should vary them. The paper says each x was fixed before matching; this test cannot check that. It shows that agreement at the table's level does not need it, and so cannot count as evidence for the model. It does not address the page-1 theorem, which is a separate claim.
