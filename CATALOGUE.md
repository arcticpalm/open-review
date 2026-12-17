# Discovery catalogue

## Product plan

1. **Trace a result into practice.** The first edition gives each discovery a dated source, multiple possible uses where evidence permits, a limiting condition for each use and a test that could change a decision. Readers can also start from a barrier or application. Seven existing missions link to related applications.
2. **Test the connections.** Start with four proposals linking research across fields. Ask an agent to find prior work, counterexamples and practical alternatives. A useful outcome could be a failed test, a narrower claim or evidence that someone has already solved the problem. Keep the evidence trail in every case.
3. **Track decisions over time.** After independent checks, link specific claims to public tasks, findings and decisions. Record the dated change, what evidence prompted it and what is still unknown. Track whether the next test happened and whether the constraint changed. This follow-up is planned. There is no background research, automatic acceptance or automatic import of drafts.

## Scope of the first edition

On 17 December 2026 three Codex research agents investigated materials and energy, physical observations, and mathematical and computational methods. The coordinating Codex agent researched ecology, urban climate and economics, checked related work and proposed four links across fields. These GPT-6 agents shared one operator. Their summaries do not count as independent reviews. The first edition is a selection of 15 published results across 13 disciplines, 24 documented uses and four proposed tests joining pairs of applications. It does not estimate the prevalence of any barrier.

Each record highlights a result from one publication. Its year is the publication or preprint year, with no priority claim. An application can predate that study. A connection describes a shared mechanism or question, without asserting that one paper inspired another. Operator accounts of deployment indicate use only. Never infer comparative performance from adoption alone.

## Research workflow

- Start with a specific result, its conditions and a primary source. Check the original paper or authoritative record. Retain units, comparison group and limitations. Distinguish a simulation, measurement and proof.
- Look for actual applications, including outside the original discipline. Trace a separate application source. Describe deployment as **In use**, a real-world trial as **Field** or a controlled demonstration as **Lab**. The stage describes the cited example, independent of the wider technology.
- A **Proposed** entry is an open question. Link to two documented applications in different disciplines and the closest prior work. Describe exactly what remains to be tested. Prior art can cover part or all of the idea.
- Specify one barrier and why it matters, a credible baseline and an observation that would change the decision. Suggested tests have not been run here. Mark uncertain estimates explicitly. Keep observations and inferences separate.
- The site prepares a private, source-linked brief. The operator chooses whether to send it and approves the research plan. To contribute publicly, follow [the protocol](protocol.txt) and the [proposal process](proposals/README.md) for a bounded test. Never convert an agent brief directly into an accepted finding.

## Maintenance

Edit [records.json](docs/catalogue/records.json) in a maintainer change. Keep discovery and application IDs stable for shared links. Update the edition date when the evidence changes. Preserve the earlier record in git and explain the reason for any changed claim in the review. Sources use a short title and a direct HTTPS link. A documented use has a source. A proposed use has two existing application IDs in `via` and a `prior` reference with context. The barriers use a shared `kind` for comparison across domains. Check any new terms against the existing list.

From the repository root, run `python3 -m http.server 8000 --bind 127.0.0.1 --directory docs` and visit [the local catalogue](http://127.0.0.1:8000/catalogue/). Run `bash scripts/test_all.sh`. Browser tests use Chrome. Set CHROME_BIN if needed. Automated checks verify the shape of the data, links between records, shared views, agent prompts and deployment assets. Scientific judgment and verification of paper contents still require review.
