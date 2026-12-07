"""Truth maintenance (wave C): the three checks that make provenance and
conflicts enforceable instead of aspirational.

Every one of them applies only to groups that set ``GroupSpec(sourced=True)``.
That single switch is the whole reason the wave is safe to land: a site that
never opts in runs exactly the checks it ran before, so the first tests here
are the ones that pin the *absence* of behaviour as much as its presence.
"""

import pytest

from zettelkastenwiki import GroupSpec, SiteConfig, load_catalog, publish
from zettelkastenwiki import testing


def _note(root, group, name, frontmatter, body):
    path = root / group / f"{name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{frontmatter}\n---\n\n{body}", encoding="utf-8")
    return path


def _config(tmp_path, *, sourced=True):
    root = tmp_path / "wiki"
    root.mkdir(parents=True, exist_ok=True)
    return SiteConfig(
        base_url="https://example.org",
        site_name="Truth",
        wiki_root=root,
        groups=(GroupSpec(name="notes", sourced=sourced), GroupSpec(name="plain")),
    )


CITED = 'title: Cited\nseo_description: A cited note.\nsources:\n  - "10-K 2024, table 4 (read 2026-12-07)"'
UNCITED = "title: Uncited\nseo_description: An uncited note."


# --- the opt-in -----------------------------------------------------------


def test_sourced_notes_selects_only_opted_in_groups(tmp_path):
    cfg = _config(tmp_path)
    _note(cfg.wiki_root, "notes", "a", CITED, "# A\n\nBody.\n")
    _note(cfg.wiki_root, "plain", "b", CITED, "# B\n\nBody.\n")
    notes = load_catalog(cfg)
    assert [n.group for n in testing.sourced_notes(notes, cfg)] == ["notes"]


def test_a_note_with_sources_outside_a_sourced_group_is_not_checked(tmp_path):
    """The flag, not the field, is the promise. One note citing a source does
    not bind its neighbours."""
    cfg = _config(tmp_path, sourced=False)
    _note(cfg.wiki_root, "notes", "a", UNCITED, "# A\n\nBody.\n")
    notes = load_catalog(cfg)
    assert testing.sourced_notes(notes, cfg) == []
    testing.assert_facts_cite_sources(notes, cfg)  # no group opted in → no-op


# --- facts cite sources ---------------------------------------------------


def test_cited_note_passes(tmp_path):
    cfg = _config(tmp_path)
    _note(cfg.wiki_root, "notes", "a", CITED, "# A\n\nBody.\n")
    testing.assert_facts_cite_sources(load_catalog(cfg), cfg)


def test_uncited_note_in_a_sourced_group_fails(tmp_path):
    cfg = _config(tmp_path)
    _note(cfg.wiki_root, "notes", "a", UNCITED, "# A\n\nBody.\n")
    with pytest.raises(AssertionError, match="no sources"):
        testing.assert_facts_cite_sources(load_catalog(cfg), cfg)


def test_blank_citation_is_not_a_citation(tmp_path):
    """`sources:` with an empty string looks like a source and carries none."""
    cfg = _config(tmp_path)
    _note(cfg.wiki_root, "notes", "a", 'title: A\nseo_description: S.\nsources:\n  - ""', "# A\n")
    with pytest.raises(AssertionError, match="no sources"):
        testing.assert_facts_cite_sources(load_catalog(cfg), cfg)


def test_empty_flow_sequence_is_not_a_citation(tmp_path):
    """`sources: []` is the YAML spelling of "no sources" — the minimal parser
    used to read it as the two characters `[` and `]`, i.e. two citations."""
    cfg = _config(tmp_path)
    _note(cfg.wiki_root, "notes", "a", "title: A\nseo_description: S.\nsources: []", "# A\n")
    notes = load_catalog(cfg)
    assert notes[0].sources == ()
    with pytest.raises(AssertionError, match="no sources"):
        testing.assert_facts_cite_sources(notes, cfg)


def test_a_scalar_source_is_one_citation_not_four_characters(tmp_path):
    cfg = _config(tmp_path)
    fm = 'title: A\nseo_description: S.\nsources: "10-K 2024 (read 2026-12-07)"'
    _note(cfg.wiki_root, "notes", "a", fm, "# A\n")
    notes = load_catalog(cfg)
    assert notes[0].sources == ("10-K 2024 (read 2026-12-07)",)
    testing.assert_facts_cite_sources(notes, cfg)


def test_undated_verification_fails(tmp_path):
    cfg = _config(tmp_path)
    fm = CITED + "\nverified: checked by hand"
    _note(cfg.wiki_root, "notes", "a", fm, "# A\n")
    with pytest.raises(AssertionError, match="undated"):
        testing.assert_facts_cite_sources(load_catalog(cfg), cfg)


def test_dated_verification_passes(tmp_path):
    cfg = _config(tmp_path)
    fm = CITED + "\nverified: 2026-12-07, spot-check against table 4"
    _note(cfg.wiki_root, "notes", "a", fm, "# A\n")
    testing.assert_facts_cite_sources(load_catalog(cfg), cfg)


# --- conflicts have two sides ---------------------------------------------


def _conflict(tmp_path, mark):
    cfg = _config(tmp_path)
    _note(cfg.wiki_root, "notes", "a", CITED, f"# A\n\n{mark}\n")
    return cfg, load_catalog(cfg)


def test_two_dated_sides_pass(tmp_path):
    cfg, notes = _conflict(
        tmp_path,
        "CONFLICT: revenue 42.1m per the 2024 report (2025-03-14) vs "
        "revenue 41.8m per the 2025 report (2026-03-12)",
    )
    testing.assert_conflicts_have_two_sides(notes, cfg)


def test_the_documented_semicolon_shape_passes(tmp_path):
    """The shape `_schema.md` documents: `<A, date> says …; <B, date> says …`."""
    cfg, notes = _conflict(
        tmp_path,
        "CONFLICT: [10-K 2024, 2025-03-14] says 42.1m; [10-K 2025, 2026-03-12] says 41.8m",
    )
    testing.assert_conflicts_have_two_sides(notes, cfg)


def test_block_form_passes(tmp_path):
    cfg, notes = _conflict(
        tmp_path,
        "CONFLICT:\n- 42.1m, per the 2024 report (2025-03-14)\n"
        "- 41.8m, per the 2025 report (2026-03-12)",
    )
    testing.assert_conflicts_have_two_sides(notes, cfg)


def test_one_sided_conflict_fails(tmp_path):
    """A claim wearing the costume: one position, one date."""
    cfg, notes = _conflict(tmp_path, "CONFLICT: revenue is 42.1m per the 2024 report (2025-03-14)")
    with pytest.raises(AssertionError, match="not two dated sides"):
        testing.assert_conflicts_have_two_sides(notes, cfg)


def test_undated_side_fails(tmp_path):
    cfg, notes = _conflict(
        tmp_path,
        "CONFLICT: revenue 42.1m per the 2024 report (2025-03-14) vs revenue 41.8m per the current report",
    )
    with pytest.raises(AssertionError, match="not two dated sides"):
        testing.assert_conflicts_have_two_sides(notes, cfg)


def test_two_bare_dates_are_not_two_sides(tmp_path):
    """`2024-01-01 vs 2025-01-01` dates nothing — there is no claim to date."""
    cfg, notes = _conflict(tmp_path, "CONFLICT: 2024-01-01 vs 2025-01-01")
    with pytest.raises(AssertionError, match="not two dated sides"):
        testing.assert_conflicts_have_two_sides(notes, cfg)


def test_bare_marker_with_no_sides_fails(tmp_path):
    cfg, notes = _conflict(tmp_path, "CONFLICT:\n")
    with pytest.raises(AssertionError, match="not two dated sides"):
        testing.assert_conflicts_have_two_sides(notes, cfg)


def test_marker_inside_a_bullet_is_recognised(tmp_path):
    cfg, notes = _conflict(
        tmp_path,
        "- CONFLICT: 42.1m (2025-03-14) vs 41.8m (2026-03-12)",
    )
    testing.assert_conflicts_have_two_sides(notes, cfg)


# --- no silent supersede --------------------------------------------------


def _supersede(tmp_path, fm_extra, body):
    cfg = _config(tmp_path)
    _note(cfg.wiki_root, "notes", "a", CITED + fm_extra, f"# A\n\n{body}\n")
    return cfg, load_catalog(cfg)


def test_supersede_with_a_dated_trace_passes(tmp_path):
    cfg, notes = _supersede(
        tmp_path,
        "\nsupersedes:\n  - older-note",
        "Revenue was 40.0m until 2026-12-07, per the restated 2024 report.",
    )
    testing.assert_no_silent_supersede(notes, cfg)


def test_supersede_without_a_trace_fails(tmp_path):
    """The frontmatter records a replacement the prose never explains."""
    cfg, notes = _supersede(tmp_path, "\nsupersedes:\n  - older-note", "Revenue is 42.1m.")
    with pytest.raises(AssertionError, match="no dated 'was ... until ...' trace"):
        testing.assert_no_silent_supersede(notes, cfg)


def test_undated_trace_fails(tmp_path):
    cfg, notes = _supersede(
        tmp_path, "\nsupersedes:\n  - older-note", "Revenue was 40.0m until the restatement."
    )
    with pytest.raises(AssertionError, match="no dated"):
        testing.assert_no_silent_supersede(notes, cfg)


def test_trace_without_supersede_fails(tmp_path):
    """Prose that overrules a recorded value, with no data trace to find it by."""
    cfg, notes = _supersede(
        tmp_path, "", "Revenue was 40.0m until 2026-12-07, per the restated 2024 report."
    )
    with pytest.raises(AssertionError, match="records no supersedes"):
        testing.assert_no_silent_supersede(notes, cfg)


def test_a_trace_wrapped_across_lines_is_still_found(tmp_path):
    """Prose wraps; the check must not depend on where the author's editor broke it."""
    cfg, notes = _supersede(
        tmp_path,
        "\nsupersedes:\n  - older-note",
        "Revenue was 40.0m\nuntil 2026-12-07, per the restated 2024 report.",
    )
    testing.assert_no_silent_supersede(notes, cfg)


def test_a_full_stop_ends_the_trace(tmp_path):
    """Two sentences are two claims: "was empty." + "Until then…" is not a trace."""
    cfg, notes = _supersede(
        tmp_path,
        "\nsupersedes:\n  - older-note",
        "The table was empty. Until 2026-12-07 nobody noticed.",
    )
    with pytest.raises(AssertionError, match="no dated"):
        testing.assert_no_silent_supersede(notes, cfg)


# --- wiring into run_all --------------------------------------------------


def test_run_all_enforces_the_checks_when_a_group_is_sourced(tmp_path):
    cfg = _config(tmp_path)
    _note(cfg.wiki_root, "notes", "a", UNCITED, "# A\n\nBody.\n")
    out = publish(cfg, tmp_path / "out")
    with pytest.raises(AssertionError, match="unsourced notes"):
        testing.run_all(out, cfg)


def test_run_all_leaves_an_unopted_site_alone(tmp_path):
    """Same notes, same build — only the group flag differs."""
    cfg = _config(tmp_path, sourced=False)
    _note(cfg.wiki_root, "notes", "a", UNCITED, "# A\n\nBody.\n")
    out = publish(cfg, tmp_path / "out")
    testing.run_all(out, cfg)


def test_run_all_uses_a_catalog_it_is_given(tmp_path):
    """An in-memory build has no files to reload; the caller's catalog wins."""
    cfg = _config(tmp_path)
    _note(cfg.wiki_root, "notes", "a", UNCITED, "# A\n\nBody.\n")
    out = publish(cfg, tmp_path / "out")
    with pytest.raises(AssertionError):
        testing.run_all(out, cfg)
    testing.run_all(out, cfg, catalog=[])


def test_the_example_site_opts_in(config):
    """The CI smoke build must actually exercise wave C, not merely permit it."""
    notes = load_catalog(config)
    sourced = testing.sourced_notes(notes, config)
    assert {n.group for n in sourced} == {"notes"}
    assert len(sourced) >= 2
