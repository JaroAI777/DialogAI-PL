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
from .util import ROOT, image_size, shows_amount, strip_tags, visible_text

LOGO_PATH = "/assets/img/logo-dialogai-600.png"

LANG_TAG = {"pl": "pl-PL", "en": "en"}

# Service line -> key of its page. The order here is the order in the markup.
SERVICE_PAGE = {"chatbots": "service-chatbots", "voicebots": "service-voicebots",
                "automation": "service-automation", "trainings": "service-training"}

KNOWS_ABOUT = {
    "pl": ["chatboty AI", "voiceboty AI", "automatyzacja procesów biznesowych z AI", "szkolenia AI dla firm",
           "duże modele językowe (LLM)", "RAG (Retrieval-Augmented Generation)", "przetwarzanie dokumentów (OCR)",
           "obsługa klienta", "RPA"],
    "en": ["AI chatbots", "AI voicebots", "AI business process automation", "AI training for companies",
           "large language models (LLM)", "retrieval-augmented generation (RAG)", "intelligent document processing (OCR)",
           "customer service automation", "RPA"],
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
        """The training page of this language when it has a section for every training, otherwise the price list."""
        page = self.site.listed(SERVICE_PAGE["trainings"], self.lang)
        if page and all(f'id="{tr["id"]}"' in page.body_src for tr in self.site.pricing["trainings"]["items"]):
            return self.site.abs(page.url)
        return self.pricing

    def service(self, category):
        return self.page(SERVICE_PAGE[category]) + "#service"


class Shown:
    """What the rendered page really shows to a visitor."""

    def __init__(self, page_html):
        self.ids = set(re.findall(r'\bid="([^"]+)"', page_html))
        self.text = visible_text(page_html)
        self.blocks = [visible_text(part) for part in re.split(r"</?(?:p|li|tr|dt|dd|h[1-6]|div|section|article)\b[^>]*>", page_html)]

    def plan(self, plan, lang):
        """The card of the plan (id = plan id), or its name and all of its prices in one paragraph, list item or table row."""
        prices = [plan[k] for k in ("monthly", "setup") if plan.get(k)]
        return self.card(plan) or (bool(prices) and any(
            plan["name"][lang] in block and all(shows_amount(block, p) for p in prices) for block in self.blocks))

    def card(self, plan):
        return plan["id"] in self.ids

    def training(self, tr, lang):
        return tr["title"][lang] in self.text and shows_amount(self.text, tr["price"])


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


def plan_offer(site, plan, lang, category, with_features):
    """with_features: the page shows the card of the plan, so the markup may repeat what the plan includes."""
    ids = Ids(site, lang)
    specs = []
    if plan.get("monthly"):
        specs.append({"@type": "UnitPriceSpecification", "name": site.t("monthly_fee", lang), "priceCurrency": "PLN",
                      "minPrice" if plan.get("monthly_from") else "price": plan["monthly"], "unitCode": "MON",
                      "referenceQuantity": {"@type": "QuantitativeValue", "value": 1, "unitCode": "MON"}})
    if plan.get("setup"):
        specs.append({"@type": "PriceSpecification", "name": site.t("setup_fee", lang), "priceCurrency": "PLN",
                      "minPrice" if plan.get("setup_from") else "price": plan["setup"]})
    offer = {
        "@type": "Offer",
        "@id": f"{ids.pricing}#{plan['id']}",
        "name": plan["name"][lang],
        "category": category_label(site, lang, category),
        "url": f"{ids.pricing}#{plan['id']}",
        "itemOffered": {"@id": ids.service(category)},
        "seller": {"@id": ids.org},
        "areaServed": site.cfg["address"]["country_code"],
    }
    if with_features:
        offer["description"] = plan["desc"][lang] + " " + "; ".join(plan["features"][lang]) + "."
    if specs:
        offer["priceSpecification"] = specs
    return offer


def training_offer(site, tr, lang):
    ids = Ids(site, lang)
    return {
        "@type": "Offer",
        "@id": f"{ids.trainings}#offer-{tr['id']}",
        "name": tr["title"][lang],
        "category": category_label(site, lang, "trainings"),
        "url": f"{ids.trainings}#{tr['id']}",
        "itemOffered": {"@id": ids.service("trainings")},
        "seller": {"@id": ids.org},
        "areaServed": site.cfg["address"]["country_code"],
        "price": tr["price"],
        "priceCurrency": "PLN",
    }


def category_offers(site, lang, category, shown):
    """Offers of one service line that the page shows."""
    if category == "trainings":
        return [training_offer(site, tr, lang) for tr in site.pricing["trainings"]["items"] if shown.training(tr, lang)]
    return [plan_offer(site, p, lang, category, shown.card(p)) for p in site.pricing["categories"][category]["plans"] if shown.plan(p, lang)]


def offer_catalog(site, lang, shown):
    groups = []
    for category in SERVICE_PAGE:
        offers = category_offers(site, lang, category, shown)
        if offers:
            groups.append({"@type": "OfferCatalog", "name": category_label(site, lang, category), "itemListElement": offers})
    return {"@type": "OfferCatalog", "@id": Ids(site, lang).catalog, "name": CATALOG_NAME[lang], "itemListElement": groups}


def courses(site, lang, shown, offers_written):
    """offers_written: the offers stand in the catalogue of the same page, so the courses only point to them."""
    ids = Ids(site, lang)
    out = []
    for tr in site.pricing["trainings"]["items"]:
        if not shown.training(tr, lang):
            continue
        offer = training_offer(site, tr, lang)
        node = {
            "@type": "Course",
            "@id": f"{ids.trainings}#{tr['id']}",
            "name": tr["title"][lang],
            "description": f'{tr["desc"][lang]} {site.t("audience", lang)}: {tr["target"][lang]}.',
            "url": f"{ids.trainings}#{tr['id']}",
            "provider": {"@id": ids.org},
            "audience": {"@type": "Audience", "audienceType": tr["target"][lang]},
            "offers": {"@id": offer["@id"]} if offers_written else offer,
        }
        if tr.get("hours"):      # on site, live online or hybrid: section "forma" of the training page
            node["hasCourseInstance"] = [{"@type": "CourseInstance", "courseMode": ["Onsite", "Online", "Blended"],
                                          "courseWorkload": f"PT{tr['hours']}H"}]
        if lang == site.cfg["default_language"]:   # nothing confirms that trainings are held in other languages
            node["inLanguage"] = LANG_TAG[lang]
        out.append(node)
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
        offers = [{"@id": o["@id"]} for o in category_offers(site, lang, category, shown)]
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
        offers = category_offers(site, lang, category, shown)
        if sch.get("courses"):                 # the courses on this page carry the same offers in full
            offers = [{"@id": o["@id"]} for o in offers]
    elif parent:
        node["isRelatedTo"] = {"@type": "Service", "@id": ids.service(parent),
                               "name": service_names(site, lang, parent)[0], "url": ids.page(SERVICE_PAGE[parent])}
        offers = category_offers(site, lang, parent, shown)
        # the ready-made solution of offer.json that this page describes, unless it is one of the plans of the price list
        product = next((p for p in site.offer["products"] if p["link"].get(lang) == page.key), None)
        if product and not any(product["id"] == plan["id"] for plan in site.pricing["categories"][parent]["plans"]) \
                and shows_amount(shown.text, product["from_price"]):
            offers.insert(0, {"@type": "Offer", "@id": url + "#offer", "name": product["title"], "url": url, "itemOffered": {"@id": url + "#service"},
                              "seller": {"@id": ids.org},
                              "priceSpecification": {"@type": "PriceSpecification", "priceCurrency": "PLN",
                                                     "minPrice": product["from_price"]}})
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
        nodes = courses(site, lang, shown, offers_written=bool(sch.get("offer_catalog")))
        graph.extend(nodes)
        if nodes:
            graph.append({"@type": "ItemList", "@id": url + "#courses", "name": COURSE_LIST_NAME[lang], "numberOfItems": len(nodes),
                          "itemListElement": [{"@type": "ListItem", "position": i, "item": {"@id": n["@id"]}}
                                              for i, n in enumerate(nodes, 1)]})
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
    return {"@context": "https://schema.org", "@graph": graph}
