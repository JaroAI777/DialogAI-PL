"""Page rendering: shortcodes, page hero, templates, <head>, HTML shell."""
import base64
import hashlib
import os
import re

from . import components as C
from . import schema
from .icons import icon
from .model import BuildError
from .util import (typography, ROOT, SRC, attr, css_class_names, esc, fmt_amount, fmt_date, fmt_price, image_size, json_ld, minify_css, minify_js,
                   purge_css, read, slugify,
                   strip_tags, unit_of)

SHORT_RE = re.compile(r"\{\{\s*([a-z_]+)\s*(?::\s*([^{}]*?))?\s*\}\}")
LANG_TAG = {"pl": "pl", "en": "en"}


# --------------------------------------------------------------------------- shortcodes
def _list(arg):
    return [a.strip() for a in arg.split(",") if a.strip()]


def _price(site, page, arg):
    """{{price:plan.<id>.setup}} (.monthly, .first_year, .overage) {{price:training.<id>}} {{price:training.<id>.online}} {{price:extra.<id>}}
    {{price:service.chatboty}}"""
    amount = site.amount(arg)
    if amount is None:
        raise BuildError(f"{page.rel}: nieznana cena {{{{price:{arg}}}}} – nie ma jej w data/pricing.json ani data/offer.json")
    return fmt_price(amount[0], page.lang, amount[1])


def _spec(site, page, arg):
    """{{spec:<plan id>.channels}}: a term of a package, word for word as in the comparison table."""
    text = site.spec(arg, page.lang)
    if text is None:
        raise BuildError(f"{page.rel}: nieznana wartość {{{{spec:{arg}}}}} – nie ma jej w polu 'specs' żadnego pakietu w data/pricing.json")
    return text


def _included(site, page, arg):
    """{{included:<plan id>}}: the monthly allowance of a package with its unit, e.g. "1 000 rozmów"."""
    for cat in site.pricing["categories"].values():
        for plan in cat["plans"]:
            if plan["id"] == arg and plan.get("included"):
                return f'{fmt_amount(plan["included"], page.lang)} {unit_of(cat, plan, page.lang)["many"]}'
    raise BuildError(f"{page.rel}: {{{{included:{arg}}}}} – taki pakiet nie ma limitu ('included') w data/pricing.json")


def _training(site, page, name):
    tr = site.training(name)
    if tr is None:
        raise BuildError(f"{page.rel}: nieznane szkolenie „{name}” – nie ma go w data/pricing.json")
    return tr


def _only(page, shortcode, names, known):
    """{{training_cards:id,id}}, {{products_grid:id,id}}: the chosen items; without ids – all of them."""
    unknown = [n for n in names if n not in known]
    if unknown:
        raise BuildError(f"{page.rel}: {{{{{shortcode}:{','.join(names)}}}}} – nieznane id: {', '.join(unknown)} (dozwolone: {', '.join(known)})")
    return names or None


def _extras(site, page, names):
    """{{extras_table:options}} – one table of data/pricing.json; {{extras_table:channel,language}} – chosen services."""
    extras = site.pricing["extras"]
    unknown = [n for n in names if n not in extras["groups"] and n not in {item["id"] for item in extras["items"]}]
    if unknown or not names or (len(names) > 1 and set(names) & set(extras["groups"])):
        raise BuildError(f"{page.rel}: {{{{extras_table:{','.join(names)}}}}} – podaj jedną tabelę ({', '.join(extras['groups'])}) albo listę id usług z 'extras' w data/pricing.json")
    return C.extras_table(site, page.lang, names)


def _bill_table(site, page, name):
    """{{bill_table:docuai}}: the cost of one ready-made solution at the volumes listed in its "usage" field."""
    for category, group in site.pricing["categories"].items():
        for plan in group["plans"]:
            if plan["id"] == name and plan.get("usage"):
                return C.bill_table(site, page.lang, category, plan)
    raise BuildError(f"{page.rel}: {{{{bill_table:{name}}}}} – taki pakiet nie ma pola 'usage' w data/pricing.json")


def _program_list(site, page, arg):
    """{{program_list:<training id>.outcomes}} (or .exercises, .tasks, .keeps, .needs): a list from data/programs.json."""
    name, _, field = arg.partition(".")
    tr = _training(site, page, name)
    if not site.programs[tr["id"]].get(field):
        raise BuildError(f"{page.rel}: brak listy „{field}” w programie „{name}” (data/programs.json)")
    return C.program_list(site, page.lang, tr, field)


def _site_value(site, page, arg):
    node = site.cfg
    for part in arg.split("."):
        if not isinstance(node, dict) or part not in node:
            raise BuildError(f"{page.rel}: nieznane pole {{{{site:{arg}}}}}")
        node = node[part]
    if isinstance(node, dict):
        node = node.get(page.lang)
    if not isinstance(node, str):
        raise BuildError(f"{page.rel}: pole {{{{site:{arg}}}}} nie jest tekstem")
    return esc(node)


def _url(site, page, arg):
    key, _, frag = arg.partition("#")
    return site.url(key.strip(), page.lang) + (("#" + frag.strip()) if frag else "")


def _time(iso, lang):
    """A date as plain text, followed by an empty <time> for machines: text extractors delete <time> together with its text."""
    return f'{esc(fmt_date(iso, lang))}<time datetime="{attr(iso)}"></time>'


def _children(site, page, arg):
    kids = site.children(arg or page.key, page.lang)
    cards = []
    for kid in kids:
        date = f'<p class="card-date">{_time(kid.get("published"), page.lang)}</p>' if kid.get("published") else ""
        kick = kid.get("card_kicker") or kid.get("kicker") or ""
        kick_html = f'<p class="card-kicker">{esc(kick)}</p>' if kick else ""
        cards.append(
            f'<li class="link-card">{kick_html}<h2 class="card-title"><a class="stretched" href="{attr(kid.url)}">'
            f'{esc(kid.get("card_title") or kid.get("h1") or kid.nav_label)}</a></h2>'
            f'<p class="card-text">{esc(kid.get("card_text") or kid.meta["description"])}</p>{date}</li>')
    return f'<ul class="link-grid link-grid--2">{"".join(cards)}</ul>' if cards else ""


def _voice_cta(site, page, arg):
    label = arg or site.t("cta_voice", page.lang)
    privacy = site.page("privacy", page.lang) or site.page("privacy", site.cfg["default_language"])
    note = site.t("voice_note", page.lang).replace("{privacy_url}", attr(privacy.url) if privacy else "#")
    return (f'<button type="button" class="voice-link" data-voice>{icon("mic", "")}<span>{esc(label)}</span></button>'
            f' <span class="voice-note">{note}</span>')


SHORTCODES = {
    "icon": lambda s, p, a, c: icon(a),
    "url": lambda s, p, a, c: attr(_url(s, p, a)),
    "abs": lambda s, p, a, c: attr(s.abs(_url(s, p, a))),
    "site": lambda s, p, a, c: _site_value(s, p, a),
    "price": lambda s, p, a, c: esc(_price(s, p, a)),
    "spec": lambda s, p, a, c: esc(_spec(s, p, a)),
    "included": lambda s, p, a, c: esc(_included(s, p, a)),
    "t": lambda s, p, a, c: esc(s.t(a, p.lang)),
    "pricing_cards": lambda s, p, a, c: C.pricing_cards(s, p.lang, a),
    "pricing_table": lambda s, p, a, c: C.pricing_table(s, p.lang, a),
    "usage_table": lambda s, p, a, c: C.usage_table(s, p.lang, a),
    "bill_table": lambda s, p, a, c: _bill_table(s, p, a),
    "extras_table": lambda s, p, a, c: _extras(s, p, _list(a)),
    "pricing_tabs": lambda s, p, a, c: C.pricing_tabs(s, p.lang),
    "training_cards": lambda s, p, a, c: C.training_cards(s, p.lang, only=_only(p, "training_cards", _list(a), [t["id"] for t in s.pricing["trainings"]["items"]])),
    "training_table": lambda s, p, a, c: C.training_table(s, p.lang),
    "program_facts": lambda s, p, a, c: C.program_facts(s, p.lang, _training(s, p, a)),
    "program_agenda": lambda s, p, a, c: C.program_agenda(s, p.lang, _training(s, p, a)),
    "program_list": lambda s, p, a, c: _program_list(s, p, a),
    "programs": lambda s, p, a, c: C.programs(s, p.lang),
    "services_grid": lambda s, p, a, c: C.services_grid(s, p.lang),
    "products_grid": lambda s, p, a, c: C.products_grid(s, p.lang, only=_only(p, "products_grid", _list(a), [x["id"] for x in s.offer["products"]])),
    "process_steps": lambda s, p, a, c: C.process_steps(s, p.lang),
    "company_data": lambda s, p, a, c: C.company_data(s, p.lang),
    "links": lambda s, p, a, c: C.link_cards(s, p.lang, _list(a)),
    "children": lambda s, p, a, c: _children(s, p, a),
    "voice_cta": lambda s, p, a, c: _voice_cta(s, p, a),
    "updated": lambda s, p, a, c: esc(fmt_date(p.get("updated"), p.lang)) if p.get("updated") else "",
    "faq": None,  # handled in expand()
    "contact_form": None,  # handled in expand()
}


def expand(site, page, text, ctx):
    def repl(match):
        name, arg = match.group(1), (match.group(2) or "").strip()
        if name == "faq":
            ctx["faq_placed"] = True
            return ctx.get("faq_html", "")
        if name == "contact_form":
            ctx["contact_placed"] = True
            return "" if ctx.get("no_contact") else C.contact_section(site, page)
        fn = SHORTCODES.get(name)
        if fn is None:
            raise BuildError(f"{page.rel}: nieznany znacznik {{{{{name}}}}}")
        try:
            return fn(site, page, arg, ctx)
        except KeyError as exc:
            raise BuildError(f"{page.rel}: błąd w znaczniku {{{{{match.group(0)}}}}}: {exc}") from exc
    out = SHORT_RE.sub(repl, text)
    if "{{" in out:
        bad = out[out.index("{{"):][:60]
        raise BuildError(f"{page.rel}: nierozpoznany znacznik w pobliżu: {bad!r}")
    return out


# --------------------------------------------------------------------------- page hero
def _actions(site, page):
    lang = page.lang
    actions = page.get("actions")
    if actions is False:
        return ""
    if actions is None:
        actions = []
        if C.has_contact(page):
            actions.append({"label": site.t("cta_consult", lang), "href": "#kontakt", "style": "primary"})
        pricing = site.page("pricing", lang)
        if pricing is not None and page.key != "pricing" and page.template == "service":
            actions.append({"label": site.t("cta_pricing", lang), "href": pricing.url, "style": "secondary"})
    out = []
    for act in actions:
        if act.get("voice"):
            out.append(f'<button type="button" class="btn btn-secondary" data-voice>{icon("mic", "btn-icon")}{esc(act["label"])}</button>')
            continue
        href = act["href"]
        if href.startswith("key:"):
            href = _url(site, page, href[4:])
        elif href == "email":
            act = {**act, "label": site.cfg["email"]}
            href = "mailto:" + site.cfg["email"]
        arrow = icon("arrow-right", "btn-icon") if act.get("style", "primary") == "primary" else ""
        out.append(f'<a class="btn btn-{attr(act.get("style", "primary"))}" href="{attr(href)}">{esc(act["label"])}{arrow}</a>')
    return f'<div class="page-actions">{"".join(out)}</div>' if out else ""


def reading_minutes(html_text):
    words = len(strip_tags(html_text).split())
    return max(1, round(words / 200))


def _date(site, page, key, label=None):
    value = page.get(key)
    return f' <span>{esc(site.t(label or key, page.lang))}: {_time(value, page.lang)}</span>' if value else ""


def _ai_note(site, page):
    """How a guide was prepared. A guide read by a person from the company names that person: "reviewed_by" and "reviewed_on"."""
    lang = page.lang
    note = site.t("ai_note_reviewed" if page.get("reviewed_by") else "ai_note", lang)
    return esc(note.format(reviewer=page.get("reviewed_by") or "",
                           date=fmt_date(page.get("reviewed_on"), lang) if page.get("reviewed_on") else "",
                           legal_name=site.cfg["legal_name_prose"])) + (
        f' <a href="mailto:{attr(site.cfg["email"])}">{esc(site.cfg["email"])}</a>')


def page_hero(site, page, body_html=""):
    lang = page.lang
    compact = page.template in ("article", "legal", "notfound", "faq", "contact") or page.get("hero") == "compact"
    parts = [C.breadcrumbs(site, page)]
    if page.get("kicker"):
        parts.append(f'<p class="page-kicker">{esc(page.get("kicker"))}</p>')
    parts.append(f'<h1 class="page-title">{esc(page.get("h1") or page.meta["title"])}</h1>')
    if page.get("lead"):
        parts.append(f'<p class="page-lead">{esc(page.get("lead"))}</p>')
    facts = page.get("facts") or []
    if facts:
        parts.append('<ul class="page-facts">' + "".join(f"<li>{esc(f)}</li>" for f in facts) + "</ul>")
    if page.template == "article":
        parts.append(f'<p class="page-info"><span>{esc(site.t("author_team", lang))}</span>{_date(site, page, "published")}'
                     f'{_date(site, page, "updated") if page.get("updated") != page.get("published") else ""}'
                     f' <span>{reading_minutes(body_html)} {esc(site.t("reading_time", lang))}</span></p>')
        parts.append(f'<p class="page-info page-info--note">{_ai_note(site, page)}</p>')
    elif page.template != "legal":
        parts.append(_actions(site, page))
    if page.template in ("service", "pricing"):
        # Who offers it, from where and as of when: readers and AI assistants often see only this one page.
        provider = site.t("provider_line", lang).format(
            brand=site.cfg["brand"], legal_name=site.cfg["legal_name_prose"], city=site.cfg["address"]["city"])
        updated = _date(site, page, "updated", "pricing_updated" if page.template == "pricing" else None)
        parts.append(f'<p class="page-info"><span>{esc(provider)}</span>{updated}</p>')
    elif page.template in ("legal", "page"):
        parts.append(f'<p class="page-info">{_date(site, page, "updated")}</p>')
    cls = "page-hero page-hero--compact" if compact else "page-hero"
    return f'<section class="{cls}"><div class="container">{"".join(parts)}</div></section>'


H2_RE = re.compile(r"<h2\b([^>]*)>(.*?)</h2>", re.S | re.I)


def add_heading_ids(body):
    """Give every <h2> an id (for the table of contents and deep links). Returns (html, [(id, text)])."""
    toc, used = [], set()

    def repl(match):
        attrs, inner = match.group(1), match.group(2)
        id_match = re.search(r'\bid="([^"]+)"', attrs)
        if id_match:
            hid = id_match.group(1)
        else:
            base = slugify(inner) or "sekcja"
            hid, n = base, 2
            while hid in used:
                hid = f"{base}-{n}"
                n += 1
            attrs = f' id="{hid}"' + attrs
        used.add(hid)
        toc.append((hid, strip_tags(inner)))
        return f"<h2{attrs}>{inner}</h2>"

    return H2_RE.sub(repl, body), toc


# Header fields that may carry {{price:…}}, so that a price changed in _src/data changes there as well.
PRICE_FIELDS = ("title", "description", "card_text", "lead", "facts")
PLAIN_TEXT = {"price": _price, "spec": _spec, "included": _included}


def prepare(site):
    """Expand prices in the page headers and shortcodes in FAQ answers once, before any page or JSON-LD is rendered."""
    for page in site.pages:
        for field in PRICE_FIELDS:
            value = page.get(field)
            if not value:
                continue
            texts = [re.sub(r"\{\{(price|spec|included):([^}]+)\}\}", lambda m: PLAIN_TEXT[m.group(1)](site, page, m.group(2).strip()), text)
                     for text in (value if isinstance(value, list) else [value])]
            if any("{{" in text for text in texts):
                raise BuildError(f"{page.rel}: w polu '{field}' działają tylko znaczniki {{{{price:…}}}}, {{{{spec:…}}}} i {{{{included:…}}}}")
            if field not in ("lead", "facts"):      # plain text for search results: ordinary spaces
                texts = [text.replace("\u00a0", " ") for text in texts]
            page.meta[field] = texts if isinstance(value, list) else texts[0]
        for qa in page.get("faq") or []:
            qa["a"] = expand(site, page, qa["a"], {})


def alternate_sections(html):
    """Neighbouring sections never share a background: the second one of such a pair switches between white and grey.

    Sections with a background of their own (hero, contact …) and sections inside another section are left alone."""
    out, last, depth, previous = [], 0, 0, None
    for match in re.finditer(r"<section\b[^>]*>|</section>", html):
        tag = match.group(0)
        if tag == "</section>":
            depth -= 1
            continue
        if depth == 0:
            plain = re.search(r'\bclass="section((?: section--[a-z]+)*)"', tag)
            grey = plain and "section--alt" in plain.group(1)
            if plain and grey == previous:
                grey = not grey
                others = plain.group(1).replace(" section--alt", "")
                out += [html[last:match.start()], tag.replace(plain.group(0), f'class="section{" section--alt" if grey else ""}{others}"', 1)]
                last = match.end()
            previous = grey if plain else None
        depth += 1
    return "".join(out) + html[last:]


def build_main(site, page):
    """Return the inner HTML of <main>."""
    lang = page.lang
    ctx = {"faq_placed": False}
    faq = page.get("faq") or []
    if faq:
        ctx["faq_html"] = C.faq_section(site, page, faq)
    body = expand(site, page, page.body_src, ctx)
    parts = []
    tpl = page.template
    if tpl == "home":
        parts.append(body)
    elif tpl == "article":
        body, toc = add_heading_ids(body)
        parts.append(page_hero(site, page, body))
        toc_html = ""
        if len(toc) >= 3:
            items = "".join(f'<li><a href="#{attr(i)}">{esc(t)}</a></li>' for i, t in toc)
            toc_html = (f'<nav aria-label="{attr(site.t("toc", lang))}"><p class="aside-title">{esc(site.t("toc", lang))}</p>'
                        f'<ol class="toc">{items}</ol></nav>')
        cta = (f'<div class="aside-cta"><p>{esc(site.t("contact_desc", lang))}</p>'
               f'<a class="btn btn-solid" href="#kontakt">{esc(site.t("cta_consult_short", lang))}</a></div>')
        parts.append(
            f'<div class="section"><div class="container layout-aside"><article class="prose">{body}</article>'
            f'<aside class="aside-box">{toc_html}{cta}</aside></div></div>')
    elif tpl in ("legal", "notfound"):
        parts.append(page_hero(site, page, body))
        cls = "prose prose--legal" if tpl == "legal" else "prose"
        parts.append(f'<div class="section"><div class="container container--narrow"><div class="{cls}">{body}</div></div></div>')
    elif tpl == "redirect":
        return ""
    else:
        parts.append(page_hero(site, page, body))
        parts.append(body)
    if faq and not ctx["faq_placed"]:
        parts.append(ctx["faq_html"])
    related = page.get("related") or []
    if related:
        parts.append(C.related_section(site, page, related))
    if C.has_contact(page) and not ctx.get("contact_placed"):
        parts.append(C.contact_section(site, page))
    return alternate_sections("".join(parts))


# --------------------------------------------------------------------------- assets + head
class Assets:
    """CSS modules (minified once), JS hash, image sizes."""

    def __init__(self, site):
        self.site = site
        self.css = {}
        for name in ("base", "page", "home", "pricing"):
            self.css[name] = minify_css(read(os.path.join(SRC, "styles", name + ".css")))
        source_js = read(os.path.join(SRC, "js", "site.js"))
        js = minify_js(source_js)
        self.js = js
        # Classes that the script can put on elements (menu-open, scrolled, visible, is-hidden ...): every class
        # name of the stylesheets that occurs anywhere in site.js, plus names built from a literal prefix.
        tokens = set(re.findall(r"[A-Za-z_][\w-]*", source_js))
        prefixes = set(re.findall(r"""['"]([A-Za-z_][\w-]*-)['"]""", source_js))
        every = set().union(*(css_class_names(css) for css in self.css.values()))
        self.dynamic_classes = {c for c in every if c in tokens or any(c.startswith(p) for p in prefixes)} | {"js"}
        self.js_hash = hashlib.sha1(js.encode("utf-8")).hexdigest()[:10]

    def css_for(self, body_html, page):
        """Inline CSS of one page: the modules it needs, minus every rule that cannot match on this page."""
        mods = ["base", "page"]
        if page.template == "home" or re.search(r'class="[^"]*\b(hero|process-steps|process)\b', body_html):
            mods.append("home")
        if re.search(r'class="[^"]*\b(pricing-grid|training-grid|pricing-tabs)\b', body_html):
            mods.append("pricing")
        css = "".join(self.css[m] for m in mods)
        if not self.site.cfg["flags"].get("purge_css", True):
            return css
        classes = set(self.dynamic_classes)
        for value in re.findall(r'\bclass="([^"]*)"', body_html):
            classes.update(value.split())
        ids = set(re.findall(r'\bid="([^"]*)"', body_html))
        return purge_css(css, classes, ids)

    def og_image(self, page):
        """Share image: the one named in the page header, else the card of the page, else the default card."""
        named = page.get("og_image")
        candidates = [named] if named else [f"/assets/og/{page.key}-{page.lang}.jpg", f"/assets/og/default-{page.lang}.jpg"]
        for candidate in candidates:
            if os.path.exists(os.path.join(ROOT, candidate.lstrip("/"))):
                return candidate
        raise BuildError(f"{page.rel}: brak obrazka udostępniania {candidates[-1]} (uruchom: node _src/tools/make-og.js)")


# The class "js" hides blocks until they are revealed on scroll. If site.js is blocked, throws an error or does not arrive
# within 4 s, the class is taken off again and the visitor gets the page exactly as it looks without JavaScript.
HEAD_JS = ("(function(d){d.className='js';function f(){if(!window.dialogaiReady)d.className=''}"
           "addEventListener('error',function(e){if((e.filename||e.target.src||'').indexOf('/js/site.js')>0)f()},true);"
           "setTimeout(f,4000)})(document.documentElement);"
           "if(location.protocol==='http:'&&/(^|\\.)dialogai\\.pl$/.test(location.hostname))"
           "location.replace('https://'+location.host+location.pathname+location.search+location.hash);")

HEAD_JS_HASH = "sha256-" + base64.b64encode(hashlib.sha256(HEAD_JS.encode("utf-8")).digest()).decode("ascii")

# Browsers that know speculation rules fetch the next page when the pointer rests on its link; others skip this block.
PREFETCH = ('<script type="speculationrules">{"prefetch":[{"where":{"href_matches":"/*"},"eagerness":"moderate"}]}'
            '</script>\n')

ROBOTS_INDEX = "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1"


def head(site, page, assets, body_html):
    cfg = site.cfg
    lang = page.lang
    url = site.abs(page.url)
    title = page.meta["title"]
    desc = page.meta["description"]
    og_image = assets.og_image(page)
    page.meta["og_image"] = og_image
    lines = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{esc(title)}</title>",
        f'<meta name="description" content="{attr(desc)}">',
    ]
    if cfg.get("csp"):
        csp = cfg["csp"].replace("{head_js_hash}", HEAD_JS_HASH)
        lines.insert(1, f'<meta http-equiv="Content-Security-Policy" content="{attr(csp)}">')
    if page.indexable:
        lines.append(f'<link rel="canonical" href="{attr(url)}">')
        alts = site.alternates(page)
        if len(alts) > 1:
            for code, alt in alts:
                lines.append(f'<link rel="alternate" hreflang="{code}" href="{attr(site.abs(alt.url))}">')
            default = next(a for c, a in alts if c == cfg["default_language"])
            lines.append(f'<link rel="alternate" hreflang="x-default" href="{attr(site.abs(default.url))}">')
        lines.append(f'<meta name="robots" content="{ROBOTS_INDEX}">')
    else:
        lines.append('<meta name="robots" content="noindex, follow">')
    for engine, name in (("google", "google-site-verification"), ("bing", "msvalidate.01"), ("yandex", "yandex-verification")):
        code = cfg["verification"].get(engine)
        if code and page.key == "home":
            lines.append(f'<meta name="{name}" content="{attr(code)}">')
    lines += [
        f'<meta name="theme-color" content="{attr(cfg["theme_color"])}">',
        '<meta name="format-detection" content="telephone=no">',
        '<link rel="icon" href="/favicon.ico" sizes="any">',
        '<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">',
        '<link rel="icon" type="image/png" sizes="48x48" href="/favicon-48.png">',
        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">',
        '<link rel="manifest" href="/site.webmanifest">',
        '<link rel="preload" href="/assets/fonts/sora-var.woff2" as="font" type="font/woff2" crossorigin>',
        '<link rel="preload" href="/assets/fonts/plus-jakarta-sans-var.woff2" as="font" type="font/woff2" crossorigin>',
        f'<meta property="og:type" content="{"article" if page.template == "article" else "website"}">',
        f'<meta property="og:site_name" content="{attr(cfg["brand"])}">',
        f'<meta property="og:locale" content="{attr(cfg["locale"][lang])}">',
    ]
    for code, alt in site.alternates(page):
        if code != lang:
            lines.append(f'<meta property="og:locale:alternate" content="{attr(cfg["locale"][code])}">')
    og_title = page.get("og_title") or title
    og_width, og_height = image_size(os.path.join(ROOT, og_image.lstrip("/")))
    # The alternative text says what the card really shows: the headline recorded when the card was made.
    headline = site.og_cards.get(og_image.rsplit("/", 1)[-1])
    og_alt = page.get("og_image_alt") or (site.t("og_image_alt", lang).format(title=headline) if headline else og_title)
    lines += [
        f'<meta property="og:title" content="{attr(og_title)}">',
        f'<meta property="og:description" content="{attr(desc)}">',
        f'<meta property="og:url" content="{attr(url)}">',
        f'<meta property="og:image" content="{attr(site.abs(og_image))}">',
        f'<meta property="og:image:width" content="{og_width}">',
        f'<meta property="og:image:height" content="{og_height}">',
        f'<meta property="og:image:alt" content="{attr(og_alt)}">',
        '<meta name="twitter:card" content="summary_large_image">',
    ]
    if page.template != "article" and page.get("updated"):      # without it some readers take the founding date for the page date
        lines.append(f'<meta property="og:updated_time" content="{attr(page.get("updated"))}">')
    if page.template == "article":
        if page.get("published"):
            lines.append(f'<meta property="article:published_time" content="{attr(page.get("published"))}">')
        if page.get("updated"):
            lines.append(f'<meta property="article:modified_time" content="{attr(page.get("updated"))}">')
    lines.append(f"<script>{HEAD_JS}</script>")
    lines.append(f"<style>{assets.css_for(body_html, page)}</style>")
    voice = cfg.get("voice_agent_id") or {}
    agent = voice.get(lang, "") if isinstance(voice, dict) else voice
    data = ""
    if agent and cfg.get("voice_widget_src"):
        data = f' data-voice-agent="{attr(agent)}" data-voice-src="{attr(cfg["voice_widget_src"])}"'
        if cfg.get("voice_widget_sri"):
            data += f' data-voice-sri="{attr(cfg["voice_widget_sri"])}"'
        if cfg["flags"].get("hide_widget_branding"):
            data += ' data-voice-brand="hide"'
    lines.append(f'<script src="/assets/js/site.js?v={assets.js_hash}" defer{data}></script>')
    return "\n".join(lines)


def tidy(markup):
    """Drop indentation and blank lines (keeps a newline between lines, so inline spacing is unchanged)."""
    return "\n".join(line.strip() for line in markup.splitlines() if line.strip())


TABLE_RE = re.compile(r"<table\b([^>]*)>(.*?)</table>", re.S)


def mark_table_columns(markup):
    """Give every table the class cols-N (N = number of columns): narrow tables are fitted to phone screens by CSS."""

    def repl(match):
        attrs, inner = match.group(1), match.group(2)
        first_row = re.search(r"<tr\b[^>]*>(.*?)</tr>", inner, re.S)
        if not first_row:
            return match.group(0)
        cols = len(re.findall(r"<t[hd]\b", first_row.group(1)))
        cls = f"cols-{min(cols, 6)}"
        if 'class="' in attrs:
            attrs = attrs.replace('class="', f'class="{cls} ', 1)
        else:
            attrs += f' class="{cls}"'
        return f"<table{attrs}>{inner}</table>"

    return TABLE_RE.sub(repl, markup)


def mark_other_language_links(site, page, markup):
    """A link from an English page to a page that exists only in Polish gets hreflang="pl"."""
    by_url = {p.url: p for p in site.pages}

    def repl(match):
        tag = match.group(0)
        target = by_url.get(match.group(1).split("#")[0].split("?")[0])
        if target is None or target.lang == page.lang or "hreflang=" in tag:
            return tag
        return f'{tag[:-1]} hreflang="{target.lang}">'

    return re.sub(r'<a\b[^>]*?\bhref="(/[^"]*)"[^>]*>', repl, markup)


def render(site, page, assets):
    lang = page.lang
    banner = (f"<!-- Plik wygenerowany automatycznie ze źródła _src/{page.rel.replace(os.sep, '/')} — nie edytuj go ręcznie. "
              f"Zmień źródło i uruchom: python3 _src/build.py -->")
    if page.template == "redirect":
        target = site.url(page.get("redirect_to"), lang) if not str(page.get("redirect_to", "")).startswith("/") else page.get("redirect_to")
        absolute = site.abs(target)
        label = esc(page.get("h1") or page.meta["title"])
        to = next((p for p in site.pages if p.url == target), None)      # link previews do not follow the redirect
        if to is None:
            raise BuildError(f"{page.rel}: pole 'redirect_to' wskazuje adres „{target}”, a takiej strony nie ma")
        return (
            f'<!DOCTYPE html>\n{banner}\n<html lang="{LANG_TAG[lang]}">\n<head>\n<meta charset="utf-8">\n'
            f"<title>{esc(page.meta['title'])}</title>\n"
            f'<link rel="canonical" href="{attr(absolute)}">\n'
            f'<meta http-equiv="refresh" content="0; url={attr(target)}">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<meta property="og:title" content="{attr(to.meta["title"])}">\n<meta property="og:description" content="{attr(to.meta["description"])}">\n'
            f'<meta property="og:url" content="{attr(absolute)}">\n<meta property="og:image" content="{attr(site.abs(assets.og_image(to)))}">\n'
            f"<script>location.replace({target!r}+location.search+location.hash)</script>\n</head>\n"
            f'<body>\n<p><a href="{attr(target)}">{label}</a></p>\n</body>\n</html>\n')
    # Class names matter to the text extractors used by AI companies (e.g. trafilatura). "page-content" has no styles: without it
    # they take the first <article> (one price card) for the whole page. They skip elements named "meta…", "hide-…" or "print…".
    main_html = mark_table_columns(mark_other_language_links(site, page, typography(tidy(build_main(site, page)), lang)))
    body_html = (
        f'<a class="skip-link" href="#main">{esc(site.t("skip", lang))}</a>\n'
        f"{C.nav(site, page)}\n"
        f'<main class="page-content" id="main" tabindex="-1">\n{main_html}\n</main>\n'
        f"{C.footer(site, page)}\n{C.voice_dock(site, page)}")
    head_html = head(site, page, assets, body_html)
    # Structured data goes last: it is up to 23 KB that a browser on a slow connection would otherwise read before the first heading.
    graph = f'<script type="application/ld+json">{json_ld(schema.build(site, page, body_html))}</script>\n' if page.indexable else ""
    return (f'<!DOCTYPE html>\n{banner}\n<html lang="{LANG_TAG[lang]}">\n<head>\n{head_html}\n</head>\n<body>\n'
            f"{body_html}{PREFETCH}{graph}</body>\n</html>\n")
