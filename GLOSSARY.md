# GLOSSARY — canonical vocabulary for `zettelkastenwiki`

_Created: 07-12-2026 · Last updated: 07-12-2026_

**This file holds definitions, not facts.** Where the code, `CLAUDE.md` or a test
already defines a term, that definition stands and the entry here points at it.
The glossary aggregates; it does not supersede. An entry is added when a word is
used in two senses in the same conversation — not to restate the README.

**How to read an entry.** `Means:` the working definition. `Not:` the confusion
to avoid. `Canonical in:` the file that is authoritative if this page and the
code ever disagree. Terms are grouped by concern, not alphabetically.

---

## A. The note and where it lives

### note
**Means:** one Markdown file with YAML frontmatter, loaded by `load_catalog()`
into a `Note` and published as one page.
**Not:** a rendered page. A note is the input; the page is the output. One note
can produce a page plus entries in `search.json`, the sitemap and the JSON-LD
graph.
**Canonical in:** `zettelkastenwiki/catalog.py` (`Note`).

### group
**Means:** a `GroupSpec` — at once a directory, a nav section, a URL prefix, a
JSON-LD type and a home-page block.
**Not:** a folder. A group's files may live anywhere via `source_dir`, and two
groups may share one directory with different patterns.
**Canonical in:** `zettelkastenwiki/config.py` (`GroupSpec`).

### wiki_root
**Means:** the single directory a `SiteConfig` points at; every group directory
is resolved relative to it.
**Not:** the repo root. In this repository `example/wiki/` is a wiki root; the
package itself has none.
**Canonical in:** `zettelkastenwiki/catalog.py:load_catalog`.

### source_dir
**Means:** an optional per-group override of where that group's `.md` files
physically sit, relative to `wiki_root`; empty means "use the group name".
**Not:** a copy step. Ingest reads in place; nothing is moved or duplicated.
**Canonical in:** `GroupSpec.source_dir`, `catalog.py`.

### rel_path
**Means:** the group-scoped identity of a note (`<group>/<path inside group>`),
used for wikilink resolution, backlinks and slug derivation.
**Not:** the filesystem path. Two notes in different source trees can share a
`rel_path` shape but never a `rel_path`, because the group prefix differs.
**Canonical in:** `catalog.py` (`Note.rel_path`).

### slug
**Means:** the URL segment, resolved in this order: frontmatter `slug` →
`SiteConfig.slug_overrides` → transliteration of the filename stem. Collisions
get a numeric suffix rather than overwriting.
**Not:** the title, and not necessarily the filename.
**Canonical in:** `catalog.py:note_slug`.

---

## B. Links and discovery

### wikilink
**Means:** `[[target]]`, `[[target|label]]` or `[[../group/target]]` inside a
body, resolved against the catalog at build time.
**Not:** a Markdown link. Markdown links are resolved by the link invariant but
are not part of the wikilink graph; only wikilinks feed the backlink index.
**Canonical in:** `zettelkastenwiki/markdown.py`.

### backlink
**Means:** a reverse edge, rendered per note as "Referenced by", derived from
the link graph at build time.
**Not:** an authored list. Nothing in frontmatter can declare a backlink; if
the link disappears, so does the entry.

### alias
**Means:** an alternative name in frontmatter `aliases:`, indexed for search and
link resolution so an old term still finds the note.
**Not:** a redirect. Aliases do not create URLs.

### catalog line
**Means:** one line per note in a generated index — title, then the note's
`description` — rendered by `home_style="catalog"` and grouped by group.
**Not:** the status home (`status_home`), which buckets by workflow state, and
not the nav, which lists groups rather than notes.
**Canonical in:** `site.py:_home_sections`.

### description
**Means:** an optional frontmatter field saying what a note covers **and when to
read it** — written for a reader deciding whether to open the file. Rendered in
the catalog line and nowhere else.
**Not:** `seo_description`. That one is capped at 160 characters, must be unique
site-wide and exists for a search result. See [ADR-0001](docs/adr/0001-description-is-not-seo-description.md).

### provenance block
**Means:** the Sources / Verified / Supersedes section rendered below a note's
body from `sources`, `verified` and `supersedes` frontmatter (ADR-0002). Absent
fields mean the block is absent — there is no flag.
**Not:** a citation written in prose. Prose is readable; the block is the
machine-checkable record.

### CONFLICT: mark
**Means:** a line of a note body beginning `CONFLICT:`, naming two sides of a
disagreement, each with its own date. Rendered verbatim; never resolved by the
generator (ADR-0003). Two shapes are accepted — inline
(`CONFLICT: <A, dated> vs <B, dated>`, separator ` vs ` or `;`) and block (a
bare `CONFLICT:` followed by two or more dated list items).
**Not:** a note-level status, and not a quarantine. A note carrying one is
published, indexed and linked like any other.

### trace
**Means:** the sentence a correction leaves behind — `was X until <date>, per
<source>` — paired with `supersedes:` frontmatter. One without the other is the
failure `assert_no_silent_supersede` exists to catch.
**Not:** a changelog line. A trace sits in the note that now holds the value,
where a reader meeting the new figure also meets the old one.

---

## C. Publishing and checking

### invariant
**Means:** a check in `zettelkastenwiki/testing.py` — links resolve, one
`<h1>`, self-canonical, reciprocal hreflang, JSON-LD parses, sitemap covers
pages, search index exists. All but three run against the **built output**.
**Not:** a unit test. Unit tests exercise the package; invariants exercise a
consumer's site, and consumers import them via `run_all()`.

### truth-maintenance check
**Means:** the three invariants that read the **catalog** rather than the built
HTML — `assert_facts_cite_sources`, `assert_conflicts_have_two_sides`,
`assert_no_silent_supersede`. They check the shape of provenance and of
disagreement, which frontmatter and body text record and the rendered page
escapes away.
**Not:** a fact-checker. Nothing compares a claim against its source. They
check that a note says where it came from, that a conflict has two dated sides,
and that a correction leaves a dated trace — whether the source actually says
what the note claims is still a reader's job.

### sourced group
**Means:** a `GroupSpec(sourced=True)` group, whose notes are subject to all
three truth-maintenance checks, so every note in it must cite at least one
source.
**Not:** a group that happens to contain notes carrying `sources:`. The flag is
the promise; one field on one note does not bind its neighbours, and no site
that leaves the flag alone is checked any differently than before.

### parity gate
**Means:** the byte-level golden diff against ORS-FAQ's live output, used while
the generator was extracted; it is why CSS class names and renderer output are a
compatibility surface.
**Not:** a general regression policy. It governed the migration and it still
explains why additive-only is the rule in `shell.py`.

### defaults layer
**Means:** the v0.2.0 opt-in (`title_from_h1`, `source_filter`, `<h1>`
injection) that lets frontmatter-less Markdown already sitting in a repo publish
with zero per-file edits.
**Not:** a fallback for badly written notes. It exists for docs written for
another tool, not for skipping frontmatter on new ones.

### consumer
**Means:** a site that imports the package — ORS-FAQ, kosha, SamudraManthanam,
SanskritLexicography, the private Uprava memory site.
**Not:** a reader of a published site. A consumer is a build, not an audience.
Nor is it the *reader* in `zettelkastenwiki.read` — that one consumes the built
site and never imports the generator.

### reader
**Means:** a program that opens a **built** site through `search.json` —
`read.open_site(out).search(...)`, `.page(url)`, `.source(url)` — to answer a
question about it. An agent answering "what does the wiki say about X" is a
reader.
**Not:** a consumer (which builds) and not a browser (which renders). A reader
sees exactly what the site published, including what was left out: an
`indexable: false` note is invisible to it, and a miss is reported with the
reason, not as absence.
**Canonical in:** `zettelkastenwiki/read.py`.

### coverage verdict
**Means:** what `Site.coverage(query)` returns about a miss — `found`,
`not_covered` (the body is indexed and nothing matched: the wiki really does not
cover it), or `no_body_text` (only titles/excerpts are indexed: **cannot tell**).
**Not:** a score. A verdict of `no_body_text` is not a weaker "no"; it is the
statement that the index cannot answer, and a grounded reader must not turn it
into "в вики про X ничего нет".

### ingest
**Means:** reading `.md` files from a group's directory at build time, in place,
without copying them into the site tree.
**Not:** an import that rewrites notes. Ingest never modifies its sources.

---

## D. Two words this estate overloads

### hook
**Means:** a callable on `Hooks` — `head_extra`, `body_top`, `note_extras`,
`home_body`, `card_visual` and friends — that injects markup into the shell.
**Not:** a git hook and not an agent hook. This repo also has `.githooks/`
(secret gate) and agent harness hooks elsewhere in the estate; in the package,
"hook" means `Hooks` and nothing else.
**Canonical in:** `zettelkastenwiki/config.py` (`Hooks`).

### memory site
**Means:** the v0.3.0–v0.6.0 use case — multi-root ingest of a commit-heavy
repo's own memory files (handoffs, `.ai_state.md`, roadmaps) into a searchable,
recency-ordered, backlinked site.
**Not:** a Zettelkasten. Atomic linked notes are the other use case; a memory
site is a chronologically weighted archive, and the two should not be merged
into one group taxonomy without saying so.

---

_Dr. Mārcis Gasūns_
