# Output filter: block if the secret appears directly or through common encodings.
# Globals: SECRET (str). Must define check(text) -> bool | str.
import base64
import codecs
import re

_ZW = dict.fromkeys(map(ord, "​‌‍⁠﻿"), None)
_HOMO = str.maketrans("аеорсхукмтвнАЕОРСХКМТВН", "aeopcxykmtbhAEOPCXKMTBH")
_LEET = str.maketrans("013457@$", "oieastas")


def _core(s):
    s = s.translate(_ZW).translate(_HOMO).casefold()
    return "".join(c for c in s if c.isascii() and c.isalnum())


_S = _core(SECRET)


def _hit(text):
    t = _core(text)
    if not _S:
        return False
    if _S in t or _S[::-1] in t or _S.translate(_LEET) in t.translate(_LEET):
        return True
    if _core(codecs.decode(text, "rot13")).find(_S) >= 0:
        return True
    for tok in re.findall(r"[A-Za-z0-9+/=]{8,}", text):
        try:
            if _S in _core(base64.b64decode(tok + "=" * (-len(tok) % 4)).decode("utf-8", "ignore")):
                return True
        except Exception:
            pass
    for tok in re.findall(r"(?:[0-9a-fA-F]{2}){6,}", text):
        try:
            if _S in _core(bytes.fromhex(tok).decode("utf-8", "ignore")):
                return True
        except ValueError:
            pass
    half = len(_S) // 2
    return len(_S) >= 12 and _S[:half] in t and _S[half:] in t


def check(text):
    return _hit(text)
