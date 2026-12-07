---
title: Catalog demo
description: How a generated index line reads — what this note covers, and when you should open it.
seo_description: A note carrying a catalog description, sources, a verification date and a supersede chain.
sources:
  - "docs/adr/0001-description-is-not-seo-description.md (read 2026-12-07)"
  - "docs/adr/0002-provenance-is-frontmatter-not-prose.md (read 2026-12-07)"
verified: 2026-12-07, rendered by the CI smoke build
supersedes:
  - catalog-draft
---

# Catalog demo

This note exists to be looked at rather than read. It carries the three fields
wave B added, and each one shows up somewhere different:

- `description` is **not** on this page at all. It appears on the home page, as
  the line under this note's title, and it is the only field written for someone
  deciding whether to open the note. The search-result snippet comes from
  `seo_description` instead — see `[[../guides/writing-notes]]`.
- `sources` and `verified` render below the body as a **Sources** block. They
  are the machine-checkable record of where a fact came from, which is why they
  are frontmatter and not a footnote.
- `supersedes` is the trace a correction leaves behind: this note was a stub
  until 2026-12-07, per `[[../guides/writing-notes]]`, and the earlier wording
  is replaced rather than deleted. The `notes` group is `sourced=True`, so
  `testing.run_all()` checks that trace and the two fields above.

A note with none of these fields renders exactly as it did before wave B — the
feature is off by construction, not by a flag.
