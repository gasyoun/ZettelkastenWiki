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
| `indexable` | bool, default `true` | the page is indexable |
| `legacy_source` | string | no legacy path recorded |
| `last_updated` | `YYYY-MM-DD` | the last git commit date for that file, when `git_recency` is on |
| `status` | string, first word wins | the group name is used as the bucket key |
| `testimonial` | mapping with `author` **and** `text` | no testimonial; a half-filled block is dropped, never attributed |
| `cta_primary`, `cta_secondary` | `Label\|URL` | `SiteConfig.default_cta_primary` / `default_cta_secondary` |
| `alt_<lang>` | string, slug of the translation | no hreflang pair — and both sides must carry it or the pair is dropped |
| `description` | string, not length-capped | the catalog line falls back to `seo_description`; `testing.notes_missing_description()` lists the degraded set |
| `sources` | list of scalar strings, one citation per entry | no Sources block; the note is unsourced, and nothing in the build says otherwise |
| `verified` | string, ideally `YYYY-MM-DD, how` | no Verified line |
| `supersedes` | list of scalars (note slugs or a dated "was X until Y") | no Supersedes section — a correction then leaves no trace |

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

## What no invariant can check

Three rules are authoring discipline, not build checks — see
[ADR-0002](../docs/adr/0002-provenance-is-frontmatter-not-prose.md) and
[ADR-0003](../docs/adr/0003-generator-renders-conflicts-never-resolves.md):

- **Cite, or say you did not.** A fact with no `sources:` entry is marked
  unsourced; it is not left looking sourced.
- **A conflict keeps both sides, dated.** `CONFLICT: <A, date> says …; <B, date>
  says …`. A one-sided conflict is a claim.
- **A correction keeps its history.** `was X until <date>, per <source>`, plus
  `supersedes:` when the earlier note still exists.

_Dr. Mārcis Gasūns_
