# Keep an offline copy of a paper check

Export a paper check as JSON. With Python 3.9+ and this repository, package it with any files you already have permission to keep. The commands run offline. They never fetch a paper, upload evidence, unpack the ZIP or execute a file inside it.

## Make a capsule

From the repository root, substitute your own local paths. Store the output somewhere private, outside a Git checkout.

```sh
python3 scripts/capsule.py pack ~/Downloads/check.json -o ~/record-only.zip
```

That saves **only the check record**. A link in the JSON will still need a working source. To preserve the paper and inputs too, explicitly include each file.

```sh
python3 scripts/capsule.py pack ~/Downloads/check.json ~/Downloads/paper.pdf ~/Downloads/data.csv -o ~/evidence.zip
```

Read the coverage list. If the check has a browser fingerprint, the tool names matching attachments or warns if none matches. That warning concerns coverage. The ZIP can still pass its own integrity check. The second example keeps the record, a PDF and a CSV. Copy the printed 64-character **ZIP SHA-256** to a separate trusted location, such as a lab notebook. Keep another copy of the ZIP on a different device. The tool refuses to overwrite an existing output.

## Verify later

```sh
python3 scripts/capsule.py verify ~/evidence.zip
```

This checks the archive layout, the record schema and the size and SHA-256 of every listed file. A missing, extra or changed file, malformed JSON, unexpected archive entry or mismatch yields a nonzero exit status. Keep a suspect copy intact and try a backup.

If someone replaces both a file and its manifest entry, the bundle can still be internally consistent. Compare the whole ZIP with the hash you saved independently. Replace `SAVED_HASH` below.

```sh
python3 scripts/capsule.py verify ~/evidence.zip --sha256 SAVED_HASH
```

A match establishes byte integrity relative to that hash. The publisher, authorship, permission to share, relation of each attachment to the paper, and scientific claims all need separate checks. An older record may predate corrections or retractions. A local capsule creates no public submission or review.

## File format and privacy

- `check.json` preserves the browser export byte for byte. It must be a UTF-8 JSON object with `"schema": "open-review/check-1"` and a nonblank `identifier` string. Other fields are preserved. The tool does not resolve the identifier.
- Files use names like `files/001.pdf` and `files/002.csv` in argument order. The packer keeps a small set of common suffixes and uses `.bin` otherwise. It omits original filenames, directory paths, permissions and timestamps. Keep a separate private mapping if filenames matter for a rerun.
- `manifest.json` uses `open-review/capsule-1`. Its `files` object maps each stored record or attachment name to `bytes` and a lowercase hexadecimal `sha256`. The ZIP digest is kept separately.
- Select regular files only. Limits are a 4 MiB record, 64 attachments and 1 GiB in total for the record and attachments. The verifier accepts this uncompressed capsule format only. Repacking with another ZIP tool can change its layout and hash.
- **The ZIP is unencrypted.** File contents, embedded metadata and the export may identify you or contain sensitive data. Inspect them before sharing. Local paths can also remain in your shell history. Treat every attachment as untrusted even after a successful integrity check.
