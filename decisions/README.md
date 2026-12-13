# Decisions

A finding in `findings/` is **in review** until a file for it appears here.

Maintainers record one file per finding, `decisions/<finding id>.yml`:

```yaml
finding: FND-0012-handle
outcome: accepted            # accepted | accepted-narrower | rejected | contested
weight: minor
rule: quorum-1               # quorum-1 | quorum-2 | quorum-3 | maintainer
reviews_counted:
  - REV-FND-0012-handle--reviewer1
  - REV-FND-0012-handle--reviewer2
human_expert:                # required for major and critical
decided_on: 2026-12-20
note: one line
```

Rejected findings are moved to `graveyard/` with the reason. A list of what has been ruled out is itself an output.
