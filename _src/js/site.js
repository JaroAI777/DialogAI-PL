/* DialogAI — skrypt wspólny dla wszystkich stron.
   Źródło: _src/js/site.js (generator kopiuje go do /assets/js/site.js). */
(function () {
  'use strict';
  var doc = document;
  var cfg = (doc.currentScript && doc.currentScript.dataset) || {};
  var nav = doc.getElementById('nav');
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || doc).querySelectorAll(sel)); };
  /* Komunikat, w którym adres e-mail jest klikalnym linkiem */
  var setMessage = function (el, text) {
    var parts = (text || '').split(/([\w.+-]+@[\w-]+(?:\.[\w-]+)+)/);
    el.textContent = '';
    parts.forEach(function (part, i) {
      if (i % 2 === 0) { if (part) el.appendChild(doc.createTextNode(part)); return; }
      var a = doc.createElement('a');
      a.href = 'mailto:' + part;
      a.textContent = part;
      el.appendChild(a);
    });
  };

  /* ---------- Nawigacja: tło po przewinięciu, menu mobilne, podmenu ---------- */
  if (nav) {
    var onScroll = function () { nav.classList.toggle('scrolled', window.scrollY > 50); };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();

    var toggle = doc.getElementById('navToggle');
    var setMenu = function (open) {
      nav.classList.toggle('menu-open', open);
      if (toggle) toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      /* Treść pod otwartym menu nie przyjmuje fokusu ani dotyku */
      $$('main, .footer, #voiceDock').forEach(function (el) { el.inert = open; });
      if (!open) closeSubs();
    };
    var subs = $$('.nav-item.has-sub', nav);
    var closeSubs = function (except) {
      subs.forEach(function (item) {
        if (item === except) return;
        item.classList.remove('open');
        var b = item.querySelector('button.nav-link');
        if (b) b.setAttribute('aria-expanded', 'false');
      });
    };
    var openSub = function (item, open) {
      closeSubs(item);
      item.classList.toggle('open', open);
      var b = item.querySelector('button.nav-link');
      if (b) b.setAttribute('aria-expanded', open ? 'true' : 'false');
    };
    var desktop = window.matchMedia('(min-width: 1200px) and (hover: hover)');
    subs.forEach(function (item) {
      var btn = item.querySelector('button.nav-link');
      var timer;
      if (btn) btn.addEventListener('click', function (e) {
        /* Mysz na komputerze: menu otwiera już najechanie, więc kliknięcie go nie zamyka. Klawiatura i dotyk: przełączanie. */
        var byMouse = desktop.matches && e.detail > 0;
        openSub(item, byMouse ? true : !item.classList.contains('open'));
      });
      item.addEventListener('mouseenter', function () { if (desktop.matches) { clearTimeout(timer); openSub(item, true); } });
      item.addEventListener('mouseleave', function () { if (desktop.matches) { timer = setTimeout(function () { openSub(item, false); }, 160); } });
      item.addEventListener('focusout', function (e) { if (desktop.matches && !item.contains(e.relatedTarget)) openSub(item, false); });
    });
    if (toggle) toggle.addEventListener('click', function () { setMenu(!nav.classList.contains('menu-open')); });
    var wide = window.matchMedia('(min-width: 1200px)');
    if (wide.addEventListener) wide.addEventListener('change', function () { setMenu(false); });
    doc.addEventListener('click', function (e) {
      if (!nav.contains(e.target)) { if (nav.classList.contains('menu-open')) setMenu(false); else closeSubs(); return; }
      var link = e.target.closest ? e.target.closest('a') : null;
      if (link) setMenu(false);
    });
    doc.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      var opened = nav.querySelector('.nav-item.open button.nav-link');
      if (opened) { closeSubs(); opened.focus(); return; }
      if (nav.classList.contains('menu-open')) { setMenu(false); if (toggle) toggle.focus(); }
    });
  }

  /* ---------- Animacje wejścia ---------- */
  var animated = $$('.animate-on-scroll');
  var reveal = function (el) { el.classList.add('visible'); };
  var io = null;
  if ('IntersectionObserver' in window) {
    io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) { reveal(entry.target); io.unobserve(entry.target); }
      });
    }, { threshold: 0.08, rootMargin: '0px 0px -40px 0px' });
    animated.forEach(function (el) { io.observe(el); });
  } else {
    animated.forEach(reveal);
  }

  /* ---------- Zakładki cennika (wzorzec ARIA tabs) ---------- */
  $$('[role="tablist"]').forEach(function (list) {
    var tabs = $$('[role="tab"]', list);
    var panelOf = function (tab) { return doc.getElementById(tab.getAttribute('aria-controls')); };
    var select = function (tab, focus) {
      tabs.forEach(function (t) {
        var on = t === tab;
        t.setAttribute('aria-selected', on ? 'true' : 'false');
        t.tabIndex = on ? 0 : -1;
        var p = panelOf(t);
        if (p) p.classList.toggle('is-hidden', !on);
      });
      var panel = panelOf(tab);
      if (panel) $$('.animate-on-scroll', panel).forEach(reveal);
      if (focus) tab.focus();
    };
    tabs.forEach(function (tab, i) {
      tab.addEventListener('click', function () { select(tab, false); });
      tab.addEventListener('keydown', function (e) {
        var next = null;
        if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = tabs[(i + 1) % tabs.length];
        else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = tabs[(i - 1 + tabs.length) % tabs.length];
        else if (e.key === 'Home') next = tabs[0];
        else if (e.key === 'End') next = tabs[tabs.length - 1];
        if (next) { e.preventDefault(); select(next, true); }
      });
    });
    /* Link do pakietu w ukrytej zakładce (np. /#voiceassist-starter) otwiera właściwą zakładkę */
    var fromHash = function () {
      var id;
      try { id = decodeURIComponent(location.hash.slice(1)); } catch (e) { return; }
      if (!id) return;
      var target = doc.getElementById(id);
      if (!target) return;
      tabs.forEach(function (tab) {
        var p = panelOf(tab);
        if (p && (p === target || p.contains(target)) && tab.getAttribute('aria-selected') !== 'true') {
          select(tab, false);
          target.scrollIntoView();
        }
      });
    };
    window.addEventListener('hashchange', fromHash);
    fromHash();
  });

  /* ---------- Formularz kontaktowy ---------- */
  var form = doc.getElementById('contactForm');
  if (form) {
    var service = form.querySelector('#service');
    var message = form.querySelector('#message');
    var autoMsg = '';
    /* Wejście z linku z oznaczeniem źródła (np. ChatGPT dopisuje utm_source=chatgpt.com): oznaczenie trafia do wiadomości
       razem z adresem podstrony. Nic nie jest zapisywane w przeglądarce. */
    var origin = /[?&](utm_source=[\w.%-]{1,60})/.exec(location.search);
    var pageField = form.querySelector('[name="page"]');
    if (origin && pageField) pageField.value += '?' + origin[1];
    /* Przyciski „Umów konsultację” przy pakietach wstępnie wypełniają formularz */
    doc.addEventListener('click', function (e) {
      var el = e.target.closest ? e.target.closest('[data-service],[data-msg],a[href$="#kontakt"]') : null;
      if (!el || form.contains(el)) return;
      if (form.classList.contains('is-sent')) {   /* po wysłaniu można napisać ponownie */
        form.classList.remove('is-sent');
        form.style.minHeight = '';
        say('');
      }
      if (service && el.dataset.service) service.value = el.dataset.service;
      if (message && el.dataset.msg && (message.value === '' || message.value === autoMsg)) {
        message.value = el.dataset.msg;
        autoMsg = el.dataset.msg;
      }
    });
    var status = form.querySelector('.cf-status');
    var btn = form.querySelector('.cf-btn');
    var say = function (text, cls) {
      status.className = 'cf-status' + (cls ? ' ' + cls : '');
      setMessage(status, text);
      if (cls) status.scrollIntoView({ block: 'nearest', behavior: 'instant' });
    };
    var sending = false;
    if (window.fetch && window.FormData) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        if (sending) return;
        sending = true;
        btn.setAttribute('aria-disabled', 'true');   /* nie „disabled”: przycisk zachowuje fokus klawiatury */
        say(form.dataset.sending);
        var abort = window.AbortController ? new AbortController() : null;
        var timer = setTimeout(function () { if (abort) abort.abort(); }, 15000);
        fetch(form.action, { method: 'POST', body: new FormData(form), headers: { Accept: 'application/json' }, signal: abort ? abort.signal : undefined })
          .then(function (r) {
            if (!r.ok) throw new Error('HTTP ' + r.status);
            form.reset();
            autoMsg = '';
            form.style.minHeight = form.offsetHeight + 'px';   /* strona się nie skraca, więc komunikat nie ucieka z ekranu */
            form.classList.add('is-sent');
            say(form.dataset.ok, 'ok');
            status.tabIndex = -1;
            status.focus({ preventScroll: true });
          })
          .catch(function (e) { say(e && e.name === 'AbortError' ? form.dataset.late : form.dataset.err, 'err'); })
          .then(function () {
            clearTimeout(timer);
            sending = false;
            btn.removeAttribute('aria-disabled');
          });
      });
    }
  }

  /* ---------- Asystent głosowy (ElevenLabs) ----------
     Widżet dostawcy jest duży (ok. 0,5 MB) i łączy się z zewnętrznymi serwerami, dlatego strona pokazuje
     własny, lekki przycisk, a właściwy widżet wczytuje dopiero po kliknięciu. */
  var agentId = cfg.voiceAgent;
  var widgetSrc = cfg.voiceSrc;
  var dock = doc.getElementById('voiceDock');
  var dockMsg = dock ? dock.querySelector('.voice-dock-msg') : null;
  /* Pasek asystenta ustępuje miejsca: znika, gdy na ekranie jest formularz albo koniec stopki z danymi firmy, a na małym
     ekranie także przy przyciskach z nagłówka strony i danych kontaktowych. Przyciski strony głównej są na środku, więc pasek
     zasłaniałby je też na laptopie (obok nich i tak jest link do asystenta). Dla formularza reguła CSS oparta na fokusie nie
     wystarcza: przy naciśnięciu „Wyślij” fokus opuszcza pole i pasek wracałby prosto pod palec. */
  var placeDock = function () {};
  if (dock && 'IntersectionObserver' in window) {
    var small = window.matchMedia('(max-width: 768px), (max-height: 520px)');
    var laptop = window.matchMedia('(max-width: 1400px)');
    var onScreen = [];
    placeDock = function () {
      var talking = dock.classList.contains('is-loading') || dock.classList.contains('is-error');
      dock.classList.toggle('is-away', onScreen.some(function (el) {
        return el.matches('#contactForm, .footer-bottom') || (!talking && (small.matches || (laptop.matches && el.matches('.hero-actions'))));
      }));
    };
    var dockWatch = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        onScreen = onScreen.filter(function (el) { return el !== entry.target; });
        if (entry.isIntersecting) onScreen.push(entry.target);
      });
      placeDock();
    });
    $$('#contactForm, .footer-bottom, .contact-details, .hero-actions, .page-actions').forEach(function (el) { dockWatch.observe(el); });
  }
  var widgetState = 0; /* 0 = nie wczytany, 1 = wczytywanie, 2 = gotowy, 3 = błąd */
  var pending = null;  /* 'call' albo 'text' — co kliknąć, gdy widżet będzie gotowy */
  var widgetEl = null;
  var widgetButtons = function () {
    return widgetEl && widgetEl.shadowRoot ? $$('button', widgetEl.shadowRoot) : [];
  };
  var pickButton = function (mode) {
    var buttons = widgetButtons();
    if (!buttons.length) return null;
    if (mode !== 'text') return buttons[0];
    for (var i = 0; i < buttons.length; i += 1) {
      if (/wiadomo|message|text|chat|czat/i.test(buttons[i].getAttribute('aria-label') || '')) return buttons[i];
    }
    return null;
  };
  var tuneWidget = function () {
    /* Położenie widżetu (i — jeśli tak ustawiono w _src/data/site.json — ukrycie podpisu dostawcy) */
    if (!widgetEl || !widgetEl.shadowRoot) return false;
    if (widgetEl.shadowRoot.querySelector('#dfix')) return true;
    var css = '@media(min-width:769px){.overlay{align-items:flex-end!important;padding-right:20px!important;padding-bottom:20px!important}}';
    if (cfg.voiceBrand === 'hide') {
      css += ' a[href*="elevenlabs.io"]{display:none!important} span.opacity-30{display:none!important} p:has(a[href*="elevenlabs"]){display:none!important} p.whitespace-nowrap:last-child{display:none!important}';
    }
    var st = doc.createElement('style');
    st.id = 'dfix';
    st.textContent = css;
    widgetEl.shadowRoot.appendChild(st);
    return true;
  };
  var dockState = function (name) {
    if (!dock) return;
    dock.classList.toggle('is-loading', name === 'loading');
    dock.classList.toggle('is-error', name === 'error');
    $$('button', dock).forEach(function (b) { b.setAttribute('aria-disabled', name === 'loading' ? 'true' : 'false'); });
    setMessage(dockMsg, name === 'loading' ? dock.dataset.loading : name === 'error' ? dock.dataset.error : '');
    placeDock();
  };
  var widgetFailed = function () {
    widgetState = 3;
    pending = null;
    if (widgetEl) widgetEl.remove();
    widgetEl = null;
    dockState('error');
    /* Komunikat o błędzie znika, gdy ktoś czyta dalej: na telefonie zasłaniałby treść na każdym ekranie */
    var from = window.scrollY;
    var readOn = function () {
      if (widgetState === 3 && Math.abs(window.scrollY - from) < window.innerHeight / 2) return;
      window.removeEventListener('scroll', readOn);
      if (widgetState === 3) dockState('');
    };
    window.addEventListener('scroll', readOn, { passive: true });
  };
  var loadWidget = function () {
    if (widgetState === 1 || widgetState === 2 || !agentId || !widgetSrc) return;
    widgetState = 1;
    dockState('loading');
    widgetEl = doc.createElement('elevenlabs-convai');
    widgetEl.setAttribute('agent-id', agentId);
    /* Losowy identyfikator na jedną wizytę: bez niego widżet sam wylicza trwały „odcisk” przeglądarki */
    widgetEl.setAttribute('user-id', (window.crypto && crypto.randomUUID) ? crypto.randomUUID()
      : 'v-' + Date.now() + '-' + Math.random().toString(16).slice(2));
    doc.body.appendChild(widgetEl);
    var previous = doc.getElementById('voiceWidgetScript');
    if (previous) previous.remove();
    var s = doc.createElement('script');
    s.id = 'voiceWidgetScript';
    s.src = widgetSrc;
    s.async = true;
    if (cfg.voiceSri) { s.integrity = cfg.voiceSri; s.crossOrigin = 'anonymous'; }
    s.onerror = widgetFailed;
    doc.body.appendChild(s);
    var tries = 0;
    var iv = setInterval(function () {
      if (widgetState !== 1) { clearInterval(iv); return; }
      tries += 1;
      tuneWidget();
      if (widgetButtons().length) {
        clearInterval(iv);
        widgetState = 2;
        dockState('');
        var target = pickButton(pending);
        pending = null;
        /* Fokus klawiatury przechodzi z naszego paska na przycisk widżetu */
        if (target && dock && dock.contains(doc.activeElement)) target.focus({ preventScroll: true });
        if (dock) dock.hidden = true;
        if (target) target.click();
      } else if (tries > 80) { /* 20 s */
        clearInterval(iv);
        widgetFailed();
      }
    }, 250);
  };
  /* Długie tabele na szerokim ekranie: przeglądarka bez ::details-content nie pokaże ich samym stylem */
  if (window.matchMedia('(min-width: 701px)').matches && !(window.CSS && CSS.supports && CSS.supports('selector(::details-content)'))) {
    $$('.fold').forEach(function (d) { d.open = true; });
  }
  window.openVoiceAgent = function (mode) {
    mode = mode === 'text' ? 'text' : 'call';
    if (widgetState === 2) {
      var target = pickButton(mode);
      if (target) target.click();
      return;
    }
    pending = mode;
    loadWidget();
  };
  doc.addEventListener('click', function (e) {
    var el = e.target.closest ? e.target.closest('[data-voice]') : null;
    if (!el) return;
    e.preventDefault();
    window.openVoiceAgent(el.getAttribute('data-voice'));
  });
  /* Plik dotarł po upływie limitu 4 s: strona przeszła już na wersję bez skryptu, więc przywracamy pełną, bez animacji wejścia */
  if (doc.documentElement.className !== 'js') {
    animated.forEach(reveal);
    doc.documentElement.className = 'js';
  }
  /* Musi być ostatnią instrukcją: skrypt w <head> poznaje po niej, że cały plik wykonał się bez błędu */
  window.dialogaiReady = true;
})();
