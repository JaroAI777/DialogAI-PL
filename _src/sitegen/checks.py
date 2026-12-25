"""Build-time quality gates. Errors stop the build; warnings are printed."""
import datetime
import glob
import gzip
import json
import os
import re
from html.parser import HTMLParser

from .model import DRAFT_MARKERS as MODEL_DRAFT_MARKERS
from .components import usage_amounts
from .util import ROOT, image_size, shows_amount, strip_tags, visible_text

TITLE_MAX = 60
DESC_MIN, DESC_MAX = 70, 155
AMOUNT_RE = re.compile(r"(?:(\d{1,3}(?:[ \u00a0.,]\d{3})+|\d{3,})[ \u00a0]?(?:PLN|zł)\b)|(?:PLN[ \u00a0](\d{1,3}(?:[ \u00a0.,]\d{3})+|\d{3,}))")
VAT_RE = re.compile(r"\bVAT[ (]{0,2}23\s*%|\b23\s*%\s*VAT\b")
DRAFT_MARKERS = MODEL_DRAFT_MARKERS + ("TODO", "Lorem ipsum")
# Statements that may appear only when there is a document or data to back them up (see AUTHORING.md, section 4).
PROOF_NEEDED_RE = re.compile(r"\b98 ?%|\b(?:powyżej|above|over) 98\b|\bPCI[ -]?DSS\b|\b50\+|\bwiodąc\w*|\bleading (?:provider|company|AI)\b"
                             r"|\blider\w* (?:rynku|branży|wśród|w Polsce|wdrożeń|AI)\b|\bmarket leaders?\b|\bnr 1 (?:w|na|wśród)\b|\b(?:number one|no\. 1) (?:in|for|among)\b"
                             r"|\bnajleps\w+ (?:firm|chatbot|voicebot|szkole|ofert|cen|rozwiąza|produkt|usług|na rynku|w Polsce)"
                             r"|\bthe best (?:AI|chatbots?|voicebots?|training|company|offer|prices?|solutions?)\b|"
                             r"\bbez ukrytych kosztów|\bno hidden (?:costs?|fees)", re.I)
PRICE_CHECK_DAYS = 120      # after that many days the prices of other companies should be checked again
TEMPLATES = {"home", "page", "service", "pricing", "article", "hub", "faq", "about", "contact", "legal", "notfound", "redirect"}
# Pola nagłówka strony ze zwykłym tekstem, których nie widać w treści strony (kwoty w nich też muszą się zgadzać z cennikiem).
META_TEXT = ("title", "description", "og_title", "card_text")
# Adresy, które nie mogą zniknąć z wyszukiwarek: zapomniany znacznik roboczy, „noindex” albo zmiana adresu to błąd, nie ostrzeżenie.
MUST_INDEX = ("/", "/chatboty-ai/", "/voiceboty-ai/", "/automatyzacja-procesow-ai/", "/szkolenia-ai/", "/cennik/", "/faq/", "/kontakt/", "/o-nas/",
              "/wdrozenia-ai-krakow/", "/wiedza/", "/en/", "/en/ai-chatbots/", "/en/ai-voicebots/", "/en/ai-process-automation/", "/en/ai-training/",
              "/en/pricing/", "/en/faq/", "/en/contact/", "/en/about/")
# Pliki HTML, które świadomie leżą w repozytorium poza generatorem (muszą mieć własne noindex).
UNMANAGED_HTML_OK = {"email/podpis.html"}
# Budżet szybkości: tyle bajtów (gzip) mieści się w pierwszej porcji danych z serwera, więc nagłówek strony widać od razu.
MAX_TO_H1, MAX_IMAGE, MAX_FONTS = 14000, 100000, 60000
IMAGE_RE = re.compile(r"\.(?:png|jpe?g|webp|avif|gif|svg)$", re.I)
CSS_FILE_RE = re.compile(r"""(?:url\(\s*["']?|@import\s+["'])([^"')\s]+)""")
# Text in elements with such class names is thrown away by the text extractors that AI companies use (e.g. trafilatura).
DROPPED_CLASS_RE = re.compile(r"meta|rating|timestamp|byline|embed|widget|overlay|social|sidebar|banner|button|menu|(?:^|\s)(?:hide|print|share)")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _Scan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.links = []
        self.headings = []
        self.images = []
        self.files = []
        self.jsonld = []
        self.blank_targets = []
        self._in_ld = False
        self._in_style = False
        self._buf = []
        self._heading = None
        self.text = []
        self._skip = 0
        self.labels_for = set()
        self.controls = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "a" and "href" in a:
            self.links.append(a["href"])
            if a.get("target") == "_blank" and "noopener" not in (a.get("rel") or ""):
                self.blank_targets.append(a["href"])
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading = [int(tag[1]), []]
        if tag == "img":
            self.images.append(a)
        self.files += [part.split()[0] for part in (a.get("srcset") or "").split(",") if part.strip()]
        self.files += [a[key] for key in ("src", "poster") if a.get(key)] + CSS_FILE_RE.findall(a.get("style") or "")
        if tag == "link" and a.get("rel") in ("icon", "apple-touch-icon", "manifest", "preload", "stylesheet"):
            self.files.append(a.get("href") or "")
        if tag == "script":
            if a.get("type") == "application/ld+json":
                self._in_ld = True
                self._buf = []
            self._skip += 1
        if tag in ("style", "svg"):
            self._skip += 1
            self._in_style = tag == "style"
        if tag == "label" and a.get("for"):
            self.labels_for.add(a["for"])
        if tag in ("input", "select", "textarea") and a.get("type") != "hidden":
            self.controls.append(a)

    def handle_endtag(self, tag):
        if tag == "script":
            if self._in_ld:
                self.jsonld.append("".join(self._buf))
                self._in_ld = False
            self._skip -= 1
        if tag in ("style", "svg"):
            self._skip -= 1
            self._in_style = False
        if tag in ("p", "li", "dt", "dd", "td", "th", "div", "h1", "h2", "h3", "h4", "h5", "h6"):
            self.text.append("\n")      # neighbouring table cells do not run together
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._heading:
            self.headings.append((self._heading[0], " ".join("".join(self._heading[1]).split())))
            self._heading = None

    def handle_data(self, data):
        if self._in_ld:
            self._buf.append(data)
            return
        if self._in_style:
            self.files += CSS_FILE_RE.findall(data)
        if self._skip:
            return
        if self._heading is not None:
            self._heading[1].append(data)
        self.text.append(data)


# Dopisek zaraz po linku do strony w innym języku: czytelnik wie, co otworzy, więc taki link nie jest ostrzeżeniem.
LANG_NOTE = {"en": "(page in Polish)", "pl": "(strona po angielsku)"}


def _link_without_note(text, path, note):
    """True when at least one link to `path` in the generated HTML is not followed by the language note."""
    pattern = re.compile(r'<a\b[^>]*\bhref="' + re.escape(path) + r'(?:[?#][^"]*)?"[^>]*>.*?</a>(\s*' + re.escape(note) + r')?', re.S)
    return any(not match.group(1) for match in pattern.finditer(text))


def _check_questions(site, errors):
    """One question, one page: the same question answered on two pages makes them compete in search results."""
    seen = {}
    for page in site.pages:
        for qa in page.get("faq") or [] if page.indexable else []:
            key = (page.lang, " ".join(qa["q"].casefold().split()))
            if key in seen:
                errors.append(f'{page.rel}: pytanie „{qa["q"]}” jest już na stronie {seen[key]} – zostaw je w jednym miejscu')
            seen[key] = page.rel


def _typed_prices(text, amounts, allowed=()):
    """Amounts of the text that equal one of our prices, e.g. "4 900 PLN"."""
    for match in AMOUNT_RE.finditer(text.replace("&nbsp;", " ")):
        value = int(re.sub(r"[^\d]", "", match.group(1) or match.group(2)))
        if "PLN" in match.group(0) and value in amounts and value not in allowed:
            yield match.group(0)


def _market_amounts(text):
    """{amount: as written} of the amounts in „zł”: prices of other firms, because ours are always in PLN."""
    found = {}
    for match in AMOUNT_RE.finditer(text.replace("&nbsp;", " ")):
        if "PLN" not in match.group(0):
            found[int(re.sub(r"[^\d]", "", match.group(1)))] = match.group(0)
    return found


def _check_typed_prices(site, amounts, errors):
    """Our own prices are written as {{price:…}}: an amount typed by hand would stay when the price changes.
    A price of another firm that happens to equal ours has to be on the page's list too, or a new price of ours stops the build of that page."""
    for page in site.pages:
        texts = [("treść", page.body_src)] + [(f"pole {f}", str(page.source_meta.get(f) or "")) for f in ("title", "description", "og_title", "card_text", "lead", "facts")]
        texts += [("odpowiedź FAQ", qa["a"]) for qa in page.source_meta.get("faq") or []]
        allow = set(page.get("allow_amounts") or [])
        market = _market_amounts("\n".join(text for _, text in texts)) if page.template != "legal" else {}
        for value, raw in sorted(market.items()):
            if value >= 100 and value in amounts and value not in allow:
                errors.append(f"{page.rel}: kwota „{raw}” jest ceną innej firmy, a dziś równa się też naszej cenie – dopisz {value} do 'allow_amounts', "
                              "inaczej zmiana naszego cennika zatrzyma budowanie tej strony")
        for source, text in texts if page.template != "legal" else []:
            for typed in _typed_prices(text, amounts, allow - set(market)):
                errors.append(f"{page.rel}: {source}: cena „{typed}” wpisana ręcznie – użyj znacznika {{{{price:…}}}} (lista w AUTHORING.md)")
    for lang, facts in site.llms["facts"].items():
        for fact in facts:
            for typed in _typed_prices(fact, amounts):
                errors.append(f"data/llms.json: {lang}: cena „{typed}” wpisana ręcznie – użyj znacznika {{{{price:…}}}}")


def _check_calculations(site, errors):
    """A guide with sums worked out from our prices names those prices, so that a new price cannot leave an old sum behind."""
    for page in site.pages:
        for ref, used in (page.get("calculated_from") or {}).items():
            now = (site.amount(ref) or (None,))[0]
            if now != used:
                errors.append(f"{page.rel}: cena {ref} to teraz {now}, a sumy w tym tekście policzono z {used} – przelicz je, popraw pole 'calculated_from' i listę 'allow_amounts'")


def reminders(site):
    """Things to do from time to time. They never stop the build."""
    today = datetime.date.today()
    out = []
    expires = datetime.date.fromisoformat(site.cfg["security_txt"]["expires"][:10])
    if (expires - today).days < 60:
        out.append(f"data/site.json: security_txt.expires ({expires}) mija za {(expires - today).days} dni – przesuń datę o rok")
    old = [p.rel for p in site.pages if p.get("allow_amounts") and p.get("updated")
           and (today - datetime.date.fromisoformat(p.get("updated"))).days > PRICE_CHECK_DAYS]
    if old:
        out.append(f"ceny innych firm sprawdzono ponad {PRICE_CHECK_DAYS} dni temu – sprawdź źródła i popraw datę: {', '.join(sorted(old))}")
    return out


def allowed_amounts(site):
    plans = [plan for cat in site.pricing["categories"].values() for plan in cat["plans"]]
    items = plans + site.pricing["trainings"]["items"] + site.pricing["extras"]["items"] + site.offer["services"]
    amounts = {int(item[field]) for item in items for field in ("setup", "monthly", "first_year", "price", "price_online", "from_price") if item.get(field)}
    amounts |= usage_amounts(site)
    if site.cfg["flags"].get("show_court_capital"):      # "1 000,00 zł" in the footer is not a price
        amounts.add(int(re.sub(r"[^\d]", "", site.cfg["share_capital"]["pl"].split(",")[0])))
    return amounts


def _nodes(value):
    """Every dict inside a JSON-LD value."""
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from _nodes(child)


def _comparable(node):
    """What has to be the same on every page that describes this offer or course: a page without the card of a package leaves out
    its contents, its monthly allowance and the price above the allowance."""
    slim = {k: v["@id"] if isinstance(v, dict) and "@id" in v else v for k, v in node.items() if k != "description"}
    if "priceSpecification" in slim:
        slim["priceSpecification"] = [{k: v for k, v in spec.items() if k != "eligibleQuantity"} for spec in slim["priceSpecification"]
                                      if "unitText" not in spec.get("referenceQuantity", {})]
    return json.dumps(slim, sort_keys=True)


def _check_structured_data(site, outputs, graphs, errors):
    """The markup must describe what the page shows, and the @id links between the nodes must work."""
    defined, referenced, variants = set(), {}, {}
    for page, docs in graphs:
        text = visible_text(outputs[page.out_path][1])
        for node in _nodes(docs):
            types = node.get("@type") or []
            types = types if isinstance(types, list) else [types]
            ident = node.get("@id")
            if ident and types:
                defined.add(ident)
            elif ident:
                referenced.setdefault(ident, page.rel)
            for key in ("price", "minPrice", "lowPrice"):
                if key in node and not shows_amount(text, node[key]):
                    errors.append(f"{page.rel}: cena {node[key]} z danych strukturalnych ({'/'.join(types)}) nie jest widoczna na stronie")
            if "Question" in types and " ".join(node["name"].split()) not in text:
                errors.append(f"{page.rel}: pytanie z danych strukturalnych nie występuje na stronie: {node['name']}")
            if "Service" in types and "availableLanguage" in node:
                errors.append(f"{page.rel}: schema.org nie zna właściwości availableLanguage dla typu Service (użyj availableChannel)")
            if ident and ("Offer" in types or "Course" in types):      # nested nodes count as references to their @id
                short = " (skrót)" if "Course" in types and "offers" not in node else ""      # a page that only sells the course
                variants.setdefault((ident + short, page.lang), {}).setdefault(_comparable(node), page.rel)
    for ident, rel in sorted(referenced.items()):
        if ident not in defined:
            errors.append(f"{rel}: dane strukturalne wskazują @id, którego nie opisuje żadna strona: {ident}")
    for (ident, _), found in sorted(variants.items()):
        if len(found) > 1:
            errors.append(f"dane strukturalne: {ident} ma różną treść na stronach {', '.join(sorted(found.values()))}")


def run(site, outputs, stale=()):
    """outputs: {relative_path: (page_or_None, text)} of generated files; stale: files of removed pages that the
    build is about to delete. Returns (errors, warnings)."""
    errors, warnings = [], []
    scans = {}
    graphs = []
    titles, descs = {}, {}
    amounts_ok = allowed_amounts(site)
    _check_questions(site, errors)
    _check_typed_prices(site, amounts_ok, errors)
    _check_calculations(site, errors)

    for rel, (page, text) in outputs.items():
        if page is None or not rel.endswith(".html") or page.template == "redirect":
            continue
        scan = _Scan()
        scan.feed(text)
        scans[page.url] = scan
        where = page.rel

        h1 = [h for h in scan.headings if h[0] == 1]
        if len(h1) != 1:
            errors.append(f"{where}: strona musi mieć dokładnie jeden <h1> (ma {len(h1)})")
        to_h1 = len(gzip.compress(text.split("</h1>")[0].encode("utf-8"), 6))
        if to_h1 > MAX_TO_H1:
            warnings.append(f"{where}: do końca nagłówka H1 jest {to_h1} B po kompresji (budżet {MAX_TO_H1} B) – strona pokaże się później")
        prev = 0
        for level, label in scan.headings:
            if prev and level > prev + 1:
                warnings.append(f"{where}: przeskok nagłówków h{prev} -> h{level} przy „{label[:50]}”")
            prev = level

        dup = {i for i in scan.ids if scan.ids.count(i) > 1}
        if dup:
            errors.append(f"{where}: zduplikowane id: {', '.join(sorted(dup))}")

        title, desc = page.meta["title"], page.meta["description"]
        if page.indexable:
            if title in titles:
                errors.append(f"{where}: tytuł identyczny jak w {titles[title]}")
            titles[title] = where
            if desc in descs:
                errors.append(f"{where}: opis (description) identyczny jak w {descs[desc]}")
            descs[desc] = where
            if len(title) > TITLE_MAX:
                warnings.append(f"{where}: tytuł ma {len(title)} znaków (zalecane do {TITLE_MAX})")
            if not DESC_MIN <= len(desc) <= DESC_MAX:
                warnings.append(f"{where}: opis ma {len(desc)} znaków (zalecane {DESC_MIN}–{DESC_MAX})")
            if (page.get("updated") or "") > datetime.date.today().isoformat():
                warnings.append(f"{where}: data aktualizacji ({page.get('updated')}) jest w przyszłości")
            if not page.get("updated"):
                errors.append(f"{where}: brak pola 'updated' (data ostatniej zmiany, RRRR-MM-DD)")

        for cls, more in re.findall(r'<(?:p|div|section|span)\b[^>]*?\bclass="([^"]*)"([^>]*)>', text[text.find("<main"):text.find("</main>")]):
            if DROPPED_CLASS_RE.search(cls) and "aria-hidden" not in more:
                warnings.append(f"{where}: klasa „{cls}” – czytniki AI pomijają treść elementów z taką nazwą klasy, nazwij ją inaczej")

        for img in scan.images:
            if "alt" not in img:
                errors.append(f"{where}: obraz bez atrybutu alt: {img.get('src')}")
            if not (img.get("width") and img.get("height")):
                errors.append(f"{where}: obraz bez width/height: {img.get('src')}")

        for raw in scan.jsonld:
            try:
                graphs.append((page, json.loads(raw)))
            except json.JSONDecodeError as exc:
                errors.append(f"{where}: niepoprawny JSON-LD: {exc}")

        for href in scan.blank_targets:
            errors.append(f"{where}: link z target=_blank bez rel=noopener: {href}")

        for control in scan.controls:
            cid = control.get("id")
            if control.get("name") == "_gotcha":
                continue
            if not cid or cid not in scan.labels_for:
                if not control.get("aria-label"):
                    errors.append(f"{where}: pole formularza bez etykiety: {control.get('name') or cid}")

        if "{{" in text:
            errors.append(f"{where}: na stronie zostałby nierozwinięty znacznik „{text[text.index('{{'):][:50]}” – w tym polu znaczniki nie działają (zob. AUTHORING.md)")
        visible = "".join(scan.text)
        allow = set(page.get("allow_amounts") or [])
        for source, text in [("treść", visible)] + [(f"pole {field}", str(page.get(field) or "")) for field in META_TEXT]:
            for match in AMOUNT_RE.finditer(text):
                raw = match.group(1) or match.group(2)
                value = int(re.sub(r"[^\d]", "", raw))
                if value >= 100 and value not in amounts_ok and value not in allow:
                    ctx = text[max(0, match.start() - 40):match.end() + 20].replace("\n", " ")
                    errors.append(f"{where}: kwota {raw} PLN nie występuje w danych cennika (_src/data) — {source}: „…{ctx}…”")

        plain = visible.replace("\u00a0", " ")
        for marker in DRAFT_MARKERS:
            if marker in plain:
                warnings.append(f"{where}: treść robocza – znacznik „{marker}” (strona nie jest gotowa do publikacji)")
        if VAT_RE.search(strip_tags(visible)) and page.template != "legal":
            errors.append(f"{where}: treść zawiera stawkę VAT – strona jej nie podaje (zob. CLAUDE.md)")
        for source in (plain, title, desc):
            claim = PROOF_NEEDED_RE.search(source.replace("\u00a0", " "))
            if claim:
                errors.append(f"{where}: „{claim.group(0)}” – takie stwierdzenie wymaga dowodu (PROOF_NEEDED_RE w checks.py)")
        if page.get("noindex") and page.template not in ("legal", "notfound"):
            warnings.append(f"{where}: pole noindex ukrywa tę stronę przed wyszukiwarkami – usuń je, jeśli strona jest gotowa")

    # --- key pages must stay in search engines --------------------------------
    indexed = {p.url for p in site.pages if p.indexable}
    for url in MUST_INDEX:
        if url not in indexed:
            errors.append(f"{url}: ta strona musi istnieć i być widoczna dla wyszukiwarek, a ma noindex albo jej brakuje "
                          "(sprawdź znaczniki robocze i pole noindex w źródle; przy zmianie adresu dodaj stronę przekierowującą i popraw MUST_INDEX)")

    # --- links and anchors ---------------------------------------------------
    generated = {("/" + rel).replace("/index.html", "/"): rel for rel in outputs}
    generated.update({"/" + rel: rel for rel in outputs})
    for page in site.pages:
        if page.template not in TEMPLATES:
            errors.append(f"{page.rel}: nieznany szablon „{page.template}” (dozwolone: {', '.join(sorted(TEMPLATES))})")
    images = set(glob.glob(os.path.join(ROOT, "assets", "img", "*.*")))
    for url, scan in scans.items():
        page = next(p for p in site.pages if p.url == url)
        for ref in sorted(set(scan.files)):
            path = ref.split("?")[0]
            if re.match(r"(https?:)?//", ref):
                errors.append(f"{page.rel}: plik wczytywany z obcego serwera: {ref} (skopiuj go do assets/)")
            elif path.startswith("/") and path not in generated:
                local = os.path.join(ROOT, path.lstrip("/"))
                if not os.path.isfile(local):
                    errors.append(f"{page.rel}: plik nie istnieje: {ref}")
                elif IMAGE_RE.search(path):
                    images.add(local)
    inbound = {url: 0 for url in scans}
    foreign = {}
    unfinished = {}
    for url, scan in scans.items():
        page = next(p for p in site.pages if p.url == url)
        for href in scan.links:
            if href.startswith(("mailto:", "tel:")):
                continue
            if href.startswith(("http://", "https://")):
                if href.startswith(site.base):
                    warnings.append(f"{page.rel}: link wewnętrzny zapisany jako bezwzględny: {href}")
                continue
            path, _, frag = href.partition("#")
            path = path.split("?")[0]
            if path == "":
                target_url = url
            elif path.startswith("/"):
                target_url = path
            else:
                errors.append(f"{page.rel}: link względny (użyj ścieżki od '/'): {href}")
                continue
            if target_url in scans:
                if target_url != url:
                    inbound[target_url] += 1
                other = next(p for p in site.pages if p.url == target_url)
                # (the language switch links to the same page or to the other language's home page: not reported)
                if (other.lang != page.lang and page.template != "redirect" and other.key not in (page.key, "home")
                        and _link_without_note(outputs[page.out_path][1], target_url, LANG_NOTE[page.lang])):
                    foreign.setdefault(page.rel, set()).add(target_url)
                if frag and frag not in scans[target_url].ids:
                    errors.append(f"{page.rel}: kotwica #{frag} nie istnieje na stronie {target_url}")
                if other.unpublished and not page.unpublished:
                    unfinished.setdefault(page.rel, set()).add(target_url)
            elif target_url in generated:
                if target_url.endswith("/index.html"):
                    errors.append(f"{page.rel}: link do pliku index.html (duplikat adresu katalogu): {href}")
            else:
                if target_url.lstrip("/") in stale or target_url.strip("/") + "/index.html" in stale:
                    errors.append(f"{page.rel}: link do strony, którą to budowanie usuwa: {href}")
                    continue
                target_fs = os.path.join(ROOT, target_url.lstrip("/"))
                if os.path.isfile(target_fs):
                    continue
                if os.path.isdir(target_fs) and os.path.isfile(os.path.join(target_fs, "index.html")):
                    if not target_url.endswith("/"):
                        errors.append(f"{page.rel}: link bez końcowego ukośnika (GitHub Pages odpowie przekierowaniem 301): {href}")
                    continue
                errors.append(f"{page.rel}: martwy link wewnętrzny: {href}")
    # --- JSON-LD: every address that points into this site must exist, anchor included ----------
    for page, doc in graphs:
        targets = {node[key] for node in _nodes(doc) for key in ("url", "serviceUrl", "item") if isinstance(node.get(key), str)}
        for target in sorted(targets):
            if not target.startswith(site.base + "/"):
                continue
            path, _, frag = target[len(site.base):].partition("#")
            if path in scans:
                if frag and frag not in scans[path].ids:
                    errors.append(f"{page.rel}: dane strukturalne wskazują kotwicę #{frag}, której nie ma na stronie {path}")
            elif path not in generated and not os.path.exists(os.path.join(ROOT, path.lstrip("/"))):
                errors.append(f"{page.rel}: dane strukturalne wskazują nieistniejący adres {target}")
    _check_structured_data(site, outputs, graphs, errors)

    # --- share cards (og:image) ------------------------------------------------
    for page in site.pages:
        if not page.indexable:
            continue
        image = page.meta["og_image"]
        name = image.rsplit("/", 1)[-1]
        headline = page.get("og_title") or page.get("h1") or re.sub(r"\s*\|\s*DialogAI\s*$", "", page.meta["title"])      # the same rule as in make-og.js
        if image_size(os.path.join(ROOT, image.lstrip("/"))) != (1200, 630):
            warnings.append(f"{page.rel}: obrazek udostępniania {image} powinien mieć 1200 × 630 px")
        elif name == f"{page.key}-{page.lang}.jpg" and site.og_cards.get(name) != headline:
            warnings.append(f"{page.rel}: plansza {name} pokazuje „{site.og_cards.get(name)}”, a nagłówek strony to „{headline}” "
                            f"(uruchom: node _src/tools/make-og.js {page.key})")

    for url, count in inbound.items():
        page = next(p for p in site.pages if p.url == url)
        if count == 0 and page.indexable and page.key != "home":
            warnings.append(f"{page.rel}: żadna inna strona nie linkuje do {url}")

    for rel, targets in sorted(foreign.items()):
        warnings.append(f"{rel}: linki do stron w innym języku ({', '.join(sorted(targets))}) – dodaj wersję językową "
                        f"albo dopisek zaraz po linku: „{LANG_NOTE['en']}” / „{LANG_NOTE['pl']}”")

    for rel, targets in sorted(unfinished.items()):
        warnings.append(f"{rel}: link do niegotowej strony ({', '.join(sorted(targets))}) – ta strona ma noindex i nie ma jej w menu; "
                        "usuń link albo dokończ stronę")

    # --- llms-full.txt: plain text for AI assistants must be clean -------------------------
    full = (outputs.get("llms-full.txt") or (None, ""))[1]
    for marker in MODEL_DRAFT_MARKERS:
        if marker in full:
            errors.append(f"llms-full.txt: zawiera treść roboczą („{marker}”)")
    glued = re.findall(r"^- \d[\d/–.,]*[a-ząćęłńóśźż]\w*", full, flags=re.M)
    if glued:
        warnings.append(f"llms-full.txt: liczba sklejona z opisem (np. „{glued[0]}”) – popraw znaczniki w źródle strony")
    buttons = re.findall(r"^\[[^\]\n]{2,60}\]$", full, flags=re.M)
    if buttons:
        warnings.append(f"llms-full.txt: tekst przycisku zamiast treści (np. „{buttons[0]}”)")

    # --- files that would be published next to the generated pages ------------
    if os.path.exists(os.path.join(ROOT, ".nojekyll")):
        errors.append(".nojekyll: usuń ten plik – wyłącza Jekylla i publikuje katalog _src/ (źródła stron jako zduplikowane podstrony)")
    if sum(os.path.getsize(f) for f in glob.glob(os.path.join(ROOT, "assets", "fonts", "*.woff2"))) > MAX_FONTS:
        errors.append(f"assets/fonts: pliki czcionek ważą razem ponad {MAX_FONTS // 1000} kB")
    for path in sorted(images):
        if os.path.getsize(path) > MAX_IMAGE:
            errors.append(f"{os.path.relpath(path, ROOT)}: obrazek waży ponad {MAX_IMAGE // 1000} kB – zmniejsz go")
    for folder, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if not d.startswith(("_", ".")) and d not in ("node_modules", "vendor")]
        for name in names:
            rel = os.path.relpath(os.path.join(folder, name), ROOT).replace(os.sep, "/")
            if re.fullmatch(r"(google|yandex_)[0-9a-z]{8,}\.html", rel):   # plik weryfikacyjny Search Console / Yandex Webmaster
                continue
            if name.endswith((".html", ".htm")) and rel not in outputs and rel not in stale and rel not in UNMANAGED_HTML_OK:
                errors.append(f"{rel}: plik HTML spoza generatora – zostanie opublikowany bez adresu kanonicznego i może trafić do indeksu (usuń go albo zastąp stroną w _src/pages)")
            elif name.endswith((".md", ".markdown")) and rel not in ("README.md", "CLAUDE.md"):
                warnings.append(f"{rel}: Jekyll zamieni ten plik Markdown na publiczną stronę HTML – przenieś go do _src/ albo dopisz do exclude w _config.yml")

    # --- language pairs -------------------------------------------------------
    for page in site.pages:
        if page.template == "hub" and not site.children(page.key, page.lang):
            warnings.append(f"{page.rel}: strona zbiorcza nie ma jeszcze żadnych stron podrzędnych (nie publikuj pustej)")
        if page.template == "redirect":
            continue
        if page.lang != site.cfg["default_language"] and site.page(page.key, site.cfg["default_language"]) is None:
            warnings.append(f"{page.rel}: brak polskiego odpowiednika strony o kluczu '{page.key}'")
    return errors, warnings
