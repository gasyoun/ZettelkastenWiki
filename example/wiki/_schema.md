# Note schema — `zettelkastenwiki`

_Created: 07-12-2026 · Last updated: 07-12-2026_

The contract a note is written against. This file is **not a note**: `load_catalog`
walks `wiki_root/<group>/` only, so a file sitting at the wiki root is never
loaded, never published and never indexed. It exists to be read — by an author,
by an agent, and by whatever validates the notes next.

Copy this file to the root of your own `wiki_root` and edit the group list.

## Where a note lives

```
<wiki_root>/<group>/<name>.md
```

The **group** comes from the directory — or from that group's `source_dir` — and
never from frontmatter. A note cannot declare itself into a group, which is why
moving a file between groups changes its URL.

## Frontmatter fields the loader reads

Every field is optional; the third column is what happens when it is absent.

| Field | Type | Absent → |
|---|---|---|
| `title` | string | first `# H1` when `title_from_h1` is on, else the filename stem |
| `slug` | string | `slug_overrides`, then a transliteration of the stem; collisions get `-2`, `-3` |
| `seo_title` | string | `title` + `seo_title_suffix` |
| `seo_description` | string ≤160, unique site-wide | an excerpt of the body, truncated at 155 |
| `og_image` | string (path or URL) | the site default, or none when OG cards are off |
| `aliases` | list of strings | no aliases; the note is found by title and slug only |
| `section` | string | the note is not grouped into a section on its home page |
| `source_type`, `teacher`, `track` | string | empty; used by consumer-specific home layouts |
| `indexable` | bool, default `true` | the page is indexable — and a reader opening the built site cannot see it at all |
| `legacy_source` | string | no legacy path recorded |
| `last_updated` | `YYYY-MM-DD` | the last git commit date for that file, when `git_recency` is on |
| `status` | string, first word wins | the group name is used as the bucket key |
| `testimonial` | mapping with `author` **and** `text` | no testimonial; a half-filled block is dropped, never attributed |
| `cta_primary`, `cta_secondary` | `Label\|URL` | `SiteConfig.default_cta_primary` / `default_cta_secondary` |
| `alt_<lang>` | string, slug of the translation | no hreflang pair — and both sides must carry it or the pair is dropped |
| `description` | string, not length-capped | the catalog line falls back to `seo_description`; `testing.notes_missing_description()` lists the degraded set |
| `sources` | list of scalar strings, one citation per entry | no Sources block; in a `sourced` group the build fails — elsewhere nothing says the note is unsourced |
| `verified` | string containing a date, ideally `YYYY-MM-DD, how` | no Verified line; in a `sourced` group an undated value fails |
| `supersedes` | list of scalars (note slugs) | no Supersedes section; in a `sourced` group a body that narrates a replacement without this field fails, and this field without a dated trace fails too |

**Not frontmatter:** the page language. It comes from `GroupSpec.lang`, falling
back to `SiteConfig.language`. Writing `lang:` into a note does nothing.

## Links

- `[[note]]` — a note in the same group.
- `[[note|label]]` — the same, with display text.
- `[[../other-group/note]]` — across groups.

Resolution is against the group-scoped `rel_path`, then the slug. A bare stem
that matches two notes in a recursive tree is rejected rather than picked
arbitrarily; an unresolvable link points home instead of rendering a dead one.
Only wikilinks feed the backlink index — Markdown `.md` links are checked by the
link invariant but do not create "Referenced by" entries.

## What the build checks

`zettelkastenwiki.testing.run_all()` asserts, against the built output:

1. every internal link resolves;
2. every OG image referenced exists;
3. every description is unique and ≤160 characters;
4. every page has exactly one `<h1>`;
5. every canonical points at itself;
6. every hreflang pair is reciprocal;
7. every JSON-LD block parses;
8. the sitemap covers every page;
9. the search index exists and is well-formed.

And, **only for groups declared `GroupSpec(sourced=True)`**, against the catalog
rather than the HTML — because that is where the data still is:

10. every note in the group cites at least one source, and a `verified:` value
    contains a date;
11. every `CONFLICT:` mark is two-sided, each side dated;
12. `supersedes:` and a dated "was X until Y" trace imply each other.

A group that does not set `sourced` is checked by 1–9 exactly as before. That
is the whole opt-in: one flag, no per-note configuration, no change on upgrade.

### The two conflict shapes

```
CONFLICT: <side A, dated> vs <side B, dated>
CONFLICT: <side A, dated>; <side B, dated>
```

```
CONFLICT:
- <side A, dated>
- <side B, dated>
```

` vs ` and `;` are both accepted inline separators. A side is *dated* when it
carries a date and something to date — `2024-01-01 vs 2025-01-01` is rejected,
`42.1m (2025-03-14) vs 41.8m (2026-03-12)` is accepted. A bare year counts: an
edition is dated by its year, and "Whitney 1889" is a dated side.

## What no invariant can check

The three truth-maintenance checks verify **shape, not truth**. No code path
compares a claim against the source it cites, and none should: that judgement
needs a reader. What remains authoring discipline:

- **A citation that supports the sentence.** The build knows a source exists,
  not that it says this. A citation pointing at the wrong page passes every
  check and is still a lie.
- **A conflict that is really a conflict.** Two dated sides can be two
  misreadings of one document. The build cannot tell a disagreement from a
  misunderstanding, and it never picks a winner either way (ADR-0003).
- **A trace that explains the change.** "was 40 until 2026-12-07" satisfies the
  pattern; whether the reader now understands why is not machine-checkable.

The one thing that *is* enforced: none of these failures can happen silently in
a `sourced` group. Each leaves a build error naming the note and the line.

## What a reader of the built site can see

`zettelkastenwiki.read.open_site(out)` opens `search.json`, so the index — not
the Markdown — decides what a reader can find:

| What the site was built with | What a reader can answer |
|---|---|
| default (`full_text_search=False`) | a question about a title, an alias, or a note's **opening line** (the `excerpt` is body text either way) |
| `full_text_search=True` | anything in the note body, up to `body_search_chars` per note |
| a note with `indexable: false` | nothing — it is absent from the index, and therefore invisible to a reader, though its page still exists |

A miss is reported with a verdict, not as absence: `not_covered` means the body
is indexed and nothing matched; `no_body_text` means the index holds titles and
excerpts only, so the honest answer is "cannot tell from the site", and a
grounded reader should say that rather than "the wiki does not cover X".

_Dr. Mārcis Gasūns_
