# The generator renders conflicts; it never resolves them

_Created: 07-12-2026 · Last updated: 07-12-2026_

**Status: accepted (MG, 07-12-2026 — implemented by wave C; the enforcement
clause is `testing.assert_conflicts_have_two_sides`).**

## Context

Consolidated corpora disagree, and the disagreement is the finding. Two filings
report different EBITDA. A distributional grammar and a generative grammar answer
different questions about the same form, and ranking one against the other is a
category error, not a tie-break.

A renderer is tempted to help: pick the newest source, pick the most-cited one,
or publish a single value and log the rest. Every one of those turns a visible
disagreement into an invisible one. The log is where conflicts go to die — it is
read once, by nobody, and the page that follows carries the false confidence of
a single number.

## Decision

The generator never resolves a conflict.

- A `CONFLICT:` marker is rendered verbatim. A note carrying one is publishable,
  indexable and linkable like any other; it is not quarantined.
- Resolution is an authoring act, and it leaves a trace: `supersedes:` plus a
  dated "was X until Y, per \<source\>".
- No code path in the package chooses between two marked sides — not "newest
  wins", not "first wins", not "most sources wins". A renderer change that
  hides, merges or arbitrates a marked conflict is a regression, not a feature.
- `assert_conflicts_have_two_sides` enforces the shape: a `CONFLICT:` mark must
  be two-sided, each side dated. A one-sided "conflict" is a claim wearing the
  costume, and it fails the build. It applies to groups declared
  `GroupSpec(sourced=True)` — a site that does not opt in is unchanged — and it
  is a shape check only: it compares no sides and picks no winner, which is the
  same stance this ADR states, expressed as code rather than as good
  intentions.

## Consequences

- A published site can show two contradictory figures on purpose. That is the
  correct state and should not be reported as a bug against the generator.
- Newest-wins logic is banned estate-wide, for a reason worth restating: an
  agent's inference must never overrule a decision recorded by the project's
  people, and a later document is not automatically a correction of an earlier
  one.
- Consumers inherit the stance for free. A site that wants a resolved value must
  resolve it in its source notes, where the trace survives, not in `SiteConfig`.
- Cost: a reader can meet a page that refuses to answer cleanly. That is the
  intended reading experience, not a defect to be smoothed over.

## Alternatives considered

- **Fail the build on any conflict.** Rejected: it makes the honest state
  unpublishable, and the practical effect is that authors delete one side to get
  a green build.
- **Auto-pick the newest source.** Rejected: newest is not the same as right.
  Different evidence classes are never ranked — a distributional §-number cannot
  overturn a derivation, and a later filing cannot silently retire an earlier
  commitment.
- **Render the resolved value and log the conflict.** Rejected: see above. The
  log is not a reader.

---

_Dr. Mārcis Gasūns_
