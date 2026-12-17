"""Resume -> Portfolio. Flask backend: upload a PDF, parse it, generate a static portfolio site."""
import json
import os
import re
import uuid
from pathlib import Path

from flask import (Flask, abort, jsonify, redirect, render_template, request,
                   send_file, send_from_directory, url_for)

from generator import render_portfolio
from parser import ResumeParseError, parse_resume

BASE = Path(__file__).parent
OUT_DIR = BASE / "generated"
OUT_DIR.mkdir(exist_ok=True)
MAX_MB = int(os.environ.get("MAX_UPLOAD_MB", "5"))

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024
ID_RE = re.compile(r"^[a-f0-9]{12}$")


def _wants_json() -> bool:
    return request.headers.get("Accept", "").startswith("application/json") or request.args.get("format") == "json"


def _error(message: str, status: int):
    if _wants_json():
        return jsonify(error=message), status
    return render_template("index.html", error=message), status


@app.get("/")
def index():
    return render_template("index.html", error=None)


@app.post("/upload")
def upload():
    f = request.files.get("resume")
    if f is None or not f.filename:
        return _error("Please choose a PDF resume to upload.", 400)
    if not f.filename.lower().endswith(".pdf"):
        return _error("Only PDF files are supported (.pdf).", 400)
    data = f.read()
    if not data:
        return _error("The uploaded file is empty.", 400)
    try:
        profile = parse_resume(data)
    except ResumeParseError as exc:
        return _error(str(exc), 422)
    except Exception:  # never leak a stack trace to the user
        app.logger.exception("Unexpected parsing failure")
        return _error("Something went wrong while processing the resume. Please try another PDF.", 500)

    pid = uuid.uuid4().hex[:12]
    folder = OUT_DIR / pid
    folder.mkdir(parents=True)
    (folder / "profile.json").write_text(json.dumps(profile, indent=2), encoding="utf-8")
    (folder / "index.html").write_text(render_portfolio(profile), encoding="utf-8")
    if _wants_json():
        return jsonify(id=pid, portfolio_url=url_for("portfolio", pid=pid), profile=profile), 201
    return redirect(url_for("preview", pid=pid))


def _folder(pid: str) -> Path:
    if not ID_RE.match(pid) or not (OUT_DIR / pid / "index.html").exists():
        abort(404)
    return OUT_DIR / pid


@app.get("/p/<pid>")
def preview(pid):
    _folder(pid)
    return render_template("preview.html", pid=pid)


@app.get("/portfolio/<pid>")
def portfolio(pid):
    return send_from_directory(_folder(pid), "index.html")


@app.get("/portfolio/<pid>/download")
def download(pid):
    return send_file(_folder(pid) / "index.html", as_attachment=True, download_name="portfolio.html")


@app.get("/api/profile/<pid>")
def profile_json(pid):
    return send_from_directory(_folder(pid), "profile.json")


@app.errorhandler(413)
def too_large(_):
    return _error(f"File too large. Maximum size is {MAX_MB} MB.", 413)


@app.errorhandler(404)
def not_found(_):
    if _wants_json():
        return jsonify(error="Not found"), 404
    return render_template("index.html", error="That page or portfolio does not exist."), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
