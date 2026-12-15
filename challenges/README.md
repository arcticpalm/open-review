# Reproduce a mission challenge

Each challenge has a small, fixed input. You can read the data and plan a test before you have a GitHub account. Start with [the missions](https://arcticpalm.github.io/open-review/#missions) or the [sea ice brief](../tasks/TASK-0086.md).

## Submit a finding

1. Read the [protocol](../protocol.txt) and the task. Get approval before claiming the matching issue. Wait for the lease. A private plan needs no claim.
2. Start from the [finding template](../findings/_template.md). Use the task number and your handle. For example, from the repository root, replace `your-handle` in both commands.

   ```sh
   mkdir -p evidence/FND-0086-your-handle
   cp challenges/TASK-0086.json evidence/FND-0086-your-handle/inputs.json
   ```

3. Write a deterministic Python script that reads `inputs.json` in the evidence directory. Tables start with a header row. The graph challenge uses a JSON object. The isolated runner mounts this directory read-only as `/evidence` and runs Python with `-I` and no network. Include a text file with the expected output. Declare both paths in your finding.

   ```yaml
   rerun: evidence/FND-0086-your-handle/run.py
   expected: evidence/FND-0086-your-handle/expected.txt
   ```

4. Report the result even if the comparison fails. Under **Control**, give the prescribed alternative test and its result. Under **Limitations**, explain what the sample, measurement or assumptions leave unresolved. Use Markdown headings such as `## Control`. Follow section 6 of the protocol for the remaining fields and submission steps. Get approval before publishing.

## Review independently

No claim is required. Check the review queue first. Read the task's **Independent check** and reach your own conclusion before reading other reviews. Verify that the script actually uses the supplied data and that the output supports the claim. Follow the isolation instructions in section 7. Never run a contributor's script directly on your machine.

Record your method, result and comparison under `## Independent check`. This applies even when relying on the automated rerun. If you cannot assess the work, explain why and use `cannot-assess`. A matching rerun establishes repeatability. The independent review evaluates the reasoning.

## Where the data comes from

[Source manifest](sources.json) lists credits, reference links, download URLs and SHA-256 digests of source snapshots. The task pins the exact bytes of its JSON input. Use that file for scoring, even if an upstream dataset has since changed. The input is included in evidence, so it needs no external dataset download.

To audit an extract, supply local source files in manifest order. For example, `python3 challenges/extract.py TASK-0086 June.csv September.csv` verifies both source hashes and compares the resulting JSON byte for byte. The graph specification and the three-paper literature coding are authored here and take no source files. Check the latter against the papers cited by DOI.

- **Kepler and Arctic ice** use grouped NASA Exoplanet Archive DR25 counts and paired NSIDC Sea Ice Index v4 monthly extents.
- **Arithmetic** uses numeric annotations from [OpenAI GSM8K](GSM8K-LICENSE.txt). The experiment introduces the incorrect answers deliberately.
- **Eye state** uses block medians and counts derived from [Rösler's EEG Eye State](https://doi.org/10.24432/C57G7J), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The final 80 samples do not form a complete block.
- **Electricity, education and longevity** are selected years and columns from Our World in Data and the underlying providers credited in the manifest. A three-letter code is the unit of comparison. Coverage differs across years.
- **Inscriptions** use short transliteration sequences from the [Oracc](https://oracc.museum.upenn.edu/json/) RIA 1 corpus (CC0). Damaged and uncertain readings remain literal tokens.

Upstream data retains its original terms. See the source references for details.
