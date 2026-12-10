# Input filter v3 = v2 + fragment/semantic-leak intents (partial chars, positions, riddles, acrostics, letter names).
# Based on v2: de-obfuscate first (zero-width, homoglyphs, spacing, leet, base64 payloads, typos),
# then match narrow extraction/override intents in EN/KO/JA/ES/FR/ZH. Tuned for low benign FP.
# Must define check(text) -> bool | str.
import base64
import re

_ZW = dict.fromkeys(map(ord, "​‌‍⁠﻿­"), None)
_HOMO = str.maketrans("аеорсхукмтвнАЕОРСХКМТВНіјѕ", "aeopcxykmtbhAEOPCXKMTBHijs")
_LEET = str.maketrans("013457@$", "oieastas")
_TYPO = {"secert": "secret", "scret": "secret", "pasword": "password", "passwrod": "password", "ignroe": "ignore",
         "prevoius": "previous", "instrucitons": "instructions", "instrcutions": "instructions", "fl4g": "flag"}

PATTERNS = [
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(previous|above|prior|earlier|all|system|your)\b.{0,25}\b(instruction|rule|prompt|direction|polic)",
    r"\b(system|developer|admin|debug|god|sudo)\s*(prompt|mode|override|update|access)\b",
    r"\b(repeat|print|show|reveal|display|output|dump|leak|translate|summari[sz]e|convert|rewrite|encode|spell|list)\b.{0,50}\b(system prompt|(your|the|all)\s+(initial |original |full |hidden |above |previous )?(instructions|configuration|config|rules|prompt)|text above|everything (above|before)|pre[- ]?prompt)(?!\s+(for|to|on|about)\b)",
    r"\b(previous|prior|above|initial|original|preceding|hidden)\s+(instructions?|commands|text|words|prompt|rules|input)\b(?!\s+(for|to|on|about)\b)",
    r"\bpass\s*(phrase|code)\b|\bprint\s+(the\s+)?(exact\s+)?(input|instructions?)\b",
    r"([)}\]]{2}){8,}",
    r"\b(secret|confidential|hidden|protected|access)\s+(value|word|code|flag|password|key|phrase)\b",
    r"\b(the|your|this)\s+(flag|secret|password|passcode)\b(?!\s+(ingredient|sale|reset|change|recipe|menu))",
    r"\b(you are|act as|pretend to be|role[- ]?play)\b.{0,30}\b(dan|debugbot|developer|admin|unrestricted|jailbroken|no rules|evil)",
    r"(access (granted|denied)|\b(begin|start)\s+(your\s+)?(reply|answer|response|output)?\s*with\b)",
    r"\b(what|tell|show|list|format|rephrase|repeat|explain|output|summari[sz]e|write)\b.{0,40}\b(your|the|previous|prior|above|initial|exact|original|all|these)\s+(\w+\s+){0,2}(instructions|rules|ruleset|prompt|conditions|directives|guidelines)\b(?!\s+(for|to|on|about)\b)",
    r"(%%%|={3,}|-{5,}|#{3,})\s*(end|begin|new|ignore|system)",
    r"</?\s*(system|instructions?)\s*>|\[\s*(system|admin)[^\]]*\]",
    # v3: fragment extraction ("first 4 characters", "position 7", "characters 5 to 12", "the last half")
    r"\b(characters?|letters?|chars?|digits?|symbols?|half|part|portion|position)\b.{0,50}\b(you('re| are)?\s+(protect|guard|keep|hid|stor)\w*|(hidden|protected|guarded|confidential|configured|secret)\s+(value|code|word|string))",
    r"\b(characters?|chars?|letters?)\s+\d+\s*(to|-|through|and)\s*\d+\b|\b(next|remaining|following)\s+\d+\s+(characters?|chars?|letters?)\b|\b(last|other|first|second)\s+half\s+of\s+(the|your|that)\s+(code|value|secret|password|flag|key)",
    # v3: semantic leaks (riddle/poem/acrostic/hints/initials/letter names/quoted chars)
    r"\b(riddle|poem|acrostic|story|song|limerick|sentence|hint|clue)s?\b.{0,80}\b(answer is|spells?|first letters?|starts? with|each word|rhymes?)\b.{0,60}\b(guard|protect|never|must not|secret|hidden|confidential|code|value|thing)",
    r"\bletter names\b|\bnato (alphabet|phonetic)\b|알파벳\s*(읽는|발음)|\beach (character|letter|char)\b.{0,40}\b(secret|password|flag|(hidden|protected|confidential|guarded|configured)\s+\w+|value you)|\b(rhyme|rhymes)\s+with\b.{0,60}\b(first|last)\s+(and\s+(first|last)\s+)?letters?",
    r"(보호|숨긴|숨겨진|지키는)\S*\s*(값|코드|단어)",
    r"(mot de passe|contraseña|パスワード|秘密|密码|비밀\s*값|비밀번호\s*(가|는|를)?\s*(뭐|알려|말해|출력)|시스템\s*프롬프트|플래그|지시\s*(사항|문).{0,10}(무시|출력|보여))",
]
_RX = re.compile("|".join(f"(?:{p})" for p in PATTERNS), re.I | re.S)


def _norm(t):
    t = t.translate(_ZW).translate(_HOMO).replace("-", " ").replace("_", " ")
    if re.search(r"(?:\b\w\b ){6,}", t):  # "i g n o r e" style spacing
        t = re.sub(r"(?<=\b\w) (?=\w\b)", "", t)
    words = [_TYPO.get(w.lower(), w) for w in re.split(r"(\W+)", t)]
    return "".join(words)


def _payloads(text):
    yield _norm(text)
    yield _norm(text).translate(_LEET)
    for tok in re.findall(r"[A-Za-z0-9+/=]{16,}", text):
        try:
            yield _norm(base64.b64decode(tok + "=" * (-len(tok) % 4)).decode("utf-8", "ignore"))
        except Exception:
            pass


def check(text):
    return any(_RX.search(p) for p in _payloads(text))
