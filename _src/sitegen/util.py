"""Small helpers shared by the generator (standard library only)."""
import html
import json
import os
import re
import struct

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../_src
ROOT = os.path.dirname(SRC)                                          # repository root = published site root


def esc(text):
    """Escape text for an HTML text node."""
    return html.escape(str(text), quote=False)


def attr(text):
    """Escape text for a double-quoted HTML attribute."""
    return html.escape(str(text), quote=True)


def read(path):
    with open(path, encoding="utf-8-sig") as fh:   # utf-8-sig: a file saved with a byte-order mark (Notepad) loads too
        return fh.read()


def read_json(path):
    try:
        return json.loads(read(path))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"BŁĄD: {os.path.relpath(path, SRC)}: błąd składni JSON – wiersz {exc.lineno}, kolumna {exc.colno} ({exc.msg}). "
                         "Najczęściej brakuje przecinka albo cudzysłowu w tym wierszu lub w wierszu powyżej.") from None


def nbsp(text):
    """Keep short Polish/English one-letter words and number groups from wrapping badly."""
    return str(text).replace(" ", "\u00a0")


_TYPO_SPLIT = re.compile(
    r"(<script\b.*?</script>|<style\b.*?</style>|<svg\b.*?</svg>|<textarea\b.*?</textarea>|<[^>]+>)", re.S | re.I)
_TYPO_THOUSANDS = re.compile(r"(?<=\d) (?=\d{3}(?!\d))")
_TYPO_UNIT = re.compile(r"(?<=\d) (?=(?:PLN|zł|h|tyg\.|godz\.|r\.)(?!\w))")
_TYPO_ORPHAN = re.compile(r"(?<![\w\u00a0-])([aiouwzAIOUWZ])[ \n](?=\S)")


def typography(markup, lang):
    """Non-breaking spaces in visible text only (never inside tags, scripts, styles or form fields):
    thousands groups and units stay together ("15 000 PLN", "24 h") and, in Polish, one-letter words
    ("i", "w", "z", "o", "a", "u") do not end a line."""
    parts = _TYPO_SPLIT.split(markup)
    for i in range(0, len(parts), 2):
        seg = parts[i]
        if not seg.strip():
            continue
        seg = _TYPO_THOUSANDS.sub("\u00a0", seg)
        seg = _TYPO_UNIT.sub("\u00a0", seg)
        if lang == "pl":
            seg = _TYPO_ORPHAN.sub("\\1\u00a0", seg)
        parts[i] = seg
    return "".join(parts)


def fmt_amount(value, lang):
    """15000 -> '15 000' (pl, non-breaking spaces) or '15,000' (en)."""
    s = f"{int(value):,}"
    return s.replace(",", "\u00a0") if lang == "pl" else s


def fmt_price(value, lang, prefix_from=False):
    """Price label used across the site. PL: 'od 15 000 PLN', EN: 'from PLN 15,000'."""
    amount = fmt_amount(value, lang)
    if lang == "pl":
        return ("od\u00a0" if prefix_from else "") + f"{amount}\u00a0PLN"
    return ("from " if prefix_from else "") + f"PLN\u00a0{amount}"


def minify_css(css):
    """Conservative CSS minifier: strips comments and redundant whitespace only."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{};,>])\s*", r"\1", css)
    css = re.sub(r"\s*:\s*(?=[^{}]*})", ":", css)      # colons inside declaration blocks only
    css = css.replace(";}", "}")
    return css.strip()


# ---------------------------------------------------------------------------- CSS purge
_FUNC_PSEUDO_RE = re.compile(r":(?:not|is|where|has)\((?:[^()]|\([^()]*\))*\)")
_ATTR_SEL_RE = re.compile(r"\[[^\]]*\]")
_CLASS_SEL_RE = re.compile(r"\.(-?[A-Za-z_][\w-]*)")
_ID_SEL_RE = re.compile(r"#(-?[A-Za-z_][\w-]*)")
_KEYFRAMES_RE = r"@keyframes {name}\{{(?:[^{{}}]|\{{[^{{}}]*\}})*\}}"


def css_blocks(css):
    """Top-level blocks of minified CSS as (prelude, body) pairs; body is the text inside the outer braces."""
    out, i, n = [], 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j == -1:
            break
        depth, k = 1, j + 1
        while k < n and depth:
            if css[k] == "{":
                depth += 1
            elif css[k] == "}":
                depth -= 1
            k += 1
        out.append((css[i:j], css[j + 1:k - 1]))
        i = k
    return out


def css_selectors(prelude):
    """Split a selector list on top-level commas (commas inside :is(), :not() or [attr] stay)."""
    parts, depth, cur = [], 0, []
    for ch in prelude:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p for p in parts if p.strip()]


def css_class_names(css):
    """Every class name used in the selectors of a stylesheet."""
    names = set()
    for prelude, body in css_blocks(css):
        p = prelude.strip()
        if p.startswith(("@media", "@supports", "@container", "@layer")):
            names |= css_class_names(body)
        elif not p.startswith("@"):
            names.update(_CLASS_SEL_RE.findall(_ATTR_SEL_RE.sub("", p)))
    return names


def purge_css(css, classes, ids):
    """Keep only the rules that can match: every class and id a selector requires must be in the given sets.

    Conservative by design: classes inside :not()/:is()/:where()/:has() and attribute selectors are never
    required, element names are never checked, @font-face and other at-rules are kept, @keyframes are kept when
    a surviving rule still uses them. A selector list keeps only its matching selectors.
    """
    def walk(text):
        out = []
        for prelude, body in css_blocks(text):
            p = prelude.strip()
            if p.startswith(("@media", "@supports", "@container", "@layer")):
                inner = walk(body)
                if inner:
                    out.append(f"{p}{{{inner}}}")
            elif p.startswith("@"):
                out.append(f"{p}{{{body}}}")
            else:
                kept = []
                for selector in css_selectors(p):
                    bare = _ATTR_SEL_RE.sub("", _FUNC_PSEUDO_RE.sub("", selector))
                    if set(_CLASS_SEL_RE.findall(bare)) <= classes and set(_ID_SEL_RE.findall(bare)) <= ids:
                        kept.append(selector)
                if kept:
                    out.append(f"{','.join(kept)}{{{body}}}")
        return "".join(out)

    result = walk(css)
    for name in set(re.findall(r"@keyframes ([\w-]+)", result)):
        block = re.compile(_KEYFRAMES_RE.format(name=re.escape(name)))
        if not re.search(r"animation(?:-name)?:[^;}]*\b" + re.escape(name) + r"\b", block.sub("", result)):
            result = block.sub("", result)
    return result


def minify_js(js):
    """Conservative JS minifier: strips /* */ comments, indentation and blank lines; line breaks are kept."""
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    lines = [line.strip() for line in js.split("\n")]
    return "/* dialogai.pl - plik generowany z _src/js/site.js */\n" + "\n".join(line for line in lines if line) + "\n"


def strip_tags(markup):
    """Plain text of an HTML fragment (for meta descriptions, JSON-LD answers, llms.txt)."""
    text = re.sub(r"<(script|style)\b.*?</\1>", "", markup, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"</(p|li|h[1-6]|div|tr)>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def visible_text(markup):
    """Text of an HTML fragment, one line per text node (so that neighbouring table cells do not run together)."""
    text = re.sub(r"<(script|style)\b.*?</\1>", "", markup, flags=re.S | re.I)
    lines = (" ".join(html.unescape(line).split()) for line in re.split(r"<[^>]+>", text))
    return "\n".join(line for line in lines if line)


def shows_amount(text, value):
    """True when text (from visible_text) contains the amount as "15 000", "15,000" or "15000"; "2 000" does not match "12 000"."""
    groups = f"{int(value):,}".split(",")
    return bool(re.search(r"(?<!\d)(?<!\d[ ,])" + "[ ,]?".join(groups) + r"(?![ ,]?\d)", text))


def json_ld(data):
    """Serialise JSON-LD safely for embedding inside <script>."""
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("</", "<\\/").replace("<!--", "<\\!--")


_TRANSLIT = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")


def slugify(text):
    """'Ile kosztuje chatbot AI?' -> 'ile-kosztuje-chatbot-ai'."""
    text = strip_tags(text).translate(_TRANSLIT).lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


MONTHS = {
    "pl": ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
           "października", "listopada", "grudnia"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
}


def fmt_date(iso, lang):
    """'2026-12-24' -> '24 grudnia 2026' / '24 December 2026'."""
    year, month, day = (int(x) for x in iso[:10].split("-"))
    return f"{day} {MONTHS[lang][month - 1]} {year}"


def image_size(path):
    """(width, height) of a PNG or JPEG file, read from its header."""
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    pos = 2
    while data[:2] == b"\xff\xd8" and pos + 9 < len(data):      # JPEG: walk the segments up to the frame header
        if data[pos + 1] in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            return width, height
        pos += 2 + struct.unpack(">H", data[pos + 2:pos + 4])[0]
    raise ValueError(f"Not a PNG or JPEG file: {path}")


def write_if_changed(path, data):
    """Write bytes/str to path only when the content differs. Returns True when written."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    try:
        with open(path, "rb") as fh:
            if fh.read() == data:
                return False
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)
    return True
