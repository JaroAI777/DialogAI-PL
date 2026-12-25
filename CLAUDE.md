# dialogai.pl – notes for Claude sessions

Static site for DialogAI (brand of DIALOG Prosta Spółka Akcyjna, Poland), served by GitHub Pages from `main`
(Jekyll default; `_config.yml` at the root; never add `.nojekyll`, it would publish `_src/`).

## How the site is built

- Everything visible is generated from `_src/` by `python3 _src/build.py` (Python standard library only).
  Generated files live at the repository root and are committed together with their sources.
  Never edit generated HTML by hand. `python3 _src/build.py --strict` must pass before publishing.
- `_src/pages/<lang>/…html` – page sources (JSON front matter in `<!--meta … -->` + HTML body with `{{…}}`
  shortcodes). File layout mirrors the URLs. The same `key` in `pl` and `en` makes the pages language
  alternates (hreflang).
- `_src/data/` – prices, limits and scope of every package, extras and trainings (`pricing.json`), content of the
  trainings (`programs.json`), offer cards (`offer.json`), company data and flags (`site.json`), navigation (`nav.json`), interface texts (`i18n.json`), key facts for AI
  assistants (`llms.json`, the first lines of `llms.txt`), headlines of the share images (`og_cards.json`, written by `_src/tools/make-og.js`).
- `_src/sitegen/` – generator: `render.py` (pages, head), `components.py` (nav, footer, form, cards, FAQ),
  `schema.py` (JSON-LD graph), `outputs.py` (sitemap, robots, llms.txt, security.txt), `checks.py`
  (build-time quality gates).
- `_src/AUTHORING.md` – format, shortcodes, building blocks and the content rules. Read it before writing pages.

## Rules that must hold

- Nothing invented: no clients, numbers, results, awards, guarantees, team members or capabilities that the
  owner has not supplied. Facts about the offer come from `_src/data/` and existing page text.
- The scope, limits, test sizes, lead times and terms in `pricing.json` are promises to customers. Do not widen them in
  page texts, and ask the owner before changing them.
- Prices only through shortcodes (`{{price:…}}`), also in the title, description, lead and facts of a page. The build
  fails on our own price typed by hand and on an amount that is not in the price data.
- Polish is the primary language; English pages mirror Polish ones.
- Legal pages (privacy policy, terms, GDPR, cookies) are changed only when the owner asks for it.

## Owner decisions (do not change without the owner's explicit request)

- The price pages carry no VAT or net/gross statement beyond the existing ones (training cards, terms). Keep it that
  way: ask the owner before adding one.
- The phone number is not published on the site (`flags.show_phone` in `site.json`).
- Registry court and share capital in the footer are switched by `flags.show_court_capital`.
- `flags.hide_widget_branding` keeps the previous behaviour of the voice widget; changing it is the owner's call.

## Testing without side effects

- Do not submit the contact form in tests: it sends a real e-mail through Formspree.
- Do not start a conversation with the voice assistant: it spends the owner's ElevenLabs credits. Clicking the
  launcher only loads the widget and shows the provider's consent prompt; never accept it.
- The voice widget is pinned to a version with an SRI hash (`site.json`); see README for the update steps.
- Each page inlines only the CSS rules it uses (`purge_css` in `sitegen/util.py`). A class that the script adds
  to an element must appear in `_src/js/site.js` as a plain string, or its rule is treated as unused.
- Class names in the templates are read by text extractors that AI companies use (e.g. trafilatura): `<main>` must keep
  the class `page-content`, content must not sit in elements whose class contains `meta`, `widget`, `banner` and the like
  (`DROPPED_CLASS_RE` in `checks.py`), and text inside `<time>` is lost, so a date stands next to an empty `<time>`.
- `site.json` `csp` is empty on purpose: a Content-Security-Policy may only be switched on together with a
  real test conversation with the voice assistant (the widget loads an audio worklet from a CDN during a call).
