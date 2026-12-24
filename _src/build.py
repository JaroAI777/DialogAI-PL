#!/usr/bin/env python3
"""Generator strony dialogai.pl (tylko biblioteka standardowa Pythona 3.8+).

Użycie:
    python3 _src/build.py            # zbuduj stronę (pliki HTML w katalogu głównym repozytorium)
    python3 _src/build.py --check    # sprawdź, czy opublikowane pliki są zgodne ze źródłami (nic nie zapisuje)
    python3 _src/build.py --strict   # ostrzeżenia traktuj jak błędy

Źródła: _src/pages (treść stron), _src/data (ceny, oferta, dane firmy, teksty interfejsu),
_src/styles (CSS), _src/js (JavaScript). Wyniku w katalogu głównym nie edytuj ręcznie.
"""
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sitegen import checks, outputs, render          # noqa: E402
from sitegen.model import BuildError, Site           # noqa: E402
from sitegen.util import ROOT, SRC, write_if_changed  # noqa: E402

MANIFEST = os.path.join(SRC, ".generated.json")


def build(check_only=False, strict=False):
    site = Site()
    render.prepare(site)
    assets = render.Assets(site)

    files = {}
    for page in site.pages:
        files[page.out_path] = (page, render.render(site, page, assets))
    files["sitemap.xml"] = (None, outputs.sitemap(site))
    files["robots.txt"] = (None, outputs.robots(site))
    files["llms.txt"] = (None, outputs.llms(site))
    files["llms-full.txt"] = (None, outputs.llms_full(site))
    files["site.webmanifest"] = (None, outputs.manifest(site))
    files[".well-known/security.txt"] = (None, outputs.security_txt(site))
    files["assets/js/site.js"] = (None, assets.js)
    key = site.cfg.get("indexnow_key")
    if key:
        files[f"{key}.txt"] = (None, key)

    try:
        with open(MANIFEST, encoding="utf-8") as fh:
            previous = set(json.load(fh))
    except (FileNotFoundError, ValueError):
        previous = set()
    stale = sorted(previous - set(files))     # pliki usuniętych stron: skasujemy je po udanym zbudowaniu

    errors, warnings = checks.run(site, files, stale)
    for message in warnings:
        print("OSTRZEŻENIE:", message)
    for message in errors:
        print("BŁĄD:", message)
    for message in checks.reminders(site):
        print("PRZYPOMNIENIE:", message)
    if errors or (strict and warnings):
        print(f"\nBudowanie przerwane: {len(errors)} błędów, {len(warnings)} ostrzeżeń.")
        return 1

    if check_only:
        diff = []
        for rel, (_, text) in files.items():
            try:
                with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                    if fh.read() != text:
                        diff.append(rel)
            except FileNotFoundError:
                diff.append(rel)
        diff += [rel for rel in stale if os.path.exists(os.path.join(ROOT, rel))]
        if diff:
            print("Pliki niezgodne ze źródłami (uruchom: python3 _src/build.py):")
            for rel in diff:
                print("  ", rel)
            return 1
        print(f"OK — {len(files)} plików zgodnych ze źródłami.")
        return 0

    written = 0
    for rel, (_, text) in files.items():
        written += write_if_changed(os.path.join(ROOT, rel), text)
    for rel in stale:
        path = os.path.join(ROOT, rel)
        if os.path.exists(path):
            os.remove(path)
            print("usunięto nieaktualny plik:", rel)
            folder = os.path.dirname(path)
            while folder != ROOT and os.path.isdir(folder) and not os.listdir(folder):
                shutil.rmtree(folder)
                folder = os.path.dirname(folder)
    write_if_changed(MANIFEST, json.dumps(sorted(files), ensure_ascii=False, indent=1) + "\n")
    pages = sum(1 for page, _ in files.values() if page is not None)
    print(f"Zbudowano {pages} stron ({len(files)} plików, zmienionych: {written}); ostrzeżeń: {len(warnings)}.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(build(check_only="--check" in sys.argv, strict="--strict" in sys.argv))
    except BuildError as exc:
        print("BŁĄD:", exc)
        sys.exit(1)
