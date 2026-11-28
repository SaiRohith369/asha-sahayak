"""Phone-style web UI + JSON API. Everything is served locally; no external network calls.
Run:  python -m asha.app   then open http://localhost:5000  (use Chrome devtools phone view, or open on a phone on the same Wi-Fi)
"""
import json
import os
from datetime import date, datetime

from flask import Flask, jsonify, request, send_from_directory

from . import planner
from .assistant import DATA_DIR, Assistant
from .llm import maybe_load

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
app = Flask(__name__, static_folder=STATIC, static_url_path="/static")
assistant = Assistant(llm=maybe_load())
_register = None


def register():
    global _register
    if _register is None:
        _register = planner.load_register()
    return _register


def meta():
    try:
        with open(os.path.join(DATA_DIR, "meta.json")) as f:
            return json.load(f)
    except OSError:
        return {}


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.post("/api/ask")
def api_ask():
    q = (request.get_json(silent=True) or {}).get("q", "")
    return jsonify(assistant.ask(q))


@app.get("/api/visits")
def api_visits():
    d = request.args.get("date") or meta().get("reference_date") or date.today().isoformat()
    try:
        today = datetime.strptime(d, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "date must be YYYY-MM-DD"}), 400
    items = planner.plan(today, register())
    limit = int(request.args.get("limit", 15))
    return jsonify({"date": d, "summary": planner.summary(items), "items": items[:limit] if limit else items,
                    "sample_data": meta().get("sample_data", False), "households": meta().get("households")})


@app.get("/api/protocol/<sid>")
def api_protocol(sid):
    s = assistant.by_id.get(sid)
    return (jsonify(s), 200) if s else (jsonify({"error": "not found"}), 404)


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "sections": len(assistant.sections), "llm": assistant.llm is not None})


def main():
    app.run(host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", 5000)), debug=False)


if __name__ == "__main__":
    main()
