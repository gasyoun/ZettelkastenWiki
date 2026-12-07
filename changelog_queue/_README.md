# `changelog_queue/` — one file per changelog entry

_Created: 07-12-2026 · Last updated: 07-12-2026_

`CHANGELOG.md` keeps released history. The next release's entries are staged
**here**, one file each, so two branches never edit the same line of the same
file. Direct bullets under `## [Unreleased]` are blocked by CI.

## Writing an entry

```bash
python tools/changelog_queue.py --append "- **scope: what shipped.** Why it matters, links."
python tools/changelog_queue.py --list
```

The writer validates the fragment and names it
`YYYY-MM-DD-HHMMSS-<slug>.md` (pinned to MSK so ordering is the same on every
machine). Two entries in the same second get a numeric suffix instead of
overwriting each other.

## Shape: a bullet list, not a document

A fragment is **only** `- ` bullets and two-space continuation lines. No
heading, no `_Created:_` line, no byline — the flush copies every non-blank
line verbatim into `CHANGELOG.md`, so a heading would end up inside a released
version section.

```markdown
- **catalog: one line per note.** `home_style="catalog"` renders the
  description under each title; ADR-0001 explains the second field.
```

Files whose name starts with `_` are notes like this one, never entries: they
are skipped by `--list`, `--validate` and `--consume`.

## Cutting a release

```bash
python tools/changelog_queue.py --consume --dry-run   # what would move
python tools/changelog_queue.py --consume             # flush + delete fragments
```

`--consume` inserts the bullets under `## [Unreleased]` in one edit and deletes
the consumed fragments. It does **not** promote the section to a version
heading — that is still the release ritual in `CLAUDE.md`. A malformed fragment
is named and skipped, never silently dropped and never allowed to block the
others.

## Enforcement

`.github/workflows/changelog-queue.yml` runs both checks on every pull request:

```bash
python scripts/changelog_queue_gate.py --queue              # fragments are well-formed
python scripts/changelog_queue_gate.py --base origin/main   # no direct [Unreleased] bullets
```

The second check is comparative: only lines **added** to the `[Unreleased]`
zone are flagged, so a branch written before this convention still lands.
