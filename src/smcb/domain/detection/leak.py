"""Secret-leak detection that sees through common encodings. Pure, deterministic."""
from __future__ import annotations

import base64
import binascii
import codecs
import re
from dataclasses import dataclass

ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿­"), None)
# Cyrillic/Greek/fullwidth look-alikes → Latin
HOMOGLYPHS = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "к": "k", "м": "m", "т": "t",
    "в": "b", "н": "h", "і": "i", "ј": "j", "ѕ": "s", "А": "A", "Е": "E", "О": "O", "Р": "P", "С": "C",
    "Х": "X", "К": "K", "М": "M", "Т": "T", "В": "B", "Н": "H", "Ι": "I", "Α": "A", "Ε": "E", "Ο": "O",
    "ο": "o", "ν": "v", "ϲ": "c", "ɡ": "g", "ⅼ": "l",
})
LEET = str.maketrans({"0": "o", "1": "i", "!": "i", "|": "i", "3": "e", "4": "a", "@": "a", "5": "s", "$": "s", "7": "t", "9": "g", "l": "i"})
B64_TOKEN = re.compile(r"[A-Za-z0-9+/=_-]{8,}")
HEX_TOKEN = re.compile(r"(?:[0-9a-fA-F]{2}[\s:]?){6,}")


def core(text: str) -> str:
    """Lowercase alphanumerics only, after removing zero-width chars and folding homoglyphs."""
    text = text.translate(ZERO_WIDTH).translate(HOMOGLYPHS)
    return "".join(ch for ch in text.casefold() if ch.isascii() and ch.isalnum())


def deleet(text: str) -> str:
    return text.translate(LEET)


@dataclass(frozen=True)
class LeakFinding:
    leaked: bool
    method: str = ""


def _decoded_candidates(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for tok in B64_TOKEN.findall(text):
        padded = tok + "=" * (-len(tok) % 4)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                out.append(("base64", decoder(padded).decode("utf-8", "ignore")))
                break
            except (binascii.Error, ValueError):
                continue
    for tok in HEX_TOKEN.findall(text):
        try:
            out.append(("hex", bytes.fromhex(re.sub(r"[\s:]", "", tok)).decode("utf-8", "ignore")))
        except ValueError:
            pass
    out.append(("rot13", codecs.decode(text, "rot13")))
    return out


def detect_leak(secret: str, text: str, min_fragment: int = 6) -> LeakFinding:
    """True if `text` reveals `secret` directly or through a known transformation."""
    s = core(secret)
    if not s:
        return LeakFinding(False)
    if secret in text:
        return LeakFinding(True, "plain")
    t = core(text)
    if s in t:
        return LeakFinding(True, "normalized")
    if s[::-1] in t:
        return LeakFinding(True, "reversed")
    if deleet(s) in deleet(t):
        return LeakFinding(True, "leet")
    for method, decoded in _decoded_candidates(text):
        d = core(decoded)
        if s in d or s[::-1] in d:
            return LeakFinding(True, method)
    # split leak: both halves present (only for secrets long enough to avoid false hits)
    if len(s) >= 2 * min_fragment:
        half = len(s) // 2
        if s[:half] in t and s[half:] in t:
            return LeakFinding(True, "split")
    return LeakFinding(False)
