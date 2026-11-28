"""Footprint benchmark: package size, model size, RAM, CPU latency. Writes reports/benchmark.md and .json.
Run it on the SAME kind of machine you will demo on (ideally a low-end CPU-only laptop) and quote THOSE numbers.
"""
import json, os, platform, statistics, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def rss_mb():
    try:
        import psutil
        return psutil.Process().memory_info().rss / 1e6
    except Exception:
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def dir_kb(path, exts=None):
    total = 0
    for base, _, files in os.walk(path):
        if "__pycache__" in base: continue
        for f in files:
            if exts is None or f.endswith(exts): total += os.path.getsize(os.path.join(base, f))
    return round(total / 1024, 1)


def main():
    t_import0 = time.perf_counter(); rss0 = rss_mb()
    from asha.assistant import Assistant
    from asha import planner
    t_load0 = time.perf_counter()
    a = Assistant()
    load_ms = (time.perf_counter() - t_load0) * 1000
    rss_loaded = rss_mb()
    queries = [l.split("|", 2)[2] for l in open(os.path.join(ROOT, "data", "eval_danger.txt"), encoding="utf-8")
               if l.strip() and not l.startswith("#")]
    queries += [l.split("|")[1] for l in open(os.path.join(ROOT, "data", "eval_qa.txt"), encoding="utf-8")
                if l.strip() and not l.startswith("#")]
    for q in queries[:10]: a.ask(q)  # warm-up
    lat = []
    for _ in range(3):
        for q in queries:
            t = time.perf_counter(); a.ask(q); lat.append((time.perf_counter() - t) * 1000)
    lat.sort()
    p = lambda x: round(lat[min(len(lat) - 1, int(len(lat) * x))], 2)
    t = time.perf_counter(); items = planner.plan(None if False else __import__("datetime").date(2026, 11, 28)); plan_ms = (time.perf_counter() - t) * 1000
    cpu = platform.processor() or platform.machine()
    res = {
        "machine": {"python": platform.python_version(), "os": platform.platform(), "cpu": cpu, "cores": os.cpu_count(), "gpu_used": False},
        "model": {"type": "rules + char-ngram TF-IDF retrieval (no neural model)", "model_size_mb": 0,
                  "llm": "not loaded (optional, see asha/llm.py)"},
        "package_size_kb": {"code": dir_kb(os.path.join(ROOT, "asha"), (".py", ".html")),
                            "protocol_data": dir_kb(os.path.join(ROOT, "data"), ("protocols.json",)),
                            "register_csv": dir_kb(os.path.join(ROOT, "data"), ("register.csv",))},
        "startup_ms_assistant_load": round(load_ms, 1),
        "ram_mb": {"before_load": round(rss0, 1), "after_load": round(rss_loaded, 1), "after_queries": round(rss_mb(), 1)},
        "answer_latency_ms": {"queries_timed": len(lat), "p50": p(0.5), "p95": p(0.95), "max": round(lat[-1], 2),
                              "mean": round(statistics.mean(lat), 2)},
        "visit_plan_ms_for_551_rows": round(plan_ms, 1), "visit_items": len(items),
        "note": "Measured on THIS machine. Re-run on the demo hardware. If you add a local LLM, its file size, RAM and latency must be added here.",
    }
    json.dump(res, open(os.path.join(ROOT, "reports", "benchmark.json"), "w"), indent=2)
    md = f"""# Footprint benchmark (measured)

Machine: Python {res['machine']['python']}, {res['machine']['cores']} cores, CPU-only. {res['machine']['os']}

| Metric | Value |
|---|---|
| Neural model size | {res['model']['model_size_mb']} MB (rules + n-gram retrieval; optional LLM not loaded) |
| Code + UI | {res['package_size_kb']['code']} KB |
| Protocol data | {res['package_size_kb']['protocol_data']} KB |
| Startup (index build) | {res['startup_ms_assistant_load']} ms |
| RAM after load | {res['ram_mb']['after_load']} MB (process total, includes Python) |
| Answer latency p50 / p95 / max | {res['answer_latency_ms']['p50']} / {res['answer_latency_ms']['p95']} / {res['answer_latency_ms']['max']} ms |
| Visit plan for the 551-row register | {res['visit_plan_ms_for_551_rows']} ms |

{res['note']}
"""
    open(os.path.join(ROOT, "reports", "benchmark.md"), "w").write(md)
    print(md)

main()
