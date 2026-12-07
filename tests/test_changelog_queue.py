"""The changelog queue: fragment shape, flush into [Unreleased], and the gate
that blocks direct appends.

Ported from Uprava (H3355/H4466) with the release-cut plumbing removed; these
tests pin the behaviour that removal must not have changed.
"""

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))

import changelog_queue as cq  # noqa: E402
import changelog_queue_gate as gate  # noqa: E402

MSK = timezone.utc


def _repo(tmp_path, changelog=True):
    if changelog:
        (tmp_path / "CHANGELOG.md").write_text(
            "# Changelog\n\n"
            "## [Unreleased]\n"
            "<!-- pointer comment -->\n\n"
            "## [0.6.2] - 2026-11-30\n\n"
            "### Added\n\n"
            "- shipped thing\n",
            encoding="utf-8",
        )
    return tmp_path


# --- fragment shape -------------------------------------------------------


def test_strict_rejects_a_heading_in_a_fragment():
    """A `# Title` would be copied verbatim into a released version section."""
    with pytest.raises(ValueError, match="must start with '- '"):
        cq.validate_entry("# Title\n\n- a bullet\n", strict=True)


def test_strict_rejects_a_byline():
    with pytest.raises(ValueError):
        cq.validate_entry("- a bullet\n_Dr. Mārcis Gasūns_\n", strict=True)


def test_strict_accepts_bullets_with_two_space_continuations():
    cq.validate_entry("- first\n  continuation\n- second\n", strict=True)


def test_lenient_floor_still_demands_one_bullet():
    for bad in ("", "   \n", "prose only\n"):
        with pytest.raises(ValueError):
            cq.validate_entry(bad)


def test_conflict_markers_are_fatal_even_leniently():
    with pytest.raises(ValueError, match="conflict markers"):
        cq.validate_entry("<<<<<<< HEAD\n- a\n=======\n- b\n>>>>>>> x\n")


# --- writing --------------------------------------------------------------


def test_append_names_the_file_by_timestamp_and_slug(tmp_path):
    repo = _repo(tmp_path)
    dest = cq.append_fragment(
        repo, "- a thing", slug="a-thing", now=datetime(2026, 12, 7, 9, 0, 0, tzinfo=MSK)
    )
    assert dest.name == "2026-12-07-090000-a-thing.md"
    assert dest.read_text(encoding="utf-8") == "- a thing\n"


def test_two_appends_in_the_same_second_do_not_overwrite(tmp_path):
    """Uprava relies on distinct filenames; the clock alone cannot guarantee it."""
    repo = _repo(tmp_path)
    stamp = datetime(2026, 12, 7, 9, 0, 0, tzinfo=MSK)
    first = cq.append_fragment(repo, "- one", slug="x", now=stamp)
    second = cq.append_fragment(repo, "- two", slug="x", now=stamp)
    assert first != second
    assert second.name == "2026-12-07-090000-x-2.md"
    assert first.read_text(encoding="utf-8") == "- one\n"


def test_collect_is_chronological_and_skips_notes(tmp_path):
    repo = _repo(tmp_path)
    q = repo / cq.QUEUE_DIR
    q.mkdir()
    (q / "2026-12-07-100000-b.md").write_text("- b\n", encoding="utf-8")
    (q / "2026-12-07-090000-a.md").write_text("- a\n", encoding="utf-8")
    (q / "_README.md").write_text("# not an entry\n", encoding="utf-8")
    assert [n for n, _ in cq.collect_fragments(repo)] == [
        "2026-12-07-090000-a.md",
        "2026-12-07-100000-b.md",
    ]


# --- flushing -------------------------------------------------------------


def test_flush_keeps_continuation_indent(tmp_path):
    fragments = [("a.md", "- one\n  continued\n- two\n")]
    assert cq.flush_bullets(fragments) == ["- one", "  continued", "- two"]


def test_insert_keeps_the_pointer_comment_above_the_bullets():
    text = "# Changelog\n\n## [Unreleased]\n<!-- pointer -->\n\n## [0.1.0]\n- birth\n"
    out = cq.insert_into_unreleased(text, ["- new"])
    assert out.index("<!-- pointer -->") < out.index("- new")
    assert out.index("- new") < out.index("## [0.1.0]")


def test_insert_refuses_a_changelog_without_the_heading():
    with pytest.raises(ValueError, match="no ## \\[Unreleased\\]"):
        cq.insert_into_unreleased("# Changelog\n\n## [0.1.0]\n- x\n", ["- new"])


def test_consume_flushes_and_deletes_the_fragments(tmp_path):
    repo = _repo(tmp_path)
    cq.append_fragment(repo, "- first", slug="first", now=datetime(2026, 12, 7, tzinfo=MSK))
    cq.append_fragment(repo, "- second", slug="second", now=datetime(2026, 12, 7, 0, 1, tzinfo=MSK))

    bullets, bad = cq.consume(repo)

    assert bullets == ["- first", "- second"]
    assert bad == []
    assert cq.collect_fragments(repo) == []
    text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert text.index("- first") < text.index("## [0.6.2]")


def test_consume_skips_a_malformed_fragment_instead_of_dying(tmp_path):
    """One author's bad fragment must not block everyone else's release."""
    repo = _repo(tmp_path)
    cq.append_fragment(repo, "- good", slug="good", now=datetime(2026, 12, 7, tzinfo=MSK))
    (repo / cq.QUEUE_DIR / "2026-12-07-999999-bad.md").write_text("no bullet\n", encoding="utf-8")

    bullets, bad = cq.consume(repo)

    assert bullets == ["- good"]
    assert [n for n, _ in bad] == ["2026-12-07-999999-bad.md"]
    assert (repo / cq.QUEUE_DIR / "2026-12-07-999999-bad.md").exists()


def test_dry_run_writes_nothing(tmp_path):
    repo = _repo(tmp_path)
    cq.append_fragment(repo, "- one", slug="one", now=datetime(2026, 12, 7, tzinfo=MSK))
    before = (repo / "CHANGELOG.md").read_text(encoding="utf-8")

    cq.consume(repo, dry_run=True)

    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8") == before
    assert len(cq.collect_fragments(repo)) == 1


# --- the gate -------------------------------------------------------------


BASE = "# Changelog\n\n## [Unreleased]\n<!-- c -->\n\n- old bullet\n\n## [0.6.2]\n- shipped\n"


def test_gate_flags_a_new_direct_bullet():
    head = BASE.replace("- old bullet", "- old bullet\n- sneaky new one")
    assert gate.added_lines(BASE, head) == ["- sneaky new one"]


def test_gate_passes_when_the_zone_is_unchanged():
    assert gate.added_lines(BASE, BASE) == []


def test_gate_ignores_comments_blank_lines_and_the_document_title():
    head = BASE.replace("<!-- c -->", "<!-- c -->\n\n<!-- another note -->").replace(
        "# Changelog", "# Changelog (retitled)"
    )
    assert gate.added_lines(BASE, head) == []


def test_gate_does_not_double_count_a_moved_bullet():
    moved = "# Changelog\n\n- old bullet\n\n## [Unreleased]\n<!-- c -->\n\n## [0.6.2]\n- shipped\n"
    assert gate.added_lines(BASE, moved) == []


def test_gate_catches_a_bullet_parked_above_the_heading():
    """The preamble is part of the zone: the release cut never reads it."""
    head = "# Changelog\n\n- parked above\n\n" + BASE.split("# Changelog\n\n", 1)[1]
    assert gate.added_lines(BASE, head) == ["- parked above"]


def test_gate_main_reports_no_base_instead_of_failing_open_silently(tmp_path, capsys):
    repo = _repo(tmp_path)
    assert gate.main(["--repo", str(repo), "--base", "does-not-exist"]) == 0
    assert "no CHANGELOG.md at" in capsys.readouterr().err


def test_queue_mode_rejects_a_heading_fragment(tmp_path, capsys):
    repo = _repo(tmp_path)
    q = repo / cq.QUEUE_DIR
    q.mkdir()
    (q / "2026-12-07-090000-bad.md").write_text("# Title\n\n- a bullet\n", encoding="utf-8")
    assert gate.main(["--repo", str(repo), "--queue"]) == 1
    assert "not shaped like entries" in capsys.readouterr().err


def test_queue_mode_accepts_the_real_queue():
    """This repo's own changelog_queue/ must always pass its own gate."""
    assert gate.main(["--repo", str(ROOT), "--queue"]) == 0


# --- the flush exemption --------------------------------------------------
#
# `--consume` writes fragment lines into the zone by definition, so the gate
# must excuse exactly those. Getting this wrong in either direction is fatal:
# too strict and the release ritual cannot be committed, too loose and deleting
# a fragment launders a hand-written bullet.


def _git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", check=True
    )


def _git_repo(tmp_path, changelog=BASE):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    (repo / cq.QUEUE_DIR).mkdir()
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base")
    return repo


def _commit(repo, msg="wip"):
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", msg)


def test_split_flushed_matches_multiset_not_membership():
    """Two fragments may hold the same text; a third copy is still a violation."""
    count, leftover = gate.split_flushed(["- a", "- a", "- a"], ["- a", "- a"])
    assert count == 2
    assert leftover == ["- a"]


def test_a_flush_commit_passes_the_gate(tmp_path, capsys):
    repo = _git_repo(tmp_path)
    cq.append_fragment(repo, "- **flushed: entry.** Body.", slug="x", now=datetime(2026, 12, 7, tzinfo=MSK))
    _commit(repo, "add fragment")

    cq.consume(repo)
    _commit(repo, "consume")

    assert gate.main(["--repo", str(repo), "--base", "HEAD~1"]) == 0
    assert "flush allowed" in capsys.readouterr().out


def test_deleting_a_fragment_does_not_launder_a_hand_written_bullet(tmp_path, capsys):
    repo = _git_repo(tmp_path)
    cq.append_fragment(repo, "- **flushed: entry.** Body.", slug="x", now=datetime(2026, 12, 7, tzinfo=MSK))
    _commit(repo, "add fragment")

    cq.consume(repo)
    text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    (repo / "CHANGELOG.md").write_text(
        cq.insert_into_unreleased(text, ["- **sneaky: hand-written.** Nope."]),
        encoding="utf-8",
    )
    _commit(repo, "consume plus a direct bullet")

    assert gate.main(["--repo", str(repo), "--base", "HEAD~1"]) == 1
    err = capsys.readouterr().err
    assert "sneaky" in err
    assert "flushed: entry" not in err, "the legitimate flush must not be reported"


def test_a_fragment_edited_before_deletion_is_not_exempt(tmp_path):
    """The exemption reads the base blob, so emptying the fragment first fails."""
    repo = _git_repo(tmp_path)
    frag = cq.append_fragment(
        repo, "- **original: text.** Body.", slug="x", now=datetime(2026, 12, 7, tzinfo=MSK)
    )
    _commit(repo, "add fragment")

    frag.write_text("- **rewritten: text.** Body.\n", encoding="utf-8")
    text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    (repo / "CHANGELOG.md").write_text(
        cq.insert_into_unreleased(text, ["- **rewritten: text.** Body."]), encoding="utf-8"
    )
    frag.unlink()
    _commit(repo, "rewrite then delete")

    assert gate.main(["--repo", str(repo), "--base", "HEAD~1"]) == 1
