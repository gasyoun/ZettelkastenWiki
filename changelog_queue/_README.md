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

Two places, the same two commands.

**Locally, before the commit exists** — once per clone:

```bash
pip install pre-commit && pre-commit install
```

`.pre-commit-config.yaml` wires both checks as `repo: local` hooks, so a
violation is reported by the commit that introduces it rather than by CI
minutes later. They are the only hooks that run on every commit whatever the
file list: a changelog entry is not a filename.

**In CI**, on every pull request, `.github/workflows/changelog-queue.yml` runs

```bash
python scripts/changelog_queue_gate.py --queue              # fragments are well-formed
python scripts/changelog_queue_gate.py --base origin/main   # no direct [Unreleased] bullets
```

The second check is comparative: only lines **added** to the `[Unreleased]`
zone are flagged, so a branch written before this convention still lands.

### Flushing is exempt

`--consume` writes fragment lines into that zone by definition, so the gate
excuses them — but only them, and only when the fragment is deleted in the same
commit. The match is against the fragment's **base** blob, so editing a
fragment and then deleting it does not widen the exemption, and deleting a
fragment never launders a hand-written bullet. Without this the release ritual
would be blocked by the gate that exists to protect it (found by adding the
pre-commit hook, 07-12-2026).
