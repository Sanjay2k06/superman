"""Generate downloadable PDF interview evaluation reports using ReportLab."""

import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_interview_pdf(interview) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = []

    report = getattr(interview, "report", None)
    story.append(Paragraph(f"AI Mock Interview Report - {interview.interview_type.title()}", styles["Title"]))
    story.append(
        Paragraph(
            f"Candidate: {interview.user.username} | Company: {interview.target_company_name} | "
            f"Role: {interview.target_role_title} | Status: {interview.status}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))

    if report:
        story.append(
            Paragraph(
                f"Overall Score: <b>{report.overall_score}/100</b> ({report.rating_band}) | "
                f"Rubric: {report.rubric_version} | Prompt: {report.prompt_version}",
                styles["Heading2"],
            )
        )
        story.append(Spacer(1, 8))

        dim_rows = [["Dimension", "Score (0-10)"]]
        for k, v in (report.dimension_scores or {}).items():
            dim_rows.append([k.replace("_", " ").title(), str(v)])
        t = Table(dim_rows, colWidths=[320, 120])
        t.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("PADDING", (0, 0), (-1, -1), 6),
            ])
        )
        story.append(t)
        story.append(Spacer(1, 12))

        story.append(Paragraph("Summary", styles["Heading3"]))
        story.append(Paragraph(report.summary_statement or interview.feedback, styles["Normal"]))
        story.append(Spacer(1, 8))

        story.append(Paragraph("Strengths", styles["Heading3"]))
        for s in report.strengths or []:
            story.append(Paragraph(f"• {s}", styles["Normal"]))
        story.append(Spacer(1, 8))

        story.append(Paragraph("Weaknesses", styles["Heading3"]))
        for w in report.weaknesses or []:
            story.append(Paragraph(f"• {w}", styles["Normal"]))
        story.append(Spacer(1, 8))

        story.append(Paragraph("Prioritised Improvement Plan", styles["Heading3"]))
        for p in report.improvement_plan or []:
            story.append(Paragraph(f"• {p}", styles["Normal"]))
        story.append(Spacer(1, 10))

        story.append(Paragraph("Question-by-Question Breakdown", styles["Heading3"]))
        for idx, item in enumerate(report.question_breakdown or [], 1):
            story.append(Paragraph(f"<b>Q{idx}: {item.get('question', '')}</b> (Score: {item.get('score', 0)}/10)", styles["Normal"]))
            story.append(Paragraph(f"Your Answer: {item.get('student_answer', '')}", styles["Normal"]))
            story.append(Paragraph(f"Feedback: {item.get('evidence_feedback', '')}", styles["Normal"]))
            story.append(Paragraph(f"To Improve: {item.get('what_to_improve', '')}", styles["Normal"]))
            story.append(Paragraph(f"Ideal Answer: {item.get('ideal_answer', '')}", styles["Normal"]))
            story.append(Spacer(1, 8))
    else:
        story.append(Paragraph(f"Overall Score: {interview.overall_score}/100", styles["Heading2"]))
        story.append(Paragraph(interview.feedback or "No detailed report generated.", styles["Normal"]))

    doc.build(story)
    return buf.getvalue()
