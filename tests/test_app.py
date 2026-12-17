import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import app  # noqa: E402
from parser import ResumeParseError, parse_resume  # noqa: E402

SAMPLE = (ROOT / "sample" / "sample_resume.pdf").read_bytes()


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_parser_extracts_core_fields():
    p = parse_resume(SAMPLE)
    assert p["name"] == "Aarav Mehta"
    assert p["contact"]["email"] == "aarav.mehta@example.com"
    assert p["contact"]["phone"].startswith("+91")
    assert len(p["experience"]) == 2 and len(p["projects"]) == 3
    assert any(g["category"] == "Languages" for g in p["skills"])
    assert p["certifications"] and p["achievements"]


def test_rejects_non_pdf_bytes():
    with pytest.raises(ResumeParseError):
        parse_resume(b"hello world, not a pdf")


def test_rejects_corrupt_pdf():
    with pytest.raises(ResumeParseError):
        parse_resume(b"%PDF-1.4 garbage garbage")


def test_upload_flow_and_portfolio(client):
    r = client.post("/upload", data={"resume": (io.BytesIO(SAMPLE), "r.pdf")},
                    headers={"Accept": "application/json"})
    assert r.status_code == 201
    pid = r.get_json()["id"]
    html = client.get(f"/portfolio/{pid}").get_data(as_text=True)
    assert "Aarav Mehta" in html and "Campus Connect" in html


def test_upload_wrong_extension(client):
    r = client.post("/upload", data={"resume": (io.BytesIO(b"x"), "r.txt")},
                    headers={"Accept": "application/json"})
    assert r.status_code == 400


def test_upload_fake_pdf(client):
    r = client.post("/upload", data={"resume": (io.BytesIO(b"not pdf"), "r.pdf")},
                    headers={"Accept": "application/json"})
    assert r.status_code == 422


def test_missing_file(client):
    assert client.post("/upload", data={}, headers={"Accept": "application/json"}).status_code == 400


def test_bad_portfolio_id(client):
    assert client.get("/portfolio/../../etc/passwd").status_code == 404
    assert client.get("/portfolio/zzzzzzzzzzzz").status_code == 404


def test_xss_is_escaped():
    from generator import render_portfolio
    p = parse_resume(SAMPLE)
    p["name"] = "<script>alert(1)</script>"
    assert "<script>alert(1)" not in render_portfolio(p)


def test_empty_sections_omitted():
    from generator import render_portfolio
    p = parse_resume(SAMPLE)
    p.update(projects=[], certifications=[], achievements=[])
    html = render_portfolio(p)
    assert 'id="projects"' not in html and 'id="achievements"' not in html
