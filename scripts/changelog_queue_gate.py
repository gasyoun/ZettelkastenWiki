#!/usr/bin/env python3
"""Changelog-queue gate — the two checks that make the queue mechanical.

Ported from Uprava `scripts/changelog_unreleased_gate.py` and
`scripts/changelog_queue_shape_gate.py` (H3355 / H4466), reduced to the modes
this repo needs: CI runs both on every pull request, and the same two commands
are wired as `repo: local` hooks in `.pre-commit-config.yaml`.

    python scripts/changelog_queue_gate.py --base origin/main   # no direct bullets
    python scripts/changelog_queue_gate.py --queue              # fragments are well-formed

**Rule 1 — no direct bullets.** Every content line in the `[Unreleased]` zone
of `CHANGELOG.md` must also exist in the base revision. Only newly added lines
are flagged, so a branch written before this convention still pushes. Blank
lines and `<!-- -->` comments are free; a `# Title` line is a document title,
not an entry surface.

The one exception is a **flush**: a commit that deletes a fragment may add the
lines that fragment contained, because `--consume` writes them into the zone by
definition. The exemption is per line, not per commit — the added lines must
match the deleted fragments' content exactly, so deleting a fragment cannot
launder a hand-written bullet. Without it the release ritual would be blocked
by the gate that protects it.

**Rule 2 — fragment shape.** Every `changelog_queue/*.md` file must be bullets
and two-space continuations, nothing else. A heading or byline in a fragment
would be copied verbatim into a released version section by the flush.

Exit 0 pass · 1 violation · 2 internal error (fail loud, never fail open
silently — except when there is genuinely no base to compare against, which is
reported as such).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

CHANGELOG = "CHANGELOG.md"
QUEUE_DIR = "changelog_queue"
UNRELEASED_H = re.compile(r"^## \[Unreleased\]\s*$", re.M | re.I)
SECTION_H = re.compile(r"^## ", re.M)
H1_TITLE = re.compile(r"^# \S")


def _run(cmd: "list[str]", cwd: "str | None" = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=60,
    )


def blob_text(rev: str, cwd: "str | None" = None) -> "str | None":
    """Blob content of ``<rev>:CHANGELOG.md``, or None when absent."""
    r = _run(["git", "show", f"{rev}:{CHANGELOG}"], cwd)
    if r.returncode != 0:
        return None
    return r.stdout


def _content_lines(region: str) -> "list[str]":
    """Non-blank, non-comment, non-H1 lines of one region — bullets and stray
    prose alike, because both are merge surfaces."""
    out: "list[str]" = []
    in_comment = False
    for ln in region.splitlines():
        s = ln.strip()
        if in_comment:
            if "-->" in s:
                in_comment = False
            continue
        if s.startswith("<!--"):
            if "-->" not in s:
                in_comment = True
            continue
        if not s:
            continue
        if H1_TITLE.match(s):
            continue
        out.append(s)
    return out


def unreleased_zone(text: str) -> "list[str]":
    """Content lines of the `[Unreleased]` zone: the preamble above the
    two-hash heading plus that heading's body, up to the next `## ` section.

    The preamble is included because a bullet parked above the heading is
    invisible to the release cut and would otherwise be invisible to this gate
    too (Uprava Y9X, 11-11-2026).
    """
    m = UNRELEASED_H.search(text)
    if m:
        regions = [text[: m.start()]]
        rest = text[m.end():]
        stop = SECTION_H.search(rest)
        regions.append(rest[: stop.start()] if stop else rest)
    else:
        stop = SECTION_H.search(text)
        regions = [text[: stop.start()] if stop else ""]
    out: "list[str]" = []
    for region in regions:
        out.extend(_content_lines(region))
    return out


def added_lines(base_text: str, head_text: str) -> "list[str]":
    """Lines in the head zone that the base zone does not already contain.

    Multiset subtraction, so a bullet that merely moved within the zone is not
    reported twice and a genuinely duplicated line still is.
    """
    remaining: "dict[str, int]" = {}
    for ln in unreleased_zone(base_text):
        remaining[ln] = remaining.get(ln, 0) + 1
    added: "list[str]" = []
    for ln in unreleased_zone(head_text):
        if remaining.get(ln, 0):
            remaining[ln] -= 1
        else:
            added.append(ln)
    return added


def deleted_fragment_lines(base: str, cwd: "str | None" = None) -> "list[str]":
    """Content lines of the fragments this change deletes — the flush source.

    Read from the *base* blobs, so a fragment cannot be emptied first and then
    deleted to widen the exemption. Notes (`_`-prefixed) are never entries and
    contribute nothing.
    """
    r = _run(["git", "diff", "--name-only", "--diff-filter=D", base, "--", QUEUE_DIR], cwd)
    if r.returncode != 0:
        return []
    lines: "list[str]" = []
    for path in r.stdout.splitlines():
        path = path.strip()
        if not path.endswith(".md") or Path(path).name.startswith("_"):
            continue
        blob = _run(["git", "show", f"{base}:{path}"], cwd)
        if blob.returncode == 0:
            lines.extend(_content_lines(blob.stdout))
    return lines


def split_flushed(added: "list[str]", available: "list[str]") -> "tuple[int, list[str]]":
    """Split added lines into (how many a flush accounts for, the rest).

    Multiset matching, so two identical bullets in two fragments are both
    excused while a third hand-written copy of the same text is not.
    """
    pool: "dict[str, int]" = {}
    for ln in available:
        pool[ln] = pool.get(ln, 0) + 1
    count = 0
    leftover: "list[str]" = []
    for ln in added:
        if pool.get(ln, 0):
            pool[ln] -= 1
            count += 1
        else:
            leftover.append(ln)
    return count, leftover


def check_queue(repo: Path) -> int:
    sys.path.insert(0, str(repo / "tools"))
    try:
        from changelog_queue import collect_fragments, validate_entry
    except ImportError as e:  # noqa: F841
        print(f"[ERROR] cannot import tools/changelog_queue.py: {e}", file=sys.stderr)
        return 2
    offenders = []
    for name, text in collect_fragments(repo):
        try:
            validate_entry(text, strict=True)
        except ValueError as e:
            offenders.append((name, str(e)))
    if offenders:
        for name, err in offenders:
            print(f"[FAIL] {name}: {err}", file=sys.stderr)
        print(
            f"\n{len(offenders)} fragment(s) are not shaped like entries. "
            "A fragment is bullets and two-space continuations only — see "
            f"{QUEUE_DIR}/_README.md.",
            file=sys.stderr,
        )
        return 1
    print("changelog_queue: all fragments valid")
    return 0


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=".", help="repo root (default: cwd)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--base", metavar="REF", help="base revision to diff the zone against")
    g.add_argument("--queue", action="store_true", help="validate every queue fragment")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    if args.queue:
        return check_queue(repo)

    base = blob_text(args.base, cwd=str(repo))
    if base is None:
        print(
            f"[SKIP] no {CHANGELOG} at {args.base!r} (new branch or unfetched base) — "
            "nothing to compare against",
            file=sys.stderr,
        )
        return 0
    head_path = repo / CHANGELOG
    if not head_path.exists():
        print(f"[ERROR] {CHANGELOG} missing from the working tree", file=sys.stderr)
        return 2
    head = head_path.read_text(encoding="utf-8")

    added = added_lines(base, head)
    if added:
        flushed, leftover = split_flushed(added, deleted_fragment_lines(args.base, cwd=str(repo)))
        if not leftover:
            print(
                f"CHANGELOG.md: {flushed} line(s) came from consumed fragments "
                "— flush allowed"
            )
            return 0
        added = leftover
        print(
            "Direct [Unreleased] entries are blocked — the queue exists so two "
            "branches never edit the same line.\n",
            file=sys.stderr,
        )
        for ln in added:
            print(f"  + {ln[:140]}", file=sys.stderr)
        print(
            "\nMove each one into its own fragment:\n"
            '  python tools/changelog_queue.py --append "- **scope: what shipped.** Why."\n'
            f"and drop the bullet from {CHANGELOG}. See {QUEUE_DIR}/_README.md.\n"
            "Only a line copied verbatim from a fragment deleted in the same "
            "commit is exempt — that is what `--consume` does.",
            file=sys.stderr,
        )
        return 1
    print("CHANGELOG.md: no direct [Unreleased] entries added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
