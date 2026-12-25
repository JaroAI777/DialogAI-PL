"""schema.org JSON-LD (@graph) generated from the same data as the visible page content.

Rules this module keeps:
* one real thing = one @id on every page (of one language) that mentions it: organisation and website live on the home
  page, each service on its service page, every plan on the price list, every training on the training page;
* prices, trainings and questions are written only for what the page really shows (class Shown);
* only facts from _src/data: no ratings, awards or people; the phone number only with flags.show_phone.
"""
import os
import re

from .components import breadcrumb_trail
from .util import ROOT, image_size, shows_amount, strip_tags, unit_of, visible_text

LOGO_PATH = "/assets/img/logo-dialogai-600.png"

LANG_TAG = {"pl": "pl-PL", "en": "en"}

# Service line -> key of its page. The order here is the order in the markup.
SERVICE_PAGE = {"chatbots": "service-chatbots", "voicebots": "service-voicebots",
                "automation": "service-automation", "trainings": "service-training"}

KNOWS_ABOUT = {
    "pl": ["chatboty AI", "voiceboty AI", "automatyzacja procesów biznesowych z AI", "szkolenia AI dla firm",
           "duże modele językowe (LLM)", "RAG (Retrieval-Augmented Generation)", "przetwarzanie dokumentów (OCR)",
           "obsługa klienta", "n8n", "Make", "integracje API"],
    "en": ["AI chatbots", "AI voicebots", "AI business process automation", "AI training for companies",
           "large language models (LLM)", "retrieval-augmented generation (RAG)", "intelligent document processing (OCR)",
           "customer service automation", "n8n", "Make", "API integration"],
}
# Tells the company apart from other organisations with a similar name.
DISAMBIGUATION = {
    "pl": "Polska spółka {legal} z siedzibą w miejscowości {city} pod Krakowem, wpisana do KRS pod numerem {krs}; "
          "działa pod marką {brand} w serwisie {host}.",
    "en": "Polish company {legal}, registered in {city} near Kraków under KRS number {krs}; it trades as {brand} at {host}.",
}
COUNTRY = {"pl": {"@type": "Country", "name": "Polska"}, "en": {"@type": "Country", "name": "Poland"}}
AUDIENCE = {"pl": "Firmy (B2B)", "en": "Companies (B2B)"}
CATALOG_NAME = {"pl": "Oferta i cennik DialogAI", "en": "DialogAI services and pricing"}
COURSE_LIST_NAME = {"pl": "Szkolenia AI dla firm", "en": "AI training for companies"}
CONTACT_CHANNEL = {"pl": "Bezpłatna konsultacja – formularz kontaktowy", "en": "Free consultation – contact form"}


class Ids:
    """Every @id used on the site, as seen from pages of one language."""

    def __init__(self, site, lang):
        self.site, self.lang = site, lang
        self.org = site.base + "/#organization"
        self.website = site.base + "/#website"
        self.logo = site.base + "/#logo"
        self.pricing = self.page("pricing")
        self.catalog = self.pricing + "#offer-catalog"
        self.trainings = self._training_home()

    def page(self, key):
        return self.site.abs(self.site.url(key, self.lang))   # page of the default language while there is no translation

    def _training_home(self):
        """The training page of this language when it lists every training, otherwise the price list."""
        page = self.site.listed(SERVICE_PAGE["trainings"], self.lang)
        if page and re.search(r"\{\{(training_cards|programs)\}\}", page.body_src):
            return self.site.abs(page.url)
        return self.pricing

    def training(self, tr):
        """(address of the training, its @id): its own page when there is one, otherwise its place on the training page."""
        page = self.site.training_page(tr, self.lang)
        if page:
            return self.site.abs(page.url), self.site.abs(page.url) + "#course"
        return f"{self.trainings}#{tr['id']}", f"{self.trainings}#{tr['id']}"

    def service(self, category, plan=None):
        """@id of the service that an offer sells: the page of a ready-made solution when it has one, otherwise its service line."""
        if category not in SERVICE_PAGE:
            product = next((p for p in self.site.offer["products"] if p["id"] == plan["id"]), None)
            ref = product["link"].get(self.lang, "") if product else ""
            if ref and "#" not in ref and self.site.listed(ref, self.lang):
                return self.page(ref) + "#service"
            category = self.site.service_line(category, plan)
        return self.page(SERVICE_PAGE[category]) + "#service"


class Shown:
    """What the rendered page really shows to a visitor."""

    def __init__(self, page_html):
        self.cards = set(re.findall(r'<article class="pricing-card[^"]*" id="([^"]+)"', page_html))
        self.text = visible_text(page_html)
        self.blocks = [visible_text(part) for part in re.split(r"</?(?:p|li|tr|dt|dd|h[1-6]|div|section|article)\b[^>]*>", page_html)]

    def plan(self, plan, lang):
        """The card of the plan, or its name and all of its prices in one paragraph, list item or table row."""
        prices = [plan[k] for k in ("monthly", "setup") if plan.get(k)]
        return self.card(plan) or (bool(prices) and any(
            plan["name"][lang] in block and all(shows_amount(block, p) for p in prices) for block in self.blocks))

    def card(self, plan):
        return plan["id"] in self.cards

    def training(self, tr, lang):
        return tr["title"][lang] in self.text and all(shows_amount(self.text, tr[k]) for k in ("price", "price_online"))


# --------------------------------------------------------------------------- company and website
def organization(site, lang, full):
    ids = Ids(site, lang)
    c = site.cfg
    width, height = image_size(os.path.join(ROOT, LOGO_PATH.lstrip("/")))
    node = {
        "@type": "Organization",
        "@id": ids.org,
        "name": c["brand"],
        "legalName": c["legal_name"],
        "url": site.base + "/",
        "logo": {"@type": "ImageObject", "@id": ids.logo, "url": site.base + LOGO_PATH,
                 "contentUrl": site.base + LOGO_PATH, "width": width, "height": height, "caption": c["brand"]},
        "image": {"@id": ids.logo},
    }
    if not full:
        return node
    a = c["address"]
    node.update({
        "alternateName": c["legal_name_short"],
        "description": c["description"][lang],
        "disambiguatingDescription": DISAMBIGUATION[lang].format(
            legal=c["legal_name_prose"], city=a["city"], krs=c["krs"], brand=c["brand"], host=c["hosts"][0]),
        "email": c["email"],
        "address": {"@type": "PostalAddress", "streetAddress": a["street"], "postalCode": a["postal_code"],
                    "addressLocality": a["city"], "addressRegion": a["region"], "addressCountry": a["country_code"]},
        "taxID": c["nip"],
        "identifier": [{"@type": "PropertyValue", "propertyID": name, "name": name, "value": c[name.lower()]}
                       for name in ("NIP", "REGON", "KRS")],
        "foundingDate": c["registered_on"],
        "areaServed": COUNTRY[lang],
        "knowsAbout": KNOWS_ABOUT[lang],
        "knowsLanguage": list(c["languages"]),
        "contactPoint": [{"@type": "ContactPoint", "contactType": "sales", "email": c["email"], "url": ids.page("contact"),
                          "availableLanguage": list(c["languages"]), "areaServed": a["country_code"]}],
    })
    if c["flags"].get("show_phone"):
        tel = c["phone"].replace(" ", "")
        node["telephone"] = tel
        node["contactPoint"][0]["telephone"] = tel
    if c.get("same_as"):
        node["sameAs"] = c["same_as"]
    return node


def website(site, lang, full):
    ids = Ids(site, lang)
    node = {"@type": "WebSite", "@id": ids.website, "url": site.base + "/", "name": site.cfg["brand"]}
    if full:      # Google reads the site name from the home page only
        node.update({"alternateName": site.cfg["hosts"][0], "description": site.cfg["description"][lang],
                     "publisher": {"@id": ids.org}, "inLanguage": [LANG_TAG[l] for l in site.cfg["languages"]]})
    return node


# --------------------------------------------------------------------------- offers
def category_label(site, lang, category):
    group = site.pricing["trainings"] if category == "trainings" else site.pricing["categories"][category]
    return group["label"][lang]


def price_specs(site, lang, item, unit=None):
    """Monthly fee, set-up fee and, with unit, the price of the next conversation, minute or document above the monthly allowance."""
    specs = []
    if item.get("monthly"):
        name = site.t("monthly_fee", lang) + (f' ({site.t("optional", lang)})' if item.get("monthly_optional") else "")
        monthly = {"@type": "UnitPriceSpecification", "name": name, "priceCurrency": "PLN",
                   "minPrice" if item.get("monthly_from") else "price": item["monthly"], "unitCode": "MON",
                   "referenceQuantity": {"@type": "QuantitativeValue", "value": 1, "unitCode": "MON"}}
        if unit and item.get("included"):
            monthly["eligibleQuantity"] = {"@type": "QuantitativeValue", "maxValue": item["included"], "unitText": unit["many"]}
        specs.append(monthly)
    if item.get("setup"):
        specs.append({"@type": "PriceSpecification", "name": site.t("setup_fee", lang), "priceCurrency": "PLN",
                      "minPrice" if item.get("setup_from") else "price": item["setup"]})
    if unit and item.get("included"):
        specs.append({"@type": "UnitPriceSpecification", "name": f'{site.t("next_unit", lang)}: {unit["next"]}', "priceCurrency": "PLN",
                      "price": item["overage"], "referenceQuantity": {"@type": "QuantitativeValue", "value": 1, "unitText": unit["one"]}})
    return specs


def plan_offer(site, plan, lang, category, with_features):
    """with_features: the page shows the card of the plan, so the markup may repeat what the plan includes."""
    ids = Ids(site, lang)
    specs = price_specs(site, lang, plan, unit=unit_of(site.pricing["categories"][category], plan, lang) if with_features else None)
    offer = {
        "@type": "Offer",
        "@id": f"{ids.pricing}#{plan['id']}",
        "name": plan["name"][lang],
        "category": category_label(site, lang, category),
        "url": f"{ids.pricing}#{plan['id']}",
        "itemOffered": {"@id": ids.service(category, plan)},
        "seller": {"@id": ids.org},
        "areaServed": site.cfg["address"]["country_code"],
    }
    if with_features:
        offer["description"] = plan["desc"][lang] + " " + "; ".join(plan["features"][lang]) + "."
    if specs:
        offer["priceSpecification"] = specs
    return offer


def training_offers(site, tr, lang):
    """One offer for the training at the client's office and one for the same training online."""
    ids = Ids(site, lang)
    url, node_id = ids.training(tr)
    base = node_id if "#" in node_id and not node_id.endswith("#course") else url + "#offer"
    return [{
        "@type": "Offer",
        "@id": f"{base}-{suffix}",
        "name": f'{tr["title"][lang]} – {site.t(label, lang)}',
        "description": site.t("group_price", lang).format(group=tr["group"][lang]),
        "category": category_label(site, lang, "trainings"),
        "url": url,
        "itemOffered": {"@id": node_id},
        "seller": {"@id": ids.org},
        "areaServed": site.cfg["address"]["country_code"],
        "price": tr[field],
        "priceCurrency": "PLN",
    } for suffix, label, field in (("onsite", "price_onsite", "price"), ("online", "price_online", "price_online"))]


def category_offers(site, lang, category, shown):
    """Offers of one service line that the page shows."""
    if category == "trainings":
        return [offer for tr in site.pricing["trainings"]["items"] if shown.training(tr, lang) for offer in training_offers(site, tr, lang)]
    return [plan_offer(site, p, lang, category, shown.card(p)) for p in site.pricing["categories"][category]["plans"] if shown.plan(p, lang)]


def line_offers(site, lang, line, shown):
    """Offers of one service line that the page shows, its ready-made solutions included."""
    if line == "trainings":
        return category_offers(site, lang, line, shown)
    return [plan_offer(site, plan, lang, name, shown.card(plan)) for name, group in site.pricing["categories"].items()
            for plan in group["plans"] if site.service_line(name, plan) == line and shown.plan(plan, lang)]


def offer_catalog(site, lang, shown):
    groups = []
    for category in list(site.pricing["categories"]) + ["trainings"]:
        offers = category_offers(site, lang, category, shown)
        if offers:
            groups.append({"@type": "OfferCatalog", "name": category_label(site, lang, category), "itemListElement": offers})
    return {"@type": "OfferCatalog", "@id": Ids(site, lang).catalog, "name": CATALOG_NAME[lang], "itemListElement": groups}


def course(site, lang, tr, full=False):
    """Every course is described once: on its own page (full: the page shows its agenda) or on the training page that lists all of them."""
    ids = Ids(site, lang)
    url, node_id = ids.training(tr)
    workload = f"PT{int(tr['hours'])}H" + ("30M" if tr["hours"] % 1 else "")
    node = {
        "@type": "Course",
        "@id": node_id,
        "name": tr["title"][lang],
        "description": f'{tr["desc"][lang]} {site.t("audience", lang)}: {tr["target"][lang]}.',
        "url": url,
        "provider": {"@id": ids.org},
        "audience": {"@type": "Audience", "audienceType": tr["target"][lang]},
        "offers": training_offers(site, tr, lang),
        "hasCourseInstance": [{"@type": "CourseInstance", "courseMode": mode, "courseWorkload": workload} for mode in ("Onsite", "Online")],
    }
    if lang == site.cfg["default_language"]:   # nothing confirms that trainings are held in other languages
        node["inLanguage"] = LANG_TAG[lang]
    if full:
        program = site.programs[tr["id"]]
        node["teaches"] = program["outcomes"][lang]
        node["syllabusSections"] = [{"@type": "Syllabus", "name": block["text"], "timeRequired": f"PT{block['min']}M"} for block in program["agenda"]]
        if program.get("needs"):
            node["coursePrerequisites"] = program["needs"]
    return node


def course_list(site, page, shown):
    """The trainings that the page shows: a list of links and, on the training page, the description of those that have no page of their own."""
    lang, url = page.lang, site.abs(page.url)
    ids = Ids(site, lang)
    listed = [tr for tr in site.pricing["trainings"]["items"] if shown.training(tr, lang)]
    if not listed:
        return []
    nodes = [course(site, lang, tr) for tr in listed if ids.trainings == url and not site.training_page(tr, lang)]
    return nodes + [{"@type": "ItemList", "@id": url + "#courses", "name": COURSE_LIST_NAME[lang], "numberOfItems": len(listed),
                     "itemListElement": [{"@type": "ListItem", "position": i, "name": tr["title"][lang], "url": ids.training(tr)[0]}
                                         for i, tr in enumerate(listed, 1)]}]


def _ids(value, key=None):
    """(described @id values, @id values that offers sell) inside a JSON-LD value."""
    described, sold = set(), []
    if isinstance(value, dict):
        if "@id" in value:
            if "@type" in value:
                described.add(value["@id"])
            elif key == "itemOffered":
                sold.append(value["@id"])
        children = list(value.items())
    else:
        children = [(key, item) for item in value] if isinstance(value, list) else []
    for name, child in children:
        inner = _ids(child, name)
        described |= inner[0]
        sold += inner[1]
    return described, sold


def sold_elsewhere(site, lang, graph, shown):
    """Short nodes of the trainings and ready-made solutions that this page only sells: a search engine reads every page on its own."""
    ids = Ids(site, lang)
    described, sold = _ids(graph)
    out = []
    for tr in site.pricing["trainings"]["items"]:
        node = course(site, lang, tr)
        if node["@id"] in sold and node["@id"] not in described:
            short = {k: node[k] for k in ("@type", "@id", "name", "description", "url", "provider")}
            if visible_text(tr["desc"][lang]) not in shown.text:
                short["description"] = f'{site.t("audience", lang)}: {tr["target"][lang]}. {site.t("duration", lang)}: {tr["duration"][lang]}. {site.t("group", lang)}: {tr["group"][lang]}.'
            out.append(short)
    for product in site.offer["products"]:
        page = site.listed(product["link"].get(lang, "").split("#")[0], lang)
        if page and site.abs(page.url) + "#service" in sold and site.abs(page.url) + "#service" not in described | {n["@id"] for n in out}:
            sch = page.get("schema") or {}
            out.append({"@type": "Service", "@id": site.abs(page.url) + "#service", "name": sch.get("name") or page.get("h1"),
                        "serviceType": sch.get("service_type") or page.nav_label, "url": site.abs(page.url), "provider": {"@id": ids.org}})
    return out


# --------------------------------------------------------------------------- services
def service_names(site, lang, category):
    """(name, serviceType) of a service line: from its own page in this language, else from its card in offer.json."""
    page = site.page(SERVICE_PAGE[category], lang)
    if page is not None:
        sch = page.get("schema") or {}
        return sch.get("name") or page.get("h1"), sch.get("service_type") or page.nav_label
    title = next(s for s in site.offer["services"] if s["category"] == category)["title"][lang]
    return title, title


def service_summaries(site, lang, shown):
    """Short nodes of the four service lines for the home page and the price list."""
    ids = Ids(site, lang)
    out = []
    for category, key in SERVICE_PAGE.items():
        name, service_type = service_names(site, lang, category)
        node = {"@type": "Service", "@id": ids.service(category), "name": name, "serviceType": service_type,
                "url": ids.page(key), "provider": {"@id": ids.org}}
        offers = [{"@id": o["@id"]} for o in line_offers(site, lang, category, shown)]
        if offers:
            node["offers"] = offers
        out.append(node)
    return out


def service(site, page, shown):
    """Full node of a service page or of a use-case page."""
    lang, sch = page.lang, page.get("schema")
    ids = Ids(site, lang)
    url = site.abs(page.url)
    node = {
        "@type": "Service",
        "@id": url + "#service",
        "name": sch.get("name") or page.get("h1"),
        "serviceType": sch.get("service_type") or page.nav_label,
        "description": page.meta["description"],
        "url": url,
        "provider": {"@id": ids.org},
        "areaServed": COUNTRY[lang],
        "audience": {"@type": "BusinessAudience", "audienceType": sch.get("audience") or AUDIENCE[lang]},
        "availableChannel": {"@type": "ServiceChannel", "name": CONTACT_CHANNEL[lang], "serviceUrl": ids.page("contact"),
                             "availableLanguage": list(site.cfg["languages"])},
        "mainEntityOfPage": {"@id": url + "#webpage"},
    }
    category = next((c for c, key in SERVICE_PAGE.items() if key == page.key), None)
    parent = next((c for c, key in SERVICE_PAGE.items() if key == page.get("parent")), None)
    offers = []
    if category:
        offers = line_offers(site, lang, category, shown)
        if ids.trainings == url:               # the courses described on this page carry the same offers in full
            described = {ids.training(tr)[1] for tr in site.pricing["trainings"]["items"] if not site.training_page(tr, lang)}
            offers = [{"@id": o["@id"]} if o["itemOffered"]["@id"] in described else o for o in offers]
    elif parent:
        node["isRelatedTo"] = {"@type": "Service", "@id": ids.service(parent),
                               "name": service_names(site, lang, parent)[0], "url": ids.page(SERVICE_PAGE[parent])}
        offers = line_offers(site, lang, parent, shown)
    if offers:
        node["offers"] = offers
    return node


# --------------------------------------------------------------------------- page
def faq_entities(faq):
    return [{"@type": "Question", "name": qa["q"],
             "acceptedAnswer": {"@type": "Answer", "text": strip_tags(qa["a"])}} for qa in faq]


def build(site, page, page_html):
    """Return the JSON-LD document for a page (dict with @context and @graph). page_html: the rendered <body>."""
    lang = page.lang
    ids = Ids(site, lang)
    url = site.abs(page.url)
    sch = page.get("schema") or {}
    shown = Shown(page_html)
    about_company = page.key in ("home", "about", "contact")
    graph = [organization(site, lang, about_company or page.key == "local-krakow"),
             website(site, lang, page.key == "home" and lang == site.cfg["default_language"])]

    page_types = {"about": "AboutPage", "contact": "ContactPage", "hub": "CollectionPage"}
    wtype = sch.get("page_type") or page_types.get(page.template, "WebPage")
    faq = page.get("faq") or []
    if wtype == "FAQPage" and not faq:
        wtype = "WebPage"                 # never announce a FAQ page that has no questions
    image = page.meta["og_image"]
    width, height = image_size(os.path.join(ROOT, image.lstrip("/")))
    webpage = {
        "@type": [wtype, "FAQPage"] if faq and wtype != "FAQPage" else wtype,
        "@id": url + "#webpage",
        "url": url,
        "name": page.meta["title"],
        "description": page.meta["description"],
        "isPartOf": {"@id": ids.website},
        "inLanguage": LANG_TAG[lang],
        "primaryImageOfPage": {"@type": "ImageObject", "url": site.abs(image), "width": width, "height": height},
    }
    if about_company:
        webpage["about"] = {"@id": ids.org}
    if page.get("updated"):
        webpage["dateModified"] = page.get("updated")
    if page.get("published"):
        webpage["datePublished"] = page.get("published")
    if faq:
        webpage["mainEntity"] = faq_entities(faq)
    graph.append(webpage)

    trail = breadcrumb_trail(site, page)
    if len(trail) > 1:
        webpage["breadcrumb"] = {"@id": url + "#breadcrumb"}
        items = []
        for i, (label, link) in enumerate(trail, 1):
            item = {"@type": "ListItem", "position": i, "name": label}
            if i < len(trail):
                item["item"] = site.abs(link)
            items.append(item)
        graph.append({"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": items})

    kind = sch.get("type")
    if kind == "Service":
        node = service(site, page, shown)
        graph.append(node)
        webpage["about" if faq else "mainEntity"] = {"@id": node["@id"]}
    if sch.get("offer_catalog"):
        graph.extend(service_summaries(site, lang, shown))
        graph.append(offer_catalog(site, lang, shown))
        graph[0]["hasOfferCatalog"] = {"@id": ids.catalog}
    if sch.get("courses"):
        graph.extend(course_list(site, page, shown))
    if kind == "Course":
        node = course(site, lang, site.training(sch["course"]), full=True)
        graph.append(node)
        webpage["about" if faq else "mainEntity"] = {"@id": node["@id"]}
    if kind == "Article":
        article = {
            "@type": sch.get("article_type", "Article"),
            "@id": url + "#article",
            "headline": page.get("h1") or page.meta["title"],
            "description": page.meta["description"],
            "image": [webpage["primaryImageOfPage"]["url"]],
            "author": {"@id": ids.org},
            "publisher": {"@id": ids.org},
            "mainEntityOfPage": {"@id": url + "#webpage"},
            "inLanguage": LANG_TAG[lang],
            "isPartOf": {"@id": ids.website},
        }
        if page.get("published"):
            article["datePublished"] = page.get("published")
        article["dateModified"] = page.get("updated") or page.get("published")
        if sch.get("about"):
            article["about"] = sch["about"]
        if sch.get("section"):
            article["articleSection"] = sch["section"]
        graph.append(article)
    if sch.get("item_list"):
        entries = []
        for i, child in enumerate(site.children(sch["item_list"], lang), 1):
            entries.append({"@type": "ListItem", "position": i, "url": site.abs(child.url), "name": child.nav_label})
        if entries:
            graph.append({"@type": "ItemList", "@id": url + "#list", "itemListElement": entries})
    for extra in sch.get("extra", []):
        graph.append(extra)
    graph.extend(sold_elsewhere(site, lang, graph, shown))
    return {"@context": "https://schema.org", "@graph": graph}
