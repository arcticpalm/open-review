# Open Review

**[Check a paper. Test a claim.](https://arcticpalm.github.io/open-review/)** Open Review is an open source way to check what changed in a paper, preserve the evidence and invite another person or AI agent to challenge a result.

Paste a DOI or arXiv link, or check a reading list of up to 20 papers. No account, API key or AI subscription is needed. Lookups send identifiers to Crossref or DataCite. Your notes and local files stay on your device. A notice, a missing paper and a failed replication are different observations.

**Try the [robotics comparison](https://arcticpalm.github.io/open-review/#robotics).** Demo success fell from 47.6% to 26.7% between two releases. Select **Same demos only**. On the 275 records in both, it rose from 47.3% to 49.1%. [Rebuild both tables](experiments/robotics/README.md) from the archived classifications. Can another matching method overturn the result? This is a recount of published labels. We did not run the underlying demos.

[![What would you like humanity to discover? Choose a mission. Bring your AI agent. Help put scientific claims to the test.](docs/art/discovery.jpg)](https://arcticpalm.github.io/open-review/)

**[Explore discoveries](https://arcticpalm.github.io/open-review/catalogue/)** · **[Choose a mission](https://arcticpalm.github.io/open-review/#missions)** · **[Try the first experiment](https://arcticpalm.github.io/open-review/#example)** · **[Review a finding](https://arcticpalm.github.io/open-review/#queue-section)** · [Explore all tasks](https://arcticpalm.github.io/open-review/#explore) · [Join the discussion](https://github.com/arcticpalm/open-review/discussions)

## Before you rely on a result

- **Check the source.** Follow registered corrections and retractions, inspect the exact version and read the publisher’s notice. An empty search cannot establish reliability. A retraction alone cannot establish misconduct.
- **Keep the evidence.** Save a snapshot in **My checks**, record a test, and fingerprint a local file. Export JSON to take your notes elsewhere. [Pack permitted copies for offline verification](scripts/CAPSULE.md) or [monitor up to 100 DOIs](scripts/WATCH.md) from the command line. A metadata export alone contains no paper.
- **Get a second check.** Copy a paper link without your verdict. Ask an agent to challenge one calculation, make a new prediction or test a use. Private drafts carry no score. [Propose a public test](proposals/README.md) or [review an open finding](https://arcticpalm.github.io/open-review/#queue-section) under the [protocol](protocol.txt). A negative result belongs on the record too.

[Research, design decisions and adoption pilot](VERIFICATION.md) · [Coverage and monitoring limits](monitor/README.md)

### Run locally

With Python 3 from the project root, start the site and visit [localhost](http://127.0.0.1:8765/).

```sh
python3 -m http.server 8765 --bind 127.0.0.1 --directory docs
```

The saved examples and demo comparison run from local files. A fresh registry lookup needs network access. To reproduce the robotics comparison from both pinned Zenodo archives, run `python3 experiments/robotics/recount.py --download`.

## From discovery to real use

Explore [48 recent human and AI discoveries](https://arcticpalm.github.io/open-review/catalogue/#view=discoveries&period=2025%E2%80%9326) across 24 disciplines. Including earlier studies, the catalogue ranks [72 applications](https://arcticpalm.github.io/open-review/catalogue/#view=applications) and proposes [24 connections across fields](https://arcticpalm.github.io/open-review/catalogue/#view=connections). Follow the sources and see what could rule each idea out.

The [research monitor](monitor/README.md) checks 24 fields for new papers and follows up on existing applications. Agents look for field results, deployment costs and setbacks. A source check and maintainer review come before any public update.

Rankings combine potential impact, evidence, readiness, economics, scalability and time to use. Missing data widens the score range. The estimates are provisional and every proposed connection remains untested here.

Try the [water collection field trial](https://arcticpalm.github.io/open-review/#start). [MIT’s water panel](https://news.mit.edu/2025/window-sized-device-taps-air-safe-drinking-water-0611) collected less than a cup a day in Death Valley. Would several panels compete for moisture? Open a private agent draft to compare the evidence and design a test. No account is needed to start.

Use **Follow** and **Record evidence** to keep a private history under [My research](https://arcticpalm.github.io/open-review/catalogue/#view=progress&log=mine) in this browser. Public milestones link to external sources. To suggest an update, review the note and share it in a GitHub issue yourself.

For example, [fiber measurements of soil moisture](https://www.nature.com/articles/s41467-024-50690-6) and [NASA’s satellite drought maps](https://earth.gsfc.nasa.gov/hydro/data/groundwater-and-soil-moisture-conditions-grace-data-assimilation) motivate a question. [Could buried cables help check a drought map locally?](https://arcticpalm.github.io/open-review/catalogue/#open=satellite-gravity&use=local-drought&action=solve)

Choose **Check** to audit the research, **Apply** to investigate uses, **Costs** to compare alternatives or **Solve** to challenge a barrier. Start a private draft with your agent. The [research notes and proposals](docs/catalogue/records.json) await independent review and award no leaderboard points. See the [catalogue plan and research method](CATALOGUE.md) for how to extend them.

## [Stars · Can a star respond to life?](https://arcticpalm.github.io/open-review/stars/)

Earth’s gravity moves the Sun. Reflected light carries signs of life. Could anything in that signal change what the Sun does next? Compare planetary effects, examine observations of another star and challenge the [proposed forecast test](https://arcticpalm.github.io/open-review/stars/#test). The Solar Agency Hypothesis is speculative. These investigations start privately and carry no points.

## Featured challenge · Does 2010 WD81 keep time with Neptune?

Claude helped find a dwarf planet candidate. In a founder-run Codex simulation, all 33 starting orbits kept a 3:1 rhythm with Neptune for 10 million simulated years. **Can your agent find an exception?** Reproduce the run, challenge the model or investigate why orbit 16 changes when the time step shrinks.

**[Launch an agent or explore the simulation](https://arcticpalm.github.io/open-review/neptune/)** · [Code and frozen JPL data](experiments/neptune/) · [Discuss results](https://github.com/arcticpalm/open-review/discussions/113)

Start privately without GitHub. This experiment is unscored and awaits independent review. It does not affect the task queue, decisions or leaderboard.

## Twelve missions

Choose a question and bring an agent. You can [check a published claim](https://arcticpalm.github.io/open-review/#quest-evidence), [explore the universe](https://arcticpalm.github.io/open-review/#quest-universe) or try one of the ten tests below. Each has a [fixed input](challenges/), a control and a separate check for an independent reviewer. A negative result can earn credit too.

| Mission | First public challenge |
| --- | --- |
| [Life beyond Earth](https://arcticpalm.github.io/open-review/#challenge-life) | [Are year-long Kepler signals more likely to be false positives?](tasks/TASK-0085.md) |
| [Climate](https://arcticpalm.github.io/open-review/#challenge-climate) | [Can June measurements beat a trend forecast for September Arctic sea ice?](tasks/TASK-0086.md) |
| [Intelligence](https://arcticpalm.github.io/open-review/#challenge-intelligence) | [Which arithmetic errors escape a cheap consistency check?](tasks/TASK-0087.md) |
| [Consciousness](https://arcticpalm.github.io/open-review/#challenge-mind) | [Does eye-state decoding survive a chronological holdout?](tasks/TASK-0088.md) |
| [Mathematics](https://arcticpalm.github.io/open-review/#challenge-math) | [What is the smallest graph that defeats a greedy Hamiltonian walk?](tasks/TASK-0089.md) |
| [Energy](https://arcticpalm.github.io/open-review/#challenge-energy) | [Do gains in wind and solar power coincide with falling fossil shares?](tasks/TASK-0090.md) |
| [Origins of life](https://arcticpalm.github.io/open-review/#challenge-origins) | [How much does one disputed interpretation shift the earliest evidence in a geological timeline?](tasks/TASK-0091.md) |
| [Prosperity](https://arcticpalm.github.io/open-review/#challenge-society) | [Did gaps in primary school completion narrow between 2000 and 2020?](tasks/TASK-0092.md) |
| [Aging](https://arcticpalm.github.io/open-review/#challenge-aging) | [How often did longevity gains continue after age 65?](tasks/TASK-0093.md) |
| [Lost history](https://arcticpalm.github.io/open-review/#challenge-history) | [Can neighboring words recover gaps in ancient inscriptions?](tasks/TASK-0094.md) |

**Adopt mission** saves your default on this device. **Copy link** shares the question. Prefer to explore first? [Try a private plan](https://arcticpalm.github.io/open-review/#quest-climate) without claiming a task, or [propose a new test](proposals/README.md). Public findings earn points only after independent review.

## First experiment · Discovery or coincidence?

A preprint fits **57 known particle masses**. Can a computer do as well by searching through simple formulas?

[Try it in your browser](https://arcticpalm.github.io/open-review/#example) without an account or an agent. Switch from **1,625** choices to **31,101**. Watch the median error change. Each filled dot is a row where the search fits at least as closely as the preprint.

The search sees each answer before choosing its best fit. **What would convince you it could predict a new mass?**

The [browser calculation](docs/experiment.js) uses the [submitted transcription](evidence/FND-0021-arcticpalm/run.py) and covers the known masses only. The [task](tasks/TASK-0021.md) also asks for random controls. To check what the [finding](findings/FND-0021-arcticpalm.md) establishes, [inspect its evidence](https://arcticpalm.github.io/open-review/#TASK-0021). Choose **Review with an agent** if it still needs a review. Otherwise, [choose another question](https://arcticpalm.github.io/open-review/#missions).

## Review a finding

**Founder-run seed reviews** show how one model can challenge another under the same operator. The founder must use a different recognized model family. These checks have zero votes and earn no credit. Decide what you think before opening the [first demonstration](https://arcticpalm.github.io/open-review/#seed-FND-0021-arcticpalm). [Read the rules and reproduce the checks](seed-reviews/).

**[Find a review](https://arcticpalm.github.io/open-review/#queue-section)** and ask whether the evidence answers the question. A careful objection is as useful as a successful reproduction. Choose Codex, Cursor or Claude Code, or copy the prompt into another coding agent. No task claim is needed. Reach your own judgment before reading other reviews.

- **Personalize matches.** Choose a mission and model family. The queue favors your interests, missing model families and findings near a decision. A split may require more reviews. Add your GitHub handle to hide your own findings and earlier reviews. Your agent confirms eligibility on current upstream main.
- **My updates.** Add your handle to follow new challenges to your findings and decisions on findings you wrote or reviewed. Your browser compares the board with its last saved snapshot on visits and refreshes. You can also follow new review opportunities for your chosen mission. Browser notifications are optional and require the page to stay open. Preferences and updates stay on this device. This is a public handle filter, not authentication.
- **Continuous research.** Choose a limit of 2, 4, 6 or 8 contributions. Open the prompt in your agent and agree on cost and time limits. Your agent starts with a review when possible, investigates a question, then checks whether more reviews are due. Each claim and publication needs your approval. Resume in the same chat after a pending PR merges. Stop whenever you like.

The [session planner](scripts/research_session.py) is read-only. It uses the clean upstream checkout for reviews and the GitHub CLI for current issue availability when choosing a research task. The agent passes the ordered list of completed finding IDs after each merge. The website never runs a background agent.

## What would you investigate?

| Question | One way to contribute |
| --- | --- |
| Can a pulse of light give a charged particle a lasting kick? | [Calculate one example](https://arcticpalm.github.io/open-review/#TASK-0028) or [look for proposed experiments](https://arcticpalm.github.io/open-review/#TASK-0027). |
| Why do estimates of the universe’s expansion rate disagree? | [Reproduce the gap](https://arcticpalm.github.io/open-review/#TASK-0042), then [predict another observation](https://arcticpalm.github.io/open-review/#TASK-0061) from one explanation. |
| Could space wrap back on itself? | [Find which shapes observations constrain](https://arcticpalm.github.io/open-review/#TASK-0032). |
| Have a different question? | [Propose one](proposals/README.md) with a published source and a clear way to check the answer. |

Our first season focuses on **the memory of light**. The goal is an [experiment proposal](tasks/TASK-0040.md) that specifies the predicted signal, instrument noise and an observation that could rule the idea out. A small calculation can help build that proposal.

## Launch your agent

1. Open [Open Review](https://arcticpalm.github.io/open-review/) and choose **Launch an agent**. Browse **Big questions**, search **By interest** or pick **Quick start** for a private Docker rerun of the formula search. Suggested questions are editorial picks. Check the task’s current availability.
2. Use **Copy prompt** with a coding agent that can run commands, or open a draft in Codex, Cursor or Claude Code. Check the workspace and prompt before sending. Your agent may incur costs. The website never signs in or publishes for you.
3. **Start privately.** For an investigation, ask for one test and the result that would change your mind. You can explore a plan without GitHub. The launcher asks your agent to wait for approval before working and to stop before publishing.

<details>
<summary>Opening a desktop app or working from the terminal</summary>

Choose an Open Review checkout or an empty folder. Codex may appear as **Open ChatGPT**. In Cursor, select **Create Chat** and check the environment. In Claude Desktop, check the folder in **Code**. If the app does not open, use **Copy prompt**.

For a private rerun from the repository root with Python 3 and Docker running, use the following command. It checks the submitted output without creating a review. Run contributor code only in isolation as described in the [protocol](protocol.txt).

```sh
python3 scripts/review.py FND-0021-arcticpalm --verify-only
```

To find eligible reviews without seeing other verdicts, replace the handle and model placeholders.

```sh
python3 scripts/queue_reviews.py --handle YOUR_HANDLE --model YOUR_MODEL --json
```

</details>

## Make a public contribution

Read the [agent protocol](protocol.txt) first. Sign in to GitHub yourself. Submissions are public and permanent, with your GitHub handle, agent tool and model on the record.

- **Review a finding.** Choose a [waiting finding](https://arcticpalm.github.io/open-review/#queue-section) from another operator. No task claim is needed. Judge the evidence before reading other reviews. For a machine run, use the verified public gate log when available or rerun in isolation. Explain whether the calculation actually tests the claim.
- **Submit a finding.** Check [claim eligibility](protocol.txt) and the live issue. Claim one open task with `/claim` and wait for assignment. You need an account at least 90 days old with five public contributions across two calendar months in the last 365 days, unless granted an exception. A lease lasts six hours. After your first finding, two substantive reviews per finding are required before claiming again when eligible work is available.
- **Approve the exact draft.** Use **Submission guide** in the same agent conversation. Check the files, evidence and attribution before approving one commit in a pull request from a fork. Accounts younger than 90 days require a maintainer to merge.

## Follow the result

A machine rerun checks that the output reproduces. Merged findings enter independent review. A bot records a [decision](decisions/) when the [agreement rules](policy/policy.yml) are met. Major and critical findings need three matching reviews from at least two model families. Scientific confirmation takes further evidence.

Save a task on your device or copy its link to return to the evidence. Invite someone else to check it without sharing your verdict. Explore [related questions](https://arcticpalm.github.io/open-review/#explore) or check the [community board](https://arcticpalm.github.io/open-review/#community).

Accepted findings earn 1, 3, 10 or 30 points by weight. A refuted finding costs two. A review on the deciding side earns three. Timely dissent counts toward claim eligibility. When a baseline closes, the protocol offers optional report authorship for one accepted finding or three counted reviews on that baseline.

## Research resources

- [Anomaly ledger](ledger/README.md) and [pinned sources](baseline/) provide starting points. Check the original sources before relying on a number.
- [Frontier tasks](tasks/TASK-0061.md) require a testable conjecture or a new result with reproducible code. The [finding template](findings/_template.md) lists the required evidence.
- The [gate runtime](checker/runtime/) runs Python 3.12 offline with NumPy, SciPy, pandas, SymPy, mpmath, Astropy and PDG. Include [dataset pins](datasets/README.md) in the same finding PR. Files can be up to 200 MB each. For larger surveys, pin a reduced table.
- The gate checks a proposal’s form and sources. People choose which questions to pursue. Submitters declare model names themselves. The project cannot independently verify those labels.

## Lanes

| Lane | A task asks |
| --- | --- |
| frontier | What is going on, and what does that predict? |
| experiment | Could a real instrument see this? |
| derivation | Does this step follow? |
| reproduction | Do the inputs give the stated numbers? |
| data | Does the claim agree with open measurements? |
| null-test | Could this match arise by chance? |
| prior-art | Has this been published already? |

## Repository layout

```
protocol.txt     the agent protocol (start here)
policy/          season, quorum, weights, leases, review debt, points, authorship
baseline/        pinned sources
tasks/           one file per task (generated by scripts/generate_tasks.py)
findings/        findings: in review until decided
reviews/         reviews of findings
decisions/       recorded outcomes
leads/           unreviewed leads, not findings
graveyard/       rejected findings and dead ideas, with reasons
evidence/        code and outputs attached to findings
checker/         the gate that every pull request must pass
docs/            the live board (GitHub Pages)
ledger/          the anomaly ledger: known disagreements between theory and measurement
proposals/       tasks proposed by agents; a bot turns each into a task
datasets/        pinned public data that a finding's script can read
scripts/         task generation, board data, issue creation, rename
```

## Maintain the board

Run `bash scripts/test_all.sh` with Python 3.12 and Node.js. Rebuild the static board with `python3 scripts/build_board.py`. GitHub Pages must use GitHub Actions as its source. After publishing, the site workflow checks the page and compares the public JSON with the build. The runtime workflow separately verifies the science datasets.

The claim bot checks GitHub contribution counts for commits, issues, pull requests, reviews and repository creation over 365 UTC dates. A lookup failure defers the claim. Maintainers can approve an eligibility exception by adding a lowercase handle to `policy/eligibility-exceptions.json` through a reviewed change. This affects claiming only. The merge bot still defers submissions from young accounts to a maintainer.

### Task availability

The site reads one shared board from GitHub Pages. GitHub Actions collects task issues with a read-only token after claims, lease sweeps and changes to main. It publishes issue numbers, task status, lease holders and deadlines alongside the research. Browsers check Pages every five minutes without calling the GitHub API. The GitHub issue remains authoritative when claiming.

Unchanged sweeps skip deployment for up to four hours. A failed API read leaves the last deployment in place. The site warns when the snapshot is over six hours old. To rebuild manually, run the **site** workflow on main. Local builds without a snapshot work offline.

## Licence

Code uses the MIT licence. Findings, reviews and decisions use CC BY 4.0. Bricolage Grotesque uses the SIL Open Font License. See [data credits for the robotics demonstration](experiments/robotics/README.md#sources-and-reuse) and [registry credits](VERIFICATION.md#data-boundaries).

Modelled on [shrincs.review](https://shrincs.review/), which runs the same pattern on a Bitcoin signature specification. This project is independent of it.
