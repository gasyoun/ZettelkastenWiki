"""Reusable site-invariant checks — the ported crown jewel of the ORS-FAQ
test suite. Import these in any consumer's pytest and run them against a
built site:

    from zettelkastenwiki import publish
    from zettelkastenwiki.testing import run_all

    def test_site_invariants(tmp_path):
        out = publish(CONFIG, tmp_path / "site")
        run_all(out, CONFIG)

Each ``assert_*`` raises ``AssertionError`` with a list of offending pages;
``run_all`` runs every applicable invariant.

Two of them take a **catalog** rather than a built site: the truth-maintenance
checks (:func:`assert_facts_cite_sources`,
:func:`assert_conflicts_have_two_sides`, :func:`assert_no_silent_supersede`)
read frontmatter and body text, which is where the data lives — the built HTML
has already escaped and reflowed it. They apply only to groups that opted in
with ``GroupSpec(sourced=True)``, so a site that does not set the flag is
checked exactly as before.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .catalog import load_catalog
from .config import SiteConfig

_LINK_RE = re.compile(r'href="([^"]+)"')
_OGIMG_RE = re.compile(r'<meta property="og:image" content="([^"]+)"')
_DESC_RE = re.compile(r'<meta name="description" content="([^"]*)"')
_CANON_RE = re.compile(r'<link rel="canonical" href="([^"]+)"')
_H1_RE = re.compile(r"<h1\b")
_LDJSON_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)
_HREFLANG_RE = re.compile(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)"')

#: A conflict mark (ADR-0003): ``CONFLICT:`` at the start of a line, optionally
#: behind a list bullet or a blockquote marker.
_CONFLICT_RE = re.compile(r"^[ \t]*(?:[-*+][ \t]+|>[ \t]*)?CONFLICT:[ \t]*(.*)$", re.MULTILINE)
#: Separators that can split a one-line conflict into its two sides. The schema
#: documents `` vs `` and ``;``; the others are tolerated spellings.
_SIDE_SEPARATORS = (" vs. ", " vs ", " | ", "; ")
#: A date precise enough to date a claim: ISO, day-first (the estate's
#: ``07-12-2026`` house style), dotted, or a bare year (editions are dated by
#: year — "Whitney 1889" is a dated side).
_DATE_RE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{2}-\d{2}-\d{4}|\d{4}-\d{2}|\d{2}\.\d{2}\.\d{4}|\d{4})\b"
)
#: The dated trace a correction leaves (ADR-0002): "was X until Y". Spans a
#: line break (prose wraps) but never a sentence break before "until" — that
#: would be another claim. A sentence break is a full stop *followed by space*,
#: not a bare period: "was 40.0m until" must not be read as two sentences.
#: The trailing window is where the date lives ("until 2026-12-07"), and is
#: generous on purpose — a false pass here costs less than failing an author
#: who wrote the trace correctly.
_TRACE_RE = re.compile(r"\bwas\b(?:(?!\.\s)[\s\S]){0,240}?\buntil\b[\s\S]{0,80}", re.IGNORECASE)
#: A letter run long enough to be a claim rather than a bare date. One letter
#: is enough: "42.1m (2025-03-14)" says something, "2025-03-14" alone does not.
_WORD_RE = re.compile(r"[^\W\d_]")


def content_pages(output_dir: "Path | str") -> list:
    out = Path(output_dir)
    return [
        p
        for p in sorted(out.rglob("*.html"))
        if 'http-equiv="refresh"' not in p.read_text(encoding="utf-8")
    ]


def _page_url(output_dir: Path, page: Path, config: SiteConfig) -> str:
    rel = page.relative_to(output_dir).as_posix()
    if rel == "index.html":
        return f"{config.base_url}/"
    if rel.endswith("/index.html"):
        return f"{config.base_url}/{rel[: -len('index.html')]}"
    return f"{config.base_url}/{rel}"


def _normalize(url: str, config: SiteConfig) -> str:
    if url.startswith(config.base_url):
        return config.base_path + url[len(config.base_url):]
    return url


def _to_file(output_dir: Path, url: str, config: SiteConfig) -> Path:
    rel = _normalize(url, config)[len(config.base_path):].lstrip("/")
    rel = rel.split("#", 1)[0].split("?", 1)[0]
    if rel == "":
        return output_dir / "index.html"
    if rel.endswith("/"):
        return output_dir / rel / "index.html"
    return output_dir / rel


def assert_internal_links_resolve(output_dir: "Path | str", config: SiteConfig) -> None:
    """Every internal href/content URL on every page maps to an emitted file."""
    out = Path(output_dir)
    missing = []
    for page in content_pages(out):
        text = page.read_text(encoding="utf-8")
        for url in _LINK_RE.findall(text):
            norm = _normalize(url, config)
            if not (norm == f"{config.base_path}/" or norm.startswith(f"{config.base_path}/")):
                continue
            target = _to_file(out, url, config)
            if not target.exists():
                missing.append(f"{page.relative_to(out)} → {url}")
    assert not missing, f"internal links to missing files: {missing[:20]}"


def assert_og_images_resolve(output_dir: "Path | str", config: SiteConfig) -> None:
    """Every og:image URL maps to an emitted PNG (only meaningful when the
    site renders OG cards — ``config.og_images``)."""
    out = Path(output_dir)
    missing = []
    for page in content_pages(out):
        for url in _OGIMG_RE.findall(page.read_text(encoding="utf-8")):
            norm = _normalize(url, config)
            if not norm.startswith(f"{config.base_path}/"):
                continue  # external override
            if not _to_file(out, url, config).exists():
                missing.append(f"{page.relative_to(out)} → {url}")
    assert not missing, f"og:image URLs without files: {missing[:20]}"


def assert_unique_descriptions(output_dir: "Path | str", max_length: int = 160) -> None:
    """Every page has a non-empty, unique meta description ≤ ``max_length``."""
    seen: dict[str, str] = {}
    problems = []
    for page in content_pages(output_dir):
        text = page.read_text(encoding="utf-8")
        match = _DESC_RE.search(text)
        if not match or not match.group(1).strip():
            problems.append(f"{page}: missing description")
            continue
        desc = match.group(1)
        if len(desc) > max_length:
            problems.append(f"{page}: description over {max_length} chars ({len(desc)})")
        if desc in seen:
            problems.append(f"{page}: duplicate description (also on {seen[desc]})")
        else:
            seen[desc] = str(page)
    assert not problems, f"description problems: {problems[:20]}"


def assert_single_h1(output_dir: "Path | str") -> None:
    problems = []
    for page in content_pages(output_dir):
        count = len(_H1_RE.findall(page.read_text(encoding="utf-8")))
        if count != 1:
            problems.append(f"{page}: {count} <h1> elements")
    assert not problems, f"h1 problems: {problems[:20]}"


def assert_canonical_self(output_dir: "Path | str", config: SiteConfig) -> None:
    """Every page's canonical URL points at the page itself."""
    out = Path(output_dir)
    problems = []
    for page in content_pages(out):
        match = _CANON_RE.search(page.read_text(encoding="utf-8"))
        if not match:
            problems.append(f"{page.relative_to(out)}: no canonical")
            continue
        expected = _page_url(out, page, config)
        if match.group(1) != expected:
            problems.append(f"{page.relative_to(out)}: canonical {match.group(1)} != {expected}")
    assert not problems, f"canonical problems: {problems[:20]}"


def assert_reciprocal_hreflang(output_dir: "Path | str", config: SiteConfig) -> None:
    """Every page that declares an alternate points at a page that declares
    one back (crawlers discard non-reciprocal clusters)."""
    out = Path(output_dir)
    problems = []
    for page in content_pages(out):
        own_url = _page_url(out, page, config)
        for lang, href in _HREFLANG_RE.findall(page.read_text(encoding="utf-8")):
            if lang == "x-default" or href == own_url:
                continue
            target = _to_file(out, href, config)
            if not target.exists():
                problems.append(f"{page.relative_to(out)}: hreflang {lang} → missing {href}")
                continue
            back = _HREFLANG_RE.findall(target.read_text(encoding="utf-8"))
            if not any(back_href == own_url for _lang, back_href in back):
                problems.append(f"{page.relative_to(out)}: {href} does not point back")
    assert not problems, f"hreflang problems: {problems[:20]}"


def assert_jsonld_parses(output_dir: "Path | str") -> None:
    problems = []
    for page in content_pages(output_dir):
        for raw in _LDJSON_RE.findall(page.read_text(encoding="utf-8")):
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as exc:
                problems.append(f"{page}: invalid JSON-LD ({exc})")
                continue
            if "@context" not in data or "@type" not in data:
                problems.append(f"{page}: JSON-LD missing @context/@type")
    assert not problems, f"JSON-LD problems: {problems[:20]}"


def assert_sitemap_covers_pages(output_dir: "Path | str", config: SiteConfig) -> None:
    """Every sitemap URL resolves to a page, and the sitemap exists."""
    out = Path(output_dir)
    sitemap = out / "sitemap.xml"
    assert sitemap.exists(), "sitemap.xml missing"
    urls = re.findall(r"<loc>([^<]+)</loc>", sitemap.read_text(encoding="utf-8"))
    assert urls, "sitemap has no URLs"
    missing = [url for url in urls if not _to_file(out, url, config).exists()]
    assert not missing, f"sitemap URLs without pages: {missing[:20]}"


def assert_search_index(output_dir: "Path | str") -> None:
    index = Path(output_dir) / "search.json"
    assert index.exists(), "search.json missing"
    records = json.loads(index.read_text(encoding="utf-8"))
    assert isinstance(records, list)
    empty = [r.get("title", "?") for r in records if not r.get("terms")]
    assert not empty, f"search records without terms: {empty[:10]}"


def notes_missing_description(notes: list) -> list:
    """Notes whose catalog line would fall back to ``seo_description``.

    ADR-0001 keeps the two fields apart: ``description`` answers "what does
    this cover and when should I read it", while ``seo_description`` is capped
    at 160 characters and unique site-wide. A catalog line built from the SEO
    field is therefore *degraded*, not wrong — this returns that set so a
    consumer can print it, warn on it, or gate on it. It is deliberately not
    an assertion: a site with no catalog does not need descriptions at all,
    so it stays out of :func:`run_all`.
    """
    return [n for n in notes if not getattr(n, "description", "")]


def sourced_notes(notes: list, config: SiteConfig) -> list:
    """The notes a truth-maintenance check applies to: those in a group that
    opted in with ``GroupSpec(sourced=True)``.

    One predicate for all three checks on purpose — a group declares the
    standard, and nothing else does. A note that happens to carry ``sources:``
    in a group that never opted in is left alone, because a single field is
    not a promise that every other note in the group makes the same one.
    """
    opted_in = {spec.name for spec in config.groups if spec.sourced}
    return [note for note in notes if note.group in opted_in]


def _conflict_marks(body: str) -> list:
    """``(line_number, inline_text, block_sides)`` for every ``CONFLICT:`` mark.

    Two shapes are recognised, both natural Markdown:

        CONFLICT: <side A, dated> vs <side B, dated>

        CONFLICT:
        - <side A, dated>
        - <side B, dated>

    For the inline form ``block_sides`` is ``None`` and the text still has to be
    split on a separator; for the block form each following non-blank line is
    already one side, so it is returned as a list and never re-split — a
    semicolon inside a side cannot then invent a third one.
    """
    lines = body.splitlines()
    marks = []
    for idx, line in enumerate(lines):
        match = _CONFLICT_RE.match(line)
        if not match:
            continue
        inline = match.group(1).strip()
        if inline:
            marks.append((idx + 1, inline, None))
            continue
        block = []
        for follow in lines[idx + 1:]:
            if not follow.strip():
                break
            block.append(re.sub(r"^[-*+>][ \t]*", "", follow.strip()))
        marks.append((idx + 1, "", block))
    return marks


def _dated_side(part: str) -> bool:
    """A side is dated when it carries a date *and* something to date."""
    if not _DATE_RE.search(part):
        return False
    return bool(_WORD_RE.search(_DATE_RE.sub(" ", part)))


def _sides(text: str) -> list:
    """Split a conflict mark into its dated sides, or ``[]`` when one-sided.

    Tries each documented separator and accepts the first that yields at least
    two non-empty parts which are *all* dated. Trying several is not
    leniency — it is what keeps a semicolon inside one side's prose from
    silently redefining where the sides begin.
    """
    for separator in _SIDE_SEPARATORS:
        parts = [p.strip(" .,;|") for p in text.split(separator)]
        parts = [p for p in parts if p]
        if len(parts) >= 2 and all(_dated_side(p) for p in parts):
            return parts
    return []


def assert_facts_cite_sources(notes: list, config: SiteConfig) -> None:
    """Every note in a sourced group cites at least one source, and a
    ``verified:`` note says *when* it was verified.

    ADR-0002: provenance is frontmatter, not prose. A blank citation is the
    same failure as no citation — it looks like a source and carries nothing —
    and an undated verification cannot be compared against the source's own
    date, which is the only thing that makes it checkable later.
    """
    problems = []
    for note in sourced_notes(notes, config):
        if not [s for s in note.sources if str(s).strip()]:
            problems.append(f"{note.rel_path}: no sources: entry")
        if note.verified and not _DATE_RE.search(note.verified):
            problems.append(f"{note.rel_path}: verified: is undated ({note.verified!r})")
    assert not problems, f"unsourced notes: {problems[:20]}"


def assert_conflicts_have_two_sides(notes: list, config: SiteConfig) -> None:
    """Every ``CONFLICT:`` mark names two sides, each dated (ADR-0003).

    A one-sided "conflict" is a claim wearing the costume: it borrows the
    authority of a disagreement while asserting a single position. The check
    is shape only — it never compares the sides, and a note whose sides
    disagree is in the correct state, not a failing one.
    """
    problems = []
    for note in sourced_notes(notes, config):
        for line_no, inline, block in _conflict_marks(note.body):
            if block is None:
                two_sided = bool(_sides(inline))
            else:
                two_sided = len(block) >= 2 and all(_dated_side(s) for s in block)
            if not two_sided:
                problems.append(f"{note.rel_path}:{line_no}: CONFLICT: is not two dated sides")
    assert not problems, f"one-sided conflicts: {problems[:20]}"


def assert_no_silent_supersede(notes: list, config: SiteConfig) -> None:
    """``supersedes:`` and a dated "was X until Y" trace imply each other.

    Both directions are the same failure. Frontmatter with no trace records a
    replacement without saying what was replaced, so a reader cannot check it.
    A trace with no frontmatter narrates the replacement in prose only, where
    no query can find it — and where the earlier value quietly stops existing.
    The trigger and the evidence are deliberately the same pattern, so there is
    no word list to guess at and no way to satisfy one half with boilerplate.
    """
    problems = []
    for note in sourced_notes(notes, config):
        trace = _TRACE_RE.search(note.body)
        dated = bool(trace and _DATE_RE.search(trace.group(0)))
        if note.supersedes and not dated:
            problems.append(
                f"{note.rel_path}: supersedes {list(note.supersedes)} "
                "with no dated 'was ... until ...' trace"
            )
        elif trace and not note.supersedes:
            line_no = note.body[: trace.start()].count("\n") + 1
            problems.append(
                f"{note.rel_path}:{line_no}: narrates a replacement "
                "but records no supersedes:"
            )
    assert not problems, f"silent supersedes: {problems[:20]}"


def run_all(
    output_dir: "Path | str",
    config: SiteConfig,
    *,
    seo: bool = True,
    catalog: "list | None" = None,
) -> None:
    """Run every applicable invariant. ``seo=False`` skips the public-SEO
    checks (unique ≤160 descriptions) that don't apply to an internal
    AI-memory site — structural invariants (links, single `<h1>`, canonical,
    hreflang, JSON-LD, sitemap, search) still run.

    The truth-maintenance checks run when at least one group is
    ``sourced=True``. The catalog is then read from ``config.wiki_root`` unless
    ``catalog`` is passed — pass it when the notes do not exist on disk (an
    in-memory build) to avoid a second read. A site with no sourced group is
    untouched by all three, and no catalog is loaded for it.
    """
    assert_internal_links_resolve(output_dir, config)
    if config.og_images:
        assert_og_images_resolve(output_dir, config)
    if seo:
        assert_unique_descriptions(output_dir)
    assert_single_h1(output_dir)
    assert_canonical_self(output_dir, config)
    assert_reciprocal_hreflang(output_dir, config)
    assert_jsonld_parses(output_dir)
    assert_sitemap_covers_pages(output_dir, config)
    assert_search_index(output_dir)
    if any(spec.sourced for spec in config.groups):
        notes = catalog if catalog is not None else load_catalog(config)
        assert_facts_cite_sources(notes, config)
        assert_conflicts_have_two_sides(notes, config)
        assert_no_silent_supersede(notes, config)
