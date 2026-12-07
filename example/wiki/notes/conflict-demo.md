---
title: Conflict demo
description: A note carrying a two-sided conflict — what the mark looks like when the generator refuses to pick a winner.
seo_description: How a two-sided conflict reads in a note, and why neither figure is marked as the wrong one.
sources:
  - "Annual report 2024, table 4 (read 2026-12-07)"
  - "Annual report 2025, table 4 (read 2026-12-07)"
---

# Conflict demo

The same line item, reported twice, disagreeing:

CONFLICT: revenue of 42.1m for FY2024, per the 2024 report (2025-03-14) vs revenue of 41.8m for FY2024, per the 2025 report (2026-03-12)

Neither figure is wrong, and neither is retired here. The later report restated
the earlier one; the earlier one still says what it said. Picking the newer
number would make the disagreement invisible — the reader would get one value
with the confidence of two sources behind it.

`CONFLICT:` is a plain line of prose, not markup: the generator renders it
verbatim, publishes the note, and never resolves the two sides (ADR-0003 in
`docs/adr/`). What the build *does* check is the shape — a mark must name two
sides, each dated, which is why both figures above carry the date of the report
that printed them. A mark with one side is a claim in costume, and it fails.
