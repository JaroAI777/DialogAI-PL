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
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def read_json(path):
    return json.loads(read(path))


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


def png_size(path):
    """(width, height) of a PNG file, read from its IHDR chunk."""
    with open(path, "rb") as fh:
        head = fh.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG file: {path}")
    return struct.unpack(">II", head[16:24])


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
