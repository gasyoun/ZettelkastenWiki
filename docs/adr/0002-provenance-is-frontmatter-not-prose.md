# Provenance is frontmatter, not prose

_Created: 07-12-2026 · Last updated: 07-12-2026_

**Status: accepted (MG, 07-12-2026 — implemented by wave B, #25; accepted on owner instruction).**

## Context

A consolidated corpus disagrees with itself. Two filings state different EBITDA;
a lexicon and a grammar answer different questions about the same word. The
useful question for a reader is not "what does the wiki say" but "who says so,
when, and what did it say before".

Today provenance can only live in prose — "per the 2024 10-K" — where nothing
checks it, nothing dates it, and a rewrite silently deletes it. A prose citation
is also indistinguishable from an assertion: a reader cannot tell a sourced fact
from a guess wearing a source-shaped sentence.

Whatever we choose has to fit the parser that already exists. `parse_frontmatter`
is deliberately minimal — scalars, `- ` lists, one level of mapping — and it is
not going to grow a YAML engine for this.

## Decision

Provenance is frontmatter data, in three keys:

- `sources:` — a list of **scalar** strings, one citation per entry, each
  carrying enough to re-find the source and the date it was read.
- `verified:` — an ISO date plus how it was verified (`2026-12-07, spot-check
  against the 10-K table 4`), or absent when unverified.
- `supersedes:` — a note slug, or a dated "was X until Y" string.

The generator renders these as a provenance block on the page. Prose citations
remain allowed and remain prose: they are never the machine-checkable record,
and no tool may parse them as one.

## Consequences

- Authoring friction goes up, deliberately. A note that states a fact now has to
  say where the fact came from, or say that it does not.
- No parser change: `sources:` must be `- ` scalars, not a list of mappings. A
  citation is one string, because that is the grammar the loader already reads.
- Three invariants become possible (wave C): every note in a `sourced` group
  cites or is explicitly marked unsourced; a `CONFLICT:` mark names two dated
  sources; a changed headline value carries a `supersedes:` chain or a dated
  "was … until …".
- Existing notes and consumers are unaffected until a group opts in, so this
  stays a default-off feature like every other post-0.1.0 addition.

## Alternatives considered

- **A per-repo `PROVENANCE.md`.** Rejected: it drifts from the notes it
  describes, and it cannot be checked per note, which is the only granularity
  that matters.
- **Markdown footnotes.** Rejected: `markdown.py` does not implement them, and
  adding footnote parsing to a stdlib-only renderer to carry a citation that
  frontmatter already carries is a poor trade.

---

_Dr. Mārcis Gasūns_
