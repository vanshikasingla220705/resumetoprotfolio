# Resume to Portfolio

Upload a PDF resume and instantly get a clean, responsive, static portfolio website. No manual data entry.

**Author:** Vanshika Singla · IIIT Kota · Roll No. 2023KUCP1043
**Submission for:** Work2Hire Full Stack Technical Screening Assessment

## Features
- PDF upload (drag and drop or browse) with client and server validation
- Local resume parsing (no API keys, no external services)
- Structured profile data (JSON) is generated from the resume
- Self-contained static `index.html` portfolio, viewable in the app and downloadable
- Sections: name and headline, About, Experience and internships, Education, Skills, Projects, Certifications and achievements, Contact and links
- Missing information is handled gracefully: empty sections are hidden and nothing is invented
- Responsive layout (desktop and mobile) with automatic dark mode
- Error handling: wrong file type, fake or corrupt PDF, password-protected PDF, scanned/image-only PDF, empty file, oversized file

## Tech stack
| Layer | Choice |
|---|---|
| Backend | Python 3, Flask |
| PDF parsing | pypdf (layout-mode text extraction) + heuristic section/entity parsing (regex) |
| Templating | Jinja2 (autoescaped, so resume text cannot inject HTML or scripts) |
| Frontend | Vanilla HTML/CSS/JS, no build step |
| Tests | pytest |

## Project structure
```
app.py                  Flask routes: upload, preview, portfolio, download, JSON API
parser/resume_parser.py PDF -> structured profile (the core logic)
generator.py            profile -> static HTML (decides which sections to show)
templates/              index.html (upload), preview.html (viewer), portfolio.html (generated site)
static/app.css          styles for the upload and preview pages
sample/                 synthetic demo resume (fictional person) + generator script
tests/test_app.py       parser, upload flow, validation, XSS and empty-section tests
screenshots/            screenshots of the app
generated/              output portfolios (git-ignored)
```

## Setup and run
Requires Python 3.9+.
```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://localhost:5000, upload `sample/sample_resume.pdf` (or any text-based PDF resume) and click **Generate portfolio**.

Run tests: `python -m pytest -q`

### Configuration
No API keys are needed. Optional environment variables (see `.env.example`): `PORT` (default 5000), `MAX_UPLOAD_MB` (default 5).

### API (optional)
```bash
curl -H "Accept: application/json" -F resume=@sample/sample_resume.pdf http://localhost:5000/upload
```
Returns `{id, portfolio_url, profile}`. Other routes: `GET /portfolio/<id>`, `GET /portfolio/<id>/download`, `GET /api/profile/<id>`.

## Implementation approach
1. **Upload**: Flask validates the extension, size limit and the `%PDF` magic bytes.
2. **Extraction**: pypdf reads the text in layout mode, which keeps visually separate lines (such as name and headline) apart.
3. **Section detection**: lines matching known headings (Education, Experience, Skills, Projects, Certifications and others, with many aliases) split the document into sections.
4. **Structuring**: the header gives name, headline, email, phone, location and links (LinkedIn, GitHub and so on). Experience, education and projects are grouped into entries (title, subtitle, date range, bullets). Skills are parsed from `Category: a, b, c` lines or loose lists. A `Tech:` line in a project becomes tech chips.
5. **Generation**: the profile is rendered into one self-contained static HTML file with Jinja2. Sections with no data are omitted.
6. **Delivery**: the portfolio is shown in an iframe, can be opened in a new tab and downloaded as `portfolio.html`.

### Design decisions
- Heuristic parsing instead of an LLM keeps the app free, offline and deterministic, with no secrets to manage. The parser is isolated in one module, so an LLM-based extractor could be added behind the same `parse_resume()` interface.
- No database: profiles are stored as plain files under `generated/<id>/`. IDs are random 12-char hex and validated, which prevents path traversal.

### Known limitations
- Scanned/image-only PDFs need OCR and are rejected with a clear message.
- Unusual resume layouts (multi-column, heavy graphics) may parse less accurately. The parsed data is viewable via "View parsed data" for debugging.

## Screenshots
| Upload | Portfolio (desktop) |
|---|---|
| ![upload](screenshots/1-upload.png) | ![desktop](screenshots/4-portfolio-desktop.png) |

| Preview page | Mobile | Error handling |
|---|---|---|
| ![preview](screenshots/3-preview.png) | ![mobile](screenshots/5-portfolio-mobile.png) | ![error](screenshots/6-error-handling.png) |

All demo data is **synthetic** (fictional person "Aarav Mehta").
