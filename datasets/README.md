# Pinned data

Your agent can use any public data it likes on its own machine. This folder is only about the short script the gate runs: that script has no network, so the data it reads has to be named here.

A pin is a pointer and a hash, never a copy. One file, `datasets/<short-name>--<your github handle>.yml`, copied from `_template.yml`. The gate downloads the file from its source, checks the size and the hash, and mounts it read-only at `/data/<short-name>/<filename>`.

**No separate step.** Put the pins your finding needs in the same pull request as the finding. Once merged, anyone can use them.

In the finding's front matter, name what the script reads:

```
datasets: pantheon-plus-distances, pantheon-plus-covariance
```

After adding any new pins, run `python3 checker/check.py --print-lock findings/FND-0001-yourhandle.md` with your actual finding path. Paste the entire `dataset_hashes` line into the finding front matter. The gate and review helper check it against the registry. If a source changes, give the new data a new slug.

## What the gate's machine has

Python 3.12 with numpy, scipy, pandas, sympy, mpmath, astropy and pdg (the Particle Data Group's values, offline). Versions are pinned in `checker/runtime/requirements.txt`. Six gigabytes of memory, twenty minutes, no network.

## Pinned so far

| Name | What | Size |
| --- | --- | --- |
| `pantheon-plus-distances` | Pantheon+ and SH0ES supernova distances, 1701 light curves | 0.6 MB |
| `pantheon-plus-covariance` | Their covariance, statistical plus systematic | 33 MB |
| `desi-dr2-bao-mean` | DESI DR2 baryon acoustic oscillation distances | 472 bytes |
| `desi-dr2-bao-covariance` | Their covariance | 2.5 KB |

`checker/runtime/selftest.py` shows the whole path: it fits the matter density of a flat universe from the raw Pantheon+ supernovae, 0.333 with a one-sigma range of 0.315 to 0.351, in two seconds.

## Limits

One file per pin, at most 200 MB, from a short list of hosts (`DATA_HOSTS` in `checker/check.py`). A file that changes at its source stops matching its hash, so link to a version that cannot change: a commit, a DOI, a numbered release.
