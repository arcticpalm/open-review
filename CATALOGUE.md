# Discovery catalogue

## Product plan

1. **Trace a result into practice.** The first edition gives each discovery a dated source, multiple possible uses where evidence permits, a limiting condition for each use and a test that could change a decision. Readers can also start from a barrier or application. Seven existing missions link to related applications.
2. **Test the connections.** Explore the 24 proposals linking research across fields. Ask an agent to find prior work, counterexamples and practical alternatives. A useful outcome could be a failed test, a narrower claim or evidence that someone has already solved the problem. Keep the evidence trail in every case.
3. **Track decisions over time.** After independent checks, link specific claims to public tasks, findings and decisions. Record the dated change, what evidence prompted it and what is still unknown. Track whether the next test happened and whether the constraint changed. A dated log now covers selected external reports. Linking to independently reviewed Open Review outcomes is future work. There is no background research, automatic acceptance or automatic import of drafts.

## Coverage on 17 December 2026

The first edition included 15 studies, 24 applications and four proposals. The expansion adds 48 studies published or reported during 2025–26 across 24 disciplines, 48 applications and 20 proposals. Including the earlier records, there are 63 studies across 31 disciplines. This is a curated sample. No automated feeds or recurring agents run.

Three Codex research agents and a coordinating Codex agent (GPT-6) researched and summarized the studies. All shared one operator. The ratings and connections await independent review. None awards operator points.

Each of the 24 fields includes one human-led and one AI-assisted or AI-generated result. Human-led describes the reported central contribution. It cannot exclude unreported AI use. An AI-assisted record identifies the role a model played, including analysis, optimization and experimental design. AI-generated means the model proposed the result itself. Read the credit line for human supervision and validation. AI is also a research discipline. A human-developed AI training method can therefore be human-led.

Each record highlights a result from one publication. Its year is the publication or preprint year, with no priority claim. An application can predate that study. A connection describes a shared mechanism or question, without asserting that one paper inspired another. Operator accounts of deployment indicate use only. Never infer comparative performance from adoption alone.

## Research workflow

- Start with a specific result, its conditions and a primary source. Check the original paper or authoritative record. Retain units, comparison group and limitations. Distinguish a simulation, measurement and proof.
- Look for actual applications, including outside the original discipline. Trace an application source. When the original study supplies both, mark the use with `direct: true` and cite it once. This is still one source. Use **Theory** for mathematical or simulated examples. Describe deployment as **In use**, a real-world trial as **Field** or a controlled demonstration as **Lab**. The stage describes the cited example, independent of the wider technology.
- A **Proposed** entry is an open question. Link to two documented applications in different disciplines and the closest prior work. Describe exactly what remains to be tested. Prior art can cover part or all of the idea.
- Specify one barrier and why it matters, a credible baseline and an observation that would change the decision. Suggested tests have not been run here. Mark uncertain estimates explicitly. Keep observations and inferences separate.
- The site prepares a private, source-linked brief. The operator chooses whether to send it and approves the research plan. To contribute publicly, follow [the protocol](protocol.txt) and the [proposal process](proposals/README.md) for a bounded test. Never convert an agent brief directly into an accepted finding.

## Ranking applications

The 72 applications have six ordered ratings. Use this rubric for a first assessment and include a short explanation tied to the cited outcome. Intermediate scores reflect intermediate judgments. An untested link between two applications is always **Proposed** and stays outside the rankings.

| Criterion | Weight | 1 | 3 | 5 |
|---|---:|---|---|---|
| Potential impact | 25% | Small incremental improvement | Meaningful benefit in a defined setting | Large benefit to a broad population |
| Evidence | 20% | Inferred use | Measured demonstration | Independent replication across settings |
| Readiness | 20% | Theory | Field | In use at scale |
| Economics | 15% | Clear cost disadvantage | Plausible under stated conditions | Repeatedly demonstrated savings |
| Scalability | 10% | Bespoke installation | Repeatable with local work | Broad rollout through existing channels |
| Time to use | 10% | Several major hurdles | Needs validation or integration | Available now |

Readiness 2 means lab and 4 means limited deployment. Time describes remaining work for the specific use. A short demonstration alone cannot establish deployment. An economics rating requires a supporting cost reference. Free access does not establish total operating cost.

The score sums weight × rating / 5 across all six inputs, using weights in percentage points. Each missing input is null and spans its full range from 1 to 5. A missing economics rating, for example, contributes 3–15 points. Sort by the lower endpoint to prioritize documented benefits. This deliberately favours applications with fewer unknowns. Ranges show missing data only. They cannot quantify uncertainty in judgments, scientific significance, or returns on investment. In a single-criterion ranking, ties share rank, ordered by overall lower endpoint, and unknowns follow rated entries. Ranks are relative to the filtered list.

Use **Costs** to ask for comparative evidence. Use **Solve** on a connection to challenge its mechanism. Link each side to a real application from a different discipline. Include the closest prior study, remaining uncertainty, baseline and a result that would rule out the connection. No test is assumed to have passed.

## Tracking progress

The homepage and Progress tab show the latest dated report for each application with a history. Open a record for earlier observations. Dates identify an event when the source specifies one, otherwise the date of the report. Keep the source’s precision. The initial log contains 17 reports across nine applications. Field trials, deployments, limitations and approvals carry different meanings. None establishes Open Review’s contribution.

Use **Follow** or **Record evidence** to keep an application in My research. Private notes include an evidence date, outcome, public HTTPS source and comparison with a baseline. They live in local browser storage, can be deleted, and disappear if site data is cleared. With storage disabled they last until reload. Following adds no notifications. No prompt, launch, follow or local note creates a public report.

To suggest a public update, review and copy a note into a GitHub issue. A maintainer checks the linked source, date, scope, baseline and limits before adding a history entry by pull request. Include failed tests and contradictory evidence. Preserve prior entries when reporting a later change. For each application, keep `history` in ascending order with `date` (YYYY, YYYY-MM or YYYY-MM-DD), `type`, `title`, `change` and `source`. Use `study` or `use` for an existing citation, otherwise supply a title and HTTPS URL. A proposed connection stays outside the log until a documented test warrants a dedicated evidence record. Changing a rating alone never creates a milestone.

## Research monitoring

The [daily research watch](monitor/README.md) collects leads separately from the progress log. Agents compare primary sources with the original baseline. A development on the same project, a comparison with another system and a clarification of an old result carry different meanings. Preserve those distinctions in review. A successful scan only confirms retrieval.

## Maintenance

Edit [records.json](docs/catalogue/records.json) in a maintainer change. Keep discovery and application IDs stable for shared links. Update the edition date when the evidence changes. Preserve the earlier record in git and explain the reason for any changed claim in the review. Sources use a short title and a direct HTTPS link. A documented use has a source. A proposed use has two existing application IDs in `via` and a `prior` reference with context. The barriers use a shared `kind` for comparison across domains. Check any new terms against the existing list.

From the repository root, run `python3 -m http.server 8000 --bind 127.0.0.1 --directory docs` and visit [the local catalogue](http://127.0.0.1:8000/catalogue/). Run `bash scripts/test_all.sh`. Browser tests use Chrome. Set CHROME_BIN if needed. Automated checks verify the shape of the data, links between records, shared views, agent prompts and deployment assets. Scientific judgment and verification of paper contents still require review.
