"""JCNP Model Test Report v1.1 generator.

Adapted exclusively from the ReportLab script supplied for the JCNP Career
Assessment Report. The layout, visual system, sections and content banks are
kept in code so completed assessment records can feed the same template.
"""

import datetime
import html
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


PROGRAMME = "Jain Career Navigation Programme"
REPORT_TEMPLATE = "Model Test Report — Template v1.1"
REPORT_VERSION = "v1.1"

MI_ORDER = [
	"Linguistic",
	"Logical-Mathematical",
	"Spatial",
	"Bodily-Kinesthetic",
	"Musical",
	"Interpersonal",
	"Intrapersonal",
	"Naturalistic",
]
RIASEC_ORDER = ["Realistic", "Investigative", "Artistic", "Social", "Enterprising", "Conventional"]

MI_BANK = {
	"Linguistic": (
		"Skill with words — reading, writing, storytelling and explaining ideas clearly.",
		[
			"Explains ideas clearly and enjoys presenting or storytelling",
			"Picks up new vocabulary and languages with relative ease",
			"Uses writing as a way to process thoughts and feelings",
		],
	),
	"Logical-Mathematical": (
		"Reasoning with numbers, patterns and logical structure; comfort with cause-and-effect thinking.",
		[
			"Engages with step-by-step problem solving",
			"Shows interest in patterns and structured reasoning",
			"Prefers logic applied to real, tangible situations over abstract drills",
		],
	),
	"Spatial": (
		"Thinking in pictures — visualising objects, space and design.",
		[
			"Follows and uses diagrams and visual layouts with ease",
			"Shows genuine interest in design and visual creation",
			"Pictures how something will look or fit together before building it",
		],
	),
	"Bodily-Kinesthetic": (
		"Learning and expressing through movement, hands-on activity and physical coordination.",
		[
			"Learns well through direct, hands-on experience",
			"Comfortable with sport, movement and physical coordination",
			"Enjoys building or making things with their hands",
		],
	),
	"Musical": (
		"Sensitivity to rhythm, pitch and sound; ease with musical patterns.",
		[
			"Notices rhythm and pitch readily, and remembers tunes easily",
			"Music affects mood and concentration",
			"Shows occasional interest in musical activity such as singing or playing",
		],
	),
	"Interpersonal": (
		"Understanding others, building relationships and working well with people.",
		[
			"Reads others' emotions and moods accurately",
			"Sought out by peers for advice, support or mediation",
			"Energised by organising and working within groups",
		],
	),
	"Intrapersonal": (
		"Self-awareness — understanding one's own emotions, values and motivations.",
		[
			"Reflects on personal goals and direction from time to time",
			"Personal goal-setting and journaling are not yet consistent habits",
			"Likely to benefit from external structure and mentoring for self-reflection",
		],
	),
	"Naturalistic": (
		"Comfort with and interest in the natural world — patterns, categories, outdoor environments.",
		[
			"Enjoys spending time outdoors and notices natural surroundings",
			"Shows curiosity about animals, plants or the environment",
			"Picks up on patterns in nature such as weather or seasons",
		],
	),
}

RI_BANK = {
	"Realistic": "Practical, hands-on work with tools, machines or the outdoors.",
	"Investigative": "Analytical, research-driven work — solving problems through data and inquiry.",
	"Artistic": "Creative, expressive work — art, writing, design, performance.",
	"Social": "Helping, teaching or supporting other people directly.",
	"Enterprising": "Leading, persuading, organising people toward a goal — business, initiative-taking.",
	"Conventional": "Structured, detail-oriented work — organising records, data or procedures.",
}

STREAM_BANK = {
	"Realistic": (
		"Health, Sport & Physical Wellbeing",
		["Physiotherapy / sports science", "Occupational therapy", "Sports coaching & athletic training", "Nursing & allied health"],
	),
	"Investigative": (
		"Research & Applied Sciences",
		["Applied sciences / environmental studies", "Data-informed research roles", "Engineering", "Biological & life sciences"],
	),
	"Artistic": (
		"Design, Media & Creative Expression",
		["Visual / communication design", "Media and content", "Writing and publishing", "Product or user-experience design"],
	),
	"Social": (
		"People, Communication & Social Impact",
		["Psychology / counselling", "Teaching & education", "Media, journalism & communications", "Social work & community outreach"],
	),
	"Enterprising": (
		"Business, Leadership & Enterprise",
		["Management & entrepreneurship", "Sales & marketing", "Event / project management", "Public relations"],
	),
	"Conventional": (
		"Structured Financial & Organisational Roles",
		["Accounting & auditing", "Banking & compliance", "Business operations", "Systems & process administration"],
	),
}

TEAL = colors.HexColor("#0F766E")
AMBER = colors.HexColor("#B45309")
GREY_DARK = colors.HexColor("#1F2937")
GREY_MID = colors.HexColor("#6B7280")
GREY_LT = colors.HexColor("#F3F4F6")
WHITE = colors.white
MARGIN = 18 * mm

sTitle = ParagraphStyle("sTitle", fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=WHITE, alignment=TA_CENTER)
sSubtitle = ParagraphStyle("sSubtitle", fontName="Helvetica", fontSize=12, leading=15, textColor=WHITE, alignment=TA_CENTER)
sTemplateNote = ParagraphStyle("sTemplateNote", fontName="Helvetica-Oblique", fontSize=9, leading=12, textColor=WHITE, alignment=TA_CENTER)
sSection = ParagraphStyle("sSection", fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=GREY_DARK, spaceBefore=14, spaceAfter=4)
sSubHeading = ParagraphStyle("sSubHeading", fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=GREY_DARK, spaceBefore=10, spaceAfter=1)
sBandHigh = ParagraphStyle("sBandHigh", fontName="Helvetica-Bold", fontSize=9, textColor=TEAL)
sBandMod = ParagraphStyle("sBandMod", fontName="Helvetica-Bold", fontSize=9, textColor=AMBER)
sBandLow = ParagraphStyle("sBandLow", fontName="Helvetica-Bold", fontSize=9, textColor=GREY_MID)
sSectionSub = ParagraphStyle("sSectionSub", fontName="Helvetica", fontSize=9.5, leading=13, textColor=GREY_MID, spaceAfter=8, alignment=TA_JUSTIFY)
sBody = ParagraphStyle("sBody", fontName="Helvetica", fontSize=9.5, leading=13.5, textColor=GREY_DARK, alignment=TA_JUSTIFY, spaceAfter=6)
sDesc = ParagraphStyle("sDesc", fontName="Helvetica-Oblique", fontSize=9, leading=12.5, textColor=GREY_MID, spaceAfter=3)
sBullet = ParagraphStyle("sBullet", fontName="Helvetica", fontSize=9, leading=12.5, textColor=GREY_DARK, leftIndent=10)
sTableHeader = ParagraphStyle("sTableHeader", fontName="Helvetica-Bold", fontSize=9, leading=11, textColor=WHITE, alignment=TA_LEFT)
sTableCell = ParagraphStyle("sTableCell", fontName="Helvetica", fontSize=9, leading=12, textColor=GREY_DARK, alignment=TA_LEFT)
sTableCellB = ParagraphStyle("sTableCellB", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=GREY_DARK, alignment=TA_LEFT)
sRawHeader = ParagraphStyle("sRawHeader", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=WHITE)
sRawCell = ParagraphStyle("sRawCell", fontName="Helvetica", fontSize=7.5, leading=9.5, textColor=GREY_DARK)
sSnapLabel = ParagraphStyle("sSnapLabel", fontName="Helvetica", fontSize=9.5, leading=13, textColor=GREY_DARK)
sSnapScore = ParagraphStyle("sSnapScore", fontName="Helvetica-Bold", fontSize=9.5, leading=13, textColor=GREY_DARK, alignment=TA_LEFT)
sClosing = ParagraphStyle("sClosing", fontName="Helvetica", fontSize=9.5, leading=14.5, textColor=GREY_DARK, alignment=TA_JUSTIFY, spaceBefore=8)
sFinal = ParagraphStyle("sFinal", fontName="Helvetica-Bold", fontSize=10, leading=14, textColor=GREY_DARK, alignment=TA_CENTER, spaceBefore=16)


def _safe(value):
	return html.escape(str(value or ""))


def band(score):
	if score >= 3.2:
		return "High"
	if score >= 1.5:
		return "Moderate"
	return "Emerging"


def band_style(value):
	return {"High": sBandHigh, "Moderate": sBandMod, "Emerging": sBandLow}[value]


def _score_narrative(first, category, score, description, rank=0, interest=False):
	level = band(score)
	kind = "interest" if interest else "learning preference"
	position = " It is one of the leading signals in this profile." if rank < 3 else ""
	return (
		f"{_safe(first)}'s responses place <b>{_safe(category)}</b> in the {level} band as a current "
		f"{kind}.{position} {_safe(description)}"
	)


def _raw_cat_table(category, items, header_color):
	rows = [[Paragraph(_safe(category), sRawHeader), Paragraph("Score", sRawHeader)]]
	for text, score in items:
		value = str(int(float(score))) if float(score).is_integer() else str(score)
		rows.append([Paragraph(_safe(text), sRawCell), Paragraph(_safe(value), sRawCell)])
	table = Table(rows, colWidths=[152 * mm, 18 * mm], repeatRows=1)
	table.setStyle(TableStyle([
		("BACKGROUND", (0, 0), (-1, 0), header_color),
		("GRID", (0, 0), (-1, -1), 0.4, GREY_LT),
		("VALIGN", (0, 0), (-1, -1), "TOP"),
		("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, GREY_LT]),
		("TOPPADDING", (0, 0), (-1, -1), 3),
		("BOTTOMPADDING", (0, 0), (-1, -1), 3),
		("LEFTPADDING", (0, 0), (-1, -1), 4),
	]))
	return table


def build_career_assessment_pdf(student_name, student_class, mi_scores, riasec_scores, mi_items, ri_items, report_date=None):
	"""Return ``(pdf_bytes, metadata)`` using the supplied v1.1 ReportLab layout."""

	student = _safe(student_name or "Student")
	first = _safe((student_name or "Student").split()[0])
	student_class = _safe(student_class or "Not specified")
	report_date = report_date or datetime.date.today().strftime("%d %B %Y")
	mi_sorted = dict(sorted(((key, float(value or 0)) for key, value in mi_scores.items()), key=lambda item: -item[1]))
	ri_sorted = dict(sorted(((key, float(value or 0)) for key, value in riasec_scores.items()), key=lambda item: -item[1]))
	top_mi3 = list(mi_sorted.items())[:3]
	top_ri3 = list(ri_sorted.items())[:3]
	holland_code = "".join(category[0] for category, _score in top_ri3)
	profile_summary = (
		f"{first}'s strongest Multiple Intelligences are {', '.join(name for name, _ in top_mi3)}. "
		f"The RIASEC Holland Code is {holland_code} ({'-'.join(name for name, _ in top_ri3)})."
	)

	story = []
	banner = Table([
		[Paragraph("Career Assessment Report", sTitle)],
		[Paragraph(f"{PROGRAMME} (JCNP)", sSubtitle)],
		[Paragraph(REPORT_TEMPLATE, sTemplateNote)],
	], colWidths=[A4[0] - 2 * MARGIN])
	banner.setStyle(TableStyle([
		("BACKGROUND", (0, 0), (-1, -1), TEAL),
		("TOPPADDING", (0, 0), (-1, 0), 16),
		("BOTTOMPADDING", (0, 0), (-1, 0), 4),
		("TOPPADDING", (0, 1), (-1, 1), 2),
		("BOTTOMPADDING", (0, 1), (-1, 1), 2),
		("TOPPADDING", (0, 2), (-1, 2), 4),
		("BOTTOMPADDING", (0, 2), (-1, 2), 16),
	]))
	story.extend([banner, Spacer(1, 8 * mm)])

	sDetailLabel = ParagraphStyle("sDetailLabel", fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=GREY_DARK)
	sDetailValue = ParagraphStyle("sDetailValue", fontName="Helvetica", fontSize=8.5, leading=11, textColor=GREY_DARK)
	def dcell(text, label=False):
		return Paragraph(_safe(text), sDetailLabel if label else sDetailValue)

	details = [
		[dcell("Student Name", True), dcell(student_name), dcell("Class", True), dcell(student_class)],
		[dcell("Programme", True), dcell(PROGRAMME), dcell("Report Date", True), dcell(report_date)],
		[dcell("Tests Administered", True), dcell("Multiple Intelligences (MI) + RIASEC Interest Inventory"), dcell("Status", True), dcell("Completed")],
		[dcell("Report Template", True), dcell(REPORT_TEMPLATE), dcell("Components", True), dcell("MI (8 intelligences, scale 1–4) + RIASEC (6 types, scale 1–4)")],
		[dcell("Template Note", True), dcell("Includes career stream mapping section"), "", ""],
	]
	detail_table = Table(details, colWidths=[30 * mm, 65 * mm, 26 * mm, 41 * mm])
	detail_table.setStyle(TableStyle([
		("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.5, GREY_LT),
		("BACKGROUND", (0, 0), (0, -1), GREY_LT), ("BACKGROUND", (2, 0), (2, -1), GREY_LT),
		("SPAN", (1, 4), (3, 4)), ("TOPPADDING", (0, 0), (-1, -1), 5),
		("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 6),
	]))
	story.extend([detail_table, Spacer(1, 6 * mm)])

	story.append(Paragraph(f"Snapshot: Where {first}'s Scores Land", sSection))
	story.append(Paragraph("Multiple Intelligences (avg score / 4)", sSubHeading))
	mi_rows = [[Paragraph(_safe(key), sSnapLabel), Paragraph(f"{value:.1f}", sSnapScore)] for key, value in mi_sorted.items()]
	mi_table = Table(mi_rows, colWidths=[70 * mm, 20 * mm])
	mi_table.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
	story.extend([mi_table, Spacer(1, 3 * mm), Paragraph("RIASEC Interest Profile (avg score / 4)", sSubHeading)])
	ri_rows = [[Paragraph(_safe(key), sSnapLabel), Paragraph(f"{value:.1f}", sSnapScore)] for key, value in ri_sorted.items()]
	ri_table = Table(ri_rows, colWidths=[70 * mm, 20 * mm])
	ri_table.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
	story.extend([ri_table, Spacer(1, 3 * mm), Paragraph(profile_summary, sBody), PageBreak()])

	story.append(Paragraph("Multiple Intelligences — Summary Analysis", sSection))
	story.append(Paragraph(
		f"Each intelligence area below is scored out of 4 based on {first}'s responses to the MI inventory. "
		"Bands are indicative (High / Moderate / Emerging) and describe relative preference, not fixed ability.", sSectionSub))
	for rank, (category, score) in enumerate(mi_sorted.items()):
		description, bullets = MI_BANK[category]
		value_band = band(score)
		header = Table([[Paragraph(f"{_safe(category)}  {score:.1f} / 4", sSubHeading), Paragraph(value_band, band_style(value_band))]], colWidths=[130 * mm, 26 * mm])
		header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
		block = [header, Paragraph(_safe(description), sDesc), Paragraph(_score_narrative(first, category, score, description, rank), sBody)]
		block.extend(Paragraph(f"• {_safe(bullet)}", sBullet) for bullet in bullets)
		story.extend([KeepTogether(block), Spacer(1, 3 * mm)])
	story.append(PageBreak())

	story.append(Paragraph("RIASEC Interest Inventory — Summary", sSection))
	story.append(Paragraph(
		f"RIASEC measures interest, not ability — it points to the type of work environment and activities {first} "
		"is naturally drawn toward. Scores are out of 4.", sSectionSub))
	ri_letter = {"Realistic": "R", "Investigative": "I", "Artistic": "A", "Social": "S", "Enterprising": "E", "Conventional": "C"}
	for rank, (category, score) in enumerate(ri_sorted.items()):
		value_band = band(score)
		description = RI_BANK[category]
		header = Table([[Paragraph(f"{_safe(category)} ({ri_letter[category]}) {score:.2f} / 4", sSubHeading), Paragraph(value_band, band_style(value_band))]], colWidths=[130 * mm, 26 * mm])
		header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
		story.extend([KeepTogether([header, Paragraph(_safe(description), sDesc), Paragraph(_score_narrative(first, category, score, description, rank, True), sBody)]), Spacer(1, 2 * mm)])
	story.append(PageBreak())

	top_mi_text = ", ".join(f"{name} ({score:.2f}/4)" for name, score in top_mi3)
	top_ri_text = " → ".join(name for name, _score in top_ri3)
	lowest_mi = list(mi_sorted.items())[-1]
	lowest_ri = list(ri_sorted.items())[-1]
	story.append(Paragraph("Overall Profile Summary", sSection))
	story.append(Paragraph(
		f"{first}'s profile is led by <b>{_safe(top_mi3[0][0])}</b> ({top_mi3[0][1]:.2f}/4), supported by "
		f"<b>{_safe(top_mi3[1][0])}</b> and <b>{_safe(top_mi3[2][0])}</b>. The RIASEC results produce the Holland "
		f"Code <b>{holland_code}</b> ({_safe(top_ri_text)}). Together, these results describe current learning and "
		"work-environment preferences rather than fixed limits. Lower-scoring areas can still grow through exposure, "
		"practice and experience.", sBody))
	story.append(Paragraph("Key Traits at a Glance", sSubHeading))
	traits = [
		[Paragraph("Dimension", sTableHeader), Paragraph("Signal", sTableHeader)],
		[Paragraph("Top Intelligences", sTableCellB), Paragraph(_safe(top_mi_text), sTableCell)],
		[Paragraph("Holland Code", sTableCellB), Paragraph(f"{holland_code} — {_safe(top_ri_text)}", sTableCell)],
		[Paragraph("Natural Style", sTableCellB), Paragraph(f"A blend of {_safe(top_mi3[0][0])}, {_safe(top_ri3[0][0])} and {_safe(top_ri3[1][0])} preferences", sTableCell)],
		[Paragraph("Growth Areas", sTableCellB), Paragraph(f"{_safe(lowest_mi[0])} and {_safe(lowest_ri[0])} currently show the lightest preference", sTableCell)],
	]
	traits_table = Table(traits, colWidths=[42 * mm, 120 * mm])
	traits_table.setStyle(TableStyle([
		("BACKGROUND", (0, 0), (-1, 0), GREY_DARK), ("GRID", (0, 0), (-1, -1), 0.5, GREY_LT),
		("VALIGN", (0, 0), (-1, -1), "TOP"), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, GREY_LT]),
		("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
		("LEFTPADDING", (0, 0), (-1, -1), 6),
	]))
	story.extend([traits_table, Spacer(1, 3 * mm), Paragraph(
		"Note: In line with JCNP practice, this report does not include a specific career-title recommendation for "
		"direct action. The navigator session uses these broad signals as a starting point for discussion, not a fixed decision.", sSectionSub), PageBreak()])

	story.append(Paragraph("Career Stream Mapping", sSection))
	story.append(Paragraph(
		f"Based on {first}'s Holland Code ({holland_code}) and strongest intelligences ({', '.join(name for name, _ in top_mi3)}), "
		"the streams below are broad directions worth exploring — not a final decision.", sSectionSub))
	for category, score in list(ri_sorted.items())[:4]:
		stream_name, paths = STREAM_BANK[category]
		block = [
			Paragraph(_safe(stream_name), sSubHeading),
			Paragraph(f"<b>Why this fits:</b> {_safe(RI_BANK[category])} The {category} score is {score:.2f}/4 and can be explored alongside {_safe(top_mi3[0][0])}.", sBody),
		]
		block.extend(Paragraph(f"• {_safe(path)}", sBullet) for path in paths)
		story.extend([KeepTogether(block), Spacer(1, 3 * mm)])
	story.extend([Paragraph(
		"Navigator note: These streams often overlap in real careers. The one-on-one navigator conversation will help "
		"narrow them into concrete next steps rather than a single fixed label.", sSectionSub), PageBreak()])

	story.append(Paragraph("Appendix — Raw Test Data", sSection))
	story.append(Paragraph(
		f"Every item response underlying the scores above, grouped and colour-coded by category. Each item was rated by "
		f"{first} on a 1–4 scale (1 = Not like me, 4 = Very much like me).", sSectionSub))
	story.append(Paragraph("Multiple Intelligences — Item Responses", sSubHeading))
	for category in MI_ORDER:
		story.extend([_raw_cat_table(category, mi_items.get(category, []), TEAL), Spacer(1, 3 * mm)])
	story.extend([PageBreak(), Paragraph("RIASEC — Item Responses", sSubHeading)])
	for category in RIASEC_ORDER:
		story.extend([_raw_cat_table(category, ri_items.get(category, []), AMBER), Spacer(1, 3 * mm)])
	story.append(PageBreak())

	story.append(Paragraph("A Note on This Report", sSection))
	story.append(Paragraph(
		"This report is based on self-reported responses to the Multiple Intelligences inventory and the RIASEC interest "
		"inventory. It is not a clinical or psychological evaluation, and scores reflect current preferences and self-perception "
		"rather than fixed, permanent traits — these can and do shift with exposure, experience and growth.", sClosing))
	story.append(Paragraph(
		f"Think of this report as a compass, not a destination: a starting point for conversation with family, mentors and "
		f"the JCNP navigator, not a final answer about who {first} should become.", sClosing))
	story.append(Paragraph(PROGRAMME, sFinal))
	story.append(Paragraph("Confidential Student Record", ParagraphStyle("sFinal2", parent=sFinal, fontName="Helvetica", fontSize=9, spaceBefore=2)))

	def on_page(canvas, doc):
		canvas.saveState()
		canvas.setFont("Helvetica", 7.5)
		canvas.setFillColor(GREY_MID)
		canvas.drawString(MARGIN, 10 * mm, f"{PROGRAMME}  |  Confidential Student Record  |  {REPORT_VERSION}")
		canvas.drawRightString(A4[0] - MARGIN, 10 * mm, f"Page {doc.page}")
		canvas.restoreState()

	buffer = BytesIO()
	document = SimpleDocTemplate(
		buffer,
		pagesize=A4,
		leftMargin=MARGIN,
		rightMargin=MARGIN,
		topMargin=16 * mm,
		bottomMargin=20 * mm,
		title=f"Career Assessment Report — {student_name}",
		author=PROGRAMME,
		subject=REPORT_TEMPLATE,
		keywords=f"MI RIASEC Career Assessment {REPORT_VERSION}",
	)
	document.build(story, onFirstPage=on_page, onLaterPages=on_page)
	return buffer.getvalue(), {
		"holland_code": holland_code,
		"top_mi_domains": [name for name, _score in top_mi3],
		"profile_summary": html.unescape(profile_summary),
		"report_version": REPORT_VERSION,
	}
