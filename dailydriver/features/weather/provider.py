"""IRIMO HTTP client and current-weather parser."""

import re
import ssl
import urllib.request

IRIMO_URL = (
    "https://www.irimo.ir/far/index.php?module=web_directory&wd_id=701&id=17561"
    "&ctitle=%D9%BE%D9%8A%D8%B4%20%D8%A8%D9%8A%D9%86%D9%8A%20%D9%88%D8%B6%D8%B9%20"
    "%D9%87%D9%88%D8%A7%D9%8A%20%D8%AA%D9%87%D8%B1%D8%A7%D9%86"
)

# IRIMO spells out zero as "صفر" instead of the digit ۰, so int() on the raw
# label crashes the weather fetch on freezing mornings. Map Persian number
# words (and compounds like "بیست و پنج") to integers; anything unparseable
# returns None so the caller falls back to cache instead of raising.
_PERSIAN_NUMBER_WORDS = {
    "صفر": 0,
    "یک": 1,
    "دو": 2,
    "سه": 3,
    "چهار": 4,
    "پنج": 5,
    "شش": 6,
    "هفت": 7,
    "هشت": 8,
    "نه": 9,
    "ده": 10,
    "یازده": 11,
    "دوازده": 12,
    "سیزده": 13,
    "چهارده": 14,
    "پانزده": 15,
    "شانزده": 16,
    "هفده": 17,
    "هجده": 18,
    "نوزده": 19,
    "بیست": 20,
    "سی": 30,
    "چهل": 40,
    "پنجاه": 50,
    "شصت": 60,
    "هفتاد": 70,
    "هشتاد": 80,
    "نود": 90,
}


def _parse_temperature(raw: str) -> int | None:
    """Parse an IRIMO temperature label (Persian digits or number words)."""
    text = raw.strip()
    if not text:
        return None
    sign = 1
    if text.startswith("منفی"):
        sign = -1
        text = text[len("منفی") :].strip()
    digits = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    text = text.translate(digits)
    if text.startswith(("-", "−")):
        sign = -sign
        text = text[1:].strip()
    elif text.endswith(("-", "−")):
        sign = -sign
        text = text[:-1].strip()
    try:
        return sign * int(text.replace(" ", "").replace("‌", ""))
    except ValueError:
        pass
    words = [w for w in text.replace("‌", " ").replace("و", " ").split() if w]
    if words and all(w in _PERSIAN_NUMBER_WORDS for w in words):
        return sign * sum(_PERSIAN_NUMBER_WORDS[w] for w in words)
    return None


def fetch_weather(url: str = IRIMO_URL) -> tuple[int, str] | None:
    """Fetch ``(temperature_celsius, Persian condition)`` from IRIMO.

    ``url`` lets callers fetch a different city's page; all IRIMO city pages
    share the template parsed below.
    """
    context = ssl.create_default_context()
    context.set_ciphers("DEFAULT:@SECLEVEL=1")
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, context=context, timeout=15) as response:
            html = response.read().decode("utf-8")
    except Exception:
        return None

    match = re.search(
        r"هوای حاضر.*?<div[^>]*?font-size:48px.*?>(.*?)°\s*c\s*</div>.*?<div[^>]*?font-size:18px.*?>(.*?)</div>",
        html,
        re.DOTALL,
    )
    if not match:
        return None

    temperature = _parse_temperature(match.group(1))
    if temperature is None:
        return None
    return temperature, match.group(2).strip()
