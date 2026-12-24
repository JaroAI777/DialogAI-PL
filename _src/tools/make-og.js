#!/usr/bin/env node
/*
 * Obrazki podglądu linków (Open Graph, 1200×630) dla stron dialogai.pl.
 *
 *   node _src/tools/make-og.js            # wszystkie strony
 *   node _src/tools/make-og.js home faq   # tylko strony o podanych kluczach
 *
 * Wymaga Node.js i pakietu "playwright" z przeglądarką Chromium (narzędzie deweloperskie – strona
 * go nie potrzebuje). Wynik: assets/og/<klucz>-<język>.jpg oraz assets/og/default-<język>.jpg.
 * Po uruchomieniu zbuduj stronę ponownie: python3 _src/build.py
 */
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const SRC = path.resolve(__dirname, '..');
const ROOT = path.resolve(SRC, '..');
const OUT = path.join(ROOT, 'assets', 'og');
const SKIP_TEMPLATES = new Set(['legal', 'notfound', 'redirect']);
const KICKERS = {
  pl: { home: 'DialogAI', pricing: 'Cennik', about: 'O firmie', contact: 'Kontakt', faq: 'FAQ', hub: 'Baza wiedzy', article: 'Poradnik', service: 'Usługa', page: 'DialogAI' },
  en: { home: 'DialogAI', pricing: 'Pricing', about: 'About', contact: 'Contact', faq: 'FAQ', hub: 'Knowledge base', article: 'Guide', service: 'Service', page: 'DialogAI' },
};
const TAGLINE = {
  pl: 'Chatboty AI · Voiceboty · Automatyzacja · Szkolenia AI',
  en: 'AI chatbots · Voicebots · Automation · AI training',
};
const DEFAULT_TITLE = {
  pl: 'Chatboty AI, voiceboty i automatyzacja procesów dla firm',
  en: 'AI chatbots, voicebots and process automation for business',
};

function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    return entry.isDirectory() ? walk(full) : full.endsWith('.html') ? [full] : [];
  });
}

function readPages() {
  return walk(path.join(SRC, 'pages')).map((file) => {
    const match = fs.readFileSync(file, 'utf8').match(/^<!--meta\s*(\{[\s\S]*?\})\s*-->/);
    if (!match) throw new Error('Brak nagłówka meta: ' + file);
    return JSON.parse(match[1]);
  });
}

const dataUri = (file, mime) => `data:${mime};base64,` + fs.readFileSync(file).toString('base64');

function html(card) {
  const fonts = path.join(ROOT, 'assets', 'fonts');
  const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  return `<!DOCTYPE html><html lang="${card.lang}"><head><meta charset="utf-8"><style>
@font-face{font-family:Sora;src:url(${dataUri(path.join(fonts, 'sora-var.woff2'), 'font/woff2')}) format('woff2');font-weight:100 800}
@font-face{font-family:Jakarta;src:url(${dataUri(path.join(fonts, 'plus-jakarta-sans-var.woff2'), 'font/woff2')}) format('woff2');font-weight:200 800}
*{margin:0;padding:0;box-sizing:border-box}
body{width:1200px;height:630px;overflow:hidden;font-family:Jakarta,sans-serif;color:#fff;
 background:linear-gradient(135deg,#0a1628 0%,#1a365d 50%,#1e40af 100%);position:relative}
.grid{position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.045) 1px,transparent 1px);background-size:48px 48px}
.glow{position:absolute;width:640px;height:640px;border-radius:50%;right:-180px;top:-260px;background:#3b82f6;filter:blur(130px);opacity:.42}
.glow2{position:absolute;width:420px;height:420px;border-radius:50%;left:-140px;bottom:-240px;background:#60a5fa;filter:blur(120px);opacity:.22}
.wrap{position:absolute;inset:0;padding:64px 72px;display:flex;flex-direction:column}
.logo{background:#fff;border-radius:18px;padding:14px 22px;align-self:flex-start;display:flex;box-shadow:0 20px 40px -12px rgba(0,0,0,.35)}
.logo img{height:58px;width:auto;display:block}
.mid{flex:1;display:flex;flex-direction:column;justify-content:center;padding-top:8px}
.kicker{font-size:24px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:#bfdbfe;margin-bottom:22px}
h1{font-family:Sora,sans-serif;font-weight:800;line-height:1.12;letter-spacing:-.01em;max-width:1010px;text-wrap:balance}
.foot{display:flex;align-items:center;justify-content:space-between;font-size:25px;color:rgba(255,255,255,.86);border-top:1px solid rgba(255,255,255,.2);padding-top:26px}
.foot b{font-family:Sora,sans-serif;font-weight:700;color:#fff;font-size:28px}
</style></head><body><div class="grid"></div><div class="glow"></div><div class="glow2"></div>
<div class="wrap"><div class="logo"><img src="${dataUri(path.join(ROOT, 'assets', 'img', 'logo-dialogai-600.png'), 'image/png')}" alt=""></div>
<div class="mid"><p class="kicker">${esc(card.kicker)}</p><h1 id="t">${esc(card.title)}</h1></div>
<div class="foot"><b>dialogai.pl</b><span>${esc(TAGLINE[card.lang])}</span></div></div></body></html>`;
}

(async () => {
  const only = new Set(process.argv.slice(2));
  const cards = [];
  for (const lang of ['pl', 'en']) {
    cards.push({ file: `default-${lang}.jpg`, key: 'default', lang, kicker: 'DialogAI', title: DEFAULT_TITLE[lang] });
  }
  for (const meta of readPages()) {
    const template = meta.template || 'page';
    if (SKIP_TEMPLATES.has(template) || meta.noindex) continue;
    const title = meta.og_title || meta.h1 || meta.title.replace(/\s*\|\s*DialogAI\s*$/, '');
    const kicker = meta.kicker || (KICKERS[meta.lang] || KICKERS.pl)[template] || 'DialogAI';
    cards.push({ file: `${meta.key}-${meta.lang}.jpg`, key: meta.key, lang: meta.lang, kicker, title });
  }
  const todo = cards.filter((card) => !only.size || only.has(card.key));
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  for (const card of todo) {
    await page.setContent(html(card), { waitUntil: 'load' });
    await page.evaluate(async () => {
      await document.fonts.ready;
      const title = document.getElementById('t');
      let size = 72;
      title.style.fontSize = size + 'px';
      while (size > 40 && title.getBoundingClientRect().height > 250) {
        size -= 2;
        title.style.fontSize = size + 'px';
      }
    });
    await page.screenshot({ path: path.join(OUT, card.file), type: 'jpeg', quality: 86 });
    console.log('assets/og/' + card.file);
  }
  await browser.close();
  // Hasła na planszach dla generatora strony: opis obrazka (og:image:alt) i kontrola, czy plansza jest aktualna.
  const record = path.join(SRC, 'data', 'og_cards.json');
  const known = JSON.parse(fs.readFileSync(record, 'utf8'));
  for (const card of todo) known[card.file] = card.title;
  const names = Object.keys(known).sort();
  fs.writeFileSync(record, JSON.stringify(Object.fromEntries(names.map((name) => [name, known[name]])), null, 2) + '\n');
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
