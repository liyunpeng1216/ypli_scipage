#!/usr/bin/env python3
"""
根据统一内容文件 data/site-content.json 生成 10 个静态页面。

用法：
  python tools/build_pages.py

页面正文、列表、统计、招生信息、联系方式等均来自 site-content.json；
论文数据仍来自 data/publications.json，并作为 publications.html 的静态降级内容。
"""

from __future__ import annotations

import hashlib
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT_PATH = ROOT / "data" / "site-content.json"
PUBLICATIONS_PATH = ROOT / "data" / "publications.json"

_ASSET_VERSION_CACHE = {}


def asset_version(rel_path):
    """根据文件内容生成短版本号，拼到 CSS/JS 链接后避免浏览器缓存旧文件。"""
    if rel_path not in _ASSET_VERSION_CACHE:
        try:
            data = (ROOT / rel_path).read_bytes()
            _ASSET_VERSION_CACHE[rel_path] = hashlib.sha256(data).hexdigest()[:8]
        except OSError:
            _ASSET_VERSION_CACHE[rel_path] = ""
    return _ASSET_VERSION_CACHE[rel_path]


def versioned(rel_path):
    version = asset_version(rel_path)
    return rel_path + ("?v=" + version if version else "")

NAV = [
    ("index.html", "首页", "home"),
    ("research.html", "研究方向", "research"),
    ("publications.html", "成果及论文", "publications"),
    ("gallery.html", "科研数据及成果展示", "gallery"),
    ("news.html", "新闻动态", "news"),
    ("contact.html", "联系我们", "contact"),
]

PAGE_LABELS = {key: label for _, label, key in NAV}

DESCRIPTIONS = {
    "home": "{site}，青岛科技大学高分子科学与工程学院副教授、硕士生导师。研究方向包括高分子结晶、外延生长、多晶型转变与取向薄膜。{headline}。",
    "research": "{site}的研究方向：聚烯烃多尺度结构调控、生物基压电聚合物的凝聚态结构调控、取向超薄膜制备与性能、人工智能辅助的高分子结晶分析与表征技术。",
    "publications": "{site}的科研项目、科研基金、专利、获奖与论文清单；论文按年份分组，支持从 ORCID / Web of Science 自动同步。",
    "gallery": "{site}的科研数据及成果展示：实验过程中的显微形貌、结构表征与性能数据图片。",
    "news": "{site}的新闻动态：论文发表、学术活动与个人近况。",
    "contact": "{site}的联系方式、联系地址与本科生培养计划申请流程。",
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
        "{{admissionsLink}}": '<a class="text-link" href="index.html#admissions">招生信息</a>',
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
      <span class="utility-note">{esc(admission_headline())}</span>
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
      <a href="https://gfz.qust.edu.cn/" target="_blank" rel="noopener">青岛科技大学高分子科学与工程学院</a>
      <a href="https://www.qust.edu.cn/" target="_blank" rel="noopener">青岛科技大学</a>
      <a href="https://www.nsfc.gov.cn/" target="_blank" rel="noopener">国家自然科学基金委员会</a>
      <a href="{profile_href('researchgate', 'https://www.researchgate.net/')}" target="_blank" rel="noopener">ResearchGate</a>
      <a href="https://www.ccopyright.com.cn/" target="_blank" rel="noopener">中国版权保护中心</a>
    </div>
  </div>
  <div class="visitor-bar">
    <div class="container">
      <span>您是第 <strong id="visitor-count">—</strong> 位访客</span>
    </div>
  </div>
</footer>
<div class="toast" role="status" aria-live="polite"></div>
<script src="{versioned('script.js')}"></script>
"""


def breadcrumb(label):
    if not label:
        return ""
    return f"""
  <div class="breadcrumb">
    <div class="container"><a href="index.html">首页</a><span class="sep">›</span><span class="current">{esc(label)}</span></div>
  </div>"""


def admission_headline():
    headline = str(SITE.get("admissionHeadline") or "").strip()
    if headline:
        return headline
    year = str(SITE.get("admissionYear") or "").strip()
    label = str(SITE.get("admissionLabel") or "").strip()
    return (f"{year} 级{label}" if year else label).strip()


def layout(key, title, content, home=False):
    description = DESCRIPTIONS.get(key, "").format(
        year=SITE.get("admissionYear", ""),
        site=SITE.get("name", ""),
        headline=admission_headline(),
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

    styles_href = versioned("styles.css")
    extra_head = (
        f'\n  <link rel="stylesheet" href="{versioned("assets/vendor/leaflet/leaflet.css")}">'
        if key == "contact" else ""
    )
    verify_meta = ""
    if key == "home":
        for site_key, meta_name in (
            ("bingVerification", "msvalidate.01"),
            ("googleVerification", "google-site-verification"),
            ("baiduVerification", "baidu-site-verification"),
        ):
            code = str(SITE.get(site_key) or "").strip()
            if code:
                verify_meta += f'\n  <meta name="{meta_name}" content="{esc(code)}">'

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
  <link rel="stylesheet" href="{styles_href}">{extra_head}{verify_meta}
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
        <a class="btn btn--ghost" href="#admissions">{year} 级招生信息</a>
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

    admissions = CONTENT.get("admissions") or {}
    year = esc(SITE.get("admissionYear", ""))
    admission_headline_html = text(admission_headline())
    admission_title = text(admissions.get("title") or "招生信息")
    admission_badge = text(SITE.get("admissionBadge", ""))
    admission_banner_text = text(admissions.get("bannerText", ""))
    admission_lead = text(admissions.get("lead", ""))
    admission_badge_html = f'<span class="admission-badge">{admission_badge}</span>' if admission_badge else ""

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
        <p class="pi-email">E-mail：<a href="mailto:{esc(SITE.get('email',''))}">{esc(SITE.get('email',''))}</a></p>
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

<section class="home-section" id="admissions" aria-labelledby="admissions-home-title">
  <div class="container">
    <h2 class="section-heading" id="admissions-home-title">{admission_title}</h2>
    <div class="admission-banner">
      <div>
        <h2>{admission_headline_html}</h2>
        <p>{admission_banner_text}</p>
      </div>
      {admission_badge_html}
    </div>
    <p class="lead">{admission_lead}</p>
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
        image = str(item.get("image") or "").strip()
        figure = ""
        content_class = "direction-content"
        if image:
            content_class += " direction-content--with-image"
            figure = (
                '<figure class="direction-figure">'
                f'<img src="{esc_attr(image)}" alt="{esc_attr(item.get("imageAlt") or item.get("title") or "")}" loading="lazy" decoding="async">'
                '</figure>'
            )
        directions.append(f"""<article class="direction-card">
  <div class="direction-index">{index + 1:02d}</div>
  <div>
    <div class="direction-head"><h2>{text(item.get('title',''))}</h2></div>
    <div class="{content_class}">
      <div class="direction-text">
        <p>{text(item.get('long',''))}</p>
        <ul class="card-tags">{tags}</ul>
      </div>
      {figure}
    </div>
  </div>
</article>""")
    return f"""
<h1 class="page-title">研究方向</h1>
<p class="lead">{text(research.get('lead',''))}</p>
{''.join(directions)}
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
    year_totals = {}
    for item in items:
        year = item.get("year") or "其他"
        year_totals[year] = year_totals.get(year, 0) + 1
    year_seen = {}
    for item in items:
        year = item.get("year") or "其他"
        if year != current_year:
            if current_year is not None:
                parts.append("</div>")
            current_year = year
            parts.append('<div class="pub-year-block">')
            parts.append(f'<h2 class="pub-year-title">{esc_attr(year)}</h2>')
        position_in_year = year_seen.get(year, 0)
        number = position_in_year + 1
        year_seen[year] = position_in_year + 1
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
<h2 class="section-heading pub-list-heading">
  <span>{text(pubs.get('metaLabel',''))}</span>
  <span class="pub-count">共 <span data-pub-count>{total}</span> 篇<span data-pub-updated></span></span>
</h2>
<div class="pub-list" data-pub-list>
{static_html}
</div>
<p class="pub-note">{text(pubs.get('note',''))}</p>
"""


# ---------------------------------------------------------------------------
# Gallery
# ---------------------------------------------------------------------------

def parse_gallery_images(raw):
    """支持 '路径 | 说明' 每行一张，也支持 [{src, caption}] 列表。"""
    entries = []
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                src = str(item.get("src") or item.get("image") or "").strip()
                caption = str(item.get("caption") or item.get("alt") or "").strip()
            else:
                src, caption = str(item or "").strip(), ""
            if src:
                entries.append((src, caption))
        return entries
    for line in str(raw or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if "|" in line:
            src, caption = line.split("|", 1)
        else:
            src, caption = line, ""
        src = src.strip()
        caption = caption.strip()
        if src:
            entries.append((src, caption))
    return entries


def page_gallery():
    gallery = CONTENT.get("gallery") or {}
    page_title = gallery.get("title") or "科研数据及成果展示"
    groups_html = []
    for group in gallery.get("groups") or []:
        if not isinstance(group, dict):
            continue
        images = parse_gallery_images(group.get("images"))
        if not images:
            continue
        cards = []
        for src, caption in images:
            alt = caption or group.get("title") or "实验图片"
            caption_html = f"<figcaption>{text(caption)}</figcaption>" if caption else ""
            cards.append(
                '<figure class="gallery-item">'
                f'<a class="gallery-link" href="{esc_attr(src)}" target="_blank" rel="noopener" data-caption="{esc_attr(caption)}">'
                f'<img src="{esc_attr(src)}" alt="{esc_attr(alt)}" loading="lazy" decoding="async">'
                '</a>'
                f"{caption_html}"
                "</figure>"
            )
        desc = str(group.get("desc") or "").strip()
        desc_html = f'<p class="gallery-group-desc">{text(desc)}</p>' if desc else ""
        groups_html.append(
            '<section class="gallery-group">'
            f'<h2 class="section-heading">{text(group.get("title", ""))}</h2>'
            f"{desc_html}"
            f'<div class="gallery-grid">{"".join(cards)}</div>'
            "</section>"
        )

    body = "".join(groups_html) if groups_html else '<p class="pub-note">暂无图片，敬请期待。</p>'
    return f"""
<h1 class="page-title">{text(page_title)}</h1>
<p class="lead">{text(gallery.get('lead', ''))}</p>
{body}
<div class="lightbox" id="lightbox" hidden>
  <button type="button" class="lightbox-close" aria-label="关闭">×</button>
  <figure class="lightbox-inner">
    <img id="lightbox-img" alt="">
    <figcaption id="lightbox-caption"></figcaption>
  </figure>
</div>
"""


# ---------------------------------------------------------------------------
# News
# ---------------------------------------------------------------------------

def page_news():
    news = CONTENT.get("news") or {}
    entries = [item for item in (news.get("items") or []) if isinstance(item, dict) and item.get("title")]
    entries.sort(key=lambda item: str(item.get("date") or ""), reverse=True)

    rows = []
    for item in entries:
        title_html = text(item.get("title", ""))
        href = str(item.get("url") or "").strip()
        if href:
            target = ' target="_blank" rel="noopener"' if href.startswith(("http://", "https://")) else ""
            title_html = f'<a href="{esc_attr(href)}"{target}>{title_html}</a>'
        date = str(item.get("date") or "").strip()
        date_html = f'<time class="news-date" datetime="{esc_attr(date)}">{esc(date)}</time>' if date else ""
        rows.append(
            f'<li class="news-row"><span class="news-title">{title_html}</span>{date_html}</li>'
        )

    if rows:
        body = '<ul class="news-list">' + "".join(rows) + "</ul>"
    else:
        body = '<p class="pub-note">暂无动态。</p>'
    return f"""
<h1 class="page-title">{text(news.get('title', '新闻动态'))}</h1>
{body}
"""


# ---------------------------------------------------------------------------
# Contact
# ---------------------------------------------------------------------------

def page_contact():
    contact = CONTENT.get("contact") or {}
    email = esc(SITE.get("email", ""))
    page_title = text(contact.get("title") or "联系我们")

    step_items = []
    for item in contact.get("steps") or []:
        if not isinstance(item, dict):
            continue
        title_html = text(item.get("title", ""))
        desc_html = text(item.get("desc", ""))
        if not title_html and not desc_html:
            continue
        if desc_html:
            step_items.append(f'<li><strong>{title_html}：</strong>{desc_html}</li>')
        else:
            step_items.append(f'<li><strong>{title_html}</strong></li>')
    process_html = ""
    if step_items:
        process_html = (
            f'<h2 class="contact-process-title">{text(contact.get("processTitle", ""))}</h2>'
            f'<ol class="contact-process">{"".join(step_items)}</ol>'
        )

    map_image = str(contact.get("mapImage") or "").strip()
    map_lat = str(contact.get("mapLat") or "").strip()
    map_lng = str(contact.get("mapLng") or "").strip()
    map_zoom = str(contact.get("mapZoom") or "16").strip()
    map_url = str(contact.get("mapUrl") or "").strip()
    map_baidu_url = str(contact.get("mapBaiduUrl") or "").strip()
    leaflet_script = ""
    if map_image:
        map_html = (
            '<div class="contact-map">'
            f'<img src="{esc_attr(map_image)}" alt="{esc_attr(contact.get("mapAlt") or contact.get("mapTitle") or "位置示意图")}" loading="lazy" decoding="async">'
            '</div>'
        )
    elif map_lat and map_lng:
        map_html = (
            '<div class="contact-map contact-map--embed">'
            f'<div id="contact-map" class="contact-map__canvas" data-lat="{esc_attr(map_lat)}" data-lng="{esc_attr(map_lng)}" '
            f'data-zoom="{esc_attr(map_zoom)}" data-title="{esc_attr(contact.get("mapTitle") or "位置")}"></div>'
            '</div>'
        )
        leaflet_script = f'\n<script src="{versioned("assets/vendor/leaflet/leaflet.js")}"></script>'
    else:
        media_html = (
            '<div class="contact-map__placeholder">'
            '<span class="contact-map__pin" aria-hidden="true">⌖</span>'
            f'<strong>{text(contact.get("mapTitle", ""))}</strong>'
            f'<small>{text(contact.get("mapSub", ""))}</small>'
            '</div>'
        )
        if map_url:
            map_html = (
                f'<a class="contact-map contact-map--link" href="{esc_attr(map_url)}" target="_blank" rel="noopener">'
                f'{media_html}'
                '<span class="contact-map__hint">点击打开地图定位 ↗</span>'
                '</a>'
            )
        else:
            map_html = f'<div class="contact-map">{media_html}</div>'

    map_links = []
    if map_url:
        map_links.append(f'<a href="{esc_attr(map_url)}" target="_blank" rel="noopener">高德地图打开 ↗</a>')
    if map_baidu_url:
        map_links.append(f'<a href="{esc_attr(map_baidu_url)}" target="_blank" rel="noopener">百度地图打开 ↗</a>')
    if map_links:
        map_html += f'<p class="contact-map-links">{"".join(map_links)}</p>'

    return f"""
<h1 class="page-title">{page_title}</h1>
<p class="contact-intro">{text(contact.get('intro', ''))}</p>
<div class="contact-info">
  <p><strong>联系人：</strong>{text(contact.get('person', ''))}</p>
  <p><strong>E-mail：</strong><a href="mailto:{email}">{email}</a></p>
  <p><strong>地址：</strong>{text(contact.get('address', ''))}</p>
  <p><strong>邮编：</strong>{text(contact.get('postcode', ''))}</p>
</div>
{process_html}
{map_html}{leaflet_script}
"""


BUILDERS = {
    "home": page_home,
    "research": page_research,
    "publications": page_publications,
    "gallery": page_gallery,
    "news": page_news,
    "contact": page_contact,
}

FILES = {
    "home": "index.html",
    "research": "research.html",
    "publications": "publications.html",
    "gallery": "gallery.html",
    "news": "news.html",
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
