"""Build-time quality gates. Errors stop the build; warnings are printed."""
import datetime
import json
import os
import re
from html.parser import HTMLParser

from .model import DRAFT_MARKERS as MODEL_DRAFT_MARKERS
from .util import ROOT, strip_tags

TITLE_MAX = 65
DESC_MIN, DESC_MAX = 70, 165
AMOUNT_RE = re.compile(r"(?:(\d{1,3}(?:[ \u00a0.,]\d{3})+|\d{3,})[ \u00a0]?(?:PLN|zł)\b)|(?:PLN[ \u00a0](\d{1,3}(?:[ \u00a0.,]\d{3})+|\d{3,}))")
DRAFT_MARKERS = MODEL_DRAFT_MARKERS + ("TODO", "Lorem ipsum")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _Scan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.links = []
        self.headings = []
        self.images = []
        self.jsonld = []
        self.blank_targets = []
        self._in_ld = False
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
        if tag == "script":
            if a.get("type") == "application/ld+json":
                self._in_ld = True
                self._buf = []
            self._skip += 1
        if tag in ("style", "svg"):
            self._skip += 1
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
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._heading:
            self.headings.append((self._heading[0], " ".join("".join(self._heading[1]).split())))
            self._heading = None

    def handle_data(self, data):
        if self._in_ld:
            self._buf.append(data)
            return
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


def allowed_amounts(site):
    amounts = set()
    for cat in site.pricing["categories"].values():
        for plan in cat["plans"]:
            for field in ("monthly", "setup"):
                if plan.get(field):
                    amounts.add(int(plan[field]))
    for tr in site.pricing["trainings"]["items"]:
        amounts.add(int(tr["price"]))
    for group in ("services", "products"):
        for item in site.offer[group]:
            amounts.add(int(item["from_price"]))
    return amounts


def run(site, outputs):
    """outputs: {relative_path: (page_or_None, text)} of generated files. Returns (errors, warnings)."""
    errors, warnings = [], []
    scans = {}
    titles, descs = {}, {}
    amounts_ok = allowed_amounts(site)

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
            if not page.get("updated"):
                errors.append(f"{where}: brak pola 'updated' (data ostatniej zmiany, RRRR-MM-DD)")

        for img in scan.images:
            if "alt" not in img:
                errors.append(f"{where}: obraz bez atrybutu alt: {img.get('src')}")
            if not (img.get("width") and img.get("height")):
                errors.append(f"{where}: obraz bez width/height: {img.get('src')}")

        for raw in scan.jsonld:
            try:
                json.loads(raw)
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

        visible = "".join(scan.text)
        allow = set(page.get("allow_amounts") or [])
        for match in AMOUNT_RE.finditer(visible):
            raw = match.group(1) or match.group(2)
            value = int(re.sub(r"[^\d]", "", raw))
            if value < 100:
                continue
            if value not in amounts_ok and value not in allow:
                ctx = visible[max(0, match.start() - 40):match.end() + 20].replace("\n", " ")
                errors.append(f"{where}: kwota {raw} PLN nie występuje w danych cennika (_src/data) — kontekst: „…{ctx}…”")

        plain = visible.replace("\u00a0", " ")
        for marker in DRAFT_MARKERS:
            if marker in plain:
                warnings.append(f"{where}: treść robocza – znacznik „{marker}” (strona nie jest gotowa do publikacji)")
        if re.search(r"\bVAT\s*23\s*%", strip_tags(visible)) and page.template != "legal":
            errors.append(f"{where}: treść zawiera stawkę VAT — właściciel usunął tę informację ze strony")

    # --- links and anchors ---------------------------------------------------
    generated = {("/" + rel).replace("/index.html", "/"): rel for rel in outputs}
    generated.update({"/" + rel: rel for rel in outputs})
    inbound = {url: 0 for url in scans}
    foreign = {}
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
            elif target_url in generated or os.path.exists(os.path.join(ROOT, target_url.lstrip("/"))):
                continue
            else:
                errors.append(f"{page.rel}: martwy link wewnętrzny: {href}")
    # --- JSON-LD: every "url" that points into this site must exist, anchor included ----------
    def ld_urls(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "url" and isinstance(value, str):
                    yield value
                else:
                    yield from ld_urls(value)
        elif isinstance(node, list):
            for item in node:
                yield from ld_urls(item)

    for url, scan in scans.items():
        page = next(p for p in site.pages if p.url == url)
        for raw in scan.jsonld:
            try:
                doc = json.loads(raw)
            except json.JSONDecodeError:
                continue
            for target in sorted(set(ld_urls(doc))):
                if not target.startswith(site.base + "/"):
                    continue
                path, _, frag = target[len(site.base):].partition("#")
                if path in scans:
                    if frag and frag not in scans[path].ids:
                        errors.append(f"{page.rel}: dane strukturalne wskazują kotwicę #{frag}, której nie ma na stronie {path}")
                elif path not in generated and not os.path.exists(os.path.join(ROOT, path.lstrip("/"))):
                    errors.append(f"{page.rel}: dane strukturalne wskazują nieistniejący adres {target}")

    for url, count in inbound.items():
        page = next(p for p in site.pages if p.url == url)
        if count == 0 and page.indexable and page.key != "home":
            warnings.append(f"{page.rel}: żadna inna strona nie linkuje do {url}")

    for rel, targets in sorted(foreign.items()):
        warnings.append(f"{rel}: linki do stron w innym języku ({', '.join(sorted(targets))}) – dodaj wersję językową "
                        f"albo dopisek zaraz po linku: „{LANG_NOTE['en']}” / „{LANG_NOTE['pl']}”")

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

    # --- security.txt expiry -------------------------------------------------------
    expires = (site.cfg.get("security_txt") or {}).get("expires", "")
    try:
        left = (datetime.date.fromisoformat(expires[:10]) - datetime.date.today()).days
        if left < 60:
            warnings.append(f"data/site.json: security_txt.expires ({expires[:10]}) mija za {left} dni – przesuń datę o rok")
    except ValueError:
        errors.append("data/site.json: security_txt.expires musi mieć postać RRRR-MM-DDTHH:MM:SSZ")

    # --- language pairs -------------------------------------------------------
    for page in site.pages:
        if page.template == "hub" and not site.children(page.key, page.lang):
            warnings.append(f"{page.rel}: strona zbiorcza nie ma jeszcze żadnych stron podrzędnych (nie publikuj pustej)")
        if page.template == "redirect":
            continue
        if page.lang != site.cfg["default_language"] and site.page(page.key, site.cfg["default_language"]) is None:
            warnings.append(f"{page.rel}: brak polskiego odpowiednika strony o kluczu '{page.key}'")
    return errors, warnings
