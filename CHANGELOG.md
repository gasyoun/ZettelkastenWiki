_Created: 03-07-2026 · Last updated: 30-11-2026_

# Changelog

At a glance — every feature after v0.1.0 is **opt-in and default-off**, so
existing consumers never change behavior on upgrade:

| Version | Theme | Wave |
|---|---|---|
| 0.6.1 | `write_text()` CRLF/LF hash-determinism fix | 5 |
| 0.6.0 | Status-grouped memory-index home | 5 |
| 0.5.0 | Bare-token (`H###`) auto-linking | 5 |
| 0.4.0 | Git recency ranking + backlinks | 5 |
| 0.3.0 | Multi-root ingest + full-text body search | 5 |
| 0.2.0 | Defaults layer for frontmatter-less Markdown | 4 |
| 0.1.1–0.1.2 | Parity-migration extension points | 2 |
| 0.1.0 | Initial extraction of the ORS-FAQ generator | 1 |

## [Unreleased]
<!-- entries land in changelog_queue/ -- one file per entry via tools/changelog_queue.py, flushed by --consume at release-cut; direct bullets here are blocked by CI (changelog_queue/_README.md) -->

### Fixed

- Package metadata now reports **0.6.2**: `pyproject.toml` and `__version__` still said `0.6.1` after the v0.6.2 cut, so a build from that tag labelled itself as its predecessor. `tests/test_version_consistency.py` now fails when the two declarations disagree.

### Changed

- ADR-0001 and ADR-0002 are **accepted** (07-12-2026): wave B (#25) implements both, so the drafts now describe shipped behaviour. ADR-0003 stays proposed — nothing implements the conflict stance yet.

## [0.6.2] - 2026-11-30
### Added

- Added a root `AGENTS.md` agent-entrypoint stub (H4634): names itself the agent entrypoint, links [CLAUDE.md](CLAUDE.md), points at the [Uprava org standard](https://github.com/gasyoun/Uprava/blob/main/AGENTS.md).

## 0.6.1 — 2026-07-28

Fixes an H1768/H1769-class defect: `site.py`'s single shared `write_text()`
writer used `Path.write_text()` with no `newline=` guard, so
`Path.write_text`'s universal-newline translation made every generated
HTML/JSON/`.htaccess` byte-for-byte host-dependent (CRLF on Windows, LF
elsewhere). Any consumer pinning a sha256 of the generated output (e.g.
`ors_faq/tools/parity_manifest.py`'s cross-machine parity comparison) would
see the hash change with the build host, not the content.

- `write_text()` now writes with `newline="\n"`, pinning LF regardless of
  build host. No consumer-facing hash *semantics* changed — only the
  previously-nondeterministic bytes are now deterministic.
- Added `tests/test_write_text_lf_determinism.py`, a byte-mode (no
  `encoding=`) regression test proven to fail pre-fix on Windows.

## Audit fixes — 2026-07-03

Implemented the repository-audit follow-ups. Validation:
`python -m pytest -q` (58 passed) and
`python example/build.py $env:TEMP\zkwiki-audit-example`.

- Recursive ingest now preserves nested source identity in `Note.rel_path`
  (`group/sub/path.md`) while keeping published URLs slug-based; stem-only
  wikilinks fall back only when the stem is unique.
- Quiz restart handlers no longer interpolate raw `QuizSpec.quiz_id` into
  JavaScript identifiers; non-identifier IDs are sanitized for the window
  handler while DOM IDs retain the escaped original.
- `publish()` now raises `ValueError` before wiping `wiki_root` or one of its
  parent directories.

## Audit notes — 2026-07-03

Repository audit completed with the full test suite and example build green:
`python -m pytest -q` (52 passed) and
`python example/build.py $env:TEMP\zkwiki-audit-example`.

Follow-up items found:

- Recursive ingest identity: `load_catalog()` currently records recursive files
  as `"{group}/{path.name}"`, so duplicate basenames in nested directories share
  one logical `rel_path` even though slugs are auto-suffixed. This can confuse
  wikilink/backlink resolution.
- Quiz ID hardening: `QuizSpec.quiz_id` is escaped for HTML attributes but is
  also inserted into JavaScript identifiers (`window.zkqRestart_{qid}`); IDs
  such as `bad-id` render invalid JavaScript. Validate IDs or derive a safe JS
  symbol separately.
- Publish safety: `publish()` wipes an existing output directory with
  `shutil.rmtree()`. Add guardrails against accidentally targeting the source
  tree, repo root, or a parent directory.

## [0.6.0] — 2026-07-03

**Status-grouped memory-index home** (Wave-5; opt-in, default off).

- **`SiteConfig.status_home`** — render the home as a memory index: a counts
  summary line + one section per status bucket, notes newest-first with
  date + group badges (mirrors the GTD / handoff-registry pattern).
- **`SiteConfig.status_of`** — a `note→bucket-key` classifier (accepts
  `(note)` or `(note, config)`); default reads frontmatter `status` (first
  word) else the note's group.
- **`SiteConfig.status_buckets`** — ordered `(key, label)` pairs for section
  order + display names; unlisted buckets append under their key.
- +4 tests (52 total).

## [0.5.0] — 2026-07-03

**Bare-token auto-linking** (Wave-5 memory increment; opt-in, default off).

- **`SiteConfig.autolink_patterns`** — regexes whose bare-token matches in
  prose become links to the note they name (e.g. `(r"\bH\d{3}\b",)` turns
  "H103" into a link to the `h103-…` handoff). A token resolves to a note
  whose slug equals it, starts with `token-`, or whose filename stem starts
  with `token_`; unresolved tokens stay plain. Tag-aware: never links inside
  existing `<a>`/`<code>`. Auto-linked references also feed the backlink
  graph. `markdown.autolink_target()` / `build_autolinker()` are public.
- +5 tests (48 total).

## [0.4.0] — 2026-07-03

**Git recency + backlinks** (Wave-5 memory increments; opt-in, default off).

- **`SiteConfig.git_recency`** — fills each note's `git_date` (YYYY-MM-DD) and
  `git_author` from `git log` at build time. The date becomes the page's
  "updated" badge when frontmatter has no `last_updated`.
- **`GroupSpec.sort="recency"`** — orders a group's nav/home newest-commit
  first (notes without a date sink to the bottom).
- **`SiteConfig.backlinks`** — a "Referenced by" section per note listing the
  notes that reference it (reverse link graph), newest-first. Resolves
  `[[wikilinks]]` AND Markdown-link targets ending in `<name>.md` (relative
  links and full repo/blob URLs alike), so it works on ordinary Markdown
  corpora, not just wikilink ones.
- `Strings.backlinks_heading`. +6 tests (42 total).

## [0.3.0] — 2026-07-03

**AI-memory sites for commit-heavy repos** (Wave 5). All opt-in, default off.

- **Multi-root in-place ingest** — `GroupSpec.source_dir` / `recursive` /
  `pattern` / `exclude`: a group loads `.md` from any dir of an existing repo
  (e.g. `handoffs/`, `.` for the root) instead of a copied `wiki/`, so the
  published memory tracks the repo as it grows. Slug collisions across roots
  are auto-suffixed.
- **Full-text body search** — `SiteConfig.full_text_search` (+ `body_search_chars`)
  indexes cleaned note bodies into `search.json`; the client search now matches
  body content, not just titles/aliases — the recall win for "have we hit this
  before?". A dedicated body cleaner preserves hyphens/slashes so technical
  terms (`golden-diff`, `bot-kb-sync`, `H103`) stay searchable.
- **`enforce_single_h1`** — guarantees exactly one `<h1>` per page (inject from
  title when none, demote extras to `<h2>`) so arbitrary repo docs stay valid.
- **`testing.run_all(out, config, seo=False)`** — skip the public-SEO checks
  (unique ≤160 descriptions) for internal memory sites; structural invariants
  still run. +6 tests (36 total).

## [0.2.0] — 2026-07-03

**Opt-in defaults layer for frontmatter-less Markdown** (Wave-3 pilot #4, MWS
docs-per-repo probe). All flags default off — no change for existing configs.

- `SiteConfig.title_from_h1` — derive a note's title from its first `# H1`
  when frontmatter has no `title:` (slug/description/aliases already degraded
  to filename / first-paragraph / empty without any flag).
- `SiteConfig.source_filter` — preprocess each body after frontmatter split,
  before title/excerpt derivation (e.g. strip Jekyll `{% raw %}` tags).
- `<h1>` injection: a frontmatter-less doc whose body has no heading gets one
  from its title, preserving the single-`<h1>` invariant.
- `catalog.first_h1()` helper. +7 tests (measured against real MWS reader
  docs: 3 frontmatter-less docs publish into a harness-passing site with
  **zero per-file edits**).

## [0.1.2] — 2026-07-03

Byte-parity refinements from the ORS-FAQ Wave-2 migration (H103):

- Shell whitespace matches the source generator (multi-line shortcuts bar and
  mobile-CTA block); search JS comments restored.
- `mobile_cta` hook output is now trusted verbatim (same contract as the
  shortcuts/nav hooks) — the theme owns escaping.

## [0.1.1] — 2026-07-03

Parity-migration extension points (needed by the ORS-FAQ Wave-2 golden-diff
migration; all additive, no behavior change for existing configs):

- `SiteConfig.css` — full stylesheet override; `strings_by_lang` — per-language
  string tables; lang-aware `format_date` (optional second arg);
  `home_title`/`home_description`/`home_og_image`; `htaccess_content`;
  `extra_search_terms`; `og_group_labels` + `og_options` (footer/home_label).
- New hooks: `note_body_filter`, `nav_override`, `footer_extra`,
  `home_main_jsonld`.

## [0.1.0] — 2026-07-03

Initial extraction from the [ORS-FAQ](https://github.com/gasyoun/ORS-FAQ)
generator (`publish.py` 3,074 lines + `wiki_catalog.py`), per
[H077](https://github.com/gasyoun/Uprava/blob/main/handoffs/archive/H077-Fable_ORS-FAQ_zettelkastenwiki_phase1_extraction_03.07.26.md).

- Core: configurable-groups catalog, Markdown + `[[wikilink]]` rendering,
  page shell with render hooks, nav, client-side search, sitemap, robots,
  JSON-LD (article/faq/course/webpage + breadcrumbs + WebSite/SearchAction),
  reciprocal hreflang, canonical URLs, optional `.htaccess`.
- i18n: `Strings` table (English defaults, zero brand literals in core),
  pluggable date formatter, per-group `lang`.
- Data-driven quiz engine (`QuizSpec`, router + scored modes) replacing the
  twelve hand-copied ORS quiz templates; restart handlers window-global.
- `zettelkastenwiki.testing` — reusable invariant harness (links resolve,
  unique descriptions ≤160, single `<h1>`, self-canonical, reciprocal
  hreflang, JSON-LD parses, sitemap coverage, search index, OG resolution).
- Optional `[og]` extra: branded 1200×630 OG card PNGs with a
  content-addressed render cache.
- Example site fixture (three home styles, hreflang pair, themed strings,
  hooked quiz) built and smoked in CI; 23-test suite.
- Release workflow via PyPI Trusted Publishing (first publish gates on the
  owner's PyPI publisher setup).

_Dr. Mārcis Gasūns_
