"""schema.org JSON-LD (@graph) generated from the same data as the visible page content."""
import os

from .components import breadcrumb_trail
from .util import ROOT, png_size, strip_tags

LOGO_PATH = "/assets/img/logo-dialogai-600.png"
_logo_file = os.path.join(ROOT, LOGO_PATH.lstrip("/"))
LOGO_SIZE = png_size(_logo_file) if os.path.exists(_logo_file) else (600, 167)

LANG_TAG = {"pl": "pl-PL", "en": "en"}
LANG_NAME = {"pl": "Polish", "en": "English"}

KNOWS_ABOUT = {
    "pl": ["chatboty AI", "voiceboty AI", "automatyzacja procesów biznesowych z AI", "szkolenia AI dla firm",
           "duże modele językowe (LLM)", "RAG (Retrieval-Augmented Generation)", "przetwarzanie dokumentów (OCR)",
           "obsługa klienta", "RPA"],
    "en": ["AI chatbots", "AI voicebots", "AI business process automation", "AI training for companies",
           "large language models (LLM)", "retrieval-augmented generation (RAG)", "intelligent document processing (OCR)",
           "customer service automation", "RPA"],
}


class Ids:
    def __init__(self, site):
        b = site.base
        self.org = b + "/#organization"
        self.website = b + "/#website"
        self.logo = b + "/#logo"


def organization(site, lang, full):
    ids = Ids(site)
    c = site.cfg
    node = {
        "@type": "Organization",
        "@id": ids.org,
        "name": c["brand"],
        "legalName": c["legal_name"],
        "url": site.base + "/",
        "logo": {"@type": "ImageObject", "@id": ids.logo, "url": site.base + LOGO_PATH,
                 "contentUrl": site.base + LOGO_PATH, "width": LOGO_SIZE[0], "height": LOGO_SIZE[1], "caption": c["brand"]},
        "image": {"@id": ids.logo},
    }
    if not full:
        return node
    a = c["address"]
    node.update({
        "description": c["description"][lang],
        "email": c["email"],
        "address": {"@type": "PostalAddress", "streetAddress": a["street"], "postalCode": a["postal_code"],
                    "addressLocality": a["city"], "addressRegion": a["region"], "addressCountry": a["country_code"]},
        "taxID": c["nip"],
        "identifier": [
            {"@type": "PropertyValue", "propertyID": "NIP", "value": c["nip"]},
            {"@type": "PropertyValue", "propertyID": "REGON", "value": c["regon"]},
            {"@type": "PropertyValue", "propertyID": "KRS", "value": c["krs"]},
        ],
        "foundingDate": c["registered_on"],
        "areaServed": {"@type": "Country", "name": "Poland" if lang == "en" else "Polska"},
        "knowsAbout": KNOWS_ABOUT[lang],
        "knowsLanguage": ["pl", "en"],
        "contactPoint": [{"@type": "ContactPoint", "contactType": "sales" if lang == "en" else "sprzedaż",
                          "email": c["email"], "availableLanguage": ["Polish", "English"], "areaServed": "PL"}],
    })
    if c["flags"].get("show_phone"):
        tel = c["phone"].replace(" ", "")
        node["telephone"] = tel
        node["contactPoint"][0]["telephone"] = tel
    if c.get("same_as"):
        node["sameAs"] = c["same_as"]
    return node


def website(site, lang):
    ids = Ids(site)
    return {
        "@type": "WebSite", "@id": ids.website, "url": site.base + "/", "name": site.cfg["brand"],
        "alternateName": ["DialogAI.pl", "dialogai.pl"], "description": site.cfg["description"][lang],
        "publisher": {"@id": ids.org}, "inLanguage": [LANG_TAG[l] for l in site.cfg["languages"]],
    }


def _price_spec(site, plan, lang):
    specs = []
    if plan.get("monthly"):
        spec = {"@type": "UnitPriceSpecification", "name": site.t("monthly_fee", lang), "priceCurrency": "PLN",
                "unitCode": "MON", "referenceQuantity": {"@type": "QuantitativeValue", "value": 1, "unitCode": "MON"}}
        spec["minPrice" if plan.get("monthly_from") else "price"] = plan["monthly"]
        specs.append(spec)
    if plan.get("setup"):
        spec = {"@type": "PriceSpecification", "name": site.t("setup_fee", lang), "priceCurrency": "PLN"}
        spec["minPrice" if plan.get("setup_from") else "price"] = plan["setup"]
        specs.append(spec)
    return specs


def home_of(site, lang, keys, fallback_url):
    """Absolute URL of the page that 'owns' an entity (first existing key), so that the same offer or course
    has one @id and one url on every page that mentions it."""
    for key in keys:
        target = site.page(key, lang)
        if target is not None:
            return site.abs(target.url)
    return site.abs(fallback_url)


def plan_offer(site, plan, lang, page_url, category_label):
    ids = Ids(site)
    owner = home_of(site, lang, ("pricing",), page_url)
    offer = {
        "@type": "Offer",
        "@id": f"{owner}#{plan['id']}",
        "name": plan["name"][lang],
        "description": plan["desc"][lang] + " " + "; ".join(plan["features"][lang]) + ".",
        "category": category_label,
        "url": f"{owner}#{plan['id']}",
        "seller": {"@id": ids.org},
        "areaServed": "PL",
    }
    specs = _price_spec(site, plan, lang)
    if specs:
        offer["priceSpecification"] = specs
    return offer


def category_offers(site, lang, category, page_url):
    cat = site.pricing["categories"][category]
    return [plan_offer(site, p, lang, page_url, cat["label"][lang]) for p in cat["plans"]]


def courses(site, lang, page_url, only=None):
    ids = Ids(site)
    owner = home_of(site, lang, ("pricing",), page_url)     # the pricing page always carries the training anchors
    out = []
    for tr in site.pricing["trainings"]["items"]:
        if only and tr["id"] not in only:
            continue
        out.append({
            "@type": "Course",
            "@id": f"{owner}#{tr['id']}",
            "name": tr["title"][lang],
            "description": f'{tr["desc"][lang]} {site.t("audience", lang)}: {tr["target"][lang]}.',
            "provider": {"@id": ids.org},
            "inLanguage": LANG_TAG[lang],
            "audience": {"@type": "Audience", "audienceType": tr["target"][lang]},
            "hasCourseInstance": [{"@type": "CourseInstance", "courseMode": ["Onsite", "Online"],
                                   "courseWorkload": f"PT{tr['hours']}H"}],
            "offers": {"@type": "Offer", "category": "Paid", "price": tr["price"], "priceCurrency": "PLN",
                       "url": f"{owner}#{tr['id']}"},
        })
    return out


def offer_catalog(site, lang, page_url):
    ids = Ids(site)
    groups = []
    for key, cat in site.pricing["categories"].items():
        groups.append({"@type": "OfferCatalog", "name": cat["label"][lang],
                       "itemListElement": category_offers(site, lang, key, page_url)})
    name = "Oferta i cennik DialogAI" if lang == "pl" else "DialogAI services and pricing"
    return {"@type": "OfferCatalog", "@id": catalog_id(site, lang, page_url), "name": name, "itemListElement": groups}


def catalog_id(site, lang, page_url):
    return home_of(site, lang, ("pricing",), page_url) + "#offer-catalog"


def faq_entities(faq):
    return [{"@type": "Question", "name": qa["q"],
             "acceptedAnswer": {"@type": "Answer", "text": strip_tags(qa["a"])}} for qa in faq]


def build(site, page):
    """Return the JSON-LD document for a page (dict with @context and @graph)."""
    lang = page.lang
    ids = Ids(site)
    url = site.abs(page.url)
    sch = page.get("schema", {}) or {}
    full_org = page.key in ("home", "about", "contact")
    graph = [organization(site, lang, full_org), website(site, lang)]

    page_types = {"about": "AboutPage", "contact": "ContactPage", "hub": "CollectionPage"}
    wtype = sch.get("page_type") or page_types.get(page.template, "WebPage")
    faq = page.get("faq") or []
    if wtype == "FAQPage" and not faq:
        wtype = "WebPage"                 # never announce a FAQ page that has no questions
    webpage = {
        "@type": [wtype, "FAQPage"] if faq and wtype != "FAQPage" else wtype,
        "@id": url + "#webpage",
        "url": url,
        "name": page.meta["title"],
        "description": page.meta["description"],
        "isPartOf": {"@id": ids.website},
        "inLanguage": LANG_TAG[lang],
        "primaryImageOfPage": {"@type": "ImageObject", "url": site.abs(page.get("og_image") or f"/assets/og/default-{lang}.jpg"),
                               "width": 1200, "height": 630},
    }
    if page.key in ("home", "about", "contact"):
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
        service = {
            "@type": "Service",
            "@id": url + "#service",
            "name": sch.get("name") or page.get("h1") or page.meta["title"],
            "serviceType": sch.get("service_type") or page.nav_label,
            "description": page.meta["description"],
            "url": url,
            "provider": {"@id": ids.org},
            "areaServed": {"@type": "Country", "name": "Poland" if lang == "en" else "Polska"},
            "availableLanguage": [LANG_NAME[l] for l in site.cfg["languages"]],
            "mainEntityOfPage": {"@id": url + "#webpage"},
        }
        if sch.get("category"):
            service["category"] = sch["category"]
        if sch.get("audience"):
            service["audience"] = {"@type": "BusinessAudience", "audienceType": sch["audience"]}
        if sch.get("offers_category"):
            offers = category_offers(site, lang, sch["offers_category"], page.url)
            low = sch.get("low_price")
            agg = {"@type": "AggregateOffer", "priceCurrency": "PLN", "offerCount": len(offers), "offers": offers}
            if low:
                agg["lowPrice"] = low
            service["offers"] = agg
        elif sch.get("low_price"):
            service["offers"] = {"@type": "Offer", "priceCurrency": "PLN", "seller": {"@id": ids.org}, "url": url,
                                 "priceSpecification": {"@type": "PriceSpecification", "priceCurrency": "PLN",
                                                        "minPrice": sch["low_price"]}}
        graph.append(service)
    if sch.get("courses"):
        only = sch["courses"] if isinstance(sch["courses"], list) else None
        graph.extend(courses(site, lang, page.url, only))
    if sch.get("offer_catalog"):
        graph.append(offer_catalog(site, lang, page.url))
        graph[0]["hasOfferCatalog"] = {"@id": catalog_id(site, lang, page.url)}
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
