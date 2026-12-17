"""Generates a SYNTHETIC demo resume (fictional person) -> sample/sample_resume.pdf"""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

out = Path(__file__).with_name("sample_resume.pdf")
doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=18*mm, rightMargin=18*mm, topMargin=14*mm, bottomMargin=14*mm)
name = ParagraphStyle("n", fontName="Helvetica-Bold", fontSize=22, spaceAfter=2)
sub = ParagraphStyle("s", fontName="Helvetica", fontSize=11, textColor=colors.HexColor("#444444"), spaceAfter=2)
h = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=12, spaceBefore=10, spaceAfter=3)
b = ParagraphStyle("b", fontName="Helvetica", fontSize=10, leading=13)
bl = ParagraphStyle("bl", parent=b, leftIndent=12, bulletIndent=2)
bold = ParagraphStyle("bo", parent=b, fontName="Helvetica-Bold")

S = []
def H(t): S.append(Paragraph(t.upper(), h))
def P(t, st=b): S.append(Paragraph(t, st))
def B(t): S.append(Paragraph(t, bl, bulletText="\u2022"))

P("Aarav Mehta", name)
P("Full Stack Developer", sub)
P("Jaipur, India | aarav.mehta@example.com | +91 98765 43210", b)
P("linkedin.com/in/aarav-mehta-demo | github.com/aarav-demo", b)

H("Summary")
P("Final-year Computer Science student who enjoys building reliable web products end to end, from "
  "REST APIs to responsive interfaces. Keen on clean architecture, testing and developer experience.")

H("Education")
P("B.Tech in Computer Science and Engineering", bold)
P("Demo Institute of Information Technology, Kota        2023 - 2027")
B("CGPA: 8.7 / 10")
B("Relevant coursework: Data Structures, DBMS, Operating Systems, Computer Networks")
P("Senior Secondary (CBSE)", bold)
P("Demo Public School, Jaipur        2021 - 2023")
B("Scored 94.2%")

H("Experience")
P("Full Stack Intern", bold)
P("Acme Technologies, Remote        Jun 2025 - Aug 2025")
B("Built an internal analytics dashboard in React and Flask used by 40+ employees.")
B("Reduced API response time by 35% by adding caching and optimising SQL queries.")
B("Wrote unit and integration tests that raised coverage from 42% to 81%.")
P("Open Source Contributor", bold)
P("Hacktoberfest        Oct 2024 - Nov 2024")
B("Merged 6 pull requests across documentation and bug fixes in popular JavaScript libraries.")

H("Technical Skills")
P("Languages: Python, JavaScript, TypeScript, Java, C++, SQL")
P("Frameworks: React, Node.js, Express, Flask, Tailwind CSS")
P("Tools: Git, Docker, PostgreSQL, MongoDB, Linux, Postman")

H("Projects")
P("Campus Connect - Event Management Platform        Jan 2025 - Mar 2025", bold)
B("A platform for students to discover, register for and manage college events with QR check-in.")
B("Tech: React, Node.js, MongoDB, JWT")
P("Smart Budget Tracker", bold)
B("Expense tracker with category insights and monthly charts, deployed on Render.")
B("Tech: Flask, SQLite, Chart.js")
P("Resume Analyzer", bold)
B("CLI tool that scores resumes against a job description using TF-IDF similarity.")
B("Tech: Python, scikit-learn")

H("Certifications")
B("AWS Certified Cloud Practitioner (Demo Issuer, 2025)")
B("Meta Front-End Developer Professional Certificate - Coursera")

H("Achievements")
B("Winner, Inter-college Hackathon 2025 (team of 4).")
B("Solved 450+ problems on LeetCode; highest contest rating 1720.")
doc.build(S)
print("wrote", out)
