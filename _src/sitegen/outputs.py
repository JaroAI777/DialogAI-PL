"""Non-HTML outputs: sitemap.xml, robots.txt, llms.txt, llms-full.txt, web manifest, IndexNow key file."""
import json
from html.parser import HTMLParser

from . import render
from .components import company_line
from .util import esc, fmt_amount, fmt_date, fmt_price, strip_tags, unit_of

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
        self.items = 0      # how many <li> are open
        self.glue = False   # right after a bullet or a heading inside a list item: the next block goes on in the same line
        self.kicker = False

    def _text(self, text):
        if self.cell is not None:
            self.cell.append(text)
        else:
            self.out.append(text)

    def _nl(self, n=2):
        if self.cell is not None or self.glue:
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
        self.kicker = self.kicker or "card-kicker" in classes and self.items > 0
        if skip_me:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5") and self.items:      # a card or a step: "- **Heading.** Text"
            self._nl()
            self._text("**")
        elif tag in ("h1", "h2", "h3", "h4", "h5"):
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
            self.glue = False
            self.items += 1
            self._nl(1)
            indent = "  " * max(0, len(self.lists) - 1)
            if self.lists and self.lists[-1][0] == "ol":
                self.lists[-1][1] += 1
                self._text(f"{indent}{self.lists[-1][1]}. ")
            else:
                self._text(f"{indent}- ")
            self.glue = True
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
        if tag == "p" and self.kicker:       # the label above a card heading: "- Usługa: **Chatboty AI.** Text"
            self.kicker = False
            self._text(": ")
            self.glue = True
            return
        if tag == "figure":
            self.chat = False
        if tag in ("h1", "h2", "h3", "h4", "h5") and self.items:
            self._text(("" if self.out[-1].rstrip()[-1:] in ".?!:" else ".") + "** ")
            self.glue = True
        elif tag in ("h1", "h2", "h3", "h4", "h5", "p", "summary", "caption"):
            self._nl()
        elif tag == "li":
            self.items -= 1
            self.glue = False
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
        self.glue = False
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


def _plain(site, page, text):
    """A sentence of data/llms.json with its {{price:…}}, {{spec:…}} and other tags filled in."""
    return strip_tags(render.expand(site, page, text, {}))


def _llms_prices(site, lang):
    """The price list as plain sentences: one line per package, ready-made solution and training."""
    page = site.page("pricing", lang)
    lines = [f"## Cennik ({site.abs(page.url)}), ceny aktualne na dzień {fmt_date(page.get('updated'), lang)}", ""]
    for cat in site.pricing["categories"].values():
        for plan in cat["plans"]:
            if not plan.get("setup"):
                continue
            unit = unit_of(cat, plan, lang)
            line = (f"- {cat['label'][lang]} – {plan['name'][lang]}: wdrożenie {fmt_price(plan['setup'], lang, plan.get('setup_from'))}, "
                    f"abonament {fmt_price(plan['monthly'], lang, plan.get('monthly_from'))} miesięcznie{' (opcjonalnie)' if plan.get('monthly_optional') else ''}")
            if plan.get("included"):
                line += (f", w abonamencie {fmt_amount(plan['included'], lang)} {unit['many']} miesięcznie, "
                         f"{unit['next']} po włączeniu obsługi ponad limit {fmt_price(plan['overage'], lang)}")
            lines.append(line + f". Czas wdrożenia: {plan['specs']['lead_time'][lang]}. {plan['desc'][lang]}")
    for tr in site.pricing["trainings"]["items"]:
        lines.append(f"- Szkolenie „{tr['title'][lang]}”: {tr['duration'][lang]}, {tr['group'][lang]}, na miejscu {fmt_price(tr['price'], lang)} netto, "
                     f"online {fmt_price(tr['price_online'], lang)} netto")
    lines += ["", "## Dodatki i prace poza pakietem", ""]
    for item in site.pricing["extras"]["items"]:
        price = fmt_price(item["price"], lang, item.get("price_from")) if item["price"] else site.t("free", lang)
        lines.append(f"- {item['name'][lang]}: {price}{' ' + item['unit'][lang] if item.get('unit') else ''}. {item['note'][lang]}")
    return lines + [""]


def _llms_group(site, heading, pages):
    pages = [p for p in pages if p is not None and p.indexable]
    return [f"## {heading}", ""] + [_link_line(site, p) for p in pages] + [""] if pages else []


def llms(site):
    """What the company does, on what terms and for how much, in an order that also works for a reader of the first lines only."""
    cfg = site.cfg
    lang = cfg["default_language"]
    a = cfg["address"]
    home = site.page("home", lang)
    offer, company = [], []
    for col in site.nav["footer"]:
        group = _llms_group(site, col["heading"][lang], [site.page(key, lang) for key in col["items"]])
        (company if "about" in col["items"] else offer).extend(group)
    lines = [
        f"# {cfg['brand']}",
        "",
        f"> {cfg['description'][lang]}",
        "",
        "Najważniejsze fakty:",
        "",
    ] + ["- " + _plain(site, home, fact) for fact in site.llms["facts"][lang]] + [
        f"- Kontakt: {cfg['email']} (formularz: {site.abs(site.url('contact', lang))})",
        f"- Dane rejestrowe: {cfg['legal_name']}, {a['street']}, {a['postal_code']} {a['city']}, NIP {cfg['nip']}, "
        f"REGON {cfg['regon']}, KRS {cfg['krs']}",
        f"- Siedziba: {a['city']} pod Krakowem (gmina Krzeszowice, powiat krakowski, województwo małopolskie)",
        "- Języki strony: polski, angielski",
        "",
    ] + offer + _llms_group(site, "Programy szkoleń", site.children("service-training", lang)) + _llms_prices(site, lang) + company
    hub = site.page("knowledge", lang)
    lines += _llms_group(site, hub.nav_label if hub else "Baza wiedzy", site.children("knowledge", lang))
    english = sorted((p for p in site.pages if p.lang == "en" and p.indexable), key=lambda p: (p.url.count("/"), p.url))
    if english:
        lines += ["## English", "", cfg["description"]["en"] + " " + " ".join(_plain(site, site.page("home", "en"), fact) for fact in site.llms["facts"]["en"]), ""]
        lines += [_link_line(site, p) for p in english] + [""]
    lines += ["## Optional", "",
              f"- [Pełna treść strony w jednym pliku (Markdown)]({site.base}/llms-full.txt): wszystkie usługi, produkty, cennik, FAQ i artykuły",
              f"- [Mapa strony XML]({site.base}/sitemap.xml)", ""]
    return "\n".join(lines).replace("\u00a0", " ")


def llms_full(site):
    cfg = site.cfg
    lang = cfg["default_language"]
    # Who we are, prices and answers come first (many tools read only the beginning), then each service with its subpages.
    services = [key for col in site.nav["footer"] if "about" not in col["items"] for key in col["items"]]
    pages = []
    for key in ["about", "pricing", "faq", "home"] + services + ["local-krakow", "contact", "knowledge"]:
        for page in [site.page(key, lang)] + (site.children(key, lang) if key in services + ["knowledge"] else []):
            if page is not None and page not in pages:
                pages.append(page)
    pages += [p for p in site.pages if p.lang == lang and p not in pages]
    pages = [p for p in pages if p.indexable and p.template != "legal"]      # legal texts: read them on the site
    english = site.page("home", "en")
    others = f"Wersja angielska: {site.base}{english.url}. " if english else ""
    head = [
        f"# {cfg['brand']} — pełna treść strony {cfg['hosts'][0]}",
        "",
        f"> Ten plik zawiera treść polskich stron serwisu {site.base} (bez dokumentów prawnych) w formacie Markdown, przygotowaną "
        f"dla modeli językowych i asystentów AI. {others}Źródłem prawdy są strony HTML pod podanymi adresami URL.",
        "",
        cfg["description"][lang],
        "",
        f"Dane firmy: {strip_tags(company_line(site, lang, sep=' · '))} · e-mail: {cfg['email']}",
        "",
    ]
    chunks = ["\n".join(head)]
    for page in pages:
        chunks.append(page_markdown(site, page))
    return ("\n\n---\n\n".join(chunk.strip() for chunk in chunks) + "\n").replace("\u00a0", " ")
