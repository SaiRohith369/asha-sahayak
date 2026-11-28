# Footprint benchmark (measured)

Machine: Python 3.12.3, 1 cores, CPU-only. Linux-6.18.44-fc-v880-x86_64-with-glibc2.39

| Metric | Value |
|---|---|
| Neural model size | 0 MB (rules + n-gram retrieval; optional LLM not loaded) |
| Code + UI | 60.0 KB |
| Protocol data | 15.8 KB |
| Startup (index build) | 19.8 ms |
| RAM after load | 20.5 MB (process total, includes Python) |
| Answer latency p50 / p95 / max | 4.32 / 7.58 / 13.02 ms |
| Visit plan for the 551-row register | 6.0 ms |

Measured on THIS machine. Re-run on the demo hardware. If you add a local LLM, its file size, RAM and latency must be added here.
