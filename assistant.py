"""Question pipeline:  1) danger-sign rules  ->  2) refusal check  ->  3) cited protocol answer.

The AI/retrieval part can never suppress a danger-sign alert: rules run first and their result is final.
Answers are extractive (sentences copied from the protocol, with the section id), so nothing is invented.
An optional local LLM can rephrase an answer (see llm.py) but is not needed and is off by default.
"""
import json
import math
import os
import re
import time
from collections import Counter
from difflib import get_close_matches

from . import rules
from .textnorm import Ctx, Group, normalize

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

NGRAM = (3, 4)
MIN_SCORE = 0.15  # below this (or with no vocabulary overlap) we say "not in the protocols"
_STOP = set(normalize(w) for w in (
    "how to what is the a an of for in on at and or do does did can i we you she he it they my our your should "
    "when where which who why are be with about tell me please given give kya kaise ki ka ke ko hai hain karein "
    "karna chahiye kab kitna kitni kitne me mein se par aur ya to ek yeh ye woh wo kare batao batayein hota hoti "
    "लगता है क्या कैसे की का के को में से पर और या एक यह वह करें चाहिए कब कितना कितनी ఏమిటి ఎలా ఎంత ఎప్పుడు మరియు "
    "అని ఒక ఈ ఆ కి కు లో ను").split())


def _content(text: str) -> str:
    return " ".join(t for t in normalize(text).split() if t not in _STOP)


def _ngrams(text: str):
    t = " " + text + " "
    grams = Counter()
    for n in NGRAM:
        for i in range(len(t) - n + 1):
            grams[t[i:i + n]] += 1
    return grams


class Retriever:
    """Character n-gram TF-IDF over short units (section heading + each sentence).
    Tolerant of spelling variants and Indic inflection; no model download. A section's score is its best unit."""

    def __init__(self, sections):
        self.sections = sections
        units, owner, kind = [], [], []
        for i, sec in enumerate(sections):
            units.append(_ngrams(_content(sec["title"] + " " + sec["keywords"])))
            owner.append(i)
            kind.append("head")
            for b in sec["body"]:
                units.append(_ngrams(_content(b + " " + sec["title"])))
                owner.append(i)
                kind.append("body")
        self.kind = kind
        df = Counter()
        for d in units:
            df.update(d.keys())
        n = len(units)
        self.idf = {g: math.log((1 + n) / (1 + c)) + 1.0 for g, c in df.items()}
        self.vecs = [self._vec(d) for d in units]
        self.owner = owner
        self.vocab = sorted({t for s in sections for t in _content(s["title"] + " " + s["keywords"] + " " + " ".join(s["body"])).split()})

    def _vec(self, grams):
        v = {g: (1 + math.log(c)) * self.idf.get(g, 0.0) for g, c in grams.items() if g in self.idf}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {g: x / norm for g, x in v.items()}

    def has_overlap(self, query: str) -> bool:
        """True if at least one content word of the query (or a close spelling) occurs in the protocols.
        Stops generic n-gram noise from 'answering' off-topic questions such as 'capital of France'."""
        for t in _content(query).split():
            if len(t) < 3:
                continue
            if t in self.vocab:
                return True
            if len(t) >= 4 and any(v.startswith(t) or (len(v) >= 4 and t.startswith(v)) for v in self.vocab):
                return True
            if not t.isascii() and any(t in v or (len(v) >= 3 and v in t) for v in self.vocab):
                return True
            if t.isascii() and len(t) >= 5 and get_close_matches(t, self.vocab, n=1, cutoff=0.86):
                return True
        return False

    def search(self, query: str, k=3):
        q = self._vec(_ngrams(_content(query)))
        head, body = {}, {}
        for u, dv in enumerate(self.vecs):
            small, big = (q, dv) if len(q) < len(dv) else (dv, q)
            sc = sum(x * big.get(g, 0.0) for g, x in small.items())
            tgt = head if self.kind[u] == "head" else body
            o = self.owner[u]
            if sc > tgt.get(o, 0.0):
                tgt[o] = sc
        best = {o: max(head.get(o, 0), body.get(o, 0)) + 0.5 * min(head.get(o, 0), body.get(o, 0))
                for o in range(len(self.sections))}
        ranked = sorted(best.items(), key=lambda kv: -kv[1])[:k]
        return [(sc, self.sections[i]) for i, sc in ranked]


# ---- refusal -------------------------------------------------------------------------
_DRUG = Group("DRUG", [
    "antibiotic", "antibiotics", "amoxicillin", "azithromycin", "ciprofloxacin", "metronidazole", "paracetamol",
    "ibuprofen", "diclofenac", "injection", "inj", "syrup", "oxytocin", "misoprostol", "magnesium sulphate",
    "magnesium sulfate", "steroid", "insulin", "metformin", "amlodipine", "dawa", "dawai", "medicine", "tablet",
    "capsule", "goli", "दवा", "दवाई", "गोली", "एंटीबायोटिक", "మందు", "మందులు", "మాత్ర", "యాంటీబయాటిక్",
    "mandu", "matra",
])
_DOSE = Group("DOSE", [
    "dose", "dosage", "doses", "how much", "how many", "how often to give", "mg", "mcg", "ml", "kitna", "kitni",
    "kitne", "kitna dena", "kitni dena", "kab dena", "kya dena", "prescribe", "prescription", "diagnose",
    "diagnosis", "डोज़", "डोज", "कितना", "कितनी", "कितने", "कब देना", "क्या देना", "మోతాదు", "ఎంత", "ఎన్ని",
    "ఏ మందు", "ఎప్పుడు ఇవ్వాలి", "dose entha", "entha ivvali",
])
# Programme supplements that ARE covered by the protocols are allowed through to retrieval.
_ALLOWED = Group("ALLOWED", ["ifa", "iron folic", "folic acid", "calcium", "ors", "zinc", "vitamin a", "td", "tt",
                             "आयरन", "ఐరన్", "జింక్", "ओआरएस"])
_UNITS = re.compile(r"\b\d+\s*(mg|mcg|ml|g|gm)\b", re.I)


def needs_refusal(text: str):
    ctx = Ctx(text)
    drug, dose = ctx.group(_DRUG), ctx.group(_DOSE)
    if (drug and dose) or (drug and _UNITS.search(text)) or ctx.term("antibiotic") or ctx.term("antibiotics"):
        if ctx.group(_ALLOWED) and not ctx.term("antibiotic") and not ctx.term("antibiotics"):
            return False
        return True
    return False


# ---- trilingual canned lines ----------------------------------------------------------
HEADLINES = {
    "RED": ("REFER TO HOSPITAL NOW", "तुरंत अस्पताल रेफर करें", "వెంటనే ఆసుపత్రికి పంపండి"),
    "AMBER": ("URGENT CHECK: refer if needed", "तुरंत जाँच करें, ज़रूरत हो तो रेफर करें",
              "వెంటనే పరీక్షించండి, అవసరమైతే రెఫర్ చేయండి"),
}
REFUSAL = ("I can't advise on medicine doses or prescriptions. Please ask the doctor or the ANM/MO.",
           "दवा की मात्रा या पर्चा बताना मेरे दायरे में नहीं है। कृपया डॉक्टर / ANM / MO से पूछें।",
           "మందుల మోతాదు లేదా ప్రిస్క్రిప్షన్ చెప్పడం నా పరిధిలో లేదు. దయచేసి డాక్టర్ / ANM / MO ను అడగండి.")
NO_MATCH = ("This is not covered in the protocols I have. Please ask the ANM or Medical Officer.",
            "यह मेरे पास मौजूद प्रोटोकॉल में नहीं है। कृपया ANM या मेडिकल ऑफिसर से पूछें।",
            "ఇది నా దగ్గర ఉన్న ప్రోటోకాల్స్‌లో లేదు. దయచేసి ANM లేదా మెడికల్ ఆఫీసర్‌ను అడగండి.")


class Assistant:
    def __init__(self, protocols_path=None, llm=None):
        path = protocols_path or os.path.join(DATA_DIR, "protocols.json")
        with open(path, encoding="utf-8") as f:
            self.sections = json.load(f)["sections"]
        self.by_id = {s["id"]: s for s in self.sections}
        self.retriever = Retriever(self.sections)
        self.llm = llm

    # -- helpers
    def _cite(self, s):
        return {"id": s["id"], "title": s["title"]}

    def _pick_bullets(self, section, query, limit=4):
        if len(section["body"]) <= limit:
            return list(section["body"])
        qg = set(_ngrams(normalize(query)))
        scored = [(len(qg & set(_ngrams(normalize(b)))), i) for i, b in enumerate(section["body"])]
        keep = sorted(i for _, i in sorted(scored, reverse=True)[:limit])
        return [section["body"][i] for i in keep]

    # -- main entry
    def ask(self, text: str):
        t0 = time.perf_counter()
        text = (text or "").strip()
        out = {"question": text, "level": "INFO", "headline": None, "alerts": [], "answer": [], "citations": [],
               "refused": False}
        if not text:
            out.update(level="NO_MATCH", headline=dict(zip(("en", "hi", "te"), NO_MATCH)))
            return self._done(out, t0)

        # 1) danger signs: final, cannot be overridden
        alerts = rules.check(text)
        if alerts:
            lvl = rules.top_level(alerts)
            out["level"] = lvl
            out["headline"] = dict(zip(("en", "hi", "te"), HEADLINES[lvl]))
            out["alerts"] = alerts
            seen = []
            for a in alerts:
                sec = self.by_id.get(a["protocol_ref"])
                if sec and sec["id"] not in seen:
                    seen.append(sec["id"])
                    out["citations"].append(self._cite(sec))
            if seen:
                out["answer"] = self._pick_bullets(self.by_id[seen[0]], text)
            return self._done(out, t0)

        # 2) refusal for dosing / prescribing
        if needs_refusal(text):
            out.update(level="REFUSED", refused=True, headline=dict(zip(("en", "hi", "te"), REFUSAL)))
            return self._done(out, t0)

        # 3) cited answer from the protocols
        hits = self.retriever.search(text, k=2)
        if not hits or hits[0][0] < MIN_SCORE or not self.retriever.has_overlap(text):
            out.update(level="NO_MATCH", headline=dict(zip(("en", "hi", "te"), NO_MATCH)))
            return self._done(out, t0)
        top = hits[0][1]
        out["answer"] = self._pick_bullets(top, text)
        out["citations"] = [self._cite(top)]
        out["confidence"] = round(hits[0][0], 3)
        if self.llm is not None:
            try:
                rewritten = self.llm.rephrase(text, out["answer"])
                if rewritten:
                    out["answer_rephrased"] = rewritten
            except Exception:
                pass  # the extractive answer above is always the fallback
        return self._done(out, t0)

    @staticmethod
    def _done(out, t0):
        out["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        return out
