import cohere, os
from fpdf import FPDF
from datetime import datetime

co = cohere.ClientV2(api_key="COHARE_API_KEY")

DIFF = {
    "easy":   "Basic concepts, simple and beginner-friendly questions.",
    "medium": "Moderate depth, mix of technical and situational questions.",
    "mixed":  "Balanced mix of easy and medium questions, ranging from basic to intermediate.",
}

def extract_text(file, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext == "pdf":
        import PyPDF2
        return "\n".join(p.extract_text() or "" for p in PyPDF2.PdfReader(file).pages)
    if ext == "docx":
        from docx import Document
        return "\n".join(p.text for p in Document(file).paragraphs)
    if ext in ("xlsx", "xls"):
        import openpyxl
        wb = openpyxl.load_workbook(file)
        return "\n".join(
            " ".join(str(c) for c in row if c is not None)
            for ws in wb.worksheets for row in ws.iter_rows(values_only=True)
        )
    if ext == "txt":
        return file.read().decode("utf-8", errors="ignore")
    return ""

def generate_questions(jd, resume, manual=None, difficulty="medium", n=10):
    extra = ("\nAlso include:\n" + "\n".join(f"- {q}" for q in manual if q.strip())) if manual else ""
    prompt = (
        f"You are a professional interviewer. Generate {n} {difficulty}-level interview questions.\n"
        f"Level guide: {DIFF[difficulty]}\n"
        f"Align with the JD, reference the resume.\n\n"
        f"JD:\n{jd[:3000]}\n\nResume:\n{resume[:3000]}{extra}\n\n"
        f"Return ONLY a numbered list:\n1. ...\n2. ..."
    )
    raw = co.chat(model="command-r-plus-08-2024", messages=[{"role": "user", "content": prompt}]).message.content[0].text
    questions = [q.strip() for q in (manual or []) if q.strip()]
    for line in raw.strip().splitlines():
        line = line.strip()
        if line and line[0].isdigit() and "." in line:
            q = line.split(".", 1)[1].strip()
            if q:
                questions.append(q)
    return questions

def build_pdf(transcript, jd_name="", resume_name="", difficulty="medium"):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_margins(15, 15, 15)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(60, 40, 120)
    pdf.cell(0, 12, "Interview Transcript", ln=True, align="C")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(130, 130, 130)
    pdf.cell(0, 6, datetime.now().strftime("%B %d, %Y  %I:%M %p"), ln=True, align="C")
    pdf.cell(0, 6, f"JD: {jd_name}  |  Resume: {resume_name}  |  Level: {difficulty.capitalize()}", ln=True, align="C")
    pdf.ln(5)
    pdf.set_draw_color(180, 160, 220)
    pdf.line(15, pdf.get_y(), 195, pdf.get_y())
    pdf.ln(7)
    for e in transcript:
        if e["role"] == "interviewer":
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(80, 50, 180)
            pdf.cell(0, 8, f"Q{e['q_num']}{' ' + e.get('note','') if e.get('note') else ''}", ln=True)
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(30, 30, 30)
            pdf.multi_cell(0, 6, e["text"])
            pdf.ln(2)
        elif e["role"] == "candidate":
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(20, 130, 100)
            pdf.cell(0, 8, "Candidate:", ln=True)
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(30, 30, 30)
            pdf.multi_cell(0, 6, e["text"] or "(no response)")
            pdf.ln(4)
    pdf.set_draw_color(180, 160, 220)
    pdf.line(15, pdf.get_y(), 195, pdf.get_y())
    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(150, 150, 150)
    qs = sum(1 for e in transcript if e["role"] == "interviewer")
    ans = sum(1 for e in transcript if e["role"] == "candidate")
    pdf.cell(0, 6, f"Questions: {qs}  |  Answers: {ans}  |  Level: {difficulty.capitalize()}", ln=True, align="C")
    return pdf.output()