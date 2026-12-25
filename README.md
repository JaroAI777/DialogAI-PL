# dialogai.pl

Kod strony [dialogai.pl](https://dialogai.pl) – DialogAI: chatboty AI, voiceboty AI, automatyzacja procesów
i szkolenia AI dla firm. Stronę publikuje GitHub Pages z gałęzi `main` tego repozytorium.

## Najważniejsza zasada

Pliki HTML w katalogu głównym (`index.html`, `cennik/index.html` itd.) są **generowane** ze źródeł w katalogu
`_src/`. Nie edytuj ich ręcznie i nie wgrywaj całych plików `index.html` przez stronę GitHuba – przy następnym
budowaniu takie zmiany zostaną nadpisane. Zmieniaj źródła, a potem zbuduj stronę:

```
python3 _src/build.py
```

Wystarczy Python 3.8 lub nowszy, bez żadnych dodatkowych bibliotek. Do repozytorium trafiają razem: zmienione
źródła i wygenerowane pliki.

## Co gdzie zmienić

| Co chcesz zmienić | Plik |
|---|---|
| ceny, limity i zakres pakietów, dodatki, szkolenia | `_src/data/pricing.json` |
| program szkoleń: bloki zajęć, efekty, ćwiczenia, materiały | `_src/data/programs.json` |
| opisy usług i gotowych rozwiązań, etapy współpracy | `_src/data/offer.json` |
| dane firmy, e-mail, ustawienia (np. widoczność telefonu) | `_src/data/site.json` |
| menu i stopka | `_src/data/nav.json` |
| najważniejsze fakty dla asystentów AI (początek pliku `llms.txt`) | `_src/data/llms.json` |
| napisy na przyciskach i w formularzu | `_src/data/i18n.json` |
| treść stron | `_src/pages/pl/…` i `_src/pages/en/…` |
| wygląd | `_src/styles/` |
| skrypty (menu, formularz, asystent głosowy) | `_src/js/site.js` |

Jak pisać strony (format pliku, znaczniki, gotowe klocki, zasady treści): [`_src/AUTHORING.md`](_src/AUTHORING.md).

Wszystkie ceny – pakietów, gotowych rozwiązań, dodatków i szkoleń – wpisuje się tylko w `_src/data/pricing.json`. Strony,
tabele, dane strukturalne i pliki `llms.txt` biorą je stamtąd, więc cena zmieniona w jednym miejscu zmienia się wszędzie.
Koszt pierwszych 12 miesięcy i rachunek przy różnym ruchu liczy generator. Wyjątek: obliczenia w poradnikach są wpisane
ręcznie. Po zmianie ceny budowanie zatrzyma się i wskaże poradniki do przeliczenia (pole `calculated_from` w nagłówku pliku).

Zmieniając cenę albo zakres pakietu, sprawdź też opis na stronie usługi i w FAQ: liczby wstawiają się same, ale zdania
o tym, co pakiet zawiera, pisze człowiek.

## Co generator robi sam

- wspólne menu, stopka, formularz kontaktowy, okruszki nawigacyjne;
- znaczniki dla wyszukiwarek: tytuł, opis, adres kanoniczny, wersje językowe (hreflang), Open Graph;
- dane strukturalne JSON-LD (organizacja, usługi, oferty, szkolenia, FAQ, okruszki) – tylko z tym, co widać na danej
  stronie; cena albo pytanie, którego na stronie nie ma, zatrzymuje budowanie;
- `sitemap.xml`, `robots.txt`, `llms.txt`, `llms-full.txt`, `site.webmanifest`, `.well-known/security.txt`,
  plik klucza IndexNow;
- style i skrypt: każda strona dostaje wbudowane tylko te reguły CSS, których faktycznie używa (reszta jest
  odcinana przy budowaniu), a skrypt jest zmniejszany. Uwaga dla programisty: klasa, którą skrypt dodaje do
  elementu, musi występować w `_src/js/site.js` jako zwykły napis – inaczej jej styl zostanie uznany za nieużywany;
- kontrola jakości – budowanie zostaje przerwane, gdy np. strona ma dwa nagłówki H1, link prowadzi donikąd,
  dwie strony mają ten sam tytuł, w treści pojawia się kwota, której nie ma w cenniku, kluczowa strona (strona
  główna, usługi, cennik, kontakt, o nas) zniknęłaby z wyszukiwarek, w repozytorium leży plik HTML spoza generatora
  albo strona wczytywałaby plik z obcego serwera, za ciężki obrazek (ponad 100 kB) lub za ciężkie czcionki.

Przed publikacją warto uruchomić wersję ścisłą, która zatrzymuje się także na ostrzeżeniach:

```
python3 _src/build.py --strict
```

Polecenie `python3 _src/build.py --check` niczego nie zapisuje – sprawdza tylko, czy opublikowane pliki
zgadzają się ze źródłami.

## Publikacja

1. Zmień źródła w `_src/`, uruchom `python3 _src/build.py`.
2. Obejrzyj stronę lokalnie: `python3 -m http.server 8000` w katalogu głównym i adres `http://localhost:8000/`.
3. Zatwierdź zmiany (źródła i wygenerowane pliki razem) i wyślij je na gałąź `main` – najlepiej przez pull request.
4. GitHub Pages opublikuje stronę w ciągu kilku minut.

Hosting to GitHub Pages z domyślnym Jekyllem. Ustawienia są w `_config.yml`. **Nie dodawaj pliku `.nojekyll`** –
opublikowałby katalog `_src/` ze źródłami.

Po każdej zmianie GitHub sam uruchamia dwa automaty (zakładka **Actions** w repozytorium):

- **Sprawdzenie strony** – porównuje opublikowane pliki ze źródłami i uruchamia kontrole jakości. Czerwony znak
  przy zmianie oznacza, że ktoś poprawił gotowy plik ręcznie zamiast źródła albo w źródle jest błąd lub ostrzeżenie
  (np. za długi tytuł). Wiersze „PRZYPOMNIENIE” nie zmieniają koloru znaku.
- **IndexNow** – po publikacji zgłasza do wyszukiwarek, które obsługują IndexNow (m.in. Bing), strony nowe, usunięte
  i te, w których zmieniła się treść (sama zmiana wyglądu lub skryptu się nie liczy).
  Google z tego nie korzysta – dla Google służy `sitemap.xml` i Search Console.

## Poradniki (baza wiedzy)

Poradniki leżą w `_src/pages/pl/wiedza/`. Nowy poradnik to nowy plik z `"template": "article"`
i `"parent": "knowledge"` – sam pojawi się na stronie `/wiedza/`, w mapie strony i w `llms.txt`. Każdy poradnik
ma datę publikacji i aktualizacji (`published`, `updated`), ramkę „W skrócie” na początku i listę źródeł na
końcu. Gdy zmieniają się przepisy albo ceny na rynku, popraw treść i ustaw nową datę `updated`.

## Obrazki do udostępniania linków

Obrazek, który pokazuje się po wklejeniu linku np. na LinkedInie lub w komunikatorze (1200 × 630 px), powstaje
z tytułu strony: `node _src/tools/make-og.js` (wymaga Node.js i Playwright). Pliki trafiają do `assets/og/`.
Po dodaniu strony albo zmianie jej tytułu uruchom to polecenie i zbuduj stronę ponownie. Strona bez własnego
obrazka dostaje obrazek domyślny. Polecenie zapisuje też hasła z plansz w `_src/data/og_cards.json`: generator robi
z nich opis obrazka i ostrzega, gdy plansza pokazuje stary nagłówek.

## Asystent głosowy

Pasek asystenta sam ustępuje miejsca: znika, gdy na ekranie jest formularz, a na telefonie także przyciski z nagłówka
strony i dane kontaktowe. Widżet dostawcy wczytuje się dopiero po kliknięciu.

Przycisk „Rozpocznij rozmowę” wczytuje widżet ElevenLabs dopiero po kliknięciu. Wersja widżetu jest przypięta,
a jego plik sprawdzany sumą kontrolną (SRI) – ustawienia w `_src/data/site.json`: `voice_widget_version`,
`voice_widget_src`, `voice_widget_sri`, `voice_agent_id`.

Aktualizacja widżetu do nowej wersji:

1. sprawdź numer najnowszej wersji pakietu `@elevenlabs/convai-widget-embed`;
2. pobierz plik `https://unpkg.com/@elevenlabs/convai-widget-embed@WERSJA/dist/index.js` i policz sumę:
   `openssl dgst -sha384 -binary index.js | openssl base64 -A`;
3. wpisz wersję, adres i `sha384-…` do `_src/data/site.json`, zbuduj stronę i kliknij przycisk na stronie,
   żeby sprawdzić, czy asystent się otwiera.

Co jakiś czas warto sprawdzić, czy asystent nadal działa – przypięta wersja nie aktualizuje się sama.

## Formularz kontaktowy

Formularz wysyła wiadomości przez Formspree (adres w `_src/data/site.json`, pole `form_endpoint`).
Przy testach nie wysyłaj formularza bez potrzeby – każda wysyłka to prawdziwy e-mail.
W wiadomości pole `page` to adres podstrony (z oznaczeniem `utm_source`, jeśli było w linku), a `source` – odpowiedź
na nieobowiązkowe pytanie „Skąd o nas wiesz?”.

## Pliki spoza generatora

`CNAME` (domena), `_config.yml` (ustawienia publikacji), ikony (`favicon*`, `apple-touch-icon.png`,
`android-chrome-*.png`, `icon-maskable-512.png`), `assets/fonts/`, `assets/img/`, `assets/og/` oraz `email/` (podpis do poczty) są
zwykłymi plikami – generator ich nie zmienia.

`toto.png` w katalogu głównym to oryginał logo (826 × 230 px). Powstały z niego pliki `assets/img/logo-dialogai*.png`;
zostaje też dlatego, że mogą do niego prowadzić stare linki.
