# Description is not seo_description

_Created: 07-12-2026 · Last updated: 07-12-2026_

**Status: accepted (MG, 07-12-2026 — implemented by wave B, #25; accepted on owner instruction).**

## Context

A note has exactly one description field today: `seo_description`, capped at 160
characters and required to be unique site-wide by `assert_unique_descriptions`.
It has exactly one consumer: a search result, where the string is truncated by
someone else's layout.

A second consumer has appeared. An agent — or a human skimming a generated index
— decides whether to open a note *before* reading it, and needs a sentence
answering "what does this cover, and when should I read it". That sentence is
routinely longer than 160 characters and is worthless in a SERP, because it
describes the note's role rather than selling it. Compressing it into the SEO
field produces the generic string the invariant was designed to prevent.

## Decision

`description` is a separate, optional frontmatter field.

- `seo_description` keeps its contract: ≤160 characters, unique, one per page,
  rendered into `<meta>` and the OG card. Its invariant is unchanged.
- `description` is not length-capped, not required to be unique, and is never
  written into `<meta>`.
- The generated catalog line renders `description`. When it is absent the line
  falls back to `seo_description` and is marked as degraded in the build log —
  never silently invented from the body.

## Consequences

- A note that matters to an agent carries two description fields. That is the
  cost, and it is the price of having two audiences with incompatible formats.
- `assert_unique_descriptions` stays as it is. No second uniqueness rule is
  added: two notes may legitimately describe the same topic from different
  angles, and forcing them apart would produce worse sentences than duplicates.
- The renderer change is additive — a provenance block on the page, nothing in
  `<head>` — so the ORS-FAQ parity gate is not touched.
- A consumer that never sets `description` loses nothing and breaks nothing;
  the degradation is visible in the build log rather than silent.

**Amendment (implementation, 07-12-2026).** "Visible in the build log" is
implemented as `testing.notes_missing_description(notes)`, which returns the
degraded set, rather than as a print from `publish()`. The package has no
logging facility and this repo's diagnostics live in `testing.py`, so a consumer
calls the helper and decides whether to print, warn or gate on it. Same
information, and no new side effect in the build path. The helper stays out of
`run_all()`: a site with no catalog does not need descriptions at all.

## Alternatives considered

- **Reuse `seo_description`.** Rejected: the 160-character cap is the whole
  point of the SEO field, and "when to read this" does not compress into it
  without becoming a generic phrase that also fails the uniqueness invariant.
- **Derive it from the body excerpt** (`markdown_excerpt`). Rejected: an excerpt
  says what the note says, not when to open it, and it duplicates text the
  reader is about to see anyway.

---

_Dr. Mārcis Gasūns_
