"""Google Translate free-endpoint proxy: text translation + TTS audio.

Both run server-side so the browser has no CORS issues. No API key needed.
"""
import json
import urllib.parse
import urllib.request

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)


def _fetch(url: str, timeout: int = 10) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://translate.google.com/"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def translate(text: str, tl: str = "zh-CN", sl: str = "auto") -> dict:
    q = urllib.parse.quote(text)
    url = (
        "https://translate.googleapis.com/translate_a/single"
        f"?client=gtx&sl={sl}&tl={tl}&dt=t&dt=bd&q={q}"
    )
    data = json.loads(_fetch(url).decode())
    translated = "".join(seg[0] for seg in data[0] if seg and seg[0])
    detected = data[2] if len(data) > 2 else sl
    # dt=bd gives dictionary entries for single words
    dictionary = []
    if len(data) > 1 and data[1]:
        for entry in data[1]:
            dictionary.append({"pos": entry[0], "terms": entry[1][:6]})
    return {"text": text, "translated": translated, "detected": detected, "dictionary": dictionary}


def tts(text: str, tl: str = "en", slow: bool = False) -> bytes:
    """Return MP3 audio for text (<=200 chars per request)."""
    q = urllib.parse.quote(text[:200])
    speed = "0.3" if slow else "1"
    url = (
        "https://translate.google.com/translate_tts"
        f"?ie=UTF-8&client=tw-ob&tl={tl}&ttsspeed={speed}&q={q}"
    )
    return _fetch(url, timeout=15)
