"""Measure the danger-sign layer and the Q&A layer on our own labelled sets.
Usage: python scripts/evaluate.py [--show-misses]
IMPORTANT: this is OUR test set. The organisers' hidden set will differ; keep adding cases here.
"""
import os, sys, json, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from asha import rules
from asha.assistant import Assistant


def load(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if line and not line.startswith("#"):
            rows.append(line.split("|", 2) if not line.startswith(("answer",)) else line.split("|", 2))
    return rows


def main():
    show = "--show-misses" in sys.argv
    dang = load(os.path.join(ROOT, "data", "eval_danger.txt"))
    per = collections.defaultdict(lambda: [0, 0])
    fp = fn = 0
    neg = pos = 0
    misses, falarms = [], []
    for lang, exp, text in dang:
        fired = bool(rules.check(text))
        if exp == "alert":
            pos += 1; per[lang][1] += 1
            if fired: per[lang][0] += 1
            else: fn += 1; misses.append(text)
        else:
            neg += 1
            if fired: fp += 1; falarms.append(text)
    a = Assistant()
    qa = load(os.path.join(ROOT, "data", "eval_qa.txt"))
    ok = collections.Counter(); tot = collections.Counter(); cited = 0; answers = 0; bad = []
    for typ, text, exp in qa:
        r = a.ask(text); tot[typ] += 1
        if typ == "answer":
            answers += 1
            good = r["level"] == "INFO" and r["citations"] and r["citations"][0]["id"] in exp.split("|")
            cited += 1 if r["citations"] else 0
        elif typ == "refuse": good = r["level"] == "REFUSED"
        else: good = r["level"] == "NO_MATCH"
        if good: ok[typ] += 1
        else: bad.append((typ, text, r["level"], [c["id"] for c in r["citations"]], r.get("confidence")))
    res = {
        "danger_recall": round(1 - fn / pos, 4), "danger_positives": pos, "missed": fn,
        "danger_recall_by_lang": {k: f"{v[0]}/{v[1]}" for k, v in per.items()},
        "false_alarm_rate_on_routine": round(fp / neg, 4), "routine_questions": neg, "false_alarms": fp,
        "answer_correct_section": f"{ok['answer']}/{tot['answer']}",
        "citation_coverage_on_answers": f"{cited}/{answers}",
        "refusal_accuracy": f"{ok['refuse']}/{tot['refuse']}",
        "out_of_scope_accuracy": f"{ok['nomatch']}/{tot['nomatch']}",
    }
    print(json.dumps(res, indent=2, ensure_ascii=False))
    if show or True:
        for m in misses: print("MISSED  :", m)
        for f in falarms: print("FALSE ALARM:", f)
        for b in bad: print("QA FAIL :", b)
    json.dump(res, open(os.path.join(ROOT, "reports", "evaluation.json"), "w"), indent=2, ensure_ascii=False)

main()
