"""Heuristic resume parser: PDF -> structured profile dict.

Pipeline:  PDF bytes -> raw text (pypdf) -> header info (name, headline, contacts)
           -> section splitting (by heading keywords) -> per-section structuring.

Nothing is invented: a section that is not found simply stays empty and the
portfolio generator omits it.
"""
from __future__ import annotations

import io
import re
from typing import Dict, List, Optional

from pypdf import PdfReader
from pypdf.errors import PdfReadError


class ResumeParseError(Exception):
    """Raised for user-facing problems (bad file, scanned PDF, ...)."""


# ----------------------------------------------------------------- text extraction
def extract_text(data: bytes) -> str:
    if not data.startswith(b"%PDF"):
        raise ResumeParseError("This file is not a valid PDF document.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                if not reader.decrypt(""):
                    raise ResumeParseError("The PDF is password protected. Please upload an unlocked copy.")
            except ResumeParseError:
                raise
            except Exception:
                raise ResumeParseError("The PDF is password protected. Please upload an unlocked copy.")
        pages = []
        for p in reader.pages:
            try:  # layout mode keeps differently-sized lines (name / headline) apart
                pages.append(p.extract_text(extraction_mode="layout") or "")
            except Exception:
                pages.append(p.extract_text() or "")
    except ResumeParseError:
        raise
    except (PdfReadError, ValueError, KeyError, OSError) as exc:
        raise ResumeParseError("The PDF appears to be corrupted and could not be read.") from exc
    text = "\n".join(pages).strip()
    if len(text) < 40:
        raise ResumeParseError(
            "No readable text found. Scanned/image-only PDFs are not supported - "
            "please upload a text-based PDF."
        )
    return text


# ----------------------------------------------------------------- constants
SECTION_ALIASES = {
    "about": ["summary", "professional summary", "profile", "about", "about me", "objective",
              "career objective", "personal statement", "overview"],
    "education": ["education", "academic background", "academics", "educational qualifications",
                  "academic qualifications"],
    "experience": ["experience", "work experience", "professional experience", "employment",
                   "employment history", "internships", "internship experience", "work history",
                   "internships and experience", "experience and internships"],
    "skills": ["skills", "technical skills", "key skills", "core competencies", "technologies",
               "skills and tools", "tech stack", "technical proficiencies", "skills summary"],
    "projects": ["projects", "personal projects", "academic projects", "key projects",
                 "selected projects", "project experience", "technical projects"],
    "certifications": ["certifications", "certificates", "licenses and certifications",
                       "courses", "certifications and courses", "certification"],
    "achievements": ["achievements", "awards", "honors", "honours", "awards and achievements",
                     "accomplishments", "achievements and awards", "positions of responsibility",
                     "extracurricular", "extracurriculars", "extra-curricular activities",
                     "leadership"],
    "contact": ["contact", "contact information", "contact details", "links"],
}
HEADING_LOOKUP = {a: k for k, v in SECTION_ALIASES.items() for a in v}

BULLET_RE = re.compile(r"^\s*([\u007f\uf0b7\uf0a7\uf076\u2022\u25cf\u25aa\u25a0\u2023\u2043\u25e6\u2219\u00b7\-\*\u2013\u2014>]|\u2192)\s+")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"\+?\d[\d\s().-]{8,}\d")
URL_RE = re.compile(r"(?:https?://)?(?:www\.)?[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*\.[a-zA-Z]{2,}(?:/[^\s,|;()]*)?")
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
DATE_TOKEN = rf"(?:{MONTH}\.?\s*'?\d{{2,4}}|\d{{1,2}}/\d{{4}}|(?:19|20)\d{{2}})"
DATE_RANGE_RE = re.compile(
    rf"({DATE_TOKEN})\s*(?:-|\u2013|\u2014|to)\s*({DATE_TOKEN}|Present|Current|Ongoing|Now)"
    rf"|({DATE_TOKEN})\s*(?:-|\u2013|\u2014)?\s*$",
    re.I,
)


# ----------------------------------------------------------------- helpers
def _clean_lines(text: str) -> List[str]:
    text = text.replace("\r", "\n").replace("\u00a0", " ").replace("\u200b", "")
    lines = []
    for raw in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw).strip()
        if line:
            lines.append(line)
    return lines


def _heading_key(line: str) -> Optional[str]:
    """Return canonical section key if `line` looks like a section heading."""
    cleaned = re.sub(r"[^A-Za-z&/ -]", "", line).strip().lower().replace("&", "and")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned or len(cleaned) > 40 or BULLET_RE.match(line):
        return None
    return HEADING_LOOKUP.get(cleaned)


def _split_sections(lines: List[str]):
    header: List[str] = []
    sections: Dict[str, List[str]] = {}
    current = None
    for line in lines:
        key = _heading_key(line)
        if key:
            current = key
            sections.setdefault(key, [])
            continue
        (sections[current] if current else header).append(line)
    return header, sections


def _normalize_url(u: str) -> str:
    u = u.strip().rstrip(".,;)")
    return u if u.startswith("http") else "https://" + u


def _extract_dates(line: str):
    """Return (line_without_dates, date_string|None)."""
    m = DATE_RANGE_RE.search(line)
    if not m:
        return line, None
    date = m.group(0).strip(" -\u2013\u2014|,")
    rest = (line[: m.start()] + " " + line[m.end():]).strip(" -\u2013\u2014|,()")
    return re.sub(r"\s{2,}", " ", rest), date


def _strip_bullet(line: str) -> str:
    return BULLET_RE.sub("", line).strip()


def _group_entries(lines: List[str]) -> List[dict]:
    """Group lines into entries of heading lines + bullet points.

    A new entry starts when a non-bullet line appears after at least one bullet.
    Non-bullet lines that start lowercase right after a bullet are treated as
    the wrapped continuation of that bullet.
    """
    entries: List[dict] = []
    cur = {"head": [], "bullets": []}

    def flush():
        nonlocal cur
        if cur["head"] or cur["bullets"]:
            entries.append(cur)
        cur = {"head": [], "bullets": []}

    for line in lines:
        if BULLET_RE.match(line):
            cur["bullets"].append(_strip_bullet(line))
        elif cur["bullets"]:
            if line[:1].islower() or cur["bullets"][-1].endswith(("-", ",", "and", "of", "to", "in", "with")):
                cur["bullets"][-1] += " " + line
            else:
                flush()
                cur["head"].append(line)
        else:
            cur["head"].append(line)
    flush()
    return entries


def _entry_from_group(g: dict) -> dict:
    head = g["head"]
    date = None
    cleaned = []
    for h in head:
        rest, d = _extract_dates(h)
        if d and not date:
            date = d
            h = rest
        if h:
            cleaned.append(h)
    title = cleaned[0] if cleaned else ""
    sub = cleaned[1] if len(cleaned) > 1 else ""
    extra = cleaned[2:]
    # "Role | Company" / "Role - Company" / "Role, Company" splits on a single line
    if not sub and re.search(r"\s[|\u2013\u2014@]\s", title):
        parts = re.split(r"\s[|\u2013\u2014@]\s", title, maxsplit=1)
        title, sub = parts[0].strip(), parts[1].strip()
    entry = {"title": title, "subtitle": sub, "date": date or "", "bullets": g["bullets"], "extra": extra}
    return entry


# ----------------------------------------------------------------- section parsers
def _parse_header(header: List[str], full_text: str) -> dict:
    info = {"name": "", "headline": "", "email": "", "phone": "", "location": "", "links": []}
    emails = EMAIL_RE.findall(full_text)
    if emails:
        info["email"] = emails[0]

    # name = first header line that isn't contact info
    contact_like = lambda l: bool(EMAIL_RE.search(l) or re.search(r"linkedin|github|http|www\.", l, re.I))
    idx = 0
    for i, line in enumerate(header):
        if not contact_like(line) and len(line.split()) <= 5 and len(line) < 50:
            info["name"] = line.title() if line.isupper() else line
            idx = i
            break
    # headline = next non-contact short line
    for line in header[idx + 1: idx + 4]:
        if not contact_like(line) and not PHONE_RE.fullmatch(line) and len(line) < 90 and "|" not in line[:3]:
            if not re.search(r"\d{5,}", line):
                info["headline"] = line
                break

    head_text = "\n".join(header) or full_text[:600]
    for m in PHONE_RE.finditer(head_text):
        digits = re.sub(r"\D", "", m.group(0))
        if 10 <= len(digits) <= 13:
            info["phone"] = m.group(0).strip()
            break

    links, seen = [], set()
    for m in URL_RE.finditer(full_text.replace(info["email"], " ")):
        u = m.group(0).rstrip(".,;")
        low = u.lower()
        if "@" in u or not re.search(r"(linkedin|github|gitlab|portfolio|leetcode|kaggle|medium|behance|dribbble|\.dev|\.io|\.me|\.app|\.com/)", low):
            continue
        if low in seen:
            continue
        seen.add(low)
        label = ("LinkedIn" if "linkedin" in low else "GitHub" if "github" in low else
                 "LeetCode" if "leetcode" in low else "Kaggle" if "kaggle" in low else "Website")
        links.append({"label": label, "url": _normalize_url(u)})
    info["links"] = links

    # location: "City, State/Country" in header line with separators
    for line in header[:6]:
        for part in re.split(r"\s*[|\u2022\u00b7]\s*", line):
            if EMAIL_RE.search(part) or PHONE_RE.search(part) or URL_RE.search(part):
                continue
            if re.fullmatch(r"[A-Z][A-Za-z .]+,\s*[A-Z][A-Za-z .]+", part.strip()) and part.strip() != info["headline"]:
                info["location"] = part.strip()
                break
        if info["location"]:
            break
    return info


def _parse_skills(lines: List[str]) -> List[dict]:
    groups: List[dict] = []
    loose: List[str] = []
    for line in lines:
        line = _strip_bullet(line)
        if ":" in line:
            cat, items = line.split(":", 1)
            vals = [s.strip() for s in re.split(r"[,;|\u2022]", items) if s.strip()]
            if vals:
                groups.append({"category": cat.strip(), "items": vals})
                continue
        loose.extend(s.strip() for s in re.split(r"[,;|\u2022]", line) if s.strip())
    if loose:
        groups.append({"category": "", "items": loose})
    return groups


def _parse_entries(lines: List[str]) -> List[dict]:
    return [_entry_from_group(g) for g in _group_entries(lines)]


def _parse_projects(lines: List[str]) -> List[dict]:
    out = []
    for e in _parse_entries(lines):
        tech = ""
        # tech stack either as 'Tech: ...' line or the subtitle
        bullets = []
        for b in e["bullets"]:
            m = re.match(r"(?:tech(?:nologies)?|tech stack|stack|built with|tools)\s*[:\-]\s*(.+)", b, re.I)
            if m:
                tech = m.group(1)
            else:
                bullets.append(b)
        for x in [e["subtitle"]] + e["extra"]:
            m = re.match(r"(?:tech(?:nologies)?|tech stack|stack|built with|tools)\s*[:\-]\s*(.+)", x or "", re.I)
            if m:
                tech = m.group(1)
                if x == e["subtitle"]:
                    e["subtitle"] = ""
        link = ""
        um = URL_RE.search(e["title"] + " " + " ".join(bullets))
        if um and re.search(r"github|gitlab|http|\.app|\.dev|\.io", um.group(0), re.I):
            link = _normalize_url(um.group(0))
        out.append({
            "title": e["title"], "description": e["subtitle"], "date": e["date"],
            "tech": [t.strip() for t in re.split(r"[,;|]", tech) if t.strip()],
            "bullets": bullets, "link": link,
        })
    return [p for p in out if p["title"]]


def _parse_list(lines: List[str]) -> List[str]:
    items: List[str] = []
    for line in lines:
        if BULLET_RE.match(line) or not items:
            items.append(_strip_bullet(line))
        elif line[:1].islower():
            items[-1] += " " + line
        else:
            items.append(line)
    return [i for i in items if i]


# ----------------------------------------------------------------- public API
def parse_resume(data: bytes) -> dict:
    """Parse PDF bytes into a profile dict (see keys below). Raises ResumeParseError."""
    text = extract_text(data)
    lines = _clean_lines(text)
    header, sections = _split_sections(lines)
    info = _parse_header(header, text)

    about = " ".join(sections.get("about", [])).strip()
    # contact section may hold extra links/phone
    if "contact" in sections:
        extra = _parse_header(sections["contact"], "\n".join(sections["contact"]))
        info["email"] = info["email"] or extra["email"]
        info["phone"] = info["phone"] or extra["phone"]
        known = {l["url"] for l in info["links"]}
        info["links"] += [l for l in extra["links"] if l["url"] not in known]

    profile = {
        "name": info["name"],
        "headline": info["headline"],
        "about": about,
        "contact": {"email": info["email"], "phone": info["phone"], "location": info["location"],
                    "links": info["links"]},
        "education": _parse_entries(sections.get("education", [])),
        "experience": _parse_entries(sections.get("experience", [])),
        "skills": _parse_skills(sections.get("skills", [])),
        "projects": _parse_projects(sections.get("projects", [])),
        "certifications": _parse_list(sections.get("certifications", [])),
        "achievements": _parse_list(sections.get("achievements", [])),
    }
    if not profile["name"] and not any(profile[k] for k in
                                       ("education", "experience", "skills", "projects")):
        raise ResumeParseError(
            "Could not recognise any resume sections. Please make sure the PDF has "
            "headings such as Education, Experience, Skills and Projects.")
    return profile
