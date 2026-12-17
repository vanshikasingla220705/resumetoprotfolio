"""Turns a structured profile into a single, self-contained static HTML portfolio."""
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape

_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=select_autoescape(["html"]),
)


def _initials(name: str) -> str:
    parts = [p for p in (name or "").split() if p]
    return ("".join(p[0] for p in parts[:2]) or "P").upper()


def has_content(profile: dict) -> dict:
    """Which sections should be rendered (no empty sections, nothing invented)."""
    c = profile["contact"]
    return {
        "about": bool(profile["about"]),
        "education": bool(profile["education"]),
        "experience": bool(profile["experience"]),
        "skills": bool(profile["skills"]),
        "projects": bool(profile["projects"]),
        "certifications": bool(profile["certifications"] or profile["achievements"]),
        "contact": bool(c["email"] or c["phone"] or c["location"] or c["links"]),
    }


def render_portfolio(profile: dict) -> str:
    return _env.get_template("portfolio.html").render(
        p=profile, show=has_content(profile), initials=_initials(profile["name"])
    )
