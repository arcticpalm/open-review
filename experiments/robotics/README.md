# Did the same robotics demos become harder to run?

Two versions of Enric Cervera’s *Is the Source Code There, and Does It Run? Availability and Reproducibility in Robotics* report a large drop in the fraction of demos that ran successfully. Table 4 in [v1](https://arxiv.org/html/2612.13548v1#S5.T4) and [v4](https://arxiv.org/html/2612.13548v4#S5.T4) covers different samples. We reconstructed both tables from the archived logs and aligned the records that appear in both.

| Records counted | Earlier successes | Later successes | Difference |
| --- | ---: | ---: | ---: |
| Each version’s sample | 188/395 (47.59%) | 222/833 (26.65%) | −20.94 percentage points |
| Same records in both | 130/275 (47.27%) | 135/275 (49.09%) | +1.82 percentage points |
| Earlier only | 58/120 (48.33%) | — | — |
| Later only | — | 87/558 (15.59%) | — |

**All 130 earlier successes in the overlap remained successes.** Two partial results and three skipped records became successes. Of the other changes, seven skipped records became partial and two became non-replicable. The later sample includes 558 records absent from the earlier sample, with a much lower success fraction. Treating the overall drop as deterioration in the same demos would be a mistake.

This is an audit of reported outcomes. We did not run any demo, test the truth of a paper’s conclusions or assess misconduct. Some entries may carry forward earlier observations. The two versions describe partial replication somewhat differently. The overlap is selected, several records share repositories and the data do not establish a trend for robotics as a field.

## Reproduce the comparison

Run from the Open Review repository root with Python 3.9 or newer. The script uses only the standard library. It fetches about 15 MB from Zenodo into memory, checks both pinned byte lengths and SHA-256 hashes, and reads only the named JSON and CSV files. It never extracts or runs archived code.

```sh
python3 experiments/robotics/recount.py --download
```

With both ZIPs saved locally, the same check works offline.

```sh
python3 experiments/robotics/recount.py /path/to/osrr-workflow-1.0.0.zip /path/to/osrr-workflow-3.0.1.zip
```

A successful run checks every Table 4 outcome count and distinct repository total, then compares both rebuilt JSON files byte for byte with the copies in this repository. The aggregate JSON goes to standard output. Sensitivity checks go to standard error. A mismatch exits with an error. Maintainers can add `--write` to intentionally rebuild the two artifacts.

The offline regression suite uses synthetic archives and the shipped numeric rows. It can catch inconsistent aggregates, but only the ZIP-based check verifies the original join.

```sh
python3 -m unittest experiments.robotics.test_recount
```

## How the samples were reconstructed

1. Within each release, match `inbox/replications.csv` to `database/web/papers.json` by venue, year and case-insensitive repository folder. In the later release accept explicit aliases in `3.0/replications_renamed.csv` only when the corresponding DOI, venue and year occur in that census. Reject ambiguous matches.
2. This retains 395 of 397 earlier log rows and 833 of 1,119 later rows, including 10 later aliases. The two samples cover 387 and 826 distinct repository folders. Only the `success` label enters the numerator. Every retained outcome, including a skip, enters the denominator.
3. Match the samples on the same three fields and require identical nonempty paper titles and URLs in the logs for every shared key. A record is a demo entry associated with a paper. Several entries can refer to the same code. The 275 shared entries cover 272 repository folders.
4. [counts.json](counts.json) contains the totals and a transition matrix. Its rows are earlier outcomes and its columns later outcomes. Both axes follow the `labels` order in the [browser data](../../docs/data/robotics.json). Each anonymous row is `[id, earlierLabelIndex, laterLabelIndex]`. The ID is the one-based position in the sorted union of 953 keys. Label indices start at zero. A null indicates absence from that version.

### Challenge the match

The script also checks how the comparison changes under three stricter definitions. Each starts from the same 275-record overlap.

| Restriction | Records | Earlier successes | Later successes |
| --- | ---: | ---: | ---: |
| Same nonempty commit field | 274 | 129 | 134 |
| Folder appears only once in the overlap | 269 | 125 | 130 |
| Neither version labels the record skipped | 259 | 130 | 132 |

A useful next check would match by paper DOI independently of repository names, inspect ambiguous or renamed records and report how many currently unmatched pairs change the result. A claim about actual reproducibility would require independent runs.

## Sources and reuse

The data are adapted from Enric Cervera’s [OSRR workflow](https://github.com/OpenSourceRoboticsRepos/osrr-workflow), © 2026 Universitat Jaume I, under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Open Review selected, matched and aggregated the classification records and replaced source identifiers with numeric IDs. The derived JSON files retain that attribution and licence. No third-party paper text or repository contents are included.

| Zenodo release | Archive | SHA-256 |
| --- | --- | --- |
| [1.0.0 · 7 Dec 2026](https://doi.org/10.5281/zenodo.24945691) | `osrr-workflow-1.0.0.zip` | `3098c5055d8c7afeaf832d0452174b6ca1a2311a8fad55254d1eca055076b670` |
| [3.0.1 · 29 Dec 2026](https://doi.org/10.5281/zenodo.25749798) | `osrr-workflow-3.0.1.zip` | `c6cd1e62e7802c9ae58e270f9a896bc0af9df1c459771bb96d7739285864bce7` |
