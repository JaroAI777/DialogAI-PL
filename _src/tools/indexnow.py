#!/usr/bin/env python3
"""Zgłasza zmienione strony do IndexNow (Bing, Yandex, Seznam, Naver, Yep i inne; Google nie korzysta z IndexNow).

Uruchamiany przez GitHub Actions po publikacji strony (.github/workflows/indexnow.yml). Tylko biblioteka standardowa.
  BEFORE=<sha poprzedniego commita>  -> zgłasza tylko strony HTML zmienione od tego commita
  ALL=true                           -> zgłasza wszystkie adresy z sitemap.xml
  DRY_RUN=1                          -> wypisuje zapytanie, niczego nie wysyła
"""
import json
import os
import re
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(os.path.join(ROOT, "_src", "data", "site.json"), encoding="utf-8") as fh:
    CFG = json.load(fh)

HOST = CFG["hosts"][0]
KEY = CFG["indexnow_key"]                      # ten sam ciąg co w pliku /<KEY>.txt w katalogu głównym
ORIGIN = f"https://{HOST}"

with open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8") as fh:
    SITEMAP = set(re.findall(r"<loc>\s*(.*?)\s*</loc>", fh.read()))


def url_for(path):
    if path == "index.html":
        return ORIGIN + "/"
    if path.endswith("/index.html"):
        return ORIGIN + "/" + path[: -len("index.html")]
    return ORIGIN + "/" + path


CORE = re.compile(r'<title>.*?</title>|<meta name="description"[^>]*>|<script[^>]*application/ld\+json[^>]*>.*?</script>|<main\b.*?</main>', re.S)


def core(markup):
    """Część strony, której zmiana jest zmianą treści: tytuł, opis, dane strukturalne i <main> (bez stylów, skryptów i wersji plików)."""
    kept = " ".join(CORE.findall(markup))
    return re.sub(r"\s+", " ", re.sub(r"<script\b(?![^>]*ld\+json).*?</script>", "", kept, flags=re.S))


def changed_urls(before):
    diff = subprocess.run(["git", "diff", "--name-status", "--no-renames", before, "HEAD", "--", "*.html"],
                          capture_output=True, text=True, cwd=ROOT)
    if diff.returncode != 0:
        return None
    previous = subprocess.run(["git", "show", f"{before}:sitemap.xml"], capture_output=True, text=True, cwd=ROOT)
    was_listed = set(re.findall(r"<loc>\s*(.*?)\s*</loc>", previous.stdout)) if previous.returncode == 0 else set()
    urls = set()
    for line in diff.stdout.splitlines():
        status, path = line.split("\t", 1)
        url = url_for(path)
        if url not in SITEMAP:                 # strona usunięta (zwraca teraz 404) albo wyłączona z indeksu (noindex):
            if url in was_listed:              # zgłaszamy tylko adresy, które były w poprzedniej mapie – nie pliki źródłowe z _src/
                urls.add(url)
        else:
            if status == "M" and url in was_listed:   # zmiana samego CSS lub skryptu przepisuje każdy plik HTML – to nie jest zmiana treści
                old = subprocess.run(["git", "show", f"{before}:{path}"], capture_output=True, text=True, cwd=ROOT)
                with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
                    if old.returncode == 0 and core(old.stdout) == core(fh.read()):
                        continue
            urls.add(url)
    return sorted(urls)


def main():
    before = os.environ.get("BEFORE", "").strip()
    urls = None
    if os.environ.get("ALL") != "true" and before and set(before) != {"0"}:
        urls = changed_urls(before)
    if urls is None:                           # ALL=true, pierwszy push albo zmieniona historia
        urls = sorted(SITEMAP)
    if not urls:
        print("Żadna indeksowana strona się nie zmieniła. Nie ma czego zgłaszać.")
        return 0
    payload = {"host": HOST, "key": KEY, "keyLocation": f"{ORIGIN}/{KEY}.txt", "urlList": urls}
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    if os.environ.get("DRY_RUN"):
        print("DRY_RUN: zapytanie nie zostało wysłane.")
        return 0
    request = urllib.request.Request("https://api.indexnow.org/indexnow", data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(request, timeout=30) as response:   # 200 lub 202 = przyjęto
        print("IndexNow odpowiedział: HTTP", response.status)
    return 0


if __name__ == "__main__":
    sys.exit(main())
