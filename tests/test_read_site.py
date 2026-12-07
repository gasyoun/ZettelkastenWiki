"""The consumer side: reading a built site back through `search.json`.

These tests build a real site with `publish()` and read it with
`zettelkastenwiki.read` — no fixtures faked by hand, because the thing under
test is precisely that the two halves agree about the file format.
"""

import json

import pytest

from zettelkastenwiki import GroupSpec, SiteConfig, publish
from zettelkastenwiki.read import Hit, catalog_lines, open_site

# Built rather than written as a literal: on this box a `\n` inside a tool-written
# test file arrives as the two characters `/` and `n`, which turns a frontmatter
# list into the scalar "/n  - A-note" and makes the fixture lie about the format.
NL = chr(10)


def _fm(*lines: str) -> str:
    return NL.join(lines) + NL


def _site(tmp_path, *, full_text=False, indexable=True):
    root = tmp_path / "wiki"
    (root / "notes").mkdir(parents=True)
    (root / "notes" / "alpha.md").write_text(
        _fm(
            "---",
            "title: Alpha",
            "seo_description: The first note.",
            "aliases:",
            "  - A-note",
            "---",
            "",
            "# Alpha",
            "",
            "This note explains provenance and how a source is recorded.",
            "",
            "A paragraph long enough that the excerpt stops before the end of the",
            "note, so a word placed here is genuinely outside the index when",
            "full-text search is off. " + ("padding " * 40),
            "",
            "The word antidisestablishmentarianism appears only down here.",
            "",
        ),
        encoding="utf-8",
    )
    (root / "notes" / "beta.md").write_text(
        _fm(
            "---",
            "title: Beta",
            "seo_description: The second note.",
            f"indexable: {'true' if indexable else 'false'}",
            "---",
            "",
            "# Beta",
            "",
            "A note about conflict, with nothing else in it.",
            "",
        ),
        encoding="utf-8",
    )
    config = SiteConfig(
        base_url="https://example.org",
        site_name="KB",
        wiki_root=root,
        groups=(GroupSpec(name="notes", home_style="list"),),
        full_text_search=full_text,
    )
    out = tmp_path / "out"
    publish(config, out)
    return root, out


# --- opening ---------------------------------------------------------------


def test_open_reads_every_indexable_note(tmp_path):
    _, out = _site(tmp_path)
    site = open_site(out)
    assert sorted(r["title"] for r in site.records) == ["Alpha", "Beta"]


def test_unindexed_note_is_absent(tmp_path):
    """`indexable: false` means "not in the site's search" — a consumer that
    cited it would point at a page a visitor cannot find."""
    _, out = _site(tmp_path, indexable=False)
    site = open_site(out)
    assert [r["title"] for r in site.records] == ["Alpha"]


def test_missing_search_json_names_the_likely_cause(tmp_path):
    with pytest.raises(FileNotFoundError, match="is this the build output"):
        open_site(tmp_path)


def test_page_returns_the_record_and_misses_loudly(tmp_path):
    _, out = _site(tmp_path)
    site = open_site(out)
    assert site.page("/notes/alpha/")["title"] == "Alpha"
    with pytest.raises(KeyError, match="closest"):
        site.page("/notes/gamma/")


def test_source_resolves_the_markdown(tmp_path):
    root, out = _site(tmp_path)
    site = open_site(out, wiki_root=root)
    assert site.source("/notes/alpha/") == root / "notes" / "alpha.md"


def test_source_without_wiki_root_says_so(tmp_path):
    _, out = _site(tmp_path)
    with pytest.raises(ValueError, match="wiki_root"):
        open_site(out).source("/notes/alpha/")


# --- searching -------------------------------------------------------------


def test_title_match_outranks_text_match(tmp_path):
    """A title hit must beat a body hit even when the body hit is listed first
    in the index — ranking is the whole point of a search floor."""
    _, out = _site(tmp_path, full_text=True)
    site = open_site(out)
    hits = site.search("conflict")
    assert hits[0].url == "/notes/beta/"


def test_alias_is_searchable(tmp_path):
    _, out = _site(tmp_path)
    hits = open_site(out).search("a-note")
    assert [h.url for h in hits] == ["/notes/alpha/"]


def test_every_hit_carries_its_url(tmp_path):
    _, out = _site(tmp_path, full_text=True)
    for hit in open_site(out).search("note"):
        assert isinstance(hit, Hit) and hit.url.startswith("/notes/")


def test_word_order_does_not_defeat_a_query(tmp_path):
    """All words must appear, in any order — a consumer asking "source
    provenance" should not miss a note that says "provenance … source"."""
    _, out = _site(tmp_path, full_text=True)
    assert open_site(out).search("source provenance")


def test_any_one_word_is_not_enough(tmp_path):
    """The fallback is all-words, not any-word: a two-word query must not
    return everything that matches one of them."""
    _, out = _site(tmp_path, full_text=True)
    assert open_site(out).search("provenance zzznope") == []


def test_limit_and_min_score(tmp_path):
    _, out = _site(tmp_path, full_text=True)
    site = open_site(out)
    assert len(site.search("note", limit=1)) == 1
    assert site.search("note", min_score=100) == []


def test_punctuation_in_the_query_is_trimmed(tmp_path):
    """`CONFLICT:` and `conflict` are the same question."""
    _, out = _site(tmp_path)
    assert open_site(out).search("conflict:")[0].url == "/notes/beta/"


def test_empty_query_returns_nothing(tmp_path):
    _, out = _site(tmp_path)
    assert open_site(out).search("   ") == []


# --- coverage: the difference between "no" and "cannot tell" ----------------


def test_zero_coverage_when_the_body_is_indexed(tmp_path):
    _, out = _site(tmp_path, full_text=True)
    cov = open_site(out).coverage("zzzznope")
    assert cov["verdict"] == "not_covered" and cov["hits"] == []
    assert cov["body_indexed"] is True


def test_titles_only_index_reports_cannot_tell_not_absent(tmp_path):
    """The honest distinction. With `full_text_search` off, a miss means the
    *index* could not answer — the wiki may well cover the topic, and telling
    a reader "there is nothing about X" would be a fabricated negative.

    The query is a word that sits past the excerpt cut-off, so with the body
    unindexed nothing in `search.json` contains it.
    """
    _, out = _site(tmp_path, full_text=False)
    cov = open_site(out).coverage("antidisestablishmentarianism")
    assert cov["verdict"] == "no_body_text"
    assert cov["body_indexed"] is False
    assert cov["index_size"] == 2


def test_excerpt_answers_before_the_body_is_indexed(tmp_path):
    """`excerpt` is body text even with full-text off, so the titles-only index
    still answers a question about a note's opening line — worth pinning,
    because it is why `no_body_text` means "cannot tell" and not "absent"."""
    _, out = _site(tmp_path, full_text=False)
    hits = open_site(out).search("provenance")
    assert [h.url for h in hits] == ["/notes/alpha/"]


def test_body_index_answers_what_titles_cannot(tmp_path):
    _, out = _site(tmp_path, full_text=True)
    hits = open_site(out).search("provenance")
    assert [h.url for h in hits] == ["/notes/alpha/"]
    assert hits[0].matched_in == "text"


# --- the whole-site view ---------------------------------------------------


def test_catalog_lines_group_by_url_prefix(tmp_path):
    _, out = _site(tmp_path)
    lines = catalog_lines(open_site(out))
    assert len(lines) == 1 and lines[0].startswith("## notes")
    assert "- Alpha —" in lines[0] and "- Beta —" in lines[0]


def test_search_json_is_the_only_contract(tmp_path):
    """A consumer must survive a site built by another tool: the record keys it
    relies on are the ones `publish()` documents, and nothing else is assumed."""
    _, out = _site(tmp_path)
    records = json.loads((out / "search.json").read_text(encoding="utf-8"))
    required = {"title", "url", "excerpt"}
    for record in records:
        assert required <= set(record)
