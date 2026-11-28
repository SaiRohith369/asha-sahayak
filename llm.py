"""OPTIONAL local LLM hook. OFF by default; the app works fully without it.

If you have a small GGUF model (e.g. a 0.5-1.5B instruct model) and `pip install llama-cpp-python`,
set ASHA_LLM_PATH=/path/to/model.gguf. The model may ONLY rephrase the protocol sentences we already
retrieved; it never decides danger signs (the rule layer does) and the cited extractive answer is always shown.

NOTE: written in a sandbox with no network and no model file, so this path is UNTESTED here.
Test it on your laptop before relying on it, and report its size/RAM/latency with scripts/benchmark.py.
"""
import os


class LocalLLM:
    def __init__(self, path, n_ctx=1024, n_threads=None):
        from llama_cpp import Llama  # imported lazily so the base app needs no extra packages
        self.path = path
        self.model = Llama(model_path=path, n_ctx=n_ctx, n_threads=n_threads or os.cpu_count(), verbose=False)

    def rephrase(self, question, bullets):
        prompt = ("Rewrite the following health-worker protocol points as a short, simple answer to the question. "
                  "Use ONLY these points. Do not add medicines, doses or new facts.\n\n"
                  f"Question: {question}\nPoints:\n- " + "\n- ".join(bullets) + "\n\nAnswer:")
        out = self.model(prompt, max_tokens=160, temperature=0.0, stop=["\n\n"])
        return out["choices"][0]["text"].strip() or None

    def size_mb(self):
        return round(os.path.getsize(self.path) / 1e6, 1)


def maybe_load():
    path = os.environ.get("ASHA_LLM_PATH")
    if path and os.path.exists(path):
        try:
            return LocalLLM(path)
        except Exception as e:  # missing package or bad model: fall back silently to extractive answers
            print("LLM not loaded:", e)
    return None
