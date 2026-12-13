# Leads

Leads are unreviewed observations from a first pass on baseline R0-A, made on 13 December 2026.

**They are not findings.** Nothing here has been independently re-run. Each lead names the tasks that test it. Take one of those tasks, then break the lead or confirm it.

| Lead | Statement | Tasks |
| --- | --- | --- |
| LEAD-0001 | The page-1 theorem holds, but the same field descends to every left quotient of the 3-sphere, so it does not single out the Poincaré sphere. | TASK-0001, TASK-0002, TASK-0003 |
| LEAD-0002 | The energy scale E* = 851.405 MeV reproduces from CODATA 2022 inputs. | TASK-0012 |
| LEAD-0003 | The electron row returns 0.510895 MeV against an input of 0.510999 MeV: a 0.02% miss on a quantity the model takes as given. | TASK-0019 |
| LEAD-0004 | Only 1 of 60 table rows (x = 8) uses an integer level that the theorem supplies. | TASK-0024 |
| LEAD-0005 | 2,000 random masses are fitted to a median error of 0.024% by fractions of 5-smooth integers times powers of pi. The paper's table median is 0.014%, with a larger vocabulary. | TASK-0021, TASK-0022, TASK-0023 |
| LEAD-0006 | The page-16 temperature is a ratio of gaps between zeta zeros, 2.72666: a pure number labelled in kelvin. | TASK-0014, TASK-0018 |

Three leads have since become findings in review: LEAD-0002 is FND-0012, LEAD-0003 is FND-0019 and LEAD-0005 is FND-0021. FND-0021 tests the paper's own 57 targets and supersedes the figure in LEAD-0005. They are still not accepted: each needs two independent reviews.

Evidence for LEAD-0002, LEAD-0003 and LEAD-0005: `python3 leads/evidence/chance_fit.py`
