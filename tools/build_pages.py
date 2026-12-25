#!/usr/bin/env python3
"""
根据统一内容文件 data/site-content.json 生成 10 个静态页面。

用法：
  python tools/build_pages.py

页面正文、列表、统计、招生信息、联系方式等均来自 site-content.json；
论文数据仍来自 data/publications.json，并作为 publications.html 的静态降级内容。
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT_PATH = ROOT / "data" / "site-content.json"
PUBLICATIONS_PATH = ROOT / "data" / "publications.json"

NAV = [
    ("index.html", "首页", "home"),
    ("research.html", "研究方向", "research"),
    ("publications.html", "成果及论文", "publications"),
    ("admissions.html", "招生信息", "admissions"),
    ("contact.html", "联系我", "contact"),
]

PAGE_LABELS = {key: label for _, label, key in NAV}

DESCRIPTIONS = {
    "home": "{site}，青岛科技大学高分子科学与工程学院教授、博士生导师。研究方向包括高分子结晶、外延生长、多晶型转变与取向薄膜。{year} 级硕士、博士招生中。",
    "research": "{site}的研究方向：高分子外延结晶与取向结构、多晶型转变与相变调控、取向超薄膜制备与性能、高分子纳米复合材料。",
    "publications": "{site}的科研项目、科研基金、专利、获奖与论文清单；论文按年份分组，支持从 ORCID / Web of Science 自动同步。",
    "admissions": "{year} 级硕士、博士与本科科研训练招生信息，包括名额、申请方式与常见问题。",
    "contact": "{site}的联系方式、办公地址与学术档案链接。",
}

DIRECTION_ICONS = [
    '<svg viewBox="0 0 24 24"><path d="M8 21v-6.5a2 2 0 0 1 4 0V17"/><path d="M12 14V7a2 2 0 1 1 4 0v7"/><path d="M16 11a2 2 0 1 1 4 0v5.5a6 6 0 0 1-6 6h-2a6 6 0 0 1-5.2-3L4 14a1.8 1.8 0 0 1 3-1.9l1 1.6"/></svg>',
    '<svg viewBox="0 0 24 24"><path d="M12 2.8 20 7.4v9.2L12 21.2 4 16.6V7.4Z"/><path d="M12 8v8M8 12h8"/></svg>',
    '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M6 12h3l2-4 3 8 2-4h2"/></svg>',
    '<svg viewBox="0 0 24 24"><path d="M4 17c4 0 4-8 8-8s4 8 8 8"/><path d="M4 20h16"/><circle cx="8" cy="13" r="1"/><circle cx="12" cy="9" r="1"/><circle cx="16" cy="13" r="1"/></svg>',
]


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print(f"[错误] 无法读取 {path}: {exc}", file=sys.stderr)
        return default


CONTENT = load_json(CONTENT_PATH, {})
SITE = CONTENT.get("site") or {}
PROFILE_LINKS = CONTENT.get("profileLinks") or {}


def esc(value):
    return html.escape(str(value or ""), quote=True)


def substitute(value):
    text = str(value or "")
    mapping = {
        "{{year}}": SITE.get("admissionYear", ""),
        "{{email}}": SITE.get("email", ""),
        "{{site}}": SITE.get("name", ""),
        "{{name}}": SITE.get("piName", ""),
        "{{tagline}}": SITE.get("tagline", ""),
        "{{piRole}}": SITE.get("piRole", ""),
    }
    for token, replacement in mapping.items():
        text = text.replace(token, str(replacement))
    return text


def link_tokens():
    def profile(key, label, fallback):
        href = PROFILE_LINKS.get(key) or fallback
        return f'<a class="text-link" href="{esc(href)}" target="_blank" rel="noopener">{label}</a>'

    return {
        "{{admissionsLink}}": '<a class="text-link" href="admissions.html">招生信息</a>',
        "{{publicationsLink}}": '<a class="text-link" href="publications.html">成果及论文</a>',
        "{{orcidLink}}": profile("orcid", "ORCID", "https://orcid.org/"),
        "{{scholarLink}}": profile("googleScholar", "Google Scholar", "https://scholar.google.com/"),
        "{{researchgateLink}}": profile("researchgate", "ResearchGate", "https://www.researchgate.net/"),
        "{{wosLink}}": profile("webOfScience", "Web of Science", "https://www.webofscience.com/wos/author/record/"),
    }


def text(value, br=True):
    rendered = esc(substitute(value))
    for token, markup in link_tokens().items():
        rendered = rendered.replace(token, markup)
    if br:
        rendered = rendered.replace("\n", "<br>")
    return rendered


def attr(value):
    return esc(substitute(value))


def profile_href(key, fallback="#"):
    href = PROFILE_LINKS.get(key) or fallback
    return esc(href)


def site_origin():
    raw = str(SITE.get("domain") or "").strip().rstrip("/")
    if not raw:
        return ""
    if not raw.startswith(("http://", "https://")):
        raw = "https://" + raw
    return raw


def site_host():
    raw = str(SITE.get("domain") or "").strip()
    if not raw:
        return ""
    raw = raw.replace("https://", "").replace("http://", "")
    return raw.split("/", 1)[0].split(":", 1)[0]


def header(active):
    links = []
    for href, label, key in NAV:
        current = ' class="active" aria-current="page"' if key == active else ""
        links.append(f'<a href="{href}"{current}>{label}</a>')
    year = esc(SITE.get("admissionYear", ""))
    label = esc(SITE.get("admissionLabel", ""))
    name = esc(SITE.get("name", ""))
    tagline = esc(SITE.get("tagline", ""))
    seal_alt = esc(SITE.get("sealAlt", "院徽"))
    return f"""
<header class="site-header">
  <div class="container header-top">
    <a class="brand" href="index.html" aria-label="{name} · 返回首页">
      <img class="brand-seal" src="assets/seal.jpg" alt="{seal_alt}">
      <span class="brand-copy">
        <span class="brand-title">{name}</span>
        <span class="brand-sub">{tagline}</span>
      </span>
    </a>
    <div class="header-utility">
      <span class="utility-note">{year} 级{label}</span>
      <a class="utility-link" href="admissions.html">查看招生信息</a>
    </div>
  </div>
</header>
<nav class="main-nav" aria-label="主导航">
  <div class="container nav-scroll">
    {''.join(links)}
  </div>
</nav>
"""


def footer():
    name = esc(SITE.get("name", ""))
    tagline = esc(SITE.get("tagline", ""))
    email = esc(SITE.get("email", ""))
    return f"""
<footer class="site-footer">
  <div class="container">
    <div class="footer-links">
      <span>友情链接：</span>
      <a href="{profile_href('googleScholar', 'https://scholar.google.com/')}" target="_blank" rel="noopener">Google Scholar</a>
      <a href="{profile_href('orcid', 'https://orcid.org/')}" target="_blank" rel="noopener">ORCID</a>
      <a href="{profile_href('researchgate', 'https://www.researchgate.net/')}" target="_blank" rel="noopener">ResearchGate</a>
      <a href="{profile_href('webOfScience', 'https://www.webofscience.com/wos/author/record/')}" target="_blank" rel="noopener">Web of Science</a>
      <a href="https://www.nsfc.gov.cn/" target="_blank" rel="noopener">国家自然科学基金委员会</a>
    </div>
    <div class="footer-bottom">
      <span>© <span data-year>{SITE.get('copyrightYear', '2026')}</span> {name} · {tagline}</span>
      <span>招生咨询：<a href="mailto:{email}">{email}</a></span>
    </div>
  </div>
</footer>
<div class="toast" role="status" aria-live="polite"></div>
<script src="script.js"></script>
"""


def breadcrumb(label):
    if not label:
        return ""
    return f"""
  <div class="breadcrumb">
    <div class="container"><a href="index.html">首页</a><span class="sep">›</span><span class="current">{esc(label)}</span></div>
  </div>"""


def layout(key, title, content, home=False):
    description = DESCRIPTIONS.get(key, "").format(
        year=SITE.get("admissionYear", ""),
        site=SITE.get("name", ""),
    )
    main = content if home else (
        breadcrumb(PAGE_LABELS.get(key, "")) +
        f'\n  <div class="container page-main">{content}</div>'
    )
    meta_title = title
    if key == "home":
        meta_title = f"{SITE.get('name', '')}｜{SITE.get('tagline', '')}"
    else:
        meta_title = f"{PAGE_LABELS.get(key, '')}｜{SITE.get('name', '')}"

    origin = site_origin()
    if origin:
        page_path = "/" if key == "home" else "/" + FILES.get(key, "index.html")
        canonical = origin + page_path
        og_image = origin + "/og-cover.png"
        canonical_html = f'\n  <link rel="canonical" href="{esc(canonical)}">'
        og_url_html = f'\n  <meta property="og:url" content="{esc(canonical)}">'
    else:
        canonical_html = ""
        og_url_html = ""
        og_image = "og-cover.png"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(meta_title)}</title>
  <meta name="description" content="{esc(description)}">{canonical_html}{og_url_html}
  <meta property="og:type" content="website">
  <meta property="og:locale" content="zh_CN">
  <meta property="og:title" content="{esc(meta_title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:image" content="{esc(og_image)}">
  <link rel="icon" href="favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <a class="skip-link" href="#main">跳到正文</a>
  {header(key)}
  <main id="main">{main}
  </main>
  {footer()}
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Home
# ---------------------------------------------------------------------------

BANNER = """
<section class="home-banner" aria-labelledby="home-title">
  <div class="container banner-inner">
    <div class="banner-copy">
      <p class="banner-kicker">{kicker}</p>
      <h1 class="banner-title" id="home-title">{title}</h1>
      <p class="banner-lead">{lead}</p>
      <div class="banner-actions">
        <a class="btn btn--light" href="research.html">了解研究方向</a>
        <a class="btn btn--ghost" href="admissions.html">{year} 级招生信息</a>
      </div>
    </div>
    <div class="banner-art" aria-hidden="true">
      <span class="banner-dots"></span>
      <div class="banner-sensor">
        <div class="banner-stack">
          <div class="banner-layer banner-layer--1"></div>
          <div class="banner-layer banner-layer--2"></div>
          <div class="banner-layer banner-layer--3">
            <svg viewBox="0 0 240 240">
              <defs>
                <pattern id="bannerDots" width="24" height="24" patternUnits="userSpaceOnUse">
                  <circle cx="12" cy="12" r="2.1" fill="rgba(255,226,176,.86)"/>
                </pattern>
              </defs>
              <rect x="48" y="48" width="144" height="144" rx="10" fill="url(#bannerDots)" opacity=".9"/>
              <g fill="none" stroke="rgba(255,226,176,.58)" stroke-width="1">
                <path d="M22 62h26V36M218 62h-26V36M22 178h26v26M218 178h-26v26"/>
                <circle cx="120" cy="120" r="54" stroke="rgba(255,255,255,.24)"/>
              </g>
              <circle cx="120" cy="120" r="18" fill="none" stroke="rgba(255,232,194,.62)"/>
              <circle cx="120" cy="120" r="4" fill="rgba(255,232,194,.94)"/>
            </svg>
          </div>
          <div class="banner-core"></div>
        </div>
      </div>
    </div>
  </div>
</section>
"""


def page_home():
    home = CONTENT.get("home") or {}
    banner = BANNER.format(
        kicker=text(home.get("bannerKicker", "")),
        title=text(home.get("bannerTitle", ""), br=True),
        lead=text(home.get("bannerLead", "")),
        year=esc(SITE.get("admissionYear", "")),
    )

    research_cards = []
    for index, direction in enumerate((CONTENT.get("research") or {}).get("directions") or []):
        icon = DIRECTION_ICONS[index % len(DIRECTION_ICONS)]
        tag_items = "".join(f"<li>{text(tag)}</li>" for tag in split_tags(direction.get("tags")))
        research_cards.append(f"""<article class="research-card">
        <div class="research-icon" aria-hidden="true">{icon}</div>
        <h3>{text(direction.get('title',''))}</h3>
        <p>{text(direction.get('short',''))}</p>
        <ul class="card-tags">{tag_items}</ul>
      </article>""")

    links = [
        (profile_href("googleScholar", "https://scholar.google.com/"), "Google Scholar · 论文列表"),
        (profile_href("orcid", "https://orcid.org/"), "ORCID · 学术档案"),
        (profile_href("researchgate", "https://www.researchgate.net/"), "ResearchGate"),
        (profile_href("webOfScience", "https://www.webofscience.com/wos/author/record/"), "Web of Science"),
        ("https://www.nsfc.gov.cn/", "国家自然科学基金委员会"),
        ("https://www.edu.cn/", "中国教育和科研计算机网"),
    ]
    links_html = "".join(f'<a href="{href}" target="_blank" rel="noopener">{label}</a>' for href, label in links)

    return banner + f"""
<section class="home-section" aria-labelledby="intro-title">
  <div class="container">
    <h2 class="section-heading" id="intro-title">个人简介</h2>
    <div class="intro-grid">
      <div class="pi-card">
        <div class="pi-avatar"><img src="assets/figures/avatar.jpg" alt="{esc(SITE.get('piName', '') or '头像')}"></div>
        <div class="pi-name">{esc(SITE.get('piName', ''))}</div>
        <div class="pi-role">{text(SITE.get('piRole', ''))}</div>
      </div>
      <div>
        <p class="pi-bio">{text(home.get('bio',''))}</p>
        <div class="pi-links">
          <a href="mailto:{esc(SITE.get('email',''))}">发送邮件</a>
          <a href="{profile_href('googleScholar', 'https://scholar.google.com/')}" target="_blank" rel="noopener">Google Scholar</a>
          <a href="{profile_href('orcid', 'https://orcid.org/')}" target="_blank" rel="noopener">ORCID</a>
          <a href="{profile_href('researchgate', 'https://www.researchgate.net/')}" target="_blank" rel="noopener">ResearchGate</a>
        </div>
      </div>
    </div>
  </div>
</section>

<section class="home-section" aria-labelledby="research-home-title">
  <div class="container">
    <div class="section-heading-row">
      <h2 class="section-heading" id="research-home-title">研究方向</h2>
      <a class="more-link" href="research.html">更多 &gt;</a>
    </div>
    <div class="research-grid">
      {''.join(research_cards)}
    </div>
  </div>
</section>

<section class="home-section" aria-labelledby="links-title">
  <div class="container">
    <div class="section-heading-row">
      <h2 class="section-heading" id="links-title">常用链接</h2>
    </div>
    <div class="links-list">{links_html}</div>
  </div>
</section>

<section class="home-section">
  <div class="container">
    <div class="admissions-strip">
      <div>
        <h3>{esc(SITE.get('admissionYear',''))} 级{text(SITE.get('admissionLabel',''))}</h3>
        <p>{text(home.get('admissionsText',''))}</p>
      </div>
      <a class="btn" href="admissions.html">查看招生信息</a>
    </div>
  </div>
</section>
"""


def split_tags(value):
    return [item.strip() for item in str(value or "").replace("，", ",").split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Research
# ---------------------------------------------------------------------------

def page_research():
    research = CONTENT.get("research") or {}
    directions = []
    for index, item in enumerate(research.get("directions") or []):
        tags = "".join(f"<li>{text(tag)}</li>" for tag in split_tags(item.get("tags")))
        directions.append(f"""<article class="direction-card">
  <div class="direction-index">{index + 1:02d}</div>
  <div>
    <div class="direction-head"><h2>{text(item.get('title',''))}</h2></div>
    <p>{text(item.get('long',''))}</p>
    <ul class="card-tags">{tags}</ul>
  </div>
</article>""")
    flow = "".join(
        f'<div class="flow-step"><span>{index + 1:02d}</span><h3>{text(item.get("title",""))}</h3><p>{text(item.get("desc",""))}</p></div>'
        for index, item in enumerate(research.get("flow") or [])
    )
    platforms = "".join(
        f'<div class="platform-card"><h3>{text(item.get("title",""))}</h3><p>{text(item.get("desc",""))}</p></div>'
        for item in research.get("platforms") or []
    )
    return f"""
<h1 class="page-title">研究方向</h1>
<p class="lead">{text(research.get('lead',''))}</p>
{''.join(directions)}
<h2 class="section-heading">研究路径</h2>
<div class="flow-steps">{flow}</div>
<h2 class="section-heading">研究平台</h2>
<div class="platform-grid">{platforms}</div>
<div class="notice">{text(research.get('notice',''))}</div>
"""


# ---------------------------------------------------------------------------
# Publications
# ---------------------------------------------------------------------------

def esc_attr(value):
    return html.escape(str(value or ""), quote=True)


def authors_html(value):
    parts = [part.strip() for part in str(value or "").split(",") if part.strip()]
    out = []
    for part in parts:
        suffix = ""
        for mark in ("***", "**", "*", "†", "‡"):
            if part.endswith(mark):
                suffix = mark
                part = part[:-len(mark)]
                break
        out.append(esc_attr(part) + (f"<sup>{esc_attr(suffix)}</sup>" if suffix else ""))
    return ", ".join(out)


def static_publications():
    data = load_json(PUBLICATIONS_PATH, {})
    items = [p for p in data.get("publications", []) if p.get("title")]
    items = sorted(enumerate(items), key=lambda pair: (-(int(pair[1].get("year") or 0)), pair[0]))
    items = [item for _, item in items]
    total = len(items)
    parts = []
    index = 0
    current_year = None
    for item in items:
        year = item.get("year") or "其他"
        if year != current_year:
            if current_year is not None:
                parts.append("</div>")
            current_year = year
            parts.append('<div class="pub-year-block">')
            parts.append(f'<h2 class="pub-year-title">{esc_attr(year)}</h2>')
        number = total - index
        index += 1

        title_raw = str(item.get("title") or "").strip()
        title_link = esc_attr(title_raw)
        if item.get("url") and not item.get("placeholder"):
            title_link = f'<a href="{esc_attr(item["url"])}" target="_blank" rel="noopener">{title_link}</a>'
        elif item.get("doi") and not item.get("placeholder"):
            doi_url = "https://doi.org/" + str(item["doi"])
            title_link = f'<a href="{esc_attr(doi_url)}" target="_blank" rel="noopener">{title_link}</a>'

        citation = []
        if item.get("authors"):
            raw = str(item["authors"]).strip()
            citation.append(authors_html(raw) + (" " if raw.endswith((".", "!", "?")) else ". "))
        title_end = " " if title_raw.endswith((".", "!", "?")) else ". "
        citation.append(f'<span class="pub-title-text">{title_link}</span>{title_end}')
        if item.get("venue"):
            citation.append(f'<span class="pub-journal">{esc_attr(item["venue"])}</span> ')
        if item.get("year"):
            citation.append(esc_attr(item["year"]) + ". ")

        if item.get("placeholder"):
            citation.append('<a href="#" class="pub-doi" data-placeholder>DOI</a>')
        elif item.get("doi"):
            doi_url = "https://doi.org/" + str(item["doi"])
            citation.append(f'<a href="{esc_attr(doi_url)}" class="pub-doi" target="_blank" rel="noopener">{esc_attr(doi_url)}</a>')
        elif item.get("url"):
            citation.append(f'<a href="{esc_attr(item["url"])}" class="pub-doi" target="_blank" rel="noopener">查看原文</a>')

        if item.get("pdf") and not item.get("placeholder"):
            citation.append(f' <a href="{esc_attr(item["pdf"])}" class="pub-doi" target="_blank" rel="noopener">[PDF]</a>')

        figure = ""
        if item.get("image"):
            figure = (
                f'<figure class="pub-figure"><img src="{esc_attr(item["image"])}" '
                f'alt="{esc_attr(item.get("imageAlt") or item.get("title"))}" loading="lazy" decoding="async"></figure>'
            )
        parts.append(
            '<article class="pub-row">'
            f'<span class="pub-num">{number}</span>'
            f'<div class="pub-body"><p class="pub-citation">{"".join(citation)}</p>{figure}</div>'
            '</article>'
        )
    if current_year is not None:
        parts.append("</div>")
    return "\n".join(parts), total


def achievement_section(title, items, kind):
    items = [item for item in (items or []) if isinstance(item, dict) and item.get("title")]
    if not items:
        return ""
    rows = []
    for item in items:
        meta = []
        detail = ""
        if kind in ("project", "funding"):
            meta = [item.get("source"), item.get("number"), item.get("role"), item.get("period")]
            if item.get("amount"):
                detail = "经费：" + str(item.get("amount"))
        elif kind == "patent":
            meta = [item.get("number"), item.get("inventors"), item.get("status"), item.get("date")]
        elif kind == "award":
            meta = [item.get("issuer"), item.get("year"), item.get("level")]
        elif kind == "other":
            meta = [item.get("year")]
            detail = item.get("detail") or ""
        meta_html = " · ".join(text(part) for part in meta if part)
        detail_html = f'<p class="achievement-detail">{text(detail)}</p>' if detail else ""
        rows.append(
            '<div class="achievement-item">'
            f'<h3 class="achievement-title">{text(item.get("title",""))}</h3>'
            + (f'<p class="achievement-meta">{meta_html}</p>' if meta_html else "")
            + detail_html +
            '</div>'
        )
    return (
        f'<h2 class="section-heading">{text(title)}</h2>'
        '<div class="achievement-list">' + "".join(rows) + '</div>'
    )


def page_publications():
    pubs = CONTENT.get("publications") or {}
    achievements = CONTENT.get("achievements") or {}
    achievement_html = "".join([
        achievement_section(achievements.get("projectsTitle", "科研项目"), achievements.get("projects"), "project"),
        achievement_section(achievements.get("fundingTitle", "科研基金"), achievements.get("funding"), "funding"),
        achievement_section(achievements.get("patentsTitle", "专利"), achievements.get("patents"), "patent"),
        achievement_section(achievements.get("awardsTitle", "获奖与荣誉"), achievements.get("awards"), "award"),
        achievement_section(achievements.get("othersTitle", "其他成果"), achievements.get("others"), "other"),
    ])
    static_html, total = static_publications()
    return f"""
<h1 class="page-title">成果及论文</h1>
{achievement_html}
<div class="pub-meta-line">
  <strong>{text(pubs.get('metaLabel',''))}</strong>
  <span>共 <span data-pub-count>{total}</span> 篇<span data-pub-updated></span></span>
</div>
<div class="pub-list" data-pub-list>
{static_html}
</div>
<p class="pub-note">{text(pubs.get('note',''))}</p>
"""


# ---------------------------------------------------------------------------
# Admissions / Contact
# ---------------------------------------------------------------------------

def page_admissions():
    admissions = CONTENT.get("admissions") or {}
    positions = "".join(
        f'<article class="position-card"><div class="position-top"><h3>{text(item.get("title",""))}</h3>'
        f'<span class="count">{text(item.get("count",""))}</span></div><p>{text(item.get("desc",""))}</p></article>'
        for item in admissions.get("positions") or []
    )
    steps = "".join(
        f'<div class="step"><span class="step-num">{index + 1:02d}</span><div><h3>{text(item.get("title",""))}</h3><p>{text(item.get("desc",""))}</p></div></div>'
        for index, item in enumerate(admissions.get("steps") or [])
    )
    qualities = "".join(
        f'<article class="value-card"><h3>{text(item.get("title",""))}</h3><p>{text(item.get("desc",""))}</p></article>'
        for item in admissions.get("qualities") or []
    )
    faq = "".join(
        f'<details><summary>{text(item.get("question",""))}</summary><p>{text(item.get("answer",""))}</p></details>'
        for item in admissions.get("faq") or []
    )
    email = esc(SITE.get("email", ""))
    year = SITE.get("admissionYear", "")
    subject = text(admissions.get("emailSubject", ""))
    return f"""
<h1 class="page-title">招生信息</h1>
<div class="admission-banner">
  <div>
    <h2>{esc(year)} 级{text(SITE.get('admissionLabel',''))}</h2>
    <p>{text(admissions.get('bannerText',''))}</p>
  </div>
  <span class="admission-badge">{text(SITE.get('admissionBadge',''))}</span>
</div>
<p class="lead">{text(admissions.get('lead',''))}</p>
<h2 class="section-heading">招生名额</h2>
<div class="positions-grid">{positions}</div>
<h2 class="section-heading">申请方式</h2>
<div class="apply-grid">
  <div class="steps">{steps}</div>
  <aside class="apply-card">
    <h3>联系与申请</h3>
    <p>{text(admissions.get('applyIntro',''))}</p>
    <div class="email-box">
      <span class="label">招生邮箱</span>
      <div class="email-row">
        <a href="mailto:{email}">{email}</a>
        <button class="copy-btn" type="button" data-copy="{email}" aria-label="复制招生邮箱"><span>复制</span></button>
      </div>
      <p class="email-subject">邮件标题建议：<code>{subject}</code></p>
    </div>
    <a class="btn" href="mailto:{email}?subject={urllib_quote(f'{year} 研究生申请')}">写邮件给我</a>
    <p class="footnote">{text(admissions.get('replyNote',''))}</p>
  </aside>
</div>
<h2 class="section-heading">我看重什么</h2>
<div class="values-grid">{qualities}</div>
<h2 class="section-heading">你可能会问</h2>
<div class="faq">{faq}</div>
"""


def urllib_quote(value):
    from urllib.parse import quote
    return quote(str(value), safe="")


def page_contact():
    contact = CONTENT.get("contact") or {}
    email = esc(SITE.get("email", ""))
    rows = "".join(
        f'<div class="contact-row"><dt>{text(item.get("label",""))}</dt><dd>{text(item.get("value",""))}</dd></div>'
        for item in contact.get("rows") or []
    )
    profile_links = [
        (profile_href("googleScholar", "https://scholar.google.com/"), "Google Scholar · 论文引用与完整列表"),
        (profile_href("orcid", "https://orcid.org/"), "ORCID · 研究员标识"),
        (profile_href("researchgate", "https://www.researchgate.net/"), "ResearchGate · 学术社交网络"),
        (profile_href("webOfScience", "https://www.webofscience.com/wos/author/record/"), "Web of Science · 作者档案"),
    ]
    links = "".join(f'<a href="{href}" target="_blank" rel="noopener">{label}</a>' for href, label in profile_links)
    return f"""
<h1 class="page-title">联系我</h1>
<p class="lead">{text(contact.get('lead',''))}</p>
<div class="contact-grid">
  <div class="contact-panel">
    <h3>联系方式</h3>
    <dl class="contact-list">
      <div class="contact-row"><dt>邮箱</dt><dd><a class="text-link" href="mailto:{email}">{email}</a></dd></div>
      {rows}
    </dl>
    <div class="email-box" style="margin-top:18px;">
      <span class="label">快速复制邮箱</span>
      <div class="email-row">
        <a href="mailto:{email}">{email}</a>
        <button class="copy-btn" type="button" data-copy="{email}" aria-label="复制邮箱地址"><span>复制邮箱</span></button>
      </div>
    </div>
  </div>
  <div class="map-placeholder" aria-label="材料楼 A 座位置示意">
    <div>
      <div class="pin" aria-hidden="true"><span>⌖</span></div>
      <strong>{text(contact.get('mapTitle',''))}</strong>
      <small>{text(contact.get('mapSub',''))}</small>
    </div>
  </div>
</div>
<h2 class="section-heading">{text(contact.get('profileTitle',''))}</h2>
<div class="links-list">{links}</div>
<h2 class="section-heading">{text(contact.get('admissionTitle',''))}</h2>
<div class="prose">
  <p>{text(contact.get('admissionParagraph1',''))}</p>
  <p>{text(contact.get('admissionParagraph2',''))}</p>
</div>
"""


BUILDERS = {
    "home": page_home,
    "research": page_research,
    "publications": page_publications,
    "admissions": page_admissions,
    "contact": page_contact,
}

FILES = {
    "home": "index.html",
    "research": "research.html",
    "publications": "publications.html",
    "admissions": "admissions.html",
    "contact": "contact.html",
}


def main():
    if not CONTENT:
        print("[错误] data/site-content.json 为空或格式错误", file=sys.stderr)
        return 1
    for key, builder in BUILDERS.items():
        output = layout(key, "", builder(), home=(key == "home"))
        (ROOT / FILES[key]).write_text(output, encoding="utf-8")

    host = site_host()
    if host:
        (ROOT / "CNAME").write_text(host + "\n", encoding="utf-8")
        print(f"已生成 {len(BUILDERS)} 个页面，并写入 CNAME：{host}")
    else:
        print(f"已生成 {len(BUILDERS)} 个页面：{', '.join(FILES.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
