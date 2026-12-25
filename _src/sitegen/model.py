"""Site model: data files + page sources."""
import datetime
import glob
import json
import os
import re

from .util import SRC, read, read_json

META_RE = re.compile(r"\A\s*<!--meta\s*(\{.*?\})\s*-->\s*", re.S)

REQUIRED = ("key", "lang", "url", "title", "description")
DATES = ("updated", "published", "reviewed_on")

# A page whose source still contains one of these markers is unfinished: it is built (so it can be previewed)
# but gets "noindex" and is left out of the menu, footer, cards, sitemap and llms files.
DRAFT_MARKERS = ("[W PRZYGOTOWANIU]", "[DO POTWIERDZENIA]")


class BuildError(Exception):
    pass


def _is_date(value):
    try:
        return datetime.date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


class Page:
    def __init__(self, path):
        self.path = path
        self.rel = os.path.relpath(path, SRC)
        raw = read(path)
        m = META_RE.match(raw)
        if not m:
            raise BuildError(f"{self.rel}: brak nagłówka <!--meta {{...}} -->")
        try:
            self.meta = json.loads(m.group(1))
        except json.JSONDecodeError as exc:
            raise BuildError(f"{self.rel}: błąd JSON w nagłówku meta: {exc}") from exc
        for field in REQUIRED:
            if not self.meta.get(field):
                raise BuildError(f"{self.rel}: brak pola '{field}' w nagłówku meta")
        for field in DATES:
            value = self.meta.get(field)
            if value and not _is_date(value):
                raise BuildError(f"{self.rel}: pole '{field}' ma wartość „{value}”, a data musi mieć postać RRRR-MM-DD, np. 2026-12-24")
        for number, qa in enumerate(self.meta.get("faq") or [], 1):
            if not (isinstance(qa, dict) and qa.get("q") and qa.get("a")):
                raise BuildError(f"{self.rel}: pytanie FAQ nr {number} nie ma treści pytania (q) albo odpowiedzi (a)")
        self.source_meta = json.loads(m.group(1))      # as typed by the author, before the {{price:…}} tags are expanded
        self.body_src = raw[m.end():]
        self.key = self.meta["key"]
        self.lang = self.meta["lang"]
        self.url = self.meta["url"]
        self.template = self.meta.get("template", "page")
        if not self.url.startswith("/"):
            raise BuildError(f"{self.rel}: url musi zaczynać się od '/'")
        plain = self.body_src.replace("&nbsp;", " ").replace("\u00a0", " ")
        self.is_draft = any(marker in plain for marker in DRAFT_MARKERS)
        self.empty_hub = False          # set by Site: a hub page with no finished child page

    def get(self, name, default=None):
        return self.meta.get(name, default)

    @property
    def out_path(self):
        """Path of the generated file relative to the site root."""
        if self.url.endswith("/"):
            return (self.url.lstrip("/") + "index.html")
        return self.url.lstrip("/")

    @property
    def unpublished(self):
        """Unfinished page: reachable by its address, but not indexable and not listed anywhere."""
        return self.is_draft or self.empty_hub

    @property
    def indexable(self):
        return (not self.meta.get("noindex", False) and self.template not in ("notfound", "redirect")
                and not self.unpublished)

    @property
    def nav_label(self):
        return self.meta.get("nav_label") or self.meta.get("h1") or self.meta["title"]


class Site:
    def __init__(self):
        d = os.path.join(SRC, "data")
        self.cfg = read_json(os.path.join(d, "site.json"))
        self.pricing = read_json(os.path.join(d, "pricing.json"))
        self.offer = read_json(os.path.join(d, "offer.json"))
        self.i18n = read_json(os.path.join(d, "i18n.json"))
        self.nav = read_json(os.path.join(d, "nav.json"))
        self.programs = read_json(os.path.join(d, "programs.json"))["items"]     # {training id: what the training contains}
        self.og_cards = read_json(os.path.join(d, "og_cards.json"))   # {file name: headline on the share card}
        expires = self.cfg["security_txt"]["expires"]
        if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", expires) or not _is_date(expires[:10]):
            raise BuildError(f"data/site.json: security_txt.expires ma wartość „{expires}”, a musi mieć postać 2027-12-01T00:00:00Z")
        self.llms = read_json(os.path.join(d, "llms.json"))           # facts for llms.txt, with the same shortcodes as the pages
        for lang in ("pl", "en"):
            facts = (self.llms.get("facts") or {}).get(lang)
            if not facts or not all(isinstance(fact, str) and fact.strip() for fact in facts):
                raise BuildError(f"data/llms.json: facts.{lang} musi być niepustą listą zdań")
        self._derive_prices()
        self.base = self.cfg["base_url"].rstrip("/")
        self.pages = []
        self.by_key = {}
        for path in sorted(glob.glob(os.path.join(SRC, "pages", "**", "*.html"), recursive=True)):
            page = Page(path)
            ident = (page.key, page.lang)
            if ident in self.by_key:
                raise BuildError(f"{page.rel}: zduplikowany klucz {ident} (także w {self.by_key[ident].rel})")
            self.by_key[ident] = page
            self.pages.append(page)
        urls = {}
        for page in self.pages:
            if page.url in urls:
                raise BuildError(f"{page.rel}: zduplikowany url {page.url} (także w {urls[page.url].rel})")
            urls[page.url] = page
        for page in self.pages:
            if page.template == "hub" and not self.children(page.key, page.lang):
                page.empty_hub = True

    def _derive_prices(self):
        """Prices live in pricing.json only. The "from" price of a service line is its cheapest set-up fee (or training);
        a ready-made solution of offer.json is a package of the price list with the same id."""
        categories = self.pricing["categories"]
        plans = {plan["id"]: plan for group in categories.values() for plan in group["plans"]}
        self._need_numbers("pricing.json", plans.values(), ("monthly", "setup", "included"), optional=True)
        self._need_numbers("pricing.json", self.pricing["trainings"]["items"], ("price", "price_online"))
        self._need_numbers("pricing.json", self.pricing["extras"]["items"], ("price",), fractions=True)
        self._need_specs()
        self._need_groups()
        self._need_programs()
        lowest = {key: min(p["setup"] for p in group["plans"] if p.get("setup")) for key, group in categories.items()}
        lowest["trainings"] = min(tr["price"] for tr in self.pricing["trainings"]["items"])
        for item in self.offer["services"]:
            if item.get("category") not in lowest:
                raise BuildError(f"data/offer.json: usługa „{item['id']}” ma kategorię „{item.get('category')}”, a może mieć: {', '.join(lowest)}")
            item["from_price"] = lowest[item["category"]]
            if item["category"] == "trainings":
                item["from_online"] = min(tr["price_online"] for tr in self.pricing["trainings"]["items"])
            else:
                item["from_plan"] = min((p for p in categories[item["category"]]["plans"] if p.get("monthly")), key=lambda p: p["monthly"])
        for plan in plans.values():
            if plan.get("setup") and plan.get("monthly"):        # the first year: the set-up fee and twelve monthly fees
                plan["first_year"] = plan["setup"] + 12 * plan["monthly"]
                plan["first_year_from"] = bool(plan.get("setup_from") or plan.get("monthly_from"))
        for item in self.offer["products"]:
            if item["id"] not in plans:
                raise BuildError(f"data/offer.json: rozwiązanie „{item['id']}” musi mieć to samo id co jego pakiet w data/pricing.json")
            item["plan"] = plans[item["id"]]

    def _need_specs(self):
        """Every package answers every row of the comparison table in every language; a monthly allowance needs the price above it."""
        for name, group in self.pricing["categories"].items():
            for plan in group["plans"]:
                units = plan.get("unit") or group["unit"]
                if not all(units.get(code, {}).get(form) for code in self.cfg["languages"] for form in ("many", "next", "per", "one")):
                    raise BuildError(f"data/pricing.json: „{plan['id']}”: jednostka limitu ('unit') musi mieć formy many, next, per i one w każdym języku")
                for row in group["compare"]:
                    texts = plan.get("specs", {}).get(row["key"]) or {}
                    if not all(texts.get(code) for code in self.cfg["languages"]):
                        raise BuildError(f"data/pricing.json: „{plan['id']}”: brak wartości „{row['key']}” w polu 'specs' "
                                         f"(wiersz tabeli porównawczej w grupie „{name}”)")
                if plan.get("usage") and not (plan.get("included") and plan.get("setup") and plan.get("monthly")):
                    raise BuildError(f"data/pricing.json: „{plan['id']}”: tabela rachunku ('usage') wymaga wdrożenia, abonamentu i limitu")
                if plan.get("usage_extra") and plan["usage_extra"] not in {x["id"] for x in self.pricing["extras"]["items"]}:
                    raise BuildError(f"data/pricing.json: „{plan['id']}”: nieznana usługa dodatkowa „{plan['usage_extra']}” w polu 'usage_extra'")
                if plan.get("included") and not isinstance(plan.get("overage"), (int, float)):
                    raise BuildError(f"data/pricing.json: „{plan['id']}”: jest limit miesięczny ('included'), a brakuje ceny powyżej limitu ('overage')")

    def _need_groups(self):
        """A group of ready-made solutions says which service line each of them belongs to; every extra service belongs to a table."""
        lines = {item["category"] for item in self.offer["services"]}
        for name, group in self.pricing["categories"].items():
            for plan in group["plans"]:
                if name not in lines and plan.get("service") not in lines:
                    raise BuildError(f"data/pricing.json: „{plan['id']}”: grupa „{name}” nie jest linią usług, więc pakiet potrzebuje pola 'service': "
                                     + ", ".join(sorted(lines)))
        for item in self.pricing["extras"]["items"]:
            if item.get("group") not in self.pricing["extras"]["groups"]:
                raise BuildError(f"data/pricing.json: „{item['id']}”: pole 'group' musi wskazywać jedną z tabel: {', '.join(self.pricing['extras']['groups'])}")

    def service_line(self, category, plan):
        """The service line a package belongs to: its own group or, for a ready-made solution, the line named in "service"."""
        return plan.get("service") or category

    def _need_programs(self):
        """Every training has its programme in programs.json: outcomes in every language and an agenda that adds up to its hours."""
        for tr in self.pricing["trainings"]["items"]:
            program = self.programs.get(tr["id"])
            if not program or not all(program["outcomes"].get(code) for code in self.cfg["languages"]):
                raise BuildError(f"data/programs.json: brak programu szkolenia „{tr['id']}” albo jego efektów ('outcomes') w jednym z języków")
            minutes = sum(block["min"] for block in program["agenda"])
            if minutes != tr["hours"] * 60:
                raise BuildError(f"data/programs.json: „{tr['id']}”: bloki programu mają razem {minutes} min, a szkolenie trwa {tr['hours']} h")

    def training(self, name):
        return next((tr for tr in self.pricing["trainings"]["items"] if tr["id"] == name), None)

    def training_page(self, tr, lang):
        """The page of one training, when it exists in this language and is finished."""
        page = self.page("training-" + tr["id"], lang)
        return None if page is None or page.unpublished else page

    @staticmethod
    def _need_numbers(source, items, fields, optional=False, fractions=False):
        for item in items:
            for field in fields:
                value = item.get(field)
                if not (type(value) is int or (optional and value is None) or (fractions and type(value) is float)):
                    raise BuildError(f"data/{source}: „{item['id']}”: pole '{field}' ma wartość {json.dumps(value, ensure_ascii=False)}, "
                                     "a musi być liczbą bez cudzysłowu i spacji, np. 15000")

    # --- lookups -----------------------------------------------------------
    def t(self, key, lang):
        try:
            return self.i18n[key][lang]
        except KeyError as exc:
            raise BuildError(f"Brak tekstu i18n: {key}/{lang}") from exc

    def amount(self, ref):
        """(price, is it a "from" price); None when there is no such price. References: plan.<id>.setup|monthly|first_year|overage,
        training.<id>[.online], extra.<id>, service.<id>."""
        kind, name, field = (ref.split(".") + ["", ""])[:3]
        if kind == "plan":
            items = [plan for group in self.pricing["categories"].values() for plan in group["plans"]]
        elif kind == "training":
            items, field = self.pricing["trainings"]["items"], {"": "price", "online": "price_online"}.get(field)
        elif kind == "extra":
            items, field = self.pricing["extras"]["items"], "price"
        elif kind == "service":
            items, field = self.offer["services"], "from_price"
        else:
            return None
        item = next((i for i in items if i["id"] == name), {})
        if type(item.get(field)) not in (int, float):
            return None
        return item[field], bool(item.get(field + "_from", kind == "service"))

    def spec(self, ref, lang):
        """One cell of the comparison table: dialogbot-start.channels; None when there is no such value."""
        name, _, key = ref.partition(".")
        plan = next((p for group in self.pricing["categories"].values() for p in group["plans"] if p["id"] == name), {})
        return plan.get("specs", {}).get(key, {}).get(lang)

    def listed(self, key, lang):
        """Page to show in a menu, footer or card list: None when it is unfinished or missing in this language."""
        if not any((key, code) in self.by_key for code in self.cfg["languages"]):
            raise BuildError(f"nie ma strony o kluczu „{key}” – popraw pole 'related', znacznik {{{{links:…}}}}, data/nav.json albo data/offer.json")
        page = self.by_key.get((key, lang))
        return None if page is None or page.unpublished else page

    def page(self, key, lang, required=False):
        page = self.by_key.get((key, lang))
        if page is None and required:
            raise BuildError(f"Brak strony o kluczu '{key}' w języku '{lang}'")
        return page

    def url(self, key, lang, fallback=True):
        """Root-relative URL of a page; falls back to the default language when missing."""
        page = self.page(key, lang)
        if page is None and fallback:
            page = self.page(key, self.cfg["default_language"])
        if page is None:
            raise BuildError(f"Brak strony o kluczu '{key}' (język '{lang}')")
        return page.url

    def abs(self, url):
        return url if url.startswith("http") else self.base + url

    def alternates(self, page):
        """[(lang, page)] of all language versions of a page (including itself), default language first."""
        out = []
        for lang in self.cfg["languages"]:
            alt = self.page(page.key, lang)
            if alt is not None and alt.indexable:
                out.append((lang, alt))
        return out

    def children(self, parent_key, lang):
        pages = [p for p in self.pages if p.lang == lang and p.get("parent") == parent_key and not p.is_draft]
        return sorted(pages, key=lambda p: (p.get("order", 100), p.get("published", ""), p.url))
