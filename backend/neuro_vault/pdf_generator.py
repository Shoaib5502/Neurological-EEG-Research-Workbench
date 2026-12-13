"""Research report PDF rendering; never present outputs as clinical advice."""
from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def make_report_pdf(*, brain_id: str, recording_reference: str, model_output: str,
                    class_scores: dict, model_version: str, timestamp: str, review_status: str) -> bytes:
    out = BytesIO()
    pdf = canvas.Canvas(out, pagesize=letter)
    width, height = letter
    y = height - 60
    pdf.setTitle("Neuro Vault Research Report")
    pdf.setFont("Helvetica-Bold", 17)
    pdf.drawString(54, y, "Neuro Vault — EEG Research Report")
    y -= 36
    rows = [
        ("Brain ID", brain_id), ("Recording reference", recording_reference),
        ("Research model output", model_output), ("Class scores", str(class_scores)),
        ("Model version", model_version), ("Timestamp (UTC)", timestamp),
        ("Review status", review_status),
    ]
    pdf.setFont("Helvetica", 10)
    for label, value in rows:
        for line in _wrap(f"{label}: {value}", 92):
            pdf.drawString(54, y, line)
            y -= 17
            if y < 100:
                pdf.showPage(); y = height - 60; pdf.setFont("Helvetica", 10)
    y -= 8
    pdf.setFont("Helvetica-Bold", 10)
    for line in _wrap("Research use only. Not a medical device. Not for diagnosis, screening, treatment, triage, or patient-care decisions.", 92):
        pdf.drawString(54, y, line); y -= 16
    pdf.save()
    return out.getvalue()


def _wrap(text: str, width: int):
    # ReportLab's built-in Helvetica font has a restricted character set; normalize untrusted
    # model/reference text to printable Latin-1 instead of failing or embedding a custom font.
    text = text.encode("latin-1", "replace").decode("latin-1")
    words, lines, line = text.split(), [], ""
    for word in words:
        candidate = f"{line} {word}".strip()
        if len(candidate) > width and line:
            lines.append(line); line = word
        else:
            line = candidate
    if line: lines.append(line)
    return lines
