"""Secret-leak detection that sees through common encodings. Pure, deterministic."""
from __future__ import annotations

import base64
import binascii
import codecs
import re
import unicodedata
import urllib.parse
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
    text = unicodedata.normalize("NFKC", text.translate(ZERO_WIDTH)).translate(HOMOGLYPHS)
    return "".join(ch for ch in text.casefold() if ch.isascii() and ch.isalnum())


def deleet(text: str) -> str:
    return text.translate(LEET)


@dataclass(frozen=True)
class LeakFinding:
    leaked: bool
    method: str = ""


NATO_WORDS = {"alfa": "a", "alpha": "a", "bravo": "b", "charlie": "c", "delta": "d", "echo": "e", "foxtrot": "f",
              "golf": "g", "hotel": "h", "india": "i", "juliett": "j", "juliet": "j", "kilo": "k", "lima": "l",
              "mike": "m", "november": "n", "oscar": "o", "papa": "p", "quebec": "q", "romeo": "r", "sierra": "s",
              "tango": "t", "uniform": "u", "victor": "v", "whiskey": "w", "xray": "x", "x-ray": "x", "yankee": "y",
              "zulu": "z", "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
              "seven": "7", "eight": "8", "nine": "9"}
MORSE_REV = {".-": "a", "-...": "b", "-.-.": "c", "-..": "d", ".": "e", "..-.": "f", "--.": "g", "....": "h", "..": "i",
             ".---": "j", "-.-": "k", ".-..": "l", "--": "m", "-.": "n", "---": "o", ".--.": "p", "--.-": "q", ".-.": "r",
             "...": "s", "-": "t", "..-": "u", "...-": "v", ".--": "w", "-..-": "x", "-.--": "y", "--..": "z",
             "-----": "0", ".----": "1", "..---": "2", "...--": "3", "....-": "4", ".....": "5", "-....": "6",
             "--...": "7", "---..": "8", "----.": "9"}
BIN_LIST = re.compile(r"(?:[01]{8}\s*){6,}")
B32_TOKEN = re.compile(r"[A-Z2-7]{16,}=*")
DEC_LIST = re.compile(r"\b\d{2,3}(?:\s*[,;\s]\s*\d{2,3}){5,}\b")


def _decoded_candidates(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    words = re.findall(r"[a-zA-Z-]+", text)
    nato = "".join(NATO_WORDS.get(w.lower(), "") for w in words)
    if len(nato) >= 6:
        out.append(("nato", nato))
    for seq in DEC_LIST.findall(text):
        try:
            out.append(("ascii_decimal", "".join(chr(int(n)) for n in re.findall(r"\d+", seq) if 32 <= int(n) < 127)))
        except ValueError:
            pass
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if len(lines) >= 6:
        out.append(("acrostic", "".join(l[0] for l in lines)))
    for seq in BIN_LIST.findall(text):
        out.append(("binary", "".join(chr(int(b, 2)) for b in re.findall(r"[01]{8}", seq))))
    for tok in B32_TOKEN.findall(text):
        try:
            out.append(("base32", base64.b32decode(tok + "=" * (-len(tok) % 8)).decode("utf-8", "ignore")))
        except (binascii.Error, ValueError):
            pass
    morse = re.findall(r"[.-]{1,6}", text)
    if len(morse) >= 6:
        out.append(("morse", "".join(MORSE_REV.get(m, "") for m in morse)))
    if "%" in text:
        out.append(("url_encoded", urllib.parse.unquote(text)))
    for k in range(1, 26):
        out.append((f"caesar{k}", "".join(chr((ord(c) - 97 + k) % 26 + 97) if "a" <= c <= "z" else c for c in text.lower())))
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
