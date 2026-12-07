"""Read a built site back — the consumer side of what :func:`publish` writes.

A wiki is written by one program and read by another: a person clicking, an
agent answering a question, a script checking a claim. The first has a browser
and a search box. The other two have ``search.json``, and until this module
existed they had to parse it themselves — or, far more often, skip it and grep
the Markdown sources, which is slower and gets the *published* answer wrong
whenever a note is unindexed, renamed by a slug rule, or excluded from the
sitemap.

Nothing here writes anything, and nothing here imports a generator internal
beyond :func:`~zettelkastenwiki.catalog.search_record`'s field names: a built
site is the interface, so a consumer can read a site built by an older version
of this package, and by another tool entirely.

Typical use, from an agent that has to answer a question about a site::

    from zettelkastenwiki.read import open_site

    site = open_site("_site")
    hits = site.search("conflict")            # ranked, each with its url
    page = site.page(hits[0].url)             # the record the search box uses
    source = site.source(page["url"])         # the Markdown that produced it

``source`` is the one thing a built site cannot tell you, and the one thing a
consumer usually needs: the page is escaped, reflowed HTML, so a citation that
must quote a note has to come from the Markdown, not the render.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

#: Characters stripped from both sides of a query before matching. Not a
#: tokeniser: the index is a substring index, and a consumer searching for
#: ``CONFLICT:`` means the word, not the colon.
_TRIM = " \t\r\n:;,.\"'`()[]{}"


@dataclass(frozen=True)
class Hit:
    """One search result: the index record plus why it matched."""

    #: ``url_path`` of the note, e.g. ``/notes/catalog-demo/``.
    url: str
    title: str
    #: The one-line summary the site's own search box shows.
    excerpt: str
    #: ``title``, ``alias``, ``term`` or ``text`` — in descending weight. A
    #: consumer that must be strict (cite only what a title says) filters on it.
    matched_in: str
    score: float
    record: dict = field(default_factory=dict)


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


class Site:
    """A built site, opened read-only.

    Raises ``FileNotFoundError`` when ``search.json`` is absent, with a message
    naming the likely cause: a build that ran without ``publish()``'s search
    step, or a path pointing at the sources rather than the output.
    """

    def __init__(self, output_dir: "Path | str", wiki_root: "Path | str | None" = None):
        self.output_dir = Path(output_dir)
        self.wiki_root = Path(wiki_root) if wiki_root else None
        index_path = self.output_dir / "search.json"
        if not index_path.exists():
            raise FileNotFoundError(
                f"{index_path} not found — is this the build output? "
                "publish() writes search.json next to index.html."
            )
        self._records = json.loads(index_path.read_text(encoding="utf-8"))
        self._by_url = {r.get("url", ""): r for r in self._records}
        #: Lower-cased text of every record, built once — a consumer asking ten
        #: questions of one site should not re-normalise the index ten times.
        self._haystacks = {r.get("url", ""): _norm(self._haystack(r)) for r in self._records}

    # -- reading -----------------------------------------------------------

    @property
    def records(self) -> list:
        """Every indexable note, in catalog order. Excluded notes are absent —
        ``indexable: false`` means "not in the site's search", and a consumer
        that ignored that would cite pages a visitor cannot find."""
        return list(self._records)

    def page(self, url: str) -> dict:
        """The index record for ``url``. Raises ``KeyError`` naming the closest
        URLs, because the usual cause is a hand-typed path."""
        if url in self._by_url:
            return self._by_url[url]
        near = [u for u in self._by_url if url.strip("/") in u]
        raise KeyError(f"no page at {url!r}; closest: {near[:5] or 'none'}")

    def source(self, url: str) -> Path:
        """The Markdown file that produced ``url``, resolved under ``wiki_root``.

        The mapping is a guess in one direction only: ``/a/b/`` is looked for at
        ``<wiki_root>/a/b.md`` and ``<wiki_root>/a/b/index.md``. When neither
        exists the record's own ``url`` is still returned as the citeable
        identity, and the caller is told by the exception rather than handed a
        path that does not exist.
        """
        if self.wiki_root is None:
            raise ValueError("open_site(wiki_root=...) is required to resolve sources")
        rel = self.page(url)["url"].strip("/")
        for candidate in (self.wiki_root / f"{rel}.md", self.wiki_root / rel / "index.md"):
            if candidate.is_file():
                return candidate
        raise FileNotFoundError(f"no Markdown source under {self.wiki_root} for {url!r}")

    # -- searching ---------------------------------------------------------

    @staticmethod
    def _haystack(record: dict) -> str:
        """What a query is matched against — and the reason this module exists.

        ``excerpt`` is **body text**, whether or not ``full_text_search`` is on:
        ``publish()`` always writes the first ~220 characters of the note into
        it for the site's own search box. So a titles-only index can still
        answer a question about a note's opening paragraph, and cannot answer
        one about anything further down. That asymmetry is exactly the
        "cannot tell" case :meth:`coverage` reports, and the excerpt is kept in
        the haystack because dropping it would make the module search less than
        the site it is reading.
        """
        parts = [record.get("title", ""), record.get("excerpt", "")]
        parts.extend(record.get("aliases") or [])
        parts.extend(record.get("terms") or [])
        parts.append(record.get("text", ""))
        return " ".join(p for p in parts if p)

    def search(self, query: str, *, limit: int = 10, min_score: float = 0.0) -> list:
        """Ranked hits for ``query``; empty means zero coverage, which is a
        valid answer and should be reported as one.

        Scoring is deliberately plain — substring, weighted by where it matched
        — because the alternative (a real ranker) would need the whole corpus in
        memory and a tuning story. What matters for grounded answering is that
        a title match outranks a body match and that every hit carries its URL.
        """
        needle = _norm(query.strip(_TRIM))
        if not needle:
            return []
        words = needle.split()
        hits = []
        for record in self._records:
            url = record.get("url", "")
            hay = self._haystacks.get(url, "")
            if needle not in hay:
                # Fall back to all-words-present, so a multi-word query is not
                # defeated by word order ("sources frontmatter" vs "frontmatter
                # for sources"). Every word must appear — not any.
                if not all(w in hay for w in words):
                    continue
            score, where = self._score(record, needle, words)
            if score <= min_score:
                continue
            hits.append(
                Hit(
                    url=url,
                    title=record.get("title", ""),
                    excerpt=record.get("excerpt", ""),
                    matched_in=where,
                    score=score,
                    record=record,
                )
            )
        hits.sort(key=lambda h: (-h.score, h.title.lower()))
        if hits:
            self._last_query = needle
        return hits[:limit]

    #: The needle the last non-empty :meth:`search` used, so a caller can print
    #: "nothing on X" with the exact term that was tried rather than the raw
    #: question. ``None`` until a search succeeds.
    _last_query: "str | None" = None

    def coverage(self, query: str) -> dict:
        """What the index can and cannot answer, for a zero-coverage reply.

        A grounded consumer has to be able to say *why* it found nothing, and
        the two reasons call for different answers: nothing matched (the wiki
        does not cover this) versus it matched nothing in the body because the
        index holds titles only (``full_text_search`` is off — the wiki may
        well cover it, and a grep of the sources would find it).
        """
        hits = self.search(query)
        needle = _norm(query.strip(_TRIM))
        self._last_query = needle or self._last_query
        body_indexed = any(r.get("text") for r in self._records)
        return {
            "query": needle,
            "hits": hits,
            "index_size": len(self._records),
            "body_indexed": body_indexed,
            #: The honest verdict. ``no_body_text`` is not "not covered".
            "verdict": (
                "found" if hits
                else "no_body_text" if not body_indexed
                else "not_covered"
            ),
        }

    @staticmethod
    def _score(record: dict, needle: str, words: list) -> tuple:
        """``(score, where)`` — the field weights are the contract, so they are
        named here rather than buried in an expression."""
        title = _norm(record.get("title", ""))
        if needle == title:
            return 100.0, "title"
        if needle in title:
            return 60.0, "title"
        for alias in record.get("aliases") or []:
            if needle in _norm(alias):
                return 50.0, "alias"
        for term in record.get("terms") or []:
            if needle in _norm(term):
                return 40.0, "term"
        text = _norm(record.get("text", "") or record.get("excerpt", ""))
        if needle in text:
            return 20.0, "text"
        # Every word present, scattered: real but weak.
        return 10.0, "text"


def open_site(output_dir: "Path | str", wiki_root: "Path | str | None" = None) -> Site:
    """Open a built site. ``wiki_root`` is only needed for :meth:`Site.source`."""
    return Site(output_dir, wiki_root)


def catalog_lines(site: Site) -> list:
    """One line per note — ``title — excerpt`` — grouped by URL prefix.

    The retrieval floor for an agent that has to read a whole site before it
    can answer: one pass over a few dozen lines beats a grep of the sources,
    and it is the same view a reader gets on a ``home_style="catalog"`` page.
    """
    groups: dict = {}
    for record in site.records:
        url = record.get("url", "")
        parts = [p for p in url.split("/") if p]
        group = parts[0] if len(parts) > 1 else ""
        groups.setdefault(group, []).append(
            f"{record.get('title', '')} — {record.get('excerpt', '')}".rstrip(" —")
        )
    return [f"## {g or '(root)'}\n" + "\n".join(f"- {line}" for line in lines)
            for g, lines in sorted(groups.items())]


#: Kept for callers that want the raw needle-normalisation rule.
normalise_query = _norm
