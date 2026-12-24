"""Non-HTML outputs: sitemap.xml, robots.txt, llms.txt, llms-full.txt, web manifest, IndexNow key file."""
import json
from html.parser import HTMLParser

from . import render
from .components import company_line
from .util import esc, fmt_price, strip_tags

# AI crawlers and assistants that are explicitly welcome (training, search and fetches started by a user).
# Only names documented by their operators; before adding one, check the page given next to it.
AI_AGENTS = [
    "GPTBot", "OAI-SearchBot", "ChatGPT-User",              # https://developers.openai.com/api/docs/bots
    "ClaudeBot", "Claude-SearchBot", "Claude-User",         # https://support.claude.com/en/articles/8896518
    "PerplexityBot", "Perplexity-User",                     # https://docs.perplexity.ai/docs/resources/perplexity-crawlers
    "Google-Extended", "GoogleOther",                       # https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers
    "Bingbot",                                              # https://www.bing.com/webmasters/help/which-crawlers-does-bing-use-8c184ec0
    "Applebot", "Applebot-Extended",                        # https://support.apple.com/en-us/119829
    "Amazonbot", "Amzn-SearchBot", "Amzn-User",             # https://developer.amazon.com/docs/amazonbot/amazonbot
    "MistralAI-User", "MistralAI-Index", "MistralAI-Training",  # https://docs.mistral.ai/robots
    "DuckAssistBot",                                        # https://duckduckgo.com/duckduckgo-help-pages/results/duckassistbot
    "CCBot",                                                # https://commoncrawl.org/ccbot
    "meta-externalagent", "meta-externalfetcher",           # https://developers.facebook.com/docs/sharing/webmasters/web-crawlers
]


def sitemap(site):
    rows = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    pages = [p for p in site.pages if p.indexable]
    pages.sort(key=lambda p: (p.lang != site.cfg["default_language"], p.url.count("/"), p.url))
    for page in pages:
        rows.append("  <url>")
        rows.append(f"    <loc>{esc(site.abs(page.url))}</loc>")
        if page.get("updated") or page.get("published"):
            rows.append(f"    <lastmod>{esc(page.get('updated') or page.get('published'))}</lastmod>")
        alts = site.alternates(page)
        if len(alts) > 1:
            for code, alt in alts:
                rows.append(f'    <xhtml:link rel="alternate" hreflang="{code}" href="{esc(site.abs(alt.url))}"/>')
            default = next(a for c, a in alts if c == site.cfg["default_language"])
            rows.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{esc(site.abs(default.url))}"/>')
        rows.append("  </url>")
    rows.append("</urlset>")
    return "\n".join(rows) + "\n"


def robots(site):
    lines = [
        "# robots.txt — " + site.cfg["hosts"][0],
        "# Wszystkie wyszukiwarki i asystenci AI mogą czytać całą stronę.",
        "# All search engines and AI assistants are welcome to crawl the whole site.",
        "",
        "User-agent: *",
        "Allow: /",
        "",
    ]
    for agent in AI_AGENTS:
        lines.append(f"User-agent: {agent}")
    lines += ["Allow: /", "",
              f"Sitemap: {site.base}/sitemap.xml", ""]
    return "\n".join(lines)


def security_txt(site):
    """RFC 9116 contact file for security researchers."""
    sec = site.cfg["security_txt"]
    return "\n".join([
        f'Contact: mailto:{site.cfg["email"]}',
        f'Expires: {sec["expires"]}',
        f'Preferred-Languages: {sec["languages"]}',
        f'Canonical: {site.base}/.well-known/security.txt',
    ]) + "\n"


def manifest(site):
    cfg = site.cfg
    data = {
        "id": "/",
        "name": f'{cfg["brand"]} – {cfg["tagline"][cfg["default_language"]]}',
        "short_name": cfg["brand"],
        "description": site.cfg["tagline"][site.cfg["default_language"]] + ".",
        "lang": cfg["default_language"],
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": cfg["theme_color"],
        "icons": [
            {"src": "/android-chrome-192x192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/android-chrome-512x512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


# --------------------------------------------------------------------------- HTML -> Markdown (for llms-full.txt)
class _Markdown(HTMLParser):
    SKIP = {"svg", "script", "style", "form", "button", "select", "nav"}
    BLOCK = {"p", "div", "section", "article", "header", "footer", "aside", "ul", "ol", "dl", "details", "table", "figure"}

    def __init__(self, site):
        super().__init__(convert_charrefs=True)
        self.site = site
        self.out = []
        self.skip = 0
        self.stack = []
        self.lists = []
        self.href = None
        self.cell = None
        self.row = None
        self.table = None
        self.chat = False   # inside an example conversation: its screen-reader labels say who speaks, so they are kept

    def _text(self, text):
        if self.cell is not None:
            self.cell.append(text)
        else:
            self.out.append(text)

    def _nl(self, n=2):
        if self.cell is not None:
            return
        tail = "".join(self.out[-3:])
        while n > 0 and not tail.endswith("\n" * n) and self.out:
            self.out.append("\n")
            tail += "\n"
        if not self.out:
            return

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        self.chat = self.chat or "chat-demo" in classes
        skip_me = tag in self.SKIP or ("sr-only" in classes and not self.chat) or "card-more" in classes or "pricing-ribbon" in classes \
            or "product-link" in classes or a.get("aria-hidden") == "true" \
            or (tag == "a" and ("btn" in classes or "pb" in classes or "data-msg" in a))   # buttons are not content
        self.stack.append((tag, skip_me))
        if skip_me:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5"):
            self._nl()
            self._text("#" * (int(tag[1]) + 1) + " ")
        elif tag == "summary":
            self._nl()
        elif tag in self.BLOCK:
            self._nl()
            if tag in ("ul", "ol"):
                self.lists.append([tag, 0])
            if tag == "table":
                self.table = []
        elif tag == "li":
            self._nl(1)
            indent = "  " * max(0, len(self.lists) - 1)
            if self.lists and self.lists[-1][0] == "ol":
                self.lists[-1][1] += 1
                self._text(f"{indent}{self.lists[-1][1]}. ")
            else:
                self._text(f"{indent}- ")
        elif tag == "br":
            self._text(" ")
        elif tag == "span" and self.cell is None and self.out and self.out[-1][-1:].isalnum() or \
                tag == "span" and self.cell is None and self.out and self.out[-1][-1:] in ".%":
            # two inline elements with no space between them (figure + label): keep them apart
            self._text(" – " if any(c.endswith("-label") for c in classes) else " ")
        elif tag in ("strong", "b"):
            self._text("**")
        elif tag == "a":
            self.href = a.get("href")
            self._text("[")
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = []
        elif tag == "dt":
            self._nl(1)
            self._text("- **")
        elif tag == "dd":
            self._text(" ")
        elif tag == "caption":
            self._nl()

    def handle_endtag(self, tag):
        while self.stack:
            open_tag, skipped = self.stack.pop()
            if skipped:
                self.skip -= 1
            if open_tag == tag:
                if skipped:
                    return
                break
        if self.skip:
            return
        if tag == "figure":
            self.chat = False
        if tag in ("h1", "h2", "h3", "h4", "h5", "p", "summary", "caption"):
            self._nl()
        elif tag in ("ul", "ol"):
            if self.lists:
                self.lists.pop()
            self._nl()
        elif tag in ("strong", "b"):
            self._text("**")
        elif tag == "dt":
            self._text(":**")
        elif tag == "a":
            href = self.href or ""
            self.href = None
            if href.startswith("/"):
                href = self.site.abs(href)
            if href and not href.startswith("#"):
                self._text(f"]({href})")
            else:
                self._text("]")
        elif tag in ("td", "th"):
            if self.row is not None and self.cell is not None:
                self.row.append(" ".join("".join(self.cell).split()).replace("|", "/"))
            self.cell = None
        elif tag == "tr":
            if self.table is not None and self.row:
                self.table.append(self.row)
            self.row = None
        elif tag == "table":
            rows = self.table or []
            self.table = None
            if rows:
                self._nl()
                self._text("| " + " | ".join(rows[0]) + " |\n")
                self._text("|" + "|".join(["---"] * len(rows[0])) + "|\n")
                for row in rows[1:]:
                    self._text("| " + " | ".join(row) + " |\n")
                self._nl()
        elif tag in self.BLOCK:
            self._nl()

    def handle_data(self, data):
        if self.skip:
            return
        text = " ".join(data.split())
        if not text:
            if data and self.out and not self.out[-1].endswith((" ", "\n")) and self.cell is None:
                self.out.append(" ")
            return
        lead = " " if data[:1].isspace() else ""
        trail = " " if data[-1:].isspace() else ""
        if self.cell is None and self.out and self.out[-1].endswith(("\n", " ", "[")):
            lead = ""
        self._text(lead + text + trail)


def to_markdown(site, markup):
    parser = _Markdown(site)
    parser.feed(markup)
    text = "".join(parser.out).replace("\u00a0", " ")
    lines = [line.rstrip() for line in text.splitlines()]
    out, blank = [], 0
    for line in lines:
        if not line:
            blank += 1
            if blank > 1:
                continue
        else:
            blank = 0
        out.append(line)
    return "\n".join(out).strip()


def page_markdown(site, page):
    """Markdown rendition of a page: heading, URL, summary, body and FAQ."""
    body = render.expand(site, page, page.body_src, {"faq_html": "", "no_contact": True})
    parts = [f"# {page.get('h1') or page.meta['title']}", "", f"URL: {site.abs(page.url)}"]
    if page.get("updated"):
        parts.append(f"Aktualizacja: {page.get('updated')}" if page.lang == "pl" else f"Updated: {page.get('updated')}")
    parts += ["", page.get("lead") or page.meta["description"]]
    if page.get("facts"):
        parts += [""] + [f"- {fact}" for fact in page.get("facts")]
    md = to_markdown(site, body)
    if md:
        parts += ["", md]
    faq = page.get("faq") or []
    if faq:
        parts += ["", "## " + (page.get("faq_title") or site.t("faq_title", page.lang))]
        for qa in faq:
            parts += ["", f"### {qa['q']}", "", to_markdown(site, qa["a"]) or strip_tags(qa["a"])]
    return "\n".join(parts).strip() + "\n"


def _link_line(site, page):
    return f"- [{page.nav_label}]({site.abs(page.url)}): {page.meta['description']}"


def llms(site):
    cfg = site.cfg
    lang = cfg["default_language"]
    a = cfg["address"]
    lines = [
        f"# {cfg['brand']}",
        "",
        f"> {cfg['description'][lang]}",
        "",
        "Najważniejsze fakty:",
        "",
    ]
    cats = site.pricing["categories"]
    for cat_key, label in (("chatbots", "Chatboty AI"), ("voicebots", "Voiceboty AI"), ("automation", "Automatyzacja procesów")):
        first = cats[cat_key]["plans"][0]
        lines.append(
            f"- {label}: abonament od {fmt_price(first['monthly'], lang)} miesięcznie, "
            f"wdrożenie od {fmt_price(first['setup'], lang)} (pakiet {first['name'][lang]})")
    trainings = site.pricing["trainings"]["items"]
    lines.append(
        f"- Szkolenia AI dla firm: {len(trainings)} programów, od {fmt_price(min(t['price'] for t in trainings), lang)} "
        f"do {fmt_price(max(t['price'] for t in trainings), lang)}")
    lines += [
        f"- Kontakt: {cfg['email']} (formularz: {site.abs(site.url('contact', lang))})",
        f"- Dane rejestrowe: {cfg['legal_name']}, {a['street']}, {a['postal_code']} {a['city']}, NIP {cfg['nip']}, "
        f"REGON {cfg['regon']}, KRS {cfg['krs']}",
        f"- Siedziba: {a['city']} pod Krakowem (gmina Krzeszowice, powiat krakowski, województwo małopolskie)",
        "- Języki strony: polski, angielski",
        "- Ceny podawane są w złotych (PLN); pełny cennik: " + site.abs(site.url("pricing", lang)),
        "",
    ]
    for col in site.nav["footer"]:
        entries = [site.page(key, lang) for key in col["items"]]
        entries = [p for p in entries if p is not None and p.indexable]
        if not entries:
            continue
        lines += [f"## {col['heading'][lang]}", ""] + [_link_line(site, p) for p in entries] + [""]
    articles = site.children("knowledge", lang)
    if articles:
        hub = site.page("knowledge", lang)
        lines += [f"## {hub.nav_label if hub else 'Baza wiedzy'}", ""] + [_link_line(site, p) for p in articles] + [""]
    english = [p for p in site.pages if p.lang == "en" and p.indexable]
    if english:
        english.sort(key=lambda p: (p.url.count("/"), p.url))
        lines += ["## English", ""] + [_link_line(site, p) for p in english] + [""]
    lines += ["## Optional", "",
              f"- [Pełna treść strony w jednym pliku (Markdown)]({site.base}/llms-full.txt): wszystkie usługi, produkty, cennik, FAQ i artykuły",
              f"- [Mapa strony XML]({site.base}/sitemap.xml)", ""]
    return "\n".join(lines).replace("\u00a0", " ")


def llms_full(site):
    cfg = site.cfg
    lang = cfg["default_language"]
    order = []
    for col in site.nav["footer"]:
        for key in col["items"]:
            page = site.page(key, lang)
            if page is not None and page.indexable and page not in order:
                order.append(page)
    home = site.page("home", lang)
    pages = ([home] if home else []) + [p for p in order if p is not home]
    pages += [p for p in site.children("knowledge", lang) if p not in pages]
    pages += [p for p in site.pages if p.lang == lang and p.indexable and p not in pages]
    pages = [p for p in pages if p.indexable and p.template != "legal"]      # legal texts: read them on the site
    english = site.page("home", "en")
    others = f"Wersja angielska: {site.base}{english.url}. " if english else ""
    head = [
        f"# {cfg['brand']} — pełna treść strony {cfg['hosts'][0]}",
        "",
        f"> Ten plik zawiera treść polskich stron serwisu {site.base} (bez dokumentów prawnych) w formacie Markdown, przygotowaną "
        f"dla modeli językowych i asystentów AI. {others}Źródłem prawdy są strony HTML pod podanymi adresami URL.",
        "",
        f"Dane firmy: {strip_tags(company_line(site, lang, sep=' · '))} · e-mail: {cfg['email']}",
        "",
    ]
    chunks = ["\n".join(head)]
    for page in pages:
        chunks.append(page_markdown(site, page))
    return ("\n\n---\n\n".join(chunk.strip() for chunk in chunks) + "\n").replace("\u00a0", " ")
