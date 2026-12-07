"""ZettelkastenWiki — static knowledge-site generator for Zettelkasten-style
Markdown wikis.

Extracted from the ORS-FAQ generator (samskrtam.ru/faq, ~170-test suite):
wikilink resolution, SEO/OG/JSON-LD, reciprocal hreflang, client-side search,
sitemap, a data-driven quiz engine, render hooks for theming, and a reusable
invariant test harness (:mod:`zettelkastenwiki.testing`).
"""

from .catalog import Note, load_catalog, markdown_excerpt, slugify
from .config import GroupSpec, Hooks, SiteConfig, Strings
from .markdown import markdown_to_html, resolve_wiki_link
from .quiz import QuizCTA, QuizOption, QuizQuestion, QuizResult, QuizSpec, render_quiz
from .read import Hit, Site, catalog_lines, open_site
from .site import publish

__version__ = "0.6.2"

__all__ = [
    "GroupSpec",
    "Hit",
    "Hooks",
    "Note",
    "QuizCTA",
    "QuizOption",
    "QuizQuestion",
    "QuizResult",
    "QuizSpec",
    "Site",
    "SiteConfig",
    "Strings",
    "__version__",
    "catalog_lines",
    "load_catalog",
    "markdown_excerpt",
    "markdown_to_html",
    "open_site",
    "publish",
    "render_quiz",
    "resolve_wiki_link",
    "slugify",
]
