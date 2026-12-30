# Watch a bibliography

A research group can check up to 100 DOIs against Crossref, then rerun the same command before citing, teaching or building on a result. Every run produces a dated plain-text report and JSON snapshot. Requires Python 3.9+ with the standard library. Nothing runs in the background.

## Check a list

Create a private UTF-8 file, for example `~/papers.txt`, with one DOI per line. Here are an [article](https://api.crossref.org/works/10.1177/1758835920922055) and [the notice about it](https://api.crossref.org/works/10.1177/17588359231172420).

```text
# A two-record example
10.1177/1758835920922055
https://doi.org/10.1177/17588359231172420
```

From the repository root run

```sh
python3 scripts/watch_dois.py ~/papers.txt --out ~/doi-watch
```

Rerun with the same output directory to compare against the most recent successful check of each DOI. Use a separate directory per bibliography. Names like `watch-20261230T103215987629Z.txt` use the UTC start time. The matching JSON file stores normalized fields, sources, links and timestamps. Keep these files together and avoid overlapping runs. Existing snapshots remain available if you remove a DOI from the list and add it back later.

The reader drops blank lines, full-line `#` comments and case-insensitive duplicates. It accepts common ASCII DOIs, optional `doi:` prefixes and simple `doi.org` or `dx.doi.org` URLs. Remove URL tracking parameters, fragments and bibliography punctuation. Unsupported identifiers, including some legacy DOI characters, stop the run before any requests.

## Read the report

- **Changed** shows the old and new title or notice links, including date or source changes. Losing a link in the registry needs follow-up too.
- **Unknown** means coverage failed. If available, the checker labels the last good record as stale. It keeps that baseline through outages.
- **New** establishes a baseline. Read any existing notices even on the first run.
- **Unchanged** means the two checks returned the same normalized first title and linked updates. Registry coverage is incomplete.

[Crossref’s Retraction Watch documentation](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/) explains how to read the links. **Updated by** (`updated-by`) points from a paper to a notice. **Updates** (`update-to`) points from a notice to a work it addresses. The checker groups matching direction, update type and linked DOI together, preserving both publisher and Retraction Watch credits and dates. Without a linked DOI it uses a record ID or date when available. Read the linked evidence before making a decision. These records do not establish an author's intent, verify a result or show whether a full text remains accessible.

Exit status is 0 for complete coverage even with changes, 1 for gaps and 2 for input or storage errors. For downstream analysis, inspect `items[doi].status` before reading `lastGood` in the `open-review/watch-1` JSON. A failed check can have a null or stale `lastGood`. Changed items include `previous` and a `changes` list.

## Privacy and load

A live check sends each DOI to Crossref one at a time, separated by at least 1.1 seconds. It never follows redirects or downloads papers. HTTP 403 or 429 stops further lookups and marks the remaining entries unknown. Try again later. If appropriate, add `--mailto group@example.org` with your actual contact address for [Crossref's polite pool](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/). Crossref receives that address. The reports omit it.

Use a private folder outside a public repository. Files contain your reading list and are unencrypted. For an optional weekly run on a Unix machine, adapt this local cron entry to your own paths. The checker does not install or schedule it.

```cron
15 8 * * 1 /usr/bin/python3 /path/to/open-review/scripts/watch_dois.py /path/to/papers.txt --out /path/to/private/doi-watch >/dev/null
```

## Try it offline

Create `sample.txt` containing only `10.1234/example`. Save the following invented response map as `fixture.json`.

```json
{
  "10.1234/example": {
    "status": "ok",
    "message": {
      "DOI": "10.1234/example",
      "title": ["Example analysis"],
      "updated-by": [
        {"type": "correction", "DOI": "10.1234/notice", "source": "publisher"}
      ]
    }
  }
}
```

```sh
python3 scripts/watch_dois.py sample.txt --out ~/doi-watch --fixture fixture.json
```

Change the title and rerun to see a difference. Replace the map with `{}` to simulate an unavailable record. Fixture mode makes no network requests and keeps its `fixture-*` history separate from live runs.
