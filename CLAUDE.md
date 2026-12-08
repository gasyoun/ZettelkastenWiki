_Created: 03-07-2026 · Last updated: 08-12-2026_

# CLAUDE.md

Guidance for Claude Code sessions in this repository.

## Domain Hazards

- **ORS-FAQ parity gate**: `zettelkastenwiki` is extracted from [ORS-FAQ](https://github.com/gasyoun/ORS-FAQ) behind a golden-diff parity gate. Treat rendering behavior and CSS class names (`shell.py`) as a compatibility surface (additive changes only).
- **UI strings**: No UI literal may live outside `Strings` (`zettelkastenwiki/config.py`).
- **Quiz globals**: In `quiz.py`, restart handlers must stay `window`-global (inline `onclick` cannot see IIFE locals).

## Pointers

- **Plan of record**: [ROADMAP_ZETTELKASTENWIKI_2026.md](https://github.com/gasyoun/ORS-FAQ/blob/main/docs/ROADMAP_ZETTELKASTENWIKI_2026.md) (decisions D1–D7 are final).
- **Tests**: `python -m pytest tests -q` (includes `tests/test_repo_invariants.py` and `tests/test_version_consistency.py`).
- **CHANGELOG**: `python tools/changelog_queue.py --append "- **scope: what shipped.** Why."` (enforced by CI & pre-commit).
- **Release**: Bump `pyproject.toml` + `zettelkastenwiki/__init__.__version__`, flush `CHANGELOG.md` (`--consume`), tag `vX.Y.Z` (annotated).
- **Memory store**: [`.claude/projects/ZettelkastenWiki/memory/`](https://github.com/gasyoun/ZettelkastenWiki/tree/main/.claude/projects/ZettelkastenWiki/memory) (indexed in `MEMORY.md`).

_Dr. Mārcis Gasūns_
