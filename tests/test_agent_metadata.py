"""Agent-facing note metadata (wave B): the `description` field, the generated
catalog home style, and the provenance block.

The three features share one rule: nothing changes for a site that does not opt
in. A note without `description`, `sources`, `verified` or `supersedes` renders
byte-for-byte as before.
"""

import pytest

from zettelkastenwiki import GroupSpec, SiteConfig, Strings, load_catalog, publish
from zettelkastenwiki import testing


def _wiki(tmp_path):
    """Two groups: one catalog, one plain list; notes with and without metadata."""
    root = tmp_path / "wiki"
    (root / "notes").mkdir(parents=True)
    (root / "other").mkdir(parents=True)

    (root / "notes" / "sourced.md").write_text(
        "---\n"
        "title: Sourced note\n"
        "description: What the note covers and when to read it.\n"
        "seo_description: Short search snippet.\n"
        "sources:\n"
        '  - "10-K 2024, table 4 — https://example.org/10k (read 2026-12-07)"\n'
        '  - "Board deck, slide 6 (read 2026-12-07)"\n'
        "verified: 2026-12-07, spot-check against table 4\n"
        "supersedes:\n"
        "  - older-note\n"
        "---\n"
        "\n"
        "# Sourced note\n"
        "\n"
        "A fact with a source.\n",
        encoding="utf-8",
    )
    (root / "notes" / "bare.md").write_text(
        "---\ntitle: Bare note\nseo_description: Only an SEO snippet.\n---\n\n# Bare note\n\nNo metadata.\n",
        encoding="utf-8",
    )
    (root / "other" / "plain.md").write_text(
        "---\ntitle: Plain\nseo_description: Plain page.\n---\n\n# Plain\n\nText.\n",
        encoding="utf-8",
    )
    return root


def _config(root, **kw):
    return SiteConfig(
        base_url="https://example.org/kb",
        site_name="KB",
        wiki_root=root,
        groups=(
            GroupSpec(name="notes", nav_label="Notes", home_style="catalog"),
            GroupSpec(name="other", nav_label="Other", home_style="list"),
        ),
        **kw,
    )


@pytest.fixture()
def built(tmp_path):
    config = _config(_wiki(tmp_path))
    out = tmp_path / "out"
    publish(config, out)
    return config, out


def test_description_is_loaded_separately_from_seo_description(tmp_path):
    notes = {n.slug: n for n in load_catalog(_config(_wiki(tmp_path)))}
    assert notes["sourced"].description == "What the note covers and when to read it."
    assert notes["sourced"].seo_description == "Short search snippet."
    assert notes["bare"].description == ""


def test_meta_description_still_uses_the_seo_field(built):
    _, out = built
    page = (out / "notes" / "sourced" / "index.html").read_text(encoding="utf-8")
    assert 'content="Short search snippet."' in page
    assert 'content="What the note covers and when to read it."' not in page


def test_catalog_home_renders_one_line_per_note_with_description(built):
    _, out = built
    home = (out / "index.html").read_text(encoding="utf-8")
    assert '<ul class="catalog-list">' in home
    assert '<span class="catalog-desc">What the note covers and when to read it.</span>' in home
    assert home.count('<ul class="catalog-list">') == 1


def test_catalog_falls_back_to_the_seo_description(built):
    """ADR-0001: a missing description degrades to the SEO field, visibly."""
    _, out = built
    home = (out / "index.html").read_text(encoding="utf-8")
    assert '<span class="catalog-desc">Only an SEO snippet.</span>' in home


def test_catalog_style_is_opt_in_per_group(built):
    """The non-catalog group keeps the plain list — no class, no descriptions."""
    _, out = built
    home = (out / "index.html").read_text(encoding="utf-8")
    assert "<li><a href=\"/kb/other/plain/\">Plain</a></li>" in home


def test_notes_missing_description_reports_the_degraded_set(tmp_path):
    notes = load_catalog(_config(_wiki(tmp_path)))
    missing = {n.slug for n in testing.notes_missing_description(notes)}
    assert missing == {"bare", "plain"}


def test_provenance_block_renders_all_three_parts(built):
    _, out = built
    page = (out / "notes" / "sourced" / "index.html").read_text(encoding="utf-8")
    assert '<section class="provenance">' in page
    assert "<h2>Sources</h2>" in page
    assert "10-K 2024, table 4 — https://example.org/10k (read 2026-12-07)" in page
    assert "Verified: 2026-12-07, spot-check against table 4" in page
    assert "<h2>Supersedes</h2>" in page
    assert "<li>older-note</li>" in page


def test_no_metadata_means_no_block(built):
    """Default-off by construction: a note without provenance renders nothing."""
    _, out = built
    page = (out / "notes" / "bare" / "index.html").read_text(encoding="utf-8")
    assert 'class="provenance"' not in page
    assert "Sources" not in page


def test_provenance_labels_come_from_the_strings_table(tmp_path):
    config = _config(
        _wiki(tmp_path),
        strings=Strings(
            provenance_heading="Источники",
            verified_label="Проверено",
            supersedes_label="Заменяет",
        ),
    )
    out = tmp_path / "out"
    publish(config, out)
    page = (out / "notes" / "sourced" / "index.html").read_text(encoding="utf-8")
    assert "<h2>Источники</h2>" in page
    assert "Проверено: 2026-12-07" in page
    assert "<h2>Заменяет</h2>" in page


def test_provenance_is_escaped(tmp_path):
    """A citation is untrusted text: angle brackets must not become markup."""
    root = tmp_path / "wiki"
    (root / "notes").mkdir(parents=True)
    (root / "notes" / "x.md").write_text(
        "---\ntitle: X\nsources:\n  - \"<script>alert(1)</script>\"\n---\n\n# X\n\nBody.\n",
        encoding="utf-8",
    )
    config = SiteConfig(
        base_url="https://example.org/kb",
        site_name="KB",
        wiki_root=root,
        groups=(GroupSpec(name="notes"),),
    )
    out = tmp_path / "out"
    publish(config, out)
    page = (out / "notes" / "x" / "index.html").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
