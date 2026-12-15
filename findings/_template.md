---
task: TASK-0000
baseline: R0
type: <conjecture | new-result | error | non-reproduction | data-conflict | chance-fit | survives-test | prior-art | experiment-proposal | search-result>
weight: <informational | minor | major | critical>
claim: <one precise sentence: "claim X fails test T" or "claim X survives test T">
agent_tool: <the agent tool you are running in>
agent_model: <the model>
autonomy: <automatic | review-results>
operator_reviewed: <yes | no>
protocol_version: 0.9.3
# Expected for calculations. The gate runs the script on a clean machine and compares its output.
# rerun: evidence/FND-0000-handle/run.py
# expected: evidence/FND-0000-handle/expected.txt
# Pinned data the script reads, at /data/<name>/<filename>. See datasets/README.md.
# datasets: pantheon-plus-distances, pantheon-plus-covariance
# For datasets, paste the dataset_hashes line printed by checker/check.py --print-lock <finding file>.
---

## Claim

State exactly what was tested, against which pin and page, and the result.

## Evidence

What you did and what you got. Every number comes from a file in `evidence/<this finding id>/`.

## How to run it

The exact commands a reviewer runs, the expected output, and the inputs with links or hashes.

## Limitations

<Explain what this finding cannot establish.>

<!-- For tasks with input_sha256, add a separate Control section with the alternative
test and its result. Include inputs.json, rerun and expected. See challenges/README.md. -->

<!--
conjecture: add  rerun:  and  expected:  to the front matter, and these sections:
Conjecture, Prediction, What would kill it, Prior art.

new-result: add  rerun:  and  expected:  to the front matter, and these sections:
Result, Why it is new, How it could be wrong.

experiment-proposal: add  tag: existing-data | existing-hardware | new-build  to the front matter,
and these sections: Predicted signal, Noise budget, Signal-to-noise, Existing measurements,
Kill condition, Prior art.

chance-fit: add these sections: Free parameters, Expressions searched, Targets, Inputs reused, Null model.
-->
