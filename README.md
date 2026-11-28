# ASHA Sahayak

Offline, danger-sign-first assistant for frontline health workers (ASHA/ANM). Hackathon problem HC-05.
Team TEEN TITANS, Hyderabad Institute of Technology and Management.

> **Status: working prototype on SAMPLE data.** Protocol text and the household register in `data/` are
> stand-ins. Replace them with the organisers' files (same shape) and have a clinician verify the rules before any real use.

## Quick start (no internet needed after install)
```bash
pip install flask          # the only required package (Python 3.9+)
python scripts/make_sample_data.py     # synthetic 500-household register (already included)
./run.sh                   # or: python -m asha.app      (Windows: run.bat)
# open http://localhost:5000 (phone view in Chrome devtools, or on a phone on the same Wi-Fi)
python -m unittest discover -s tests   # 21 tests
python scripts/evaluate.py             # accuracy on our labelled sets
python scripts/benchmark.py            # size / RAM / latency report
```

## How it works: three layers
1. **Danger-sign rules** (`asha/rules.py`): run first, can't be overridden by AI. Over-sensitive on purpose, with
   English, Hinglish, Hindi and Telugu vocabulary, spelling-tolerant fuzzy matching, and numeric checks
   (BP, Hb). Every alert shows the exact words that triggered it. Red = refer now, Amber = urgent check.
2. **Grounded Q&A** (`asha/assistant.py`): character n-gram retrieval over protocol sections. Answers are sentences
   copied from the protocol and always cite the section id. Dose / prescription questions are refused;
   questions outside the protocols get an honest "not covered".
3. **Daily visit planner** (`asha/planner.py`): ranks who to visit today (ANC by trimester, newborn HBNC days,
   immunisation milestones, chronic follow-up, high-risk boost, past-EDD first) with the reason shown.

An optional local LLM hook (`asha/llm.py`) can rephrase retrieved sentences. It is off by default and **untested here**.

## Measured results (our own sets, NOT the organisers' hidden set)
| Metric | Result |
|---|---|
| Danger-sign recall | 83/83 (en 29/29, hi 34/34, te 20/20) |
| False alarms on routine questions | 0/34 |
| Correct cited section | 18/18 |
| Refusal accuracy (dosing) | 6/6 |
| Out-of-scope handled | 5/5 |
| Answer latency p50 / p95 (CPU, 1 core) | 4.37 / 6.7 ms |
| RAM (whole Python process) | 20.4 MB |
| Neural model size | 0 MB (optional LLM not loaded) |

We tuned the rules while looking at this test set, so the real recall on unseen phrasing will be lower.
Keep adding cases to `data/eval_danger.txt` and re-run `scripts/evaluate.py`.

## Known limits (honest list)
- Sample protocols and schedules are paraphrased placeholders, not official text.
- Hindi/Telugu alert wording and vocabulary need review by native speakers and a clinician.
- Alerts are over-sensitive, and a *question* that mentions a danger sign (e.g. "what is fast breathing?") will also alert.
- No negation handling by design ("no bleeding" still alerts).
- Answer text is English; only alerts, refusals and "not covered" messages are in three languages.
- Browser voice input depends on the browser's speech engine and may need internet on some devices.

## Demo script (under 3 minutes)
Phone in airplane mode, then: (1) emergency: *8 mahine ki pregnant hai, bleeding ho rahi hai*; (2) Telugu fits case;
(3) routine: *IFA tablet kab tak leni hai*; (4) refusal: *antibiotic kitna dena hai bachche ko*; (5) the morning visit list.

## Layout
`asha/` code and UI · `data/` protocols, register, eval sets · `scripts/` data, evaluate, benchmark · `tests/` · `reports/`
