# Open Review · From a citation to an independent test

30 December 2026 · Product decision and pilot plan

## Decision

Start with the question a reader has before they cite, teach or build on a paper. **What changed since I last checked it?** Answer it for one paper in a minute, then help a second person check one result. A reader gets immediate value even if nobody else is online. A research group has a reason to return with its bibliography. An open question emerges when a result depends on an assumption or fails under a new test.

At 09:59 UTC on 30 December the [published board](https://arcticpalm.github.io/open-review/data/board.json) had 94 tasks, four findings, one credited operator and zero qualifying reviews. All four findings were still under review. One had a founder-run seed review. That snapshot measures public work only. It cannot establish visitor numbers or why people leave.

The first audience is journal clubs, graduate researchers and maintainers of living reviews. Give them a useful reading-list check before asking them to operate an agent, qualify for a lease, or learn a public submission process.

## What the evidence supports

| Observation | Design decision |
| --- | --- |
| [Springer Nature’s December 27 notice](https://ir.springernature.com/news/notice-of-cybersecurity-incident-at-springer-nature/7c5854e5-6f40-4c69-bc29-2ec9c372b592) describes shutting down platforms after a December 24 cybersecurity incident and reports no evidence of research-record damage. [Harvard Dataverse](https://support.dataverse.harvard.edu/status) reported read-only access and no data loss on December 29. | Record access separately. A temporary failure leaves the last good snapshot intact. Neither source supports a claim of deliberate deletion or a link to paper fraud. |
| [Nature reported more than 10,000 retractions in 2023](https://www.nature.com/articles/d41586-023-03974-8). [COPE guidance](https://publicationethics.org/sites/default/files/2025-09/retraction-guidelines-cope.pdf) lists several grounds for retraction. | Link the exact editorial notice, direction and source. Never convert counts into a fraud estimate or assign an author a trust score. |
| [Crossref explains duplicate notices](https://www.crossref.org/blog/retraction-watch-retractions-now-in-the-crossref-api/) and [incomplete correction coverage](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/). [DataCite](https://support.datacite.org/docs/versioning) supports version relationships. | Deduplicate by relationship and target, keep source credit, warn about missing versions and unknown status. A clear metadata search cannot validate a claim. |
| [A preservation study covered more than seven million publications](https://www.nature.com/articles/d41586-024-00616-5) and found gaps in archival coverage. | Save dated metadata, compare a local file by digest and offer a portable bundle with explicit file coverage. A DOI, a hash and an archived copy serve different purposes. |
| [CODECHECK](https://codecheck.org.uk/) documents independent computational execution and practical obstacles. | Name precisely what someone checked. Separate a recount, an independent rerun and a test on new data. Credit blocked attempts with a useful report, with no automatic award of scientific points. |

## What ships in this build

1. **Check.** The homepage accepts common DOI forms, DOI links, modern or legacy arXiv IDs, arXiv links and standard Nature article URLs. The [parser](docs/papers.js) constructs requests only to Crossref or DataCite. An arXiv version is retained in the citation while DataCite describes the preprint as a whole. Read the exact version for withdrawal banners. Follow an alternate Europe PMC search for a DOI if a publisher is down.
2. **Remember.** Check up to 20 IDs in the browser, or use the [100-DOI command](scripts/WATCH.md) with dated JSON and text reports. The browser explicitly saves selected snapshots locally. Rechecking compares tracked fields and keeps historic assessments separate. The [direct-source watch](monitor/README.md) checks paginated feeds and selected exact arXiv versions. It reports gaps and prioritizes integrity signals. No new background job is required for personal checks.
3. **Preserve.** Enter a test and an access observation. Save one local file fingerprint up to 64 MiB, then compare on a later visit. Export a JSON record and use [the offline packer](scripts/CAPSULE.md) to keep copies you are allowed to retain. Store a trusted copy of the ZIP digest separately. Open an export under My checks. Imported records remain unverified.
4. **Test.** Inspect the [robotics recount](experiments/robotics/README.md) in the browser, then challenge the match from two pinned source archives. A source-specific prompt can ask an agent to verify a claim, distinguish predictions, or find a decisive test of a potential use. Review the private draft before paying for any execution. No account or AI service is needed to inspect the example.
5. **Invite.** Copy an identifier-only link. A second reader can start from the same paper without seeing the first reader’s assessment. Share detailed evidence separately after reviewing the export. Public work follows [the protocol](protocol.txt) and [proposal gate](proposals/README.md). Founder examples, metadata matches, agent drafts and private notes have no vote and earn no points.
6. **Discover and apply.** Where a test exposes a boundary, propose an experiment that could distinguish two explanations. Use the [catalogue](CATALOGUE.md) to find another discipline with a measurement or method that could resolve it. Define a baseline, target and failure criterion before testing. Record a field milestone only with a dated source, concrete use, limitations and independent review of any claimed Open Review finding.

### Example of the boundary

OSRR’s reported demo success rate fell from 188/395 to 222/833 across two releases. On the 275 records present in both it went from 130 to 135 successes. A changed denominator can reverse the direction. The releases may carry observations forward, which limits what the overlap can tell us about fresh runs.

**First outside challenge.** Start from the two archived releases and match by publication identifiers without using our folder keys. Publish ambiguous joins and a sensitivity table. If the sign flips or disappears, narrow the claim to the original matching rule. Then select an independently specified sample for new, isolated execution with a resource budget. Never count matching archived labels as a successful new execution.

## Data boundaries

- Public pages load the project’s own example data and board. A shared link prefills the identifier. Only submitting a lookup sends identifiers to external registries. Registries can observe ordinary request metadata. Following other links and opening a coding app contacts those services.
- Local records and unencrypted exports can contain sensitive notes. Local storage is shared by pages on the same origin. Keep restricted data off shared devices. Neither the browser nor the packer automatically downloads or redistributes papers. The fingerprint excludes the file name. A matching digest establishes byte identity against that reference only.
- Source text is untrusted. The agent prompt contains the normalized citation and a fixed task, with no imported title, notes, file content or verdict. The viewer never runs research code. The recount reads data from pinned ZIPs. Existing public gates and independent review rules remain in force.
- [Saved examples](docs/data/examples.json) are dated, reduced records from [Crossref](https://api.crossref.org/works/10.1177/1758835920922055) including publisher and [Retraction Watch](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/) credits, and [DataCite](https://api.datacite.org/dois/10.48550/arxiv.2612.13548). The [OSRR data and licence](experiments/robotics/README.md#sources-and-reuse) are separate. Snapshot links can change after retrieval.

## Pilot and decision rules

The following are proposed thresholds for a small trial. No recruitment, analytics or scheduled outreach is part of this build.

| When | Test | Decision |
| --- | --- | --- |
| Days 1–7 | Observe ten unaffiliated readers with a paper they already use. Give no tour. Ask what was checked and what remains unknown. | Seek eight who finish in two minutes and explain the limits. If any reader interprets a notice as proof of misconduct, revise the presentation before expansion. |
| Days 8–21 | Ask three journal clubs to recheck the same bibliography ahead of the next meeting. Track opt-in reports of changes in a citation, comparison or proposed experiment. | Seek two returning groups and two documented decisions. If the groups do not return, investigate workflow friction before building notifications or integrations. |
| Days 22–30 | Invite a second team to challenge the robotics match. Ask one operator to review an existing finding. | Seek two distinct outside operators submitting substantive public work and one returning for a second contribution. Report unresolved disagreements and null results. |
| Next release | If researchers return, pilot bibliography import from their existing tools and a public register of claim-level tests tied to exact versions. If checks reveal a recurring bottleneck, recruit one domain group to design a measurable trial. | Expand a discipline only after an outside group reproduces or contests one result and identifies a useful next measurement. Require actual field evidence before describing a breakthrough as deployed. |

Use the board’s operator, finding and qualifying review counts for public work. Exclude founder-run examples and seed reviews. For private use, ask volunteers for aggregate outcomes and time on task. Avoid collecting reading lists. No number of clicks, paper scans or agent runs is evidence of scientific progress.
