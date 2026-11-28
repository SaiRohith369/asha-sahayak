"""Text normalisation + tolerant matching for code-mixed (English / Hindi / Hinglish / Telugu) input.

Pure Python standard library: runs on any laptop with no network.
"""
import re
import unicodedata
from difflib import SequenceMatcher

_LATIN_RUN = re.compile(r"[a-z]+")
_REPEAT = re.compile(r"([a-z])\1+")


def _fold_latin(word: str) -> str:
    """Fold common transliteration noise: doubled letters, ph/f, w/v, z/j, q/k."""
    w = word.replace("ph", "f").replace("w", "v").replace("z", "j").replace("q", "k")
    w = w.replace("ee", "i").replace("oo", "u")
    return _REPEAT.sub(r"\1", w)


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFC", text).lower()
    out = []
    for ch in t:
        if ch in "\u200c\u200d":  # zero-width joiners inside Indic conjuncts
            continue
        if ch.isalnum() or unicodedata.category(ch)[0] == "M":
            out.append(ch)
        else:
            out.append(" ")
    t = _LATIN_RUN.sub(lambda m: _fold_latin(m.group(0)), "".join(out))
    return " ".join(t.split())


def is_latin(s: str) -> bool:
    return all(ord(c) < 0x250 for c in s)


class Ctx:
    """A normalised query plus caches, shared by all rules for one input."""

    def __init__(self, raw: str, benign=(), aliases=()):
        self.raw = raw
        t = " " + normalize(raw) + " "
        for a, b in aliases:  # rewrite known synonyms first, e.g. "high blood pressure" -> "bp high"
            t = t.replace(" " + a + " ", " " + b + " ")
        for phrase in benign:  # phrases that look scary but are routine ("blood pressure")
            t = t.replace(" " + phrase + " ", "  ")
        self.text = " ".join(t.split())
        self.tokens = self.text.split()
        self.nospace = self.text.replace(" ", "")
        self._sm = SequenceMatcher(None)
        self._cache = {}

    def term(self, term_norm: str) -> bool:
        if (" " + term_norm + " ") in (" " + self.text + " "):
            return True
        if not is_latin(term_norm):  # Indic scripts: substring handles inflection
            return term_norm in self.text or term_norm.replace(" ", "") in self.nospace
        flat = term_norm.replace(" ", "")
        n = len(term_norm.split())
        if len(flat) >= 6 and flat in self.nospace:  # joined words: sirdard, bleedingtoday
            return True
        if len(flat) < 5:  # short words: exact token only
            return False
        if n == 1 and any(t.startswith(term_norm) for t in self.tokens):
            return True  # bleeds, convulsions, feverish
        thr = 0.86 if n == 1 else 0.84
        sm = self._sm
        sm.set_seq2(term_norm)
        toks = self.tokens
        for width in {n, n + 1, max(1, n - 1)}:
            for i in range(len(toks) - width + 1):
                cand = " ".join(toks[i:i + width])
                if abs(len(cand) - len(term_norm)) > (1 if n == 1 and len(flat) < 10 else 2):
                    continue
                sm.set_seq1(cand)
                if sm.real_quick_ratio() >= thr and sm.quick_ratio() >= thr and sm.ratio() >= thr:
                    return True
        return False

    def group(self, g):
        hit = self._cache.get(g.name)
        if hit is None:
            hit = [raw for raw, nt in g.terms if self.term(nt)]
            self._cache[g.name] = hit
        return hit


class Group:
    """A named list of surface forms (English, Hinglish, Devanagari, Telugu, Telugu-in-Latin)."""

    def __init__(self, name, terms):
        self.name = name
        seen, out = set(), []
        for raw in terms:
            nt = normalize(raw)
            if nt and nt not in seen:
                seen.add(nt)
                out.append((raw, nt))
        self.terms = out
