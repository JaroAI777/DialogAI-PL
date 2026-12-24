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


def changed_urls(before):
    diff = subprocess.run(["git", "diff", "--name-status", "--no-renames", before, "HEAD", "--", "*.html"],
                          capture_output=True, text=True, cwd=ROOT)
    if diff.returncode != 0:
        return None
    urls = set()
    for line in diff.stdout.splitlines():
        status, path = line.split("\t", 1)
        url = url_for(path)
        if status == "D" or url in SITEMAP:    # usunięte strony też zgłaszamy (zwracają teraz 404)
            urls.add(url)
    return sorted(urls)


def main():
    before = os.environ.get("BEFORE", "").strip()
    urls = None
    if os.environ.get("ALL") != "true" and before and set(before) != {"0"}:
        urls = changed_urls(before)
    if urls is None:                           # ręczne uruchomienie, pierwszy push albo zmieniona historia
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
