# Jak pisać i zmieniać strony dialogai.pl

Ten dokument opisuje źródła strony w katalogu `_src/`. Pliki HTML w katalogu głównym repozytorium są
**generowane** — nie edytuj ich ręcznie. Zmień źródło i uruchom `python3 _src/build.py`.

## 1. Plik strony

Każda strona to jeden plik w `_src/pages/<język>/…html`: nagłówek `<!--meta { JSON } -->`, a pod nim treść
(HTML ze znacznikami `{{…}}`). Nawigację, okruszki, nagłówek strony (H1, lead), stopkę, formularz kontaktowy,
`<head>`, dane strukturalne (JSON-LD), mapę strony i pliki `llms.txt` generator dodaje sam.

```html
<!--meta
{
  "key": "service-chatbots",            // stały identyfikator strony (ten sam w PL i EN = wersje językowe)
  "lang": "pl",
  "url": "/chatboty-ai/",               // adres; kończy się ukośnikiem
  "template": "service",                // home | page | service | article | hub | faq | about | contact | legal | notfound | redirect
  "title": "…",                         // <title>, do 60 znaków, kończy się „| DialogAI”
  "description": "…",                   // meta description, 120–155 znaków, zwykły tekst
  "h1": "…",                            // nagłówek H1 (zwykły tekst)
  "kicker": "Usługa",                   // mały napis nad H1 (opcjonalnie)
  "lead": "…",                          // 1–3 zdania pod H1: definicja + dla kogo + cena/czas (zwykły tekst)
  "facts": ["wdrożenie w 2–3 tygodnie"],  // 2–4 krótkie „pigułki” pod leadem (opcjonalnie, zwykły tekst)
  "nav_label": "Chatboty AI",           // nazwa w menu, okruszkach i kartach linków
  "breadcrumb": "…",                    // krótsza nazwa w okruszkach (opcjonalnie)
  "parent": "service-chatbots",         // klucz strony nadrzędnej (okruszki), opcjonalnie
  "order": 2,                           // kolejność wśród stron podrzędnych tej samej strony (opcjonalnie)
  "updated": "2026-12-24",              // data ostatniej zmiany treści (wymagana)
  "published": "2026-12-24",            // tylko artykuły
  "contact_service": "chatbot",         // wstępny wybór w formularzu: chatbot | voicebot | automation | training | other; dobiera też nagłówek sekcji kontaktu
  "contact_heading": "…",               // opcjonalnie własny nagłówek sekcji kontaktu (łamanie wiersza: <br>)
  "actions": [{"label": "Zobacz cennik", "href": "key:pricing", "style": "secondary"}],   // przyciski pod leadem; href: „#kotwica”, „key:klucz strony” albo „email”; false = brak
  "related": ["pricing", "faq"],        // karty „Zobacz też” na dole (klucze stron)
  "faq": [ {"q": "Pytanie?", "a": "<p>Odpowiedź w HTML.</p>"} ],   // opcjonalnie "group": "Nazwa grupy" (strona FAQ)
  "schema": {"type": "Service", "service_type": "Wdrożenie chatbota AI"}   // oferty i ceny generator dobiera sam; strona szkolenia: {"type": "Course", "course": "ai-w-hr"}
}
-->
<section class="section"> … </section>
```

W JSON nie ma komentarzy (powyższe `//` to tylko objaśnienia). `title`, `description`, `card_text`, `lead`, `facts`, `h1`
i pytania FAQ to zwykły tekst bez HTML. W pierwszych pięciu działa jeden znacznik: cena `{{price:…}}`. Odpowiedzi FAQ (`a`) to HTML i mogą zawierać znaczniki.
To samo pytanie może stać tylko na jednej stronie w danym języku – powtórka zatrzymuje budowanie.

Pod nagłówkiem stron usług i cennika generator sam wypisuje, czyja to oferta (dane z `site.json`), i datę
aktualizacji z pola `updated`; na stronach `page` i prawnych tylko datę. Nie powtarzaj tego w treści.

## 2. Znaczniki `{{…}}`

| Znacznik | Wynik |
|---|---|
| `{{url:klucz}}`, `{{url:klucz#kotwica}}` | adres strony o danym kluczu — **zawsze** tak linkuj strony wewnętrzne: `<a href="{{url:pricing}}">cennik</a>` |
| `{{price:plan.dialogbot-starter.setup}}` / `.monthly` / `.first_year` / `.overage` | wdrożenie, abonament, koszt pierwszych 12 miesięcy i cena ponad limit pakietu z `_src/data/pricing.json` (np. „4 900 PLN”, „od 29 900 PLN”) |
| `{{included:dialogbot-starter}}` | miesięczny limit pakietu, np. „500 rozmów” |
| `{{spec:dialogbot-starter.channels}}` | jedna komórka tabeli porównawczej (klucze: `compare` i `specs` w `pricing.json`) |
| `{{price:service.chatboty}}` | cena „od” usługi (chatboty, voiceboty, szkolenia, automatyzacja) |
| `{{price:extra.analysis}}` | cena usługi dodatkowej (identyfikatory: `extras.items` w `pricing.json`) |
| `{{price:training.ai-w-hr}}`, `{{price:training.ai-w-hr.online}}` | cena szkolenia na miejscu i online |
| `{{pricing_cards:chatbots}}` | karty pakietów (chatbots, voicebots, automation, ready) z przyciskami „Umów konsultację” |
| `{{pricing_table:chatbots}}` | tabela porównawcza pakietów |
| `{{usage_table:chatbots}}` | miesięczny rachunek przy różnym ruchu (chatbots, voicebots), liczony z danych |
| `{{bill_table:docuai}}` | rachunek i koszt pierwszych 12 miesięcy jednego rozwiązania przy różnym ruchu (pole `usage` pakietu; `usage_extra` dodaje kolumnę z usługą dodatkową) |
| `{{extras_table:entry}}`, `{{extras_table:options}}`, `{{extras_table:hour,channel}}` | tabela usług dodatkowych: cała grupa albo wybrane pozycje |
| `{{training_cards}}`, `{{training_cards:id1,id2}}`, `{{training_table}}` | karty / tabela szkoleń |
| `{{programs}}` | wszystkie szkolenia jedno pod drugim (dla języka bez osobnych stron szkoleń) |
| `{{program_facts:id}}`, `{{program_agenda:id}}`, `{{program_list:id.outcomes}}` | na stronie szkolenia: ramka z ceną i czasem, program z minutami, lista (`outcomes`, `exercises`, `tasks`, `keeps`, `needs`) z `_src/data/programs.json` |
| `{{services_grid}}`, `{{products_grid}}`, `{{products_grid:leadbot,docuai}}` | karty usług / gotowych rozwiązań |
| `{{process_steps}}` | 6 etapów współpracy |
| `{{links:klucz1,klucz2,klucz3}}` | karty z linkami do stron |
| `{{children}}` | karty stron podrzędnych (np. artykuły w bazie wiedzy) |
| `{{company_data}}` | dane rejestrowe spółki |
| `{{site:email}}`, `{{site:legal_name_prose}}`, `{{site:krs}}`, `{{site:nip}}` | dane z `_src/data/site.json` (`legal_name_prose` = nazwa spółki w tekście ciągłym: „DIALOG Prosta Spółka Akcyjna”) |
| `{{voice_cta}}` | przycisk „Porozmawiaj z asystentem AI” (uruchamia asystenta głosowego) |
| `{{icon:nazwa}}` | ikona (lista nazw w `_src/sitegen/icons.py`) |
| `{{faq}}` | miejsce na sekcję FAQ z nagłówka (domyślnie trafia na koniec treści) |
| `{{contact_form}}` | miejsce na formularz kontaktowy (domyślnie trafia na koniec strony) |

Strona szkoleń w każdym języku musi mieć `{{training_cards}}` albo `{{programs}}`: do nich prowadzą linki z cennika.

**Naszych cen nigdy nie wpisuj ręcznie** – ani w treści, ani w nagłówku pliku (`title`, `description`, `card_text`,
`lead`, `facts`). Używaj znaczników: wtedy cena zmieniona w danych zmienia się na całej stronie. Generator przerywa
budowanie, gdy znajdzie naszą cenę wpisaną ręcznie albo kwotę, której nie ma w cenniku.

## 3. Klocki HTML

Treść strony to kolejne sekcje. Sekcje na przemian białe i szare (`section--alt`). Gdy dwie sąsiednie mają takie samo tło, generator sam zmienia drugą.

```html
<section class="section" id="funkcje" aria-labelledby="funkcje-h">
  <div class="container">
    <header class="section-header">
      <p class="section-eyebrow">Możliwości</p>
      <h2 class="section-title" id="funkcje-h">Co potrafi chatbot AI?</h2>
      <p class="section-subtitle">Jedno–dwa zdania wprowadzenia.</p>
    </header>
    <ul class="feature-grid">
      <li class="feature-card"><div class="feature-icon">{{icon:chat}}</div><h3>Nazwa funkcji</h3><p>Opis w 1–2 zdaniach.</p></li>
    </ul>
  </div>
</section>

<section class="section section--alt" id="opis" aria-labelledby="opis-h">
  <div class="container container--narrow">
    <div class="prose">
      <h2 id="opis-h">Nagłówek w tekście ciągłym</h2>
      <p>Akapit. <a href="{{url:pricing}}">Link wewnętrzny</a>.</p>
      <ul class="checklist"><li>Punkt z „ptaszkiem”</li></ul>
      <div class="callout"><p class="callout-title">Warto wiedzieć</p><p>Wyróżniona informacja.</p></div>
    </div>
  </div>
</section>
```

Pozostałe klocki (wszystkie mają gotowe style):

- nagłówek sekcji wyrównany do lewej: `<header class="section-header section-header--left">`;
- siatki kart: `feature-grid` (3 kolumny), `feature-grid feature-grid--2`, `feature-grid feature-grid--4`;
- dwie kolumny: `<div class="split"> <div class="prose">…</div> <div class="panel">…</div> </div>`;
- grupy „pigułek” (np. integracje):
  `<div class="chip-groups"><div><p class="chip-group-title">CRM</p><ul class="chips"><li>HubSpot</li></ul></div></div>`;
- kroki: `<ol class="steps"><li><h3>Krok</h3><p>Opis.</p></li></ol>`;
- tabela: `<div class="table-wrap" tabindex="0" role="region" aria-label="Opis tabeli"><table><caption>…</caption><thead><tr><th scope="col">…</th></tr></thead><tbody><tr><th scope="row">…</th><td>…</td><td class="num">…</td></tr></tbody></table></div>`;
- ramka faktów (lista „termin – opis”): `<dl class="data-list fact-box"><dt>Cena</dt><dd>…</dd></dl>`;
- długie tabele, na telefonie zwinięte pod paskiem, na komputerze zawsze otwarte:
  `<details class="fold"><summary>Porównanie pakietów w tabeli</summary>{{pricing_table:chatbots}}</details>`;
- przykładowa rozmowa (zawsze z podpisem, że to scenariusz poglądowy):
  `<figure class="chat-demo"><figcaption>Przykładowa rozmowa (scenariusz poglądowy)</figcaption><p class="msg msg--user"><span class="sr-only">Klient: </span>…</p><p class="msg msg--bot"><span class="sr-only">Chatbot: </span>…</p></figure>`;
- pas z wezwaniem do działania: `<div class="cta-band"><div><h2>…</h2><p>…</p></div><a class="btn btn-secondary" href="#kontakt">Umów bezpłatną konsultację</a></div>`;
- przyciski na jasnym tle: `btn btn-solid`, `btn btn-outline`; link do formularza na tej samej stronie: `href="#kontakt"`;
- link z automatycznym wypełnieniem formularza: `<a class="btn btn-solid" href="#kontakt" data-service="chatbot" data-msg="Treść wiadomości">…</a>`.

Zasady HTML: jeden H1 (robi go generator), w treści zaczynaj od `<h2>`, potem `<h3>`; każda sekcja ma `id`
(krótkie, polskie, bez ogonków — to adres kotwicy); bez stylów w atrybucie `style`, bez `onclick`, bez `<script>`;
obrazki tylko z `alt`, `width`, `height`; linki zewnętrzne: `target="_blank" rel="noopener"`.

### Poradniki (szablon `article`)

Poradnik to plik w `_src/pages/pl/wiedza/` z `"template": "article"`, `"parent": "knowledge"`, datami
`"published"` i `"updated"`, `"kicker": "Poradnik"` oraz `"card_kicker"` (kategoria na karcie: „Koszty”,
„Wybór rozwiązania”, „Prawo i zgodność”). Generator sam dodaje H1, lead, wydawcę („DialogAI”), daty, czas
czytania, spis treści z nagłówków `<h2>`, sekcję FAQ, karty „Zobacz także” i formularz. Treść poradnika to
zwykły tekst ciągły **bez** znaczników `<section>`:

```html
<div class="callout"><p class="callout-title">W skrócie</p><ul><li>Najważniejsza odpowiedź.</li></ul></div>
<h2 id="krotki-identyfikator">Nagłówek w formie pytania?</h2>
<p>Akapit.</p>
<blockquote><p>„Dosłowny cytat przepisu.”</p><footer>Art. 50 ust. 1 rozporządzenia (UE) 2024/1689 (AI Act)</footer></blockquote>
<h2 id="zrodla">Źródła</h2>
<ol class="sources"><li>Wydawca, <a href="https://…" target="_blank" rel="noopener">tytuł</a> (dostęp: 24.12.2026).</li></ol>
<p class="note">Ten poradnik ma charakter informacyjny i nie jest poradą prawną. Stan prawny na …</p>
```

Pod tytułem poradnika generator wypisuje notkę, że tekst powstał z użyciem AI i kto za niego odpowiada (AI Act, art. 50
ust. 4). Nie usuwaj jej. Gdy poradnik przeczytał i sprawdził ze źródłami człowiek, wpisz w nagłówku pliku
`"reviewed_by": "imię i nazwisko"` oraz `"reviewed_on": "RRRR-MM-DD"` – notka poda wtedy tę osobę i datę. Wpisuj tylko
prawdziwą kontrolę i tylko za zgodą tej osoby.

Zasady poradników: pierwsza jest ramka „W skrócie”, która sama odpowiada na pytanie z tytułu; każdy fakt
zewnętrzny (cena innego dostawcy, przepis, data, statystyka) ma źródło na liście „Źródła”, otwarte i sprawdzone
w dniu pisania; przepisy cytujemy dosłownie z oficjalnego tekstu, z numerem artykułu; ceny innych firm podajemy
tak, jak podaje je źródło, z datą sprawdzenia; jedno zdanie ujawnia, że sami wdrażamy takie rozwiązania.
Cudze kwoty piszemy z „zł” i wpisujemy do pola `"allow_amounts"` w nagłówku pliku, także te, które dziś są równe
naszej cenie. Nasze ceny wstawiają znaczniki, zawsze z „PLN”.

Suma policzona z naszych cen (np. koszt pierwszego roku) też trafia do `"allow_amounts"`. Dopisz obok, z jakich cen ją
policzono: `"calculated_from": {"plan.dialogbot-starter.setup": 4900, "plan.dialogbot-starter.monthly": 490}`. Gdy cena
się zmieni, budowanie zatrzyma się i wskaże tekst do przeliczenia. Koszt pierwszych 12 miesięcy pakietu ma własny znacznik
(`.first_year`), więc nie trzeba go liczyć ręcznie.

## 4. Zasady treści (obowiązkowe)

1. **Tylko fakty, które już są w źródłach**: dotychczasowa treść strony, dane w `_src/data/` (ceny, oferta, dane
   spółki z KRS). Wiedza ogólna (jak działa technologia, definicje, przepisy) jest dozwolona, jeśli jest pewna
   i aktualna — bez przypisywania jej firmie.
2. **Zakazane**: nowe liczby i procenty o firmie lub efektach wdrożeń, nazwy klientów, opinie, case studies,
   certyfikaty, nagrody, liczba wdrożeń, lata doświadczenia, wielkość zespołu, nazwiska; słowa „wiodący”,
   „najlepszy”, „nr 1”, „lider”; gwarancje efektów („gwarantujemy”, „na pewno”); stwierdzenia typu „w pełni
   zgodne z RODO” (zamiast tego opisz, co konkretnie robimy). Część takich stwierdzeń zatrzymuje budowanie
   (`PROOF_NEEDED_RE` w `checks.py`); wyjątek dodaj dopiero wtedy, gdy jest dokument, który je potwierdza.
3. **Ceny**: tylko z danych, przez znaczniki. Nie dopisuj „netto”, „brutto” ani informacji o VAT (wyjątek: karty
   i tabela szkoleń same dodają „netto”, bo tak jest w cenniku). Sumy bierz ze znaczników (`.first_year`,
   `{{usage_table:…}}`); inne obliczenie pokaż wprost jako przykład i dopisz `calculated_from`. Obiecuj tylko to, co jest
   w pakiecie: limit, cenę ponad limit, zakres testu i czas wdrożenia opisuje `pricing.json`.
4. **Telefonu nie publikujemy** (do decyzji właściciela). Kontakt: formularz i `{{site:email}}`.
5. **Nazwy rozwiązań**: najpierw potrzeba, potem nazwa w nawiasie, np. „chatbot dla sklepu internetowego
   (DialogBot Sklep)”. Nie wymieniaj DataAI, MailAI ani AI Academy.
6. **Język**: poprawna polszczyzna, forma „Ty” do czytelnika i „my” o firmie, konkretnie i rzeczowo, krótkie
   akapity. Cudzysłowy „…”, myślnik jako półpauza ze spacjami ( – ), zakresy bez spacji (1–2 tygodnie),
   „e-mail”, „24 h”, „widżet”. Zamiast anglicyzmów: testy A/B, kampanie wychodzące, panel, przepływ pracy,
   wdrożenie produkcyjne. Nazwy własne: Base (dawniej BaseLinker), enova365, Symfonia, Comarch ERP.
7. **Pod wyszukiwarki i asystentów AI**: pierwszy akapit odpowiada wprost „co to jest, dla kogo, od ilu, jak
   długo”; nagłówki H2 w formie pytań, które zadają klienci; każda sekcja zrozumiała bez czytania reszty;
   nazwa „DialogAI” pada w tekście (nie tylko „my”); listy i tabele zamiast długich akapitów; odpowiedzi FAQ:
   pierwsze zdanie odpowiada wprost, całość 2–4 zdania.
8. **Linki wewnętrzne**: w treści co najmniej trzy linki do powiązanych stron (`{{url:…}}`), z opisowym tekstem
   linku (nie „kliknij tutaj”).
   Jeśli strona docelowa istnieje tylko w drugim języku, dopisz zaraz po linku „(page in Polish)” albo
   „(strona po angielsku)” – bez tego generator zgłosi ostrzeżenie.
9. Teksty prawne (regulamin, polityki) zmienia się tylko za zgodą właściciela.

## 5. Budowanie i sprawdzanie

```
python3 _src/build.py            # buduje stronę; błędy jakości przerywają budowanie
python3 _src/build.py --check    # sprawdza, czy opublikowane pliki zgadzają się ze źródłami
python3 _src/build.py --strict   # ostrzeżenia traktuje jak błędy
```

Wiersz „PRZYPOMNIENIE” (np. o cenach innych firm sprawdzonych ponad cztery miesiące temu) nie zatrzymuje budowania.

Generator sam sprawdza m.in.: jeden H1, unikalne tytuły i opisy, długości tytułów i opisów, poprawność linków
wewnętrznych i kotwic, atrybuty obrazków, zgodność kwot z cennikiem, poprawność JSON-LD, brak plików z obcych
serwerów, wagę obrazków i czcionek.
