"""Reusable HTML components: navigation, footer, contact form, pricing, cards, FAQ."""

import re

from .icons import icon
from .util import attr, esc, fmt_amount, fmt_price, slugify, unit_of

# The logo is shown 40 px high: srcset gives every screen density a file of the right size (1x, 2x, 3x).
# src keeps the largest file (for image search and old browsers). All three files have the same 18:5 proportions.
LOGO = ('<img src="/assets/img/logo-dialogai.png" srcset="/assets/img/logo-dialogai-144.png 1x, '
        '/assets/img/logo-dialogai-288.png 2x, /assets/img/logo-dialogai.png 3x" '
        'width="432" height="120" alt="DialogAI"{extra}>')
LOGO_EAGER = LOGO.format(extra=' fetchpriority="high"')
LOGO_LAZY = LOGO.format(extra=' loading="lazy" decoding="async"')


# --------------------------------------------------------------------------- navigation
def nav(site, page):
    lang = page.lang
    t = lambda k: site.t(k, lang)
    items = []
    for entry in site.nav["main"]:
        if "children" in entry:
            subs = []
            for key in entry["children"]:
                target = site.listed(key, lang)
                if target is None:
                    continue
                cur = ' aria-current="page"' if target.url == page.url else ""
                subs.append(f'<li><a href="{attr(target.url)}"{cur}>{esc(target.nav_label)}</a></li>')
            if not subs:
                continue
            sid = f'sub-{entry["id"]}'
            items.append(
                f'<li class="nav-item has-sub"><button type="button" class="nav-link" aria-expanded="false" '
                f'aria-controls="{sid}">{esc(entry["label"][lang])}{icon("chevron-down", "chev")}</button>'
                f'<div class="nav-sub" id="{sid}"><ul class="nav-sub-inner">{"".join(subs)}</ul></div></li>')
        else:
            target = site.listed(entry["key"], lang)
            if target is None:
                continue
            cur = ' aria-current="page"' if target.url == page.url else ""
            items.append(f'<li class="nav-item"><a class="nav-link" href="{attr(target.url)}"{cur}>{esc(target.nav_label)}</a></li>')
    items.append(f'<li class="nav-item"><a class="nav-link nav-cta" href="{attr(contact_href(site, page))}">{esc(t("contact_nav"))}</a></li>')

    # language switch: link to the same page in the other language, else to that language's home page
    names = {"pl": "Polski", "en": "English"}
    langs = []
    for code in site.cfg["languages"]:
        if code == lang:
            langs.append(f'<a class="lang-btn active" href="{attr(page.url)}" lang="{code}" hreflang="{code}" aria-current="true" title="{names[code]}">{code.upper()}</a>')
            continue
        alt = site.listed(page.key, code) if page.template != "notfound" else None   # także strony prawne z noindex
        alt = alt or site.page("home", code)
        if alt is None:
            continue
        langs.append(f'<a class="lang-btn" href="{attr(alt.url)}" lang="{code}" hreflang="{code}" title="{names[code]}">{code.upper()}</a>')
    if len(langs) > 1:
        items.append(f'<li class="lang-switch"><span class="sr-only">{esc(t("lang_aria"))}:</span>{"".join(langs)}</li>')

    home = site.url("home", lang)
    return (
        f'<header class="nav" id="nav"><div class="nav-container">'
        f'<a href="{attr(home)}" class="nav-logo" aria-label="{attr(t("home_aria"))}">{LOGO_EAGER}</a>'
        f'<button type="button" class="nav-toggle" id="navToggle" aria-label="{attr(t("menu"))}" aria-expanded="false" aria-controls="navMenu"><span></span><span></span><span></span></button>'
        f'<nav class="nav-menu-wrap" id="navMenu" aria-label="{attr(t("nav_aria"))}"><ul class="nav-menu">{"".join(items)}</ul></nav>'
        f'</div></header>')


def has_contact(page):
    return page.get("contact", page.template not in ("legal", "notfound"))


def contact_href(site, page):
    return "#kontakt" if has_contact(page) else site.url("contact", page.lang) + "#kontakt"


# --------------------------------------------------------------------------- footer
def company_line(site, lang, sep=" &middot; "):
    c = site.cfg
    a = c["address"]
    addr = f'{a["street"]}, {a["postal_code"]} {a["city"]}' + ("" if lang == "pl" else f', {a["country"][lang]}')
    parts = [c["legal_name"], addr, f'NIP: {c["nip"]}', f'REGON: {c["regon"]}', f'KRS: {c["krs"]}']
    if c["flags"].get("show_court_capital"):
        parts.insert(2, c["court"][lang])
        parts.append(f'{site.t("share_capital_label", lang)}: {c["share_capital"][lang]}')
    return sep.join(f"<span>{esc(p)}</span>" for p in parts)


def footer(site, page):
    lang = page.lang
    t = lambda k: site.t(k, lang)
    c = site.cfg
    cols = []
    for col in site.nav["footer"]:
        links = []
        for key in col["items"]:
            target = site.listed(key, lang)
            if target is None:
                continue
            cur = ' aria-current="page"' if target.url == page.url else ""
            links.append(f'<li class="footer-link"><a href="{attr(target.url)}"{cur}>{esc(target.nav_label)}</a></li>')
        if links:
            hid = f"footer-col-{len(cols) + 1}"
            cols.append(f'<div><p class="footer-heading" id="{hid}">{esc(col["heading"][lang])}</p>'
                        f'<ul class="footer-links" aria-labelledby="{hid}">{"".join(links)}</ul></div>')
    contact = f'<a href="mailto:{attr(c["email"])}">{esc(c["email"])}</a>'
    if c["flags"].get("show_phone"):
        tel = c["phone"].replace(" ", "")
        contact += f'<br><a href="tel:{attr(tel)}">{esc(c["phone"])}</a>'
    year = max(p.get("updated") or p.get("published") or "" for p in site.pages)[:4]   # rok ostatniej aktualizacji treści, nie dzień budowania
    return (
        f'<footer class="footer"><div class="footer-container"><div class="footer-grid">'
        f'<div class="footer-brand"><a href="{attr(site.url("home", lang))}" class="footer-logo" aria-label="{attr(t("home_aria"))}">{LOGO_LAZY}</a>'
        f'<p class="footer-tagline">{esc(t("footer_tagline"))}</p><p class="footer-contact">{contact}</p></div>'
        f'{"".join(cols)}</div>'
        f'<div class="footer-bottom"><div><p class="footer-copyright">&copy; {year} {esc(c["brand"])}. {esc(t("footer_rights"))}</p>'
        f'<p class="footer-company">{company_line(site, lang)}</p></div></div>'
        f'</div></footer>')


def voice_dock(site, page):
    """Light launcher for the voice assistant; the vendor widget itself is loaded only after a click (see site.js)."""
    lang = page.lang
    cfg = site.cfg
    voice = cfg.get("voice_agent_id") or {}
    agent = voice.get(lang, "") if isinstance(voice, dict) else voice
    if not agent or not cfg.get("voice_widget_src") or page.template in ("notfound", "redirect"):
        return ""
    t = lambda k: site.t(k, lang)
    error = t("voice_error").format(email=cfg["email"])
    return (
        f'<aside class="voice-dock" id="voiceDock" aria-label="{attr(t("voice_label"))}" data-loading="{attr(t("voice_loading"))}" data-error="{attr(error)}">'
        f'<p class="voice-dock-msg" role="status" aria-live="polite"></p>'
        f'<div class="voice-dock-bar"><span class="voice-orb" aria-hidden="true"></span>'
        f'<button type="button" class="voice-dock-call" data-voice="call" aria-describedby="voiceHint" title="{attr(t("voice_hint"))}">{icon("phone", "")}<span class="vl-long">{esc(t("voice_call"))}</span><span class="vl-short">{esc(t("voice_call_short"))}</span></button>'
        f'<button type="button" class="voice-dock-text" data-voice="text" aria-label="{attr(t("voice_text"))}" title="{attr(t("voice_text"))}">{icon("chat", "")}</button>'
        f'<span class="sr-only" id="voiceHint">{esc(t("voice_hint"))}</span>'
        f'</div></aside>\n')


# --------------------------------------------------------------------------- contact form
# Answers to "how did you hear about us": what the owner sees in the e-mail (the same in every language) and the label key.
SOURCES = (("wyszukiwarka", "search"), ("asystent AI", "ai"), ("polecenie", "referral"), ("media społecznościowe", "social"),
           ("katalog firm", "directory"), ("inne źródło", "other"))


def contact_section(site, page):
    lang = page.lang
    t = lambda k: site.t(k, lang)
    c = site.cfg
    preset = page.get("contact_service", "")
    heading_key = f"contact_heading_{preset}" if f"contact_heading_{preset}" in site.i18n else "contact_heading"
    heading = (page.get("contact_heading") or t(heading_key)).replace("<br>", " <br>")   # the space keeps the words apart in plain text
    desc = page.get("contact_desc") or t("contact_desc")
    opts = [("", t("f_service_ph"))] + [(v, t(f"f_opt_{v}")) for v in ("chatbot", "voicebot", "automation", "training", "other")]
    options = "".join(
        f'<option value="{attr(v)}"{" selected" if v == preset and v else ""}>{esc(label)}</option>' for v, label in opts)
    sources = "".join(f'<option value="{attr(v)}">{esc(t(k))}</option>' for v, k in
                      [("", "f_source_ph")] + [(value, f"f_src_{key}") for value, key in SOURCES])
    details = f'<a href="mailto:{attr(c["email"])}" class="contact-detail">{icon("mail", "")}{esc(c["email"])}</a>'
    if c["flags"].get("show_phone"):
        details += f'<a href="tel:{attr(c["phone"].replace(" ", ""))}" class="contact-detail">{icon("phone", "")}{esc(c["phone"])}</a>'
    privacy = site.page("privacy", lang) or site.page("privacy", site.cfg["default_language"])
    note = t("f_note").format(legal_name=esc(c["legal_name"]), privacy_url=attr(privacy.url) if privacy else "#")
    req = f'<span class="req" aria-hidden="true">*</span><span class="sr-only"> ({esc(t("f_required"))})</span>'
    return (
        f'<section class="contact" id="kontakt" aria-labelledby="kontakt-h"><div class="contact-bg"><div class="section-container"><div class="contact-wrapper">'
        f'<div class="contact-left"><div class="contact-left-inner"><h2 class="contact-heading" id="kontakt-h">{heading}</h2>'
        f'<p class="contact-desc">{esc(desc)}</p><div class="contact-details">{details}</div></div></div>'
        f'<div class="contact-right"><form class="contact-form-new" id="contactForm" action="{attr(c["form_endpoint"])}" method="POST" '
        f'data-sending="{attr(t("f_sending"))}" data-ok="{attr(t("f_ok"))}" data-err="{attr(t("f_err"))}" data-late="{attr(t("f_late"))}">'
        f'<input type="hidden" name="_subject" value="{attr(t("f_subject"))}">'
        f'<input type="hidden" name="page" value="{attr(site.abs(page.url))}">'
        f'<div class="cf-hp" aria-hidden="true"><label>{esc(t("form_hp"))} <input type="text" name="_gotcha" tabindex="-1" autocomplete="off"></label></div>'
        f'<p class="cf-req-note"><span aria-hidden="true">*</span> {esc(t("f_required_note"))}</p>'
        f'<div class="cfr">'
        f'<div class="cfg"><label class="cfl" for="name">{esc(t("f_name"))} {req}</label><input type="text" class="cfi" id="name" name="name" autocomplete="name" required></div>'
        f'<div class="cfg"><label class="cfl" for="company">{esc(t("f_company"))}</label><input type="text" class="cfi" id="company" name="company" autocomplete="organization"></div>'
        f'</div><div class="cfr">'
        f'<div class="cfg"><label class="cfl" for="email">{esc(t("f_email"))} {req}</label><input type="email" class="cfi" id="email" name="email" autocomplete="email" required></div>'
        f'<div class="cfg"><label class="cfl" for="phone">{esc(t("f_phone"))}</label><input type="tel" class="cfi" id="phone" name="phone" autocomplete="tel"></div>'
        f'</div>'
        f'<div class="cfg"><label class="cfl" for="service">{esc(t("f_service"))}</label><select class="cfi cfs" id="service" name="service">{options}</select></div>'
        f'<div class="cfg"><label class="cfl" for="message">{esc(t("f_message"))} {req}</label><textarea class="cfi cft" id="message" name="message" rows="4" placeholder="{attr(t("f_message_ph"))}" required></textarea></div>'
        f'<div class="cfg"><label class="cfl" for="source">{esc(t("f_source"))}</label><select class="cfi cfs" id="source" name="source" aria-describedby="source-hint">{sources}</select>'
        f'<p class="cf-hint" id="source-hint">{esc(t("f_source_hint"))}</p></div>'
        f'<p class="cf-status" role="status" aria-live="polite"></p>'
        f'<button type="submit" class="cf-btn">{esc(t("cta_consult"))}{icon("arrow-right", "")}</button>'
        f'<p class="cf-note">{esc(t("f_next"))}</p><p class="cf-note">{note}</p>'
        f'</form></div></div></div></div></section>')


# --------------------------------------------------------------------------- pricing
# In every card the heading comes first in the source, so that a price or a label read as plain text belongs to its
# heading; the styles put the label above the heading.
def _per_month(site, plan, lang):
    """"/ month"; a package that also works without the subscription says so."""
    return site.t("per_month", lang) + (f', {site.t("optional", lang)}' if plan.get("monthly_optional") else "")


def _plan_price(site, plan, lang):
    """(amount_html, suffix_html) for the big price line of a plan card."""
    if plan.get("monthly"):
        amount = fmt_amount(plan["monthly"], lang)
        pre = (site.t("from", lang) + "\u00a0") if plan.get("monthly_from") else ""
        if lang == "pl":
            return f'<span class="a">{esc(pre + amount)}</span> <span class="c">PLN</span> <span class="pe">{esc(_per_month(site, plan, lang))}</span>'
        return f'<span class="a">{esc(pre)}<span class="c">PLN</span> {esc(amount)}</span> <span class="pe">{esc(_per_month(site, plan, lang))}</span>'
    first, _, rest = plan["price_label"][lang].partition(" ")
    return f'<span class="a">{esc(first)}</span> <span class="pe">{esc(rest)}</span>'


def plan_monthly_text(site, plan, lang):
    if plan.get("monthly"):
        return fmt_price(plan["monthly"], lang, plan.get("monthly_from")) + " " + _per_month(site, plan, lang)
    return plan["price_label"][lang]


def plan_setup_text(site, plan, lang, with_label=True):
    if plan.get("setup"):
        value = fmt_price(plan["setup"], lang, plan.get("setup_from"))
        return f'{site.t("setup", lang)}: {value}' if with_label else value
    return plan["setup_label"][lang]


def plan_setup_html(site, plan, lang):
    """Set-up fee line of a plan card; the amount is emphasised because it is the larger part of the price."""
    if plan.get("setup"):
        value = fmt_price(plan["setup"], lang, plan.get("setup_from"))
        return f'{esc(site.t("setup", lang))}: <strong>{esc(value)}</strong>'
    return esc(plan["setup_label"][lang])


def plan_allowance(site, plan, lang, unit):
    """What the monthly fee covers and what the next unit costs: "1 000 rozmów, kolejna 0,60 PLN"."""
    if not plan.get("included"):
        return ""
    return site.t("allowance", lang).format(count=fmt_amount(plan["included"], lang), units=unit["many"], next=unit["next"],
                                            price=fmt_price(plan["overage"], lang))


def pricing_cards(site, lang, category, level=3):
    cat = site.pricing["categories"][category]
    cards = []
    for plan in cat["plans"]:
        allowance = plan_allowance(site, plan, lang, unit_of(cat, plan, lang))
        allowance = f'<p class="pa">{esc(allowance)}</p>' if allowance else ""
        ribbon = f'<span class="pricing-ribbon">{esc(site.t("popular", lang))}</span>' if plan.get("featured") else ""
        feats = "".join(f'<li class="pfi">{esc(f)}</li>' for f in plan["features"][lang])
        cards.append(
            f'<article class="pricing-card{" featured" if plan.get("featured") else ""} animate-on-scroll" id="{attr(plan["id"])}">'
            f'<h{level} class="pn">{esc(plan["name"][lang])}</h{level}>{ribbon}'
            f'<p class="pd">{esc(plan["desc"][lang])}</p>'
            f'<p class="pp">{_plan_price(site, plan, lang)}</p>'
            f'<p class="ps">{plan_setup_html(site, plan, lang)}</p>{allowance}'
            f'<ul class="pf">{feats}</ul>'
            f'<a href="#kontakt" class="pb" data-service="{attr(plan["contact_service"])}" data-msg="{attr(plan["contact_msg"][lang])}">'
            f'{esc(site.t("cta_consult_short", lang))}<span class="sr-only"> – {esc(plan["name"][lang])}</span></a>'
            f'</article>')
    return f'<div class="pricing-grid{" pricing-grid--2" if len(cards) in (2, 4) else ""}">{"".join(cards)}</div>'


def _table(caption, heads, rows, cls):
    """rows: (label, [cells], row class or "")."""
    body = "".join(f'<tr{f" class={chr(34)}{cls_row}{chr(34)}" if cls_row else ""}><th scope="row">{esc(label)}</th>'
                   + "".join(f"<td>{esc(cell)}</td>" for cell in cells) + "</tr>" for label, cells, cls_row in rows)
    return (f'<div class="table-wrap" tabindex="0" role="region" aria-label="{attr(caption)}"><table class="{cls}">'
            f'<caption>{esc(caption)}</caption><thead><tr>{"".join(f"<th scope={chr(34)}col{chr(34)}>{esc(h)}</th>" for h in heads)}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


def pricing_table(site, lang, category):
    """Comparison of the packages: one row per parameter, one column per package. Prices, the monthly allowance and the cost of the
    first year come from the prices; the other rows are "compare" and "specs" in pricing.json."""
    cat = site.pricing["categories"][category]
    t = lambda k: site.t(k, lang)
    plans, own = cat["plans"], t("individual")
    units = [unit_of(cat, p, lang) for p in plans]
    rows = [(t("setup_fee"), [plan_setup_text(site, p, lang, with_label=False) for p in plans], "price"),
            (t("monthly_fee"), [plan_monthly_text(site, p, lang) for p in plans], "price"),
            (t("in_monthly_fee"), [f'{fmt_amount(p["included"], lang)} {u["many"]}' if p.get("included") else own for p, u in zip(plans, units)], ""),
            (t("next_unit"), [f'{fmt_price(p["overage"], lang)} {u["per"]}' if p.get("included") else own for p, u in zip(plans, units)], "")]
    rows += [(line["label"][lang], [p["specs"][line["key"]][lang] for p in plans], "") for line in cat["compare"]]
    rows.append((t("first_year"), [fmt_price(p["first_year"], lang, p["first_year_from"]) + (f' {t("with_subscription")}' if p.get("monthly_optional") else "")
                                   if p.get("first_year") else own for p in plans], "price"))
    return _table(f'{cat["label"][lang]} – {t("plans_compared")}', [t("scope")] + [p["name"][lang] for p in plans], rows, "compare")


def _bill(plan, volume):
    """The monthly bill for this volume with service above the allowance switched on."""
    return round(plan["monthly"] + max(0, volume - plan["included"]) * plan["overage"])


def usage_table(site, lang, category):
    """The monthly bill of every package for typical volumes, worked out from the fee, the allowance and the price above it."""
    cat = site.pricing["categories"][category]
    unit, plans = cat["unit"][lang], [p for p in cat["plans"] if p.get("included")]
    rows = []
    for volume in cat["usage"]:
        rows.append((f'{fmt_amount(volume, lang)} {unit["many"]}', [fmt_price(_bill(p, volume), lang, p.get("monthly_from")) for p in plans], ""))
    caption = site.t("usage_caption", lang).format(what=cat["label"][lang])
    return _table(caption, [site.t("usage_volume", lang)] + [p["name"][lang] for p in plans], rows, "compare compare--sums")


def _usage_extra(site, plan):
    return next((item for item in site.pricing["extras"]["items"] if item["id"] == plan.get("usage_extra")), None)


def _bill_sums(site, plan, volume):
    """(monthly bill, first year with the set-up fee[, the same year with the extra service named in "usage_extra"])"""
    bill, extra = _bill(plan, volume), _usage_extra(site, plan)
    year = plan["setup"] + 12 * bill
    return (bill, year) + ((year + extra["price"],) if extra else ())


def bill_table(site, lang, category, plan):
    """What one ready-made solution costs at typical volumes ("usage" of the package in pricing.json)."""
    t = lambda k: site.t(k, lang)
    unit, extra = unit_of(site.pricing["categories"][category], plan, lang)["many"], _usage_extra(site, plan)
    heads = [t("usage_volume"), t("bill_month"), t("bill_year")] + ([t("bill_year_extra").format(extra=extra["name"][lang])] if extra else [])
    rows = []
    for volume in plan["usage"]:
        bill, *years = _bill_sums(site, plan, volume)
        rows.append((f'{fmt_amount(volume, lang)} {unit}', [fmt_price(bill, lang, plan.get("monthly_from"))] + [fmt_price(y, lang, plan["first_year_from"]) for y in years], ""))
    return _table(t("bill_caption").format(what=plan["name"][lang]), heads, rows, "compare compare--sums")


def usage_amounts(site):
    """Every sum that the bill tables show (they are not prices of the price list, so the amount check has to know them)."""
    sums = set()
    for cat in site.pricing["categories"].values():
        sums |= {_bill(plan, volume) for plan in cat["plans"] if plan.get("included") for volume in cat.get("usage") or []}
        sums |= {amount for plan in cat["plans"] for volume in plan.get("usage") or [] for amount in _bill_sums(site, plan, volume)}
    return sums


def extras_table(site, lang, only):
    """Services sold next to the packages: one whole table (only = ["options"]) or chosen services (only = their ids, in this order)."""
    t = lambda k: site.t(k, lang)
    extras = site.pricing["extras"]
    if len(only) == 1 and only[0] in extras["groups"]:
        items = [item for item in extras["items"] if item["group"] == only[0]]
    else:
        items = [next(item for item in extras["items"] if item["id"] == name) for name in only]
    price = lambda item: fmt_price(item["price"], lang, item.get("price_from")) if item["price"] else t("free")
    rows = [(item["name"][lang], [price(item) + (f' {item["unit"][lang]}' if item.get("unit") else ""),
                                  item["note"][lang]], "") for item in items]
    return _table(extras["groups"][items[0]["group"]][lang], [t("service_item"), t("price"), t("notes")], rows, "cols-3 extras")


def training_link(site, tr, lang):
    """Title of a training, linked to its own page when there is one."""
    target = site.training_page(tr, lang)
    title = esc(tr["title"][lang])
    return f'<a href="{attr(target.url)}">{title}</a>' if target else title


def training_cards(site, lang, level=3, only=None):
    cards = []
    for tr in site.pricing["trainings"]["items"]:
        if only and tr["id"] not in only:
            continue
        target, name = site.training_page(tr, lang), f'<span class="sr-only"> – {esc(tr["title"][lang])}</span>'
        ask = (f'<a href="#kontakt" class="{"tc-ask" if target else "tc-btn"}" data-service="{attr(tr["contact_service"])}" '
               f'data-msg="{attr(tr["contact_msg"][lang])}">{esc(site.t("ask_date", lang))}{name}</a>')
        if target:
            ask = f'<a href="{attr(target.url)}" class="tc-btn">{esc(site.t("see_program", lang))}{name}</a>' + ask
        cards.append(
            f'<article class="tc animate-on-scroll" id="{attr(tr["id"])}">'
            f'<h{level} class="tt">{esc(tr["title"][lang])}</h{level}><p class="tb">{esc(tr["duration"][lang])}</p>'
            f'<p class="ttar">{esc(tr["target"][lang])}</p><p class="tdesc">{esc(tr["desc"][lang])}</p>'
            f'<div class="tf"><p class="tpr">{esc(fmt_price(tr["price"], lang))} <span>{esc(site.t("net", lang))}</span></p>'
            f'<p class="tgr">{esc(tr["group"][lang])}</p></div>'
            f'<p class="ton">{esc(site.t("price_online", lang))}: {esc(fmt_price(tr["price_online"], lang))} {esc(site.t("net", lang))}</p>{ask}</article>')
    return f'<div class="training-grid">{"".join(cards)}</div>'


def training_table(site, lang):
    t = lambda k: site.t(k, lang)
    rows = []
    for tr in site.pricing["trainings"]["items"]:
        rows.append(
            f'<tr><th scope="row">{training_link(site, tr, lang)}</th><td class="wide-only">{esc(tr["duration"][lang])}</td>'
            f'<td class="wide-only">{esc(tr["target"][lang])}</td><td class="wide-only">{esc(tr["group"][lang])}</td>'
            f'<td class="num">{esc(fmt_price(tr["price"], lang))} {esc(t("net"))}</td>'
            f'<td class="num">{esc(fmt_price(tr["price_online"], lang))} {esc(t("net"))}</td></tr>')
    caption = f'{site.pricing["trainings"]["label"][lang]} – {t("programs_prices")}'
    return (
        f'<div class="table-wrap" tabindex="0" role="region" aria-label="{attr(caption)}"><table class="sm-3">'
        f'<caption>{esc(caption)}</caption>'
        f'<thead><tr><th scope="col">{esc(t("training"))}</th><th scope="col" class="wide-only">{esc(t("duration"))}</th>'
        f'<th scope="col" class="wide-only">{esc(t("audience"))}</th>'
        f'<th scope="col" class="wide-only">{esc(t("group"))}</th><th scope="col" class="num">{esc(t("price_onsite"))}</th>'
        f'<th scope="col" class="num">{esc(t("price_online"))}</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>')


def program_facts(site, lang, tr):
    """Audience, length, group and prices of one training."""
    t = lambda k: site.t(k, lang)
    rows = [(t("for_whom"), tr["target"][lang]), (t("duration"), tr["duration"][lang]), (t("group"), tr["group"][lang]),
            (t("price_onsite"), f'{fmt_price(tr["price"], lang)} {t("net")}'), (t("price_online"), f'{fmt_price(tr["price_online"], lang)} {t("net")}')]
    travel = next(x for x in site.pricing["extras"]["items"] if x["id"] == "travel")
    rows.append((t("travel_far"), t("travel_far_short") if tr["hours"] < 6 else f'+ {fmt_price(travel["price"], lang)} {t("net")}'))   # short trainings are not held far away on their own
    return '<dl class="data-list fact-box">' + "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in rows) + "</dl>"


def program_list(site, lang, tr, field):
    items = site.programs[tr["id"]][field]
    return ('<ul class="checklist">' if field in ("outcomes", "keeps") else "<ul>") + "".join(f"<li>{esc(i)}</li>" for i in (items[lang] if isinstance(items, dict) else items)) + "</ul>"


def program_agenda(site, lang, tr):
    """The agenda block by block. A block may open a new part ("part": "Dzień 2")."""
    t = lambda k: site.t(k, lang)
    groups = [[None, ""]]
    for block in site.programs[tr["id"]]["agenda"]:
        if block.get("part"):
            groups.append([block["part"], ""])
        groups[-1][1] += f'<tr><th scope="row">{block["min"]} min</th><td>{esc(block["text"])}</td></tr>'
    body = "".join("<tbody>" + (f'<tr class="part"><th colspan="2" scope="rowgroup">{esc(part)}</th></tr>' if part else "") + rows + "</tbody>"
                   for part, rows in groups if rows)
    caption = t("agenda_caption").format(title=tr["title"][lang], duration=tr["duration"][lang])
    return (f'<div class="table-wrap" tabindex="0" role="region" aria-label="{attr(caption)}"><table class="cols-2 agenda"><caption>{esc(caption)}</caption>'
            f'<thead><tr><th scope="col">{esc(t("agenda_time"))}</th><th scope="col">{esc(t("agenda_block"))}</th></tr></thead>{body}</table></div>')


def programs(site, lang, level=3):
    """All trainings one under another: facts and outcomes (for a language without separate training pages)."""
    out = []
    for tr in site.pricing["trainings"]["items"]:
        out.append(f'<section class="program" id="{attr(tr["id"])}"><div class="prose"><h{level}>{esc(tr["title"][lang])}</h{level}><p>{esc(tr["desc"][lang])}</p>'
                   f'<p><strong>{esc(site.t("after_training", lang))}</strong></p>{program_list(site, lang, tr, "outcomes")}</div>'
                   f'<div>{program_facts(site, lang, tr)}<a class="btn btn-outline" href="#kontakt" data-service="{attr(tr["contact_service"])}" '
                   f'data-msg="{attr(tr["contact_msg"][lang])}">{esc(site.t("ask_date", lang))}<span class="sr-only"> – {esc(tr["title"][lang])}</span></a></div></section>')
    return "".join(out)


def pricing_tabs(site, lang):
    """Tabbed pricing block of the home page (works without JavaScript: panels simply stack)."""
    order = ["chatbots", "voicebots", "automation"]
    tabs, panels = [], []
    for i, key in enumerate(order + ["trainings"]):
        label = site.pricing["trainings"]["label"][lang] if key == "trainings" else site.pricing["categories"][key]["label"][lang]
        sel = "true" if i == 0 else "false"
        tabs.append(
            f'<button type="button" class="pricing-tab" role="tab" id="tab-{key}" aria-controls="pricing-{key}" '
            f'aria-selected="{sel}" tabindex="{0 if i == 0 else -1}" data-target="{key}">{esc(label)}</button>')
        body = training_cards(site, lang, level=4) if key == "trainings" else pricing_cards(site, lang, key, level=4)
        panels.append(
            f'<div class="pricing-content{"" if i == 0 else " is-hidden"}" id="pricing-{key}" role="tabpanel" aria-labelledby="tab-{key}" tabindex="0">'
            f'<h3 class="pricing-content-title">{esc(label)}</h3>{body}</div>')
    return f'<div class="pricing-tabs" role="tablist" aria-label="{attr(site.t("pricing_tabs_label", lang))}">{"".join(tabs)}</div>{"".join(panels)}'


# --------------------------------------------------------------------------- offer cards
def _offer_href(site, lang, item):
    """URL of the page (optionally with #fragment) an offer card links to, or None when that page does not exist."""
    ref = (item.get("link") or {}).get(lang)
    if not ref:
        return None
    key, _, frag = ref.partition("#")
    target = site.listed(key, lang)
    if target is None:
        return None
    return target.url + (("#" + frag) if frag else "")


def _service_price(site, svc, lang):
    """Two lines of a service card: the lowest set-up fee and subscription, or the lowest price of a training on site and online."""
    price = fmt_price(svc["from_price"], lang, True)
    if svc["category"] == "trainings":
        return f'{price} {site.t("for_group", lang)}', f'{site.t("price_online", lang).lower()} {fmt_price(svc["from_online"], lang, True)}'
    plan = svc["from_plan"]
    return f'{site.t("setup", lang).lower()} {price}', f'+ {fmt_price(plan["monthly"], lang, True)}{_per_month(site, plan, lang).replace("/ ", "/")}'


def services_grid(site, lang, level=3):
    cards = []
    for svc in site.offer["services"]:
        href = _offer_href(site, lang, svc)
        title = esc(svc["title"][lang])
        if href:
            title = f'<a class="stretched" href="{attr(href)}">{title}</a>'
        feats = "".join(f'<li class="service-feature">{esc(f)}</li>' for f in svc["features"][lang])
        more = (f'<span class="card-more" aria-hidden="true">{esc(site.t("more", lang))}{icon("arrow-right", "")}</span>' if href else "")
        cards.append(
            f'<article class="service-card animate-on-scroll"><div class="service-icon">{icon(None, "", svc["icon_path"])}</div>'
            f'<h{level} class="service-title">{title}</h{level}>'
            f'<p class="price-badge">{"<br>".join(esc(line) for line in _service_price(site, svc, lang))}</p>'
            f'<p class="service-description">{esc(svc["desc"][lang])}</p>'
            f'<ul class="service-features">{feats}</ul>{more}</article>')
    return f'<div class="services-grid">{"".join(cards)}</div>'


def products_grid(site, lang, level=3, only=None):
    cards = []
    for prod in site.offer["products"]:
        if only and prod["id"] not in only:
            continue
        href = _offer_href(site, lang, prod)
        title = esc(prod["need"][lang])
        if href:
            title = f'<a class="stretched" href="{attr(href)}">{title}</a>'
        more = (f'<span class="product-link" aria-hidden="true">{esc(site.t("more_solution", lang))}</span>' if href else "")
        plan = prod["plan"]
        monthly = fmt_price(plan["monthly"], lang, plan.get("monthly_from")) + _per_month(site, plan, lang).replace("/ ", "/")
        price = fmt_price(plan["setup"], lang, plan.get("setup_from"))
        cost = (f'<p class="product-price">{esc(price)} + {esc(monthly)}<br>{esc(site.t("implementation", lang))}: '
                f'{esc(plan["specs"]["lead_time"][lang])}</p>')
        cards.append(
            f'<article class="product-card animate-on-scroll" id="rozwiazanie-{attr(prod["id"])}"><div class="product-icon">{icon(None, "", prod["icon_path"])}</div>'
            f'<h{level} class="product-title">{title}</h{level}><p class="product-name">{esc(plan["name"][lang])}</p>{cost}'
            f'<p class="product-description">{esc(prod["desc"][lang])}</p>{more}</article>')
    return f'<div class="products-grid{" products-grid--2" if len(cards) in (2, 4) else ""}">{"".join(cards)}</div>'


def process_steps(site, lang, level=3):
    steps = []
    for i, step in enumerate(site.offer["process"], 1):
        steps.append(
            f'<li class="process-step animate-on-scroll"><div class="process-step-number" aria-hidden="true">{i}</div>'
            f'<h{level} class="process-step-title"><span class="sr-only">{i}. </span>{esc(step["title"][lang])}</h{level}>'
            f'<p class="process-step-text">{esc(step["text"][lang])}</p></li>')
    return f'<ol class="process-steps">{"".join(steps)}</ol>'


# --------------------------------------------------------------------------- page furniture
def breadcrumb_trail(site, page):
    """[(label, url)] from home to the current page, following the 'parent' keys."""
    trail = [(page.get("breadcrumb") or page.nav_label, page.url)]
    seen = {page.key}
    parent_key = page.get("parent")
    while parent_key and parent_key not in seen:
        seen.add(parent_key)
        parent = site.page(parent_key, page.lang)
        if parent is None:
            break
        trail.append((parent.get("breadcrumb") or parent.nav_label, parent.url))
        parent_key = parent.get("parent")
    if page.key != "home":
        trail.append((site.t("home", page.lang), site.url("home", page.lang)))
    return list(reversed(trail))


def breadcrumbs(site, page):
    trail = breadcrumb_trail(site, page)
    if len(trail) < 2:
        return ""
    items = []
    for label, url in trail[:-1]:
        items.append(f'<li><a href="{attr(url)}">{esc(label)}</a></li>')
    items.append(f'<li><span aria-current="page">{esc(trail[-1][0])}</span></li>')
    return f'<nav aria-label="{attr(site.t("breadcrumb_aria", page.lang))}"><ol class="breadcrumb">{"".join(items)}</ol></nav>'


def faq_groups(faq):
    """[(group_name_or_None, [qa, ...])] in order of first appearance."""
    order, by = [], {}
    for qa in faq:
        name = qa.get("group") or None
        if name not in by:
            by[name] = []
            order.append(name)
        by[name].append(qa)
    return [(name, by[name]) for name in order]


def faq_section(site, page, faq):
    """FAQ block. Questions may carry "group": the block is then split into titled groups.

    On the dedicated FAQ page (template "faq") the page title already says what this is, so the groups become
    the <h2> headings and the block has no header of its own."""
    lang = page.lang
    dedicated = page.template == "faq"
    groups = faq_groups(faq)
    grouped = any(name for name, _ in groups)
    group_level = 2 if dedicated else 3
    q_level = group_level + 1 if grouped else 3

    def item(qa):
        answer = qa["a"] if qa["a"].lstrip().startswith("<") else "<p>" + qa["a"] + "</p>"
        return (f'<details class="faq-item"><summary><h{q_level}>{esc(qa["q"])}</h{q_level}></summary>'
                f'<div class="faq-answer">{answer}</div></details>')

    if grouped:
        blocks, nav = [], []
        for name, items in groups:
            label = name or site.t("faq_other", lang)
            gid = "faq-" + (slugify(label) or "inne")
            nav.append(f'<li><a href="#{attr(gid)}">{esc(label)}</a></li>')
            blocks.append(
                f'<div class="faq-group" id="{attr(gid)}"><h{group_level} class="faq-group-title">{esc(label)}</h{group_level}>'
                f'<div class="faq">{"".join(item(qa) for qa in items)}</div></div>')
        inner = "".join(blocks)
        if dedicated:
            inner = (f'<nav class="faq-nav" aria-label="{attr(site.t("faq_nav", lang))}"><ul class="chips">{"".join(nav)}</ul></nav>'
                     + inner)
    else:
        inner = f'<div class="faq">{"".join(item(qa) for qa in faq)}</div>'
    if dedicated:
        return f'<section class="section" id="faq"><div class="container container--narrow">{inner}</div></section>'
    title = page.get("faq_title") or site.t("faq_title", lang)
    return (
        f'<section class="section section--alt" id="faq" aria-labelledby="faq-h"><div class="container">'
        f'<header class="section-header"><p class="section-eyebrow">{esc(site.t("faq_eyebrow", lang))}</p>'
        f'<h2 class="section-title" id="faq-h">{esc(title)}</h2></header>'
        f'{inner}</div></section>')


def link_cards(site, lang, keys, level=3, kicker=None):
    cards = []
    for key in keys:
        target = site.listed(key, lang)
        if target is None:
            continue
        kick = target.get("card_kicker") or kicker
        kick_html = f'<p class="card-kicker">{esc(kick)}</p>' if kick else ""
        text = target.get("card_text") or target.meta["description"]
        cards.append(
            f'<li class="link-card">{kick_html}<h{level} class="card-title"><a class="stretched" href="{attr(target.url)}">{esc(target.get("card_title") or target.nav_label)}</a></h{level}>'
            f'<p class="card-text">{esc(text)}</p>'
            f'<span class="card-more" aria-hidden="true">{esc(site.t("more", lang))}{icon("arrow-right", "")}</span></li>')
    grid = "link-grid link-grid--2" if len(cards) in (2, 4) else "link-grid"      # four cards: 2 × 2, not 3 + 1
    return f'<ul class="{grid}">{"".join(cards)}</ul>' if cards else ""


def related_section(site, page, keys):
    cards = link_cards(site, page.lang, keys)
    if not cards:
        return ""
    return (
        f'<section class="section" aria-labelledby="related-h"><div class="container">'
        f'<header class="section-header"><h2 class="section-title" id="related-h">{esc(site.t("related_title", page.lang))}</h2></header>'
        f'{cards}</div></section>')


def company_data(site, lang):
    c = site.cfg
    a = c["address"]
    labels = {
        "pl": ["Firma", "Adres siedziby", "NIP", "REGON", "KRS", "Sąd rejestrowy", "Kapitał akcyjny", "E-mail", "Telefon"],
        "en": ["Company name", "Registered office", "Tax ID (NIP)", "Statistical number (REGON)", "KRS (National Court Register)", "Registry court", "Share capital", "Email", "Phone"],
    }[lang]
    rows = [
        (labels[0], esc(c["legal_name"])),
        (labels[1], esc(f'{a["street"]}, {a["postal_code"]} {a["city"]}, {a["country"][lang]}')),
        (labels[2], esc(c["nip"])), (labels[3], esc(c["regon"])), (labels[4], esc(c["krs"])),
    ]
    if c["flags"].get("show_court_capital"):
        rows += [(labels[5], esc(c["court"][lang])), (labels[6], esc(c["share_capital"][lang]))]
    rows.append((labels[7], f'<a href="mailto:{attr(c["email"])}">{esc(c["email"])}</a>'))
    if c["flags"].get("show_phone"):
        rows.append((labels[8], f'<a href="tel:{attr(c["phone"].replace(" ", ""))}">{esc(c["phone"])}</a>'))
    return '<dl class="data-list">' + "".join(f"<dt>{esc(k)}</dt><dd>{v}</dd>" for k, v in rows) + "</dl>"
