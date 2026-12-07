#!/usr/bin/env python3
"""`changelog_queue/` writer and consumer.

Ported from Uprava `tools/changelog_queue_consume.py` (H3355), trimmed of the
guarded-main-tree and release-cut plumbing this repo does not have. The
convention is the same: a changelog entry lands as ONE FILE PER ENTRY under
`changelog_queue/` instead of a bullet appended directly under
`## [Unreleased]` in `CHANGELOG.md`. Distinct filenames never collide at merge
time; two branches appending to the same anchor line do.

    python tools/changelog_queue.py --append "- **scope: what shipped.** Why." \
        [--slug what-shipped]
    python tools/changelog_queue.py --from-file entry.md [--slug x]
    echo "- ..." | python tools/changelog_queue.py --stdin
    python tools/changelog_queue.py --list
    python tools/changelog_queue.py --consume [--dry-run]

Fragment contract: UTF-8 markdown whose content lines start with `- `
(continuation lines indented by two spaces are allowed); no conflict markers;
one logical entry per file. Filenames sort chronologically:
`YYYY-MM-DD-HHMMSS-<slug>.md`. Files whose name starts with `_` are notes, not
entries, and are never collected or consumed.

`--consume` is the release-cut step: it flushes every pending fragment under
`## [Unreleased]` in one edit and deletes the consumed files. It does not
promote the section to a version heading — that is still the release ritual in
`CLAUDE.md` — so run it, review the diff, then cut.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

QUEUE_DIR = "changelog_queue"
CHANGELOG = "CHANGELOG.md"
# Filenames must sort the same way on every machine writing this repo, so the
# stamp is pinned to one zone rather than to whoever's clock is running.
MSK = timezone(timedelta(hours=3))
MARKER_PAIR = (re.compile(r"^<<<<<<< ", re.M), re.compile(r"^>>>>>>> ", re.M))


def now_msk() -> datetime:
    return datetime.now(MSK)


def validate_entry(text: str, strict: bool = False) -> None:
    """Raise ValueError when a fragment violates the contract.

    Two strictnesses, deliberately (Uprava H4466):

    * lenient (default) — the consume-time floor: only shapes that would break
      the flush outright are fatal.
    * ``strict=True`` — the append/commit-time contract, where the author is
      still present. It additionally rejects every non-bullet, non-continuation
      line, because the flush copies each line verbatim into `CHANGELOG.md`: a
      `# Title` heading or a byline that passes the lenient check would land
      INSIDE a released `## [x.y.z]` section.
    """
    if MARKER_PAIR[0].search(text) and MARKER_PAIR[1].search(text):
        raise ValueError("entry carries conflict markers — resolve it first")
    body = [ln for ln in text.splitlines() if ln.strip()]
    if not body:
        raise ValueError("entry is empty")
    if not any(ln.lstrip().startswith("- ") for ln in body):
        raise ValueError("entry must contain at least one line starting with '- '")
    if not strict:
        return
    seen_bullet = False
    for ln in body:
        if ln.startswith("- "):
            seen_bullet = True
            continue
        if seen_bullet and ln.startswith("  "):
            continue  # continuation line under the bullet above it
        raise ValueError(
            "every line must start with '- ' (or be a two-space continuation "
            f"under a bullet); the flush copies this line verbatim into "
            f"CHANGELOG.md: {ln.strip()[:80]!r}"
        )


def partition_fragments(
    fragments: "list[tuple[str, str]]",
) -> "tuple[list[tuple[str, str]], list[tuple[str, str]]]":
    """Split (name, text) fragments into (consumable, offenders).

    Offenders come back as (name, error) so the caller can name every one of
    them in a single report instead of dying on the first.
    """
    good: "list[tuple[str, str]]" = []
    bad: "list[tuple[str, str]]" = []
    for name, text in fragments:
        try:
            validate_entry(text)
        except ValueError as e:
            bad.append((name, str(e)))
        else:
            good.append((name, text))
    return good, bad


def slugify(text: str, fallback: str = "entry") -> str:
    words = re.findall(r"[A-Za-z0-9]+", text[:80])
    slug = "-".join(words)[:60].strip("-").lower()
    return slug or fallback


def queue_path(repo: Path) -> Path:
    return repo / QUEUE_DIR


def collect_fragments(repo: Path) -> "list[tuple[str, str]]":
    """Sorted (filename, text) pending entries. Sorted order IS consumption
    order (chronological filenames), so a flush is deterministic."""
    q = queue_path(repo)
    if not q.is_dir():
        return []
    return [
        (p.name, p.read_text(encoding="utf-8"))
        for p in sorted(q.glob("*.md"))
        if not p.name.startswith("_")
    ]


def append_fragment(
    repo: Path, text: str, slug: "str | None" = None, now: "datetime | None" = None
) -> Path:
    """Write ONE new entry file; returns its path.

    Two appends inside the same second would otherwise collide, so a numeric
    suffix is added rather than overwriting someone else's entry.
    """
    validate_entry(text, strict=True)
    stamp = (now or now_msk()).strftime("%Y-%m-%d-%H%M%S")
    stem = f"{stamp}-{slugify(slug or text)}"
    q = queue_path(repo)
    q.mkdir(parents=True, exist_ok=True)
    dest = q / f"{stem}.md"
    n = 2
    while dest.exists():
        dest = q / f"{stem}-{n}.md"
        n += 1
    with dest.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text.rstrip("\n") + "\n")
    return dest


def flush_bullets(fragments: "list[tuple[str, str]]") -> "list[str]":
    """Fragment texts → ordered bullet lines for the `[Unreleased]` section."""
    bullets: "list[str]" = []
    for _name, text in fragments:
        validate_entry(text)
        bullets.extend(ln.rstrip() for ln in text.splitlines() if ln.strip())
    return bullets


def insert_into_unreleased(changelog_text: str, bullets: "list[str]") -> str:
    """Insert bullet lines under `## [Unreleased]`, keeping its pointer comment
    above them (the comment documents the mechanism and must stay first)."""
    m = re.search(r"^## \[Unreleased\][^\n]*\n", changelog_text, re.M)
    if not m:
        raise ValueError("CHANGELOG.md has no ## [Unreleased] heading")
    insert_at = m.end()
    rest = changelog_text[insert_at:]
    comment = re.match(r"(?:[ \t]*<!--.*?-->\s*\n)+", rest, re.S)
    if comment:
        insert_at += comment.end()
    block = "\n".join(bullets) + "\n"
    return changelog_text[:insert_at] + block + changelog_text[insert_at:]


def consume(repo: Path, dry_run: bool = False) -> "tuple[list[str], list[tuple[str, str]]]":
    """Flush the queue into `CHANGELOG.md`; delete consumed fragments.

    Returns (bullets_written, offenders). Offenders are left in the queue and
    reported — one malformed fragment never blocks the others.
    """
    fragments = collect_fragments(repo)
    if not fragments:
        return [], []
    good, bad = partition_fragments(fragments)
    if not good:
        return [], bad
    bullets = flush_bullets(good)
    changelog = repo / CHANGELOG
    text = changelog.read_text(encoding="utf-8")
    new_text = insert_into_unreleased(text, bullets)
    if not dry_run:
        changelog.write_text(new_text, encoding="utf-8", newline="\n")
        for name, _text in good:
            (queue_path(repo) / name).unlink()
    return bullets, bad


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=".", help="repo root (default: cwd)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--append", metavar="TEXT", help="add one entry (quoted markdown)")
    g.add_argument("--from-file", metavar="PATH", help="add one entry from a file")
    g.add_argument("--stdin", action="store_true", help="add one entry from stdin")
    g.add_argument("--list", action="store_true", help="show pending entries")
    g.add_argument("--consume", action="store_true", help="flush the queue into CHANGELOG.md")
    g.add_argument("--validate", action="store_true", help="check every pending entry")
    ap.add_argument("--slug", default=None, help="filename slug (default: derived)")
    ap.add_argument("--dry-run", action="store_true", help="with --consume: report only")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    try:
        if args.list:
            frags = collect_fragments(repo)
            if not frags:
                print("queue is empty")
                return 0
            print(f"{len(frags)} pending entries:")
            for name, text in frags:
                first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
                print(f"  {name}  {first[:120]}")
            return 0

        if args.validate:
            _good, bad = partition_fragments(collect_fragments(repo))
            if bad:
                for name, err in bad:
                    print(f"[FAIL] {name}: {err}", file=sys.stderr)
                return 1
            print("changelog_queue: all entries valid")
            return 0

        if args.consume:
            bullets, bad = consume(repo, dry_run=args.dry_run)
            for name, err in bad:
                print(f"[SKIP] {name}: {err}", file=sys.stderr)
            if not bullets:
                print("queue is empty" if not bad else "nothing consumable")
                return 1 if bad else 0
            verb = "would flush" if args.dry_run else "flushed"
            print(f"{verb} {len(bullets)} line(s) into {CHANGELOG}")
            return 1 if bad else 0

        if args.append:
            text = args.append
        elif args.from_file:
            text = Path(args.from_file).read_text(encoding="utf-8")
        else:
            text = sys.stdin.read()
        dest = append_fragment(repo, text, slug=args.slug)
        print(dest.relative_to(repo).as_posix())
        return 0
    except ValueError as e:
        print(f"[FATAL] {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
