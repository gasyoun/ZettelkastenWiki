"""The publish orchestrator: home page, note pages, nav, search index,
sitemap, robots and optional .htaccess/OG images."""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

from .catalog import (
    Note,
    escape_attr,
    load_catalog,
    markdown_excerpt,
    search_body_text,
    search_record,
)
from .config import SiteConfig, _run
from .jsonld import json_ld_for_note
from .markdown import markdown_to_html
from .shell import page_shell


def publish(config: SiteConfig, output_dir: "str | Path", render_og: "bool | None" = None) -> Path:
    """Build the whole site into ``output_dir`` (wiped first). Returns it."""
    output_path = Path(output_dir)
    _ensure_safe_output_path(output_path, config)
    if output_path.exists():
        shutil.rmtree(output_path)
    output_path.mkdir(parents=True, exist_ok=True)

    for subdir, source in config.static_assets.items():
        source = Path(source)
        if source.is_dir():
            shutil.copytree(
                source,
                output_path / subdir,
                ignore=shutil.ignore_patterns("README.md", ".gitkeep"),
            )

    notes = load_catalog(config)

    og_enabled = config.og_images if render_og is None else render_og
    if og_enabled:
        from .og import write_og_images

        write_og_images(output_path, notes, config)

    backlinks = _compute_backlinks(notes, config) if config.backlinks else {}
    render_home(output_path, notes, config)
    for note in notes:
        render_note(output_path, note, notes, config, backlinks.get(note.rel_path, []))

    write_search_index(output_path, notes, config)
    write_sitemap(output_path, notes, config)
    write_robots(output_path, config)
    if config.emit_htaccess:
        write_htaccess(output_path, config)
    return output_path


def _ensure_safe_output_path(output_path: Path, config: SiteConfig) -> None:
    """Refuse output paths that would wipe the source tree or its parents."""
    root = Path(config.wiki_root).resolve()
    out = output_path.resolve()
    if out == root or root.is_relative_to(out):
        raise ValueError(
            "publish() refuses to wipe the source tree or its parent; "
            f"choose an output directory outside {root}"
        )


# --- home page --------------------------------------------------------------


def render_article_cards(notes_list: list, config: SiteConfig) -> str:
    cards = "".join(
        f'<a class="article-card" href="{escape_attr(n.url_path)}">'
        f"{_run(config.hooks.card_visual, note=n, notes=None, config=config)}"
        f'<strong class="ac-title">{html.escape(n.title)}</strong>'
        f'<p class="ac-excerpt">{html.escape(n.seo_description)}</p>'
        f'<span class="ac-cta">{html.escape(config.strings.read_more)}</span>'
        f"</a>"
        for n in notes_list
    )
    return f'<div class="article-cards">{cards}</div>'


def _home_sections(notes: list, config: SiteConfig) -> str:
    sections = []
    for label, group_notes_list in group_notes(notes, config).items():
        style = "list"
        spec = config.group(group_notes_list[0].group) if group_notes_list else None
        if spec:
            style = spec.home_style
        if style == "hidden":
            continue
        sec_id = html.escape(label.lower().replace(" ", "-"))
        if style == "cards":
            sections.append(
                f'<section id="{sec_id}">'
                f"<h2>{html.escape(label)}</h2>"
                f"{render_article_cards(group_notes_list, config)}"
                f"</section>"
            )
        elif style == "accordion":
            # Native <details>: keyboard/screen-reader accessible, and the
            # excerpt stays in the DOM (crawlable) while collapsed.
            items = "\n".join(
                f'<details class="faq-item">'
                f"<summary>{html.escape(note.title)}</summary>"
                f'<div class="faq-answer"><p>{html.escape(markdown_excerpt(note.body, 220))}</p>'
                f'<p><a href="{note.url_path}">{html.escape(config.strings.details_label)}</a></p></div>'
                f"</details>"
                for note in group_notes_list
            )
            sections.append(f'<section id="{sec_id}"><h2>{html.escape(label)}</h2>{items}</section>')
        elif style == "catalog":
            # Generated index: one line per note — title plus the agent-facing
            # `description` ("what this covers and when to read it"), falling
            # back to the SEO field when no description was written
            # (docs/adr/0001). Every group set to "catalog" makes the home page
            # a whole-wiki index grouped by domain.
            rows = []
            for note in group_notes_list:
                desc = note.description or note.seo_description
                desc_html = (
                    f' <span class="catalog-desc">{html.escape(desc)}</span>' if desc else ""
                )
                rows.append(
                    f'<li><a href="{note.url_path}">{html.escape(note.title)}</a>{desc_html}</li>'
                )
            sections.append(
                f'<section id="{sec_id}"><h2>{html.escape(label)}</h2>'
                f'<ul class="catalog-list">{"".join(rows)}</ul></section>'
            )
        else:
            links = "\n".join(
                f'<li><a href="{note.url_path}">{html.escape(note.title)}</a></li>'
                for note in group_notes_list
            )
            sections.append(
                f'<section id="{sec_id}"><h2>{html.escape(label)}</h2><ul>{links}</ul></section>'
            )
    return "".join(sections)


def _default_status(note: Note, config: SiteConfig) -> str:
    """Fallback classifier: frontmatter ``status`` (first word) else group."""
    raw = str(note.frontmatter.get("status", "")).strip()
    return raw.split()[0].lower() if raw else note.group


def _status_home(notes: list, config: SiteConfig) -> str:
    """Home as a status-grouped memory index: a counts summary + one section
    per bucket, notes newest-first with date + group badges."""
    classify = config.status_of or _default_status
    buckets: dict = {}
    for note in notes:
        try:
            key = classify(note, config) or "other"
        except TypeError:  # a classifier that takes only the note
            key = classify(note) or "other"
        buckets.setdefault(str(key), []).append(note)

    labels = dict(config.status_buckets)
    order = [k for k, _ in config.status_buckets if k in buckets]
    order += sorted(k for k in buckets if k not in labels)

    summary = " · ".join(f"{labels.get(k, k.title())}: {len(buckets[k])}" for k in order)
    sections = [
        f"<h1>{html.escape(config.site_name)}</h1>",
        f'<p class="status-summary">{html.escape(summary)}</p>',
    ]
    for key in order:
        items = sorted(buckets[key], key=lambda n: (n.git_date or "", n.title), reverse=True)
        label = labels.get(key, key.title())
        rows = []
        for n in items:
            meta = " · ".join(x for x in (n.git_date, n.group) if x)
            meta_html = f' <span class="mi-meta">{html.escape(meta)}</span>' if meta else ""
            rows.append(f'<li><a href="{n.url_path}">{html.escape(n.title)}</a>{meta_html}</li>')
        sec_id = html.escape(key.lower().replace(" ", "-"))
        sections.append(
            f'<section class="mi-section" id="{sec_id}">'
            f"<h2>{html.escape(label)} ({len(items)})</h2>"
            f'<ul class="mi-list">{"".join(rows)}</ul></section>'
        )
    return "\n".join(sections)


def render_home(output_dir: Path, notes: list, config: SiteConfig) -> None:
    custom = None
    if config.hooks.home_body is not None:
        custom = config.hooks.home_body(notes=notes, config=config)
    if custom is not None:
        body = custom
    elif config.status_home:
        body = _status_home(notes, config)
    else:
        body = f"<h1>{html.escape(config.site_name)}</h1>\n" + _home_sections(notes, config)

    # When the home_extra_jsonld hook is present, its returned list is used
    # EXACTLY (order matters byte-for-byte for parity migrations); otherwise a
    # default WebSite+SearchAction block is emitted.
    main_jsonld = None
    if config.hooks.home_main_jsonld is not None:
        main_jsonld = config.hooks.home_main_jsonld(notes=notes, config=config)
    if config.hooks.home_extra_jsonld is not None:
        extra_jsonld = config.hooks.home_extra_jsonld(notes=notes, config=config) or []
    else:
        extra_jsonld = [
            {
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": config.site_name,
                "url": f"{config.base_url}/",
                "inLanguage": config.language,
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": {
                        "@type": "EntryPoint",
                        "urlTemplate": f"{config.base_url}/?q={{search_term_string}}",
                    },
                    "query-input": "required name=search_term_string",
                },
            }
        ]

    nav = None
    if config.hooks.nav_override is not None:
        nav = config.hooks.nav_override(note=None, notes=notes, config=config)
    if nav is None:
        nav = render_nav(notes, config)

    html_text = page_shell(
        config=config,
        title=config.home_title or config.site_name,
        description=config.home_description or f"{config.site_name} — {len(notes)} pages",
        canonical_url=f"{config.base_url}/",
        body=body,
        nav=nav,
        og_image=config.home_og_image or f"{config.base_url}/og/index.png",
        og_type="website",
        json_ld=main_jsonld
        or {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": config.site_name,
            "url": f"{config.base_url}/",
            "inLanguage": config.language,
        },
        extra_jsonld=extra_jsonld,
    )
    write_text(output_dir / "index.html", html_text)


# --- note pages -------------------------------------------------------------


def _ensure_single_h1(body: str, title: str) -> str:
    """Guarantee exactly one `<h1>` in rendered ``body``: inject one from the
    title when there is none, and demote any extras to `<h2>` (arbitrary
    repo docs often carry several top-level headings)."""
    import html as _html
    import re as _re

    positions = [m.start() for m in _re.finditer(r"<h1\b", body)]
    if not positions:
        return f"<h1>{_html.escape(title)}</h1>\n{body}"
    if len(positions) == 1:
        return body
    # Keep the first; demote the rest (and their closing tags) to <h2>.
    first_end = body.index("</h1>", positions[0]) + len("</h1>")
    head, tail = body[:first_end], body[first_end:]
    tail = tail.replace("<h1>", "<h2>").replace("<h1 ", "<h2 ").replace("</h1>", "</h2>")
    return head + tail


def render_note(
    output_dir: Path, note: Note, notes: list, config: SiteConfig, backlinks: "list | None" = None
) -> None:
    body = markdown_to_html(note.body, note, notes, config)
    # Defaults / memory layer (opt-in): guarantee exactly one <h1> per page.
    if config.enforce_single_h1:
        body = _ensure_single_h1(body, note.title)
    elif config.title_from_h1 and "<h1" not in body:
        import html as _html

        body = f"<h1>{_html.escape(note.title)}</h1>\n{body}"
    if config.hooks.note_body_filter is not None:
        body = config.hooks.note_body_filter(body=body, note=note, notes=notes, config=config)
    extras = _run(config.hooks.note_extras, note=note, notes=notes, config=config)
    cta_html = render_cta(note, config)
    related_html = render_related(note, notes, config)
    backlinks_html = render_backlinks(backlinks or [], config)
    provenance_html = render_provenance(note, config)

    nav = None
    if config.hooks.nav_override is not None:
        nav = config.hooks.nav_override(note=note, notes=notes, config=config)
    if nav is None:
        spec = config.group(note.group)
        nav = (
            _standalone_nav(note, notes, config)
            if spec and spec.standalone_nav
            else render_nav(notes, config)
        )

    html_text = page_shell(
        config=config,
        title=note.seo_title,
        description=note.seo_description,
        canonical_url=note.canonical_url,
        body=f"{body}{provenance_html}{extras}{cta_html}{related_html}{backlinks_html}",
        nav=nav,
        note=note,
        og_image=note.og_image,
        json_ld=json_ld_for_note(note, config),
        # Recency: frontmatter last_updated wins, else the git commit date.
        last_updated=str(note.frontmatter.get("last_updated", "")) or note.git_date,
    )
    write_text(output_dir / note.group / note.slug / "index.html", html_text)


def _standalone_nav(note: Note, notes: list, config: SiteConfig) -> str:
    """Minimal own-group nav (the lead-gen pattern): this group's pages + home."""
    siblings = [n for n in notes if n.group == note.group]
    links = "\n".join(
        f'<li><a href="{n.url_path}">{html.escape(n.title)}</a></li>' for n in siblings
    )
    spec = config.group(note.group)
    label = spec.nav_label if spec and spec.nav_label else note.group
    return (
        f'<nav class="nav-group" aria-label="{escape_attr(label)}">'
        f"<h2>{html.escape(label)}</h2><ul>{links}"
        f'<li><a href="{config.base_path}/">{html.escape(config.site_name)} →</a></li>'
        f"</ul></nav>"
    )


def render_cta(note: Note, config: SiteConfig) -> str:
    if not note.cta_primary and not note.cta_secondary:
        return ""
    links = []
    if note.cta_primary:
        label, url = note.cta_primary
        links.append(f'<a href="{escape_attr(url)}">{html.escape(label)}</a>')
    if note.cta_secondary:
        label, url = note.cta_secondary
        links.append(f'<a class="secondary" href="{escape_attr(url)}">{html.escape(label)}</a>')
    return (
        f'\n<section class="cta">\n  <h2>{html.escape(config.strings.cta_heading)}</h2>\n  '
        + "\n  ".join(links)
        + "\n</section>\n"
    )


def render_related(note: Note, notes: list, config: SiteConfig) -> str:
    candidates = [
        item
        for item in notes
        if item.rel_path != note.rel_path
        and (item.section == note.section or (note.track and item.track == note.track))
    ][:6]
    if not candidates:
        return ""
    links = "\n".join(
        f'<li><a href="{item.url_path}">{html.escape(item.title)}</a></li>' for item in candidates
    )
    return (
        f'<section class="related"><h2>{html.escape(config.strings.related_heading)}</h2>'
        f"<ul>{links}</ul></section>"
    )


def _compute_backlinks(notes: list, config: SiteConfig) -> dict:
    """rel_path → notes that reference it (the reverse link graph). Scans each
    note body for both ``[[wikilinks]]`` AND Markdown-link targets ending in
    ``<name>.md`` — the latter resolves relative links *and* full repo URLs
    (e.g. a GitHub blob URL to a sibling handoff) by filename stem, so the
    backlinks work on corpora that use ordinary Markdown links, not just
    wikilinks."""
    import re as _re

    from .markdown import autolink_target, resolve_wiki_link

    by_rel = {n.rel_path: [] for n in notes}
    wikilink = _re.compile(r"\[\[([^]|\n]+)(?:\|[^]\n]+)?]]")
    mdlink = _re.compile(r"\]\(([^)\s]+\.md)(?:[#?][^)\s]*)?\)")
    autolink_re = (
        _re.compile("|".join(f"(?:{p})" for p in config.autolink_patterns))
        if config.autolink_patterns
        else None
    )
    for src in notes:
        seen = set()

        def _add(resolved):
            if resolved is not None and resolved.rel_path != src.rel_path:
                if resolved.rel_path not in seen:
                    seen.add(resolved.rel_path)
                    by_rel[resolved.rel_path].append(src)

        for target in wikilink.findall(src.body):
            _url, resolved = resolve_wiki_link(target, src, notes, config)
            _add(resolved)
        # Markdown-link URLs → the trailing filename stem (handles ../x.md and
        # https://…/handoffs/H103_….md alike).
        for url in mdlink.findall(src.body):
            _url, resolved = resolve_wiki_link(url.rsplit("/", 1)[-1][:-3], src, notes, config)
            _add(resolved)
        # Bare autolink tokens (e.g. H103) in prose also count as references.
        if autolink_re is not None:
            for m in autolink_re.finditer(src.body):
                _add(autolink_target(m.group(0), notes))
    return by_rel


def render_provenance(note: Note, config: SiteConfig) -> str:
    """Provenance block: sources, verification date, supersedes (ADR-0002).

    Renders nothing when the note records none of the three, so an existing
    site's output is unchanged on upgrade — the feature is default-off by
    construction rather than by a flag.
    """
    parts = []
    if note.sources:
        items = "".join(f"<li>{html.escape(s)}</li>" for s in note.sources)
        parts.append(
            f"<h2>{html.escape(config.strings.provenance_heading)}</h2><ul>{items}</ul>"
        )
    if note.verified:
        parts.append(
            f'<p class="provenance-verified">{html.escape(config.strings.verified_label)}: '
            f"{html.escape(note.verified)}</p>"
        )
    if note.supersedes:
        items = "".join(f"<li>{html.escape(s)}</li>" for s in note.supersedes)
        parts.append(
            f"<h2>{html.escape(config.strings.supersedes_label)}</h2><ul>{items}</ul>"
        )
    if not parts:
        return ""
    return f'<section class="provenance">{"".join(parts)}</section>'


def render_backlinks(sources: list, config: SiteConfig) -> str:
    if not sources:
        return ""
    ordered = sorted(sources, key=lambda n: (n.git_date, n.title), reverse=True)
    links = "\n".join(
        f'<li><a href="{n.url_path}">{html.escape(n.title)}</a></li>' for n in ordered
    )
    return (
        f'<section class="backlinks"><h2>{html.escape(config.strings.backlinks_heading)}</h2>'
        f"<ul>{links}</ul></section>"
    )


def _sorted_group(items: list, spec) -> list:
    if spec is not None and spec.sort == "recency":
        # Newest git commit first; notes without a date sink to the bottom.
        return sorted(items, key=lambda n: (n.git_date or "", n.title), reverse=True)
    return sorted(items, key=lambda n: n.title)


# --- nav --------------------------------------------------------------------


def group_notes(notes: list, config: SiteConfig) -> dict:
    """Group notes into ordered nav/home sections. Group order follows
    ``config.groups``; the per-note ``group_label`` hook can split one group
    into several labelled sections (the "Courses: {track}" pattern)."""
    buckets: dict[str, list] = {}
    for spec in config.groups:
        for note in notes:
            if note.group != spec.name:
                continue
            label = ""
            if config.hooks.group_label is not None:
                label = config.hooks.group_label(note=note, config=config) or ""
            label = label or spec.nav_label or spec.name
            buckets.setdefault(label, []).append((note, spec))
    result = {}
    for label, pairs in buckets.items():
        if not pairs:
            continue
        spec = pairs[0][1]
        result[label] = _sorted_group([n for n, _ in pairs], spec)
    return result


def render_nav(notes: list, config: SiteConfig) -> str:
    sections = []
    for label, group_notes_list in group_notes(notes, config).items():
        spec = config.group(group_notes_list[0].group)
        if spec and spec.standalone_nav:
            continue  # standalone groups don't appear in the main tree
        links = "\n".join(
            f'<li><a href="{note.url_path}">{html.escape(note.title)}</a></li>'
            for note in group_notes_list
        )
        sections.append(
            f'<nav class="nav-group" aria-label="{escape_attr(label)}">'
            f"<h2>{html.escape(label)}</h2><ul>{links}</ul></nav>"
        )
    top = _run(config.hooks.nav_top, note=None, notes=notes, config=config)
    return top + "\n".join(sections)


# --- machine outputs --------------------------------------------------------


def write_search_index(output_dir: Path, notes: list, config: "SiteConfig | None" = None) -> None:
    extra = config.extra_search_terms if config else None
    full_text = bool(config and config.full_text_search)
    body_chars = config.body_search_chars if config else 4000
    records = []
    for note in notes:
        if not note.indexable:
            continue
        record = search_record(note)
        if extra is not None:
            record["terms"] = record["terms"] + [t for t in extra(note) if t]
        if full_text:
            # Cleaned body text so a query matches content, not just titles —
            # the recall win for AI-memory sites. Preserves hyphens/slashes so
            # technical terms stay searchable.
            record["text"] = search_body_text(note.body, body_chars)
        records.append(record)
    # Minified: fetched by the client, not read by humans.
    write_text(
        output_dir / "search.json",
        json.dumps(records, ensure_ascii=False, separators=(",", ":")),
    )


def write_sitemap(output_dir: Path, notes: list, config: SiteConfig) -> None:
    urls = [f"{config.base_url}/"]
    urls.extend(note.canonical_url for note in notes if note.indexable)
    body = "\n".join(f"  <url><loc>{html.escape(url)}</loc></url>" for url in sorted(set(urls)))
    write_text(
        output_dir / "sitemap.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}\n</urlset>\n',
    )


def write_robots(output_dir: Path, config: SiteConfig) -> None:
    write_text(
        output_dir / "robots.txt",
        f"User-agent: *\nAllow: {config.base_path}/\nSitemap: {config.base_url}/sitemap.xml\n",
    )


_HTACCESS = """\
# Static site. RewriteEngine Off keeps a CMS on the same host (e.g. WordPress)
# from intercepting these paths — they are served straight from disk.
RewriteEngine Off

<IfModule mod_deflate.c>
  AddOutputFilterByType DEFLATE text/html text/plain text/css text/xml \\
    application/javascript application/json application/xml \\
    image/svg+xml application/rss+xml
</IfModule>

<IfModule mod_expires.c>
  ExpiresActive On
  ExpiresByType text/html "access plus 1 hour"
  ExpiresByType application/json "access plus 1 day"
  ExpiresByType image/png "access plus 1 year"
  ExpiresByType image/svg+xml "access plus 1 year"
  ExpiresByType text/css "access plus 1 year"
  ExpiresByType application/javascript "access plus 1 year"
</IfModule>
"""


def write_htaccess(output_dir: Path, config: "SiteConfig | None" = None) -> None:
    content = config.htaccess_content if config and config.htaccess_content is not None else _HTACCESS
    write_text(output_dir / ".htaccess", content)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # newline="\n" pins LF regardless of build host — Path.write_text's default
    # universal-newline translation otherwise makes generated-output hashes a
    # property of the platform (CRLF on Windows, LF elsewhere).
    path.write_text(text, encoding="utf-8", newline="\n")
