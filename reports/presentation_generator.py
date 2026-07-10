"""
presentation_generator.py
--------------------------
Builds the 5-7 slide executive PowerPoint DIRECTLY from a PortfolioAnalysis
+ list of ProjectResult objects — i.e. Phase 3 is fully automated, not a
manually-built deck. Re-running main.py against a different set of project
plans regenerates a different deck with no manual editing required.

Scales from 2 projects to a large portfolio: project-level detail renders
as cards for small portfolios and collapses to a table past
CARD_LAYOUT_MAX_PROJECTS, so this doesn't break once run against 100+ plans.
"""

from __future__ import annotations

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION

from config import config as cfg
from config.constants import RED, AMBER, GREEN, STATUS_COLOR_HEX
from utils.logger import get_logger

log = get_logger("presentation_generator")

# ---------------------------------------------------------------------------
# Palette (Midnight Executive)
# ---------------------------------------------------------------------------
NAVY = RGBColor(0x1E, 0x27, 0x61)
ICE = RGBColor(0xCA, 0xDC, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x23, 0x26, 0x2F)
MUTED = RGBColor(0x6B, 0x72, 0x80)
CARD_BG = RGBColor(0xF4, 0xF6, 0xFB)
CARD_NAVY = RGBColor(0x27, 0x33, 0x70)

STATUS_RGB = {s: RGBColor.from_string(h) for s, h in STATUS_COLOR_HEX.items()}

CARD_LAYOUT_MAX_PROJECTS = 4
MAX_PHASE_HOTSPOTS_SHOWN = 5
MAX_RECOMMENDATIONS_SHOWN = 4

PW, PH = Inches(13.33), Inches(7.5)


def _blank_slide(prs, bg=WHITE):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank layout
    bg_shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, PW, PH)
    bg_shape.fill.solid()
    bg_shape.fill.fore_color.rgb = bg
    bg_shape.line.fill.background()
    bg_shape.shadow.inherit = False
    # send to back
    bg_shape._element.getparent().remove(bg_shape._element)
    slide.shapes._spTree.insert(2, bg_shape._element)
    return slide


def _textbox(slide, x, y, w, h, text, size=14, bold=False, italic=False,
             color=INK, align=PP_ALIGN.LEFT, font="Calibri", anchor=None, line_spacing=None):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    if anchor:
        tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    if line_spacing:
        p.line_spacing = line_spacing
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    run.font.name = font
    return box


def _rounded_rect(slide, x, y, w, h, fill, radius=0.06):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    try:
        shp.adjustments[0] = radius
    except Exception:
        pass
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def _circle(slide, x, y, d, fill):
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, x, y, d, d)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def _footer(slide, dark=False):
    _textbox(slide, Inches(0.5), Inches(7.08), Inches(9), Inches(0.3),
             "Professional Services Portfolio Health Review  |  Confidential",
             size=9, color=RGBColor(0x9A, 0xA6, 0xC7) if dark else MUTED)


def _bullet_list(slide, x, y, w, items, size=12.5, color=INK, gap=1.0, dot_color=NAVY):
    cy = int(y)
    for text in items:
        _circle(slide, x, Emu(cy + int(Pt(6))), Pt(10), dot_color)
        _textbox(slide, Emu(int(x) + int(Inches(0.3))), Emu(cy - int(Pt(3))), w,
                 Inches(max(gap - 0.15, 0.3)), text, size=size, color=color)
        cy += int(Inches(gap))
    return Emu(cy)


# ---------------------------------------------------------------------------
# Slide builders
# ---------------------------------------------------------------------------

def _slide_title(prs, analysis):
    s = _blank_slide(prs, NAVY)
    _textbox(s, Inches(10.0), Inches(0.55), Inches(2.4), Inches(0.9), str(analysis.project_count),
             size=44, bold=True, color=RGBColor(0x4C, 0x5A, 0x9C), align=PP_ALIGN.RIGHT, font="Cambria")
    _textbox(s, Inches(8.4), Inches(1.3), Inches(4.0), Inches(0.55), "client engagements reviewed this cycle",
             size=10.5, color=RGBColor(0x9A, 0xA6, 0xC7), align=PP_ALIGN.RIGHT)
    _textbox(s, Inches(0.9), Inches(2.55), Inches(11.5), Inches(1.1), "Portfolio Health Review",
             size=40, bold=True, color=WHITE, font="Cambria")
    _textbox(s, Inches(0.9), Inches(3.55), Inches(11.5), Inches(0.5),
             "Professional Services  |  Automated Weekly Project Health Reporting",
             size=18, color=ICE)
    _textbox(s, Inches(0.9), Inches(4.15), Inches(11), Inches(0.4),
             "Generated automatically by the Project Health Reporting Agent from live project plan data",
             size=13, italic=True, color=RGBColor(0x9A, 0xA6, 0xC7))
    _footer(s, dark=True)
    return s


def _slide_snapshot(prs, analysis, results):
    s = _blank_slide(prs, WHITE)
    _textbox(s, Inches(0.6), Inches(0.45), Inches(10), Inches(0.6), "Portfolio Snapshot",
             size=30, bold=True, color=NAVY, font="Cambria")
    _textbox(s, Inches(0.6), Inches(1.05), Inches(11), Inches(0.4),
             f"{analysis.project_count} active engagement(s) assessed against five weighted health signals",
             size=13, color=MUTED)

    stats = [
        (str(analysis.project_count), "Projects reviewed"),
        (str(analysis.status_counts.get(RED, 0)), "RED — needs escalation"),
        (str(analysis.status_counts.get(GREEN, 0)), "GREEN — on track"),
        (f"{analysis.avg_pct_complete:.0f}%", "Avg. portfolio completion"),
    ]
    stat_w, gap_, start_x = Inches(2.75), Inches(0.25), Inches(0.6)
    for i, (n, label) in enumerate(stats):
        x = Emu(int(start_x) + i * (int(stat_w) + int(gap_)))
        _rounded_rect(s, x, Inches(1.65), stat_w, Inches(1.25), CARD_BG)
        _textbox(s, x, Inches(1.72), stat_w, Inches(0.6), n, size=28, bold=True, color=NAVY,
                 align=PP_ALIGN.CENTER, font="Cambria")
        _textbox(s, Emu(int(x) + int(Inches(0.1))), Inches(2.35), Emu(int(stat_w) - int(Inches(0.2))), Inches(0.5),
                 label, size=10.5, color=MUTED, align=PP_ALIGN.CENTER)

    if len(results) <= CARD_LAYOUT_MAX_PROJECTS:
        card_w, card_h, cy0 = Inches(5.9), Inches(3.15), Inches(3.2)
        for i, r in enumerate(results[:CARD_LAYOUT_MAX_PROJECTS]):
            col = i % 2
            row = i // 2
            x = Emu(int(Inches(0.6)) + col * (int(card_w) + int(Inches(0.35))))
            y = Emu(int(cy0) + row * (int(card_h) + int(Inches(0.15))))
            color = STATUS_RGB.get(r.status, MUTED)
            _rounded_rect(s, x, y, card_w, card_h, CARD_BG)
            _circle(s, Emu(int(x) + int(Inches(0.3))), Emu(int(y) + int(Inches(0.3))), Inches(0.55), color)
            _textbox(s, Emu(int(x) + int(Inches(0.3))), Emu(int(y) + int(Inches(0.3))), Inches(0.55), Inches(0.55),
                     r.status[0], size=20, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
            _textbox(s, Emu(int(x) + int(Inches(1.05))), Emu(int(y) + int(Inches(0.2))),
                     Emu(int(card_w) - int(Inches(1.3))), Inches(0.75), r.project_name, size=14.5, bold=True,
                     color=INK, anchor=MSO_ANCHOR.MIDDLE)
            _textbox(s, Emu(int(x) + int(Inches(0.3))), Emu(int(y) + int(Inches(1.0))),
                     Emu(int(card_w) - int(Inches(0.6))), Inches(0.35),
                     f"RAG Status: {r.status}   |   Risk Score: {r.score:.1f} / 100", size=12.5, bold=True, color=color)
            rows = [("Project Manager", r.project_manager), ("Current Stage", r.project_stage),
                    ("% Complete", f"{r.pct_complete:.0f}%" if r.pct_complete is not None else "n/a")]
            ry = Emu(int(y) + int(Inches(1.45)))
            for label, val in rows:
                _textbox(s, Emu(int(x) + int(Inches(0.3))), ry, Inches(2.1), Inches(0.32), label, size=11, color=MUTED)
                _textbox(s, Emu(int(x) + int(Inches(2.3))), ry, Emu(int(card_w) - int(Inches(2.6))), Inches(0.32),
                         val, size=11, bold=True, color=INK)
                ry = Emu(int(ry) + int(Inches(0.36)))
    else:
        rows_n = len(results) + 1
        table_shape = s.shapes.add_table(rows_n, 5, Inches(0.6), Inches(3.2), Inches(12.1), Inches(3.6))
        table = table_shape.table
        headers = ["Project", "PM", "Stage", "RAG", "Score"]
        for c, h in enumerate(headers):
            cell = table.cell(0, c)
            cell.text = h
            cell.text_frame.paragraphs[0].runs[0].font.bold = True
            cell.text_frame.paragraphs[0].runs[0].font.size = Pt(11)
        for i, r in enumerate(results, start=1):
            vals = [r.project_name, r.project_manager, r.project_stage, r.status, f"{r.score:.1f}"]
            for c, v in enumerate(vals):
                cell = table.cell(i, c)
                cell.text = str(v)
                run = cell.text_frame.paragraphs[0].runs[0]
                run.font.size = Pt(10.5)
                if c == 3:
                    run.font.color.rgb = STATUS_RGB.get(r.status, INK)
                    run.font.bold = True
    _footer(s)
    return s


def _slide_insights(prs, analysis, results):
    s = _blank_slide(prs, WHITE)
    _textbox(s, Inches(0.6), Inches(0.45), Inches(12), Inches(0.6),
             "Trend: Manual Risk Tags vs. Computed Risk", size=26, bold=True, color=NAVY, font="Cambria")
    _textbox(s, Inches(0.6), Inches(1.05), Inches(12), Inches(0.4),
             "Computed composite risk score vs. each project's manually assigned 'At Risk' tag",
             size=13, color=MUTED)

    chart_data = CategoryChartData()
    chart_data.categories = [r.project_name for r in results]
    tag_series = []
    for r in results:
        tag_score = cfg.AT_RISK_TAG_NUMERIC.get((r.at_risk_tag or "").strip().lower())
        tag_series.append(tag_score if tag_score is not None else 0)
    chart_data.add_series("Leadership 'At Risk' Tag (normalized)", tag_series)
    chart_data.add_series("Computed Composite Risk Score", [r.score for r in results])

    gframe = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.65),
                                 Inches(7.6), Inches(4.9), chart_data)
    chart = gframe.chart
    chart.has_title = True
    chart.chart_title.text_frame.text = "Risk Score (0-100)"
    chart.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    chart.value_axis.maximum_scale = 100
    chart.value_axis.minimum_scale = 0
    plot = chart.plots[0]
    plot.has_data_labels = True
    plot.data_labels.number_format = "0"
    plot.data_labels.number_format_is_linked = False
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    series_colors = [ICE, NAVY]
    for i, series in enumerate(plot.series):
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = series_colors[i % len(series_colors)]
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    chart.legend.font.size = Pt(10)

    _bullet_list(s, Inches(8.55), Inches(1.85), Inches(4.0), analysis.insights[:3], size=12, gap=1.15)

    if analysis.recommendations:
        _rounded_rect(s, Inches(8.55), Inches(5.55), Inches(4.15), Inches(1.15), CARD_BG)
        _textbox(s, Inches(8.75), Inches(5.65), Inches(3.8), Inches(0.95),
                 f"Recommendation: {analysis.recommendations[0]}", size=10.5, italic=True, color=NAVY)
    _footer(s)
    return s


def _slide_schedule_trend(prs, analysis, results):
    s = _blank_slide(prs, WHITE)
    _textbox(s, Inches(0.6), Inches(0.45), Inches(12), Inches(0.6),
             "Trend: Schedule Slippage Across the Portfolio", size=26, bold=True, color=NAVY, font="Cambria")
    op = analysis.overdue_prevalence
    _textbox(s, Inches(0.6), Inches(1.05), Inches(12), Inches(0.4),
             f"{op['projects_with_overdue_tasks']} of {op['total_projects']} project(s) have overdue tasks "
             f"({op['total_overdue_tasks']} in total)", size=13, color=MUTED)

    cd1 = CategoryChartData()
    cd1.categories = [r.project_name for r in results]
    cd1.add_series("Overdue Tasks", [r.overdue_any_count for r in results])
    gframe1 = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.65),
                                  Inches(5.9), Inches(4.6), cd1)
    c1 = gframe1.chart
    c1.has_title = True
    c1.chart_title.text_frame.text = "Overdue Tasks (count)"
    c1.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    c1.plots[0].series[0].format.fill.solid()
    c1.plots[0].series[0].format.fill.fore_color.rgb = RGBColor(0xB8, 0x72, 0x0A)
    c1.plots[0].has_data_labels = True
    c1.plots[0].data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    c1.has_legend = False

    gap_results = [r for r in results if r.progress_gap is not None]
    if gap_results:
        # Display convention: flip sign so "ahead of plan" reads as positive,
        # matching the caption below and typical stakeholder intuition.
        # (progress_gap itself is positive = behind plan; see signals.py)
        cd2 = CategoryChartData()
        cd2.categories = [r.project_name for r in gap_results]
        cd2.add_series("Ahead / Behind Plan (pts)", [round(-r.progress_gap, 1) for r in gap_results])
        gframe2 = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(6.8), Inches(1.65),
                                      Inches(5.9), Inches(4.6), cd2)
        c2 = gframe2.chart
        c2.has_title = True
        c2.chart_title.text_frame.text = "Ahead / Behind Plan (percentage points)"
        c2.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
        c2.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        c2.plots[0].series[0].format.fill.solid()
        c2.plots[0].series[0].format.fill.fore_color.rgb = NAVY
        c2.plots[0].has_data_labels = True
        c2.plots[0].data_labels.number_format = "0.0"
        c2.plots[0].data_labels.number_format_is_linked = False
        c2.plots[0].data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
        c2.has_legend = False
        _textbox(s, Inches(6.8), Inches(6.35), Inches(5.9), Inches(0.3),
                 "Positive = ahead of schedule, negative = behind schedule", size=10, italic=True, color=MUTED)

    trend_note = next((i for i in analysis.insights if "furthest behind" in i or "lifecycle" in i), None)
    if trend_note:
        _textbox(s, Inches(0.6), Inches(6.35), Inches(5.9), Inches(0.65), trend_note, size=10, italic=True, color=MUTED)
    _footer(s)
    return s


def _slide_phase_hotspots(prs, analysis):
    s = _blank_slide(prs, NAVY)
    _textbox(s, Inches(0.6), Inches(0.5), Inches(12), Inches(0.6),
             "Emerging Risk: Phase-Level Hotspots", size=28, bold=True, color=WHITE, font="Cambria")
    _textbox(s, Inches(0.6), Inches(1.15), Inches(12), Inches(0.4),
             "Aggregated overdue-task rate by project phase, across the full portfolio", size=14, color=ICE)

    hotspots = analysis.phase_hotspots[:MAX_PHASE_HOTSPOTS_SHOWN]
    if not hotspots:
        _textbox(s, Inches(0.6), Inches(2.2), Inches(11), Inches(1),
                 "No phase crossed the overdue-rate threshold this cycle across the reviewed projects.",
                 size=14, color=RGBColor(0xC7, 0xD0, 0xEE))
    else:
        iy = 1.9
        for h in hotspots:
            _rounded_rect(s, Inches(0.6), Inches(iy), Inches(12.1), Inches(1.05), CARD_NAVY)
            _textbox(s, Inches(0.9), Inches(iy + 0.1), Inches(11.5), Inches(0.35),
                     f"{h['phase']}  —  {h['overdue_rate']:.0%} overdue rate", size=14, bold=True, color=WHITE)
            _textbox(s, Inches(0.9), Inches(iy + 0.48), Inches(11.5), Inches(0.5),
                     f"{h['overdue']} of {h['total']} tasks overdue across "
                     f"{len(h['projects_affected'])} project(s): {', '.join(h['projects_affected'])}",
                     size=11.5, color=RGBColor(0xC7, 0xD0, 0xEE))
            iy += 1.2
    _footer(s, dark=True)
    return s


def _slide_recommendations(prs, analysis):
    s = _blank_slide(prs, WHITE)
    _textbox(s, Inches(0.6), Inches(0.45), Inches(10), Inches(0.6), "Recommendations",
             size=30, bold=True, color=NAVY, font="Cambria")
    _textbox(s, Inches(0.6), Inches(1.05), Inches(10), Inches(0.4),
             "Actions for leadership and PM leads this cycle", size=13, color=MUTED)

    recs = analysis.recommendations[:MAX_RECOMMENDATIONS_SHOWN]
    col_w, row_h = Inches(5.9), Inches(2.55)
    for i, rec in enumerate(recs):
        col, row = i % 2, i // 2
        x = Emu(int(Inches(0.6)) + col * (int(col_w) + int(Inches(0.35))))
        y = Emu(int(Inches(1.7)) + row * (int(row_h) + int(Inches(0.25))))
        _rounded_rect(s, x, y, col_w, row_h, CARD_BG)
        _circle(s, Emu(int(x) + int(Inches(0.28))), Emu(int(y) + int(Inches(0.28))), Inches(0.55), NAVY)
        _textbox(s, Emu(int(x) + int(Inches(0.28))), Emu(int(y) + int(Inches(0.28))), Inches(0.55), Inches(0.55),
                 str(i + 1), size=18, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        headline, _, detail = rec.partition(" — ") if " — " in rec else (rec, "", "")
        _textbox(s, Emu(int(x) + int(Inches(1.0))), Emu(int(y) + int(Inches(0.2))),
                 Emu(int(col_w) - int(Inches(1.3))), Inches(0.75), headline, size=13.5, bold=True, color=INK,
                 anchor=MSO_ANCHOR.MIDDLE)
        if detail:
            _textbox(s, Emu(int(x) + int(Inches(0.3))), Emu(int(y) + int(Inches(1.0))),
                     Emu(int(col_w) - int(Inches(0.6))), Emu(int(row_h) - int(Inches(1.2))), detail, size=11,
                     color=MUTED)
    _footer(s)
    return s


def _slide_methodology(prs, analysis):
    s = _blank_slide(prs, WHITE)
    _textbox(s, Inches(0.6), Inches(0.45), Inches(11), Inches(0.6), "How This Report Is Produced",
             size=28, bold=True, color=NAVY, font="Cambria")
    _textbox(s, Inches(0.6), Inches(1.05), Inches(12), Inches(0.4),
             "Generated automatically by the Project Health Reporting Agent — same methodology, every project, every week",
             size=13, color=MUTED)

    _textbox(s, Inches(0.6), Inches(1.75), Inches(6), Inches(0.35),
             "Five weighted signals feed a 0-100 risk score:", size=13, bold=True, color=INK)
    label_map = {
        "schedule_health": "Schedule Health rollup",
        "progress_vs_time": "Progress vs. time elapsed",
        "at_risk_rating": "At-Risk rating / on-hold tasks",
        "blockers": "Blockers (overdue + flagged comments)",
        "sentiment": "Stakeholder sentiment",
    }
    sy = 2.2
    for key, weight in cfg.SIGNAL_WEIGHTS.items():
        _textbox(s, Inches(0.6), Inches(sy), Inches(4.6), Inches(0.35), label_map.get(key, key), size=11.5, color=INK)
        _textbox(s, Inches(5.3), Inches(sy), Inches(0.9), Inches(0.35), f"{weight:.0%}",
                 size=11.5, bold=True, color=NAVY, align=PP_ALIGN.RIGHT)
        sy += 0.42
    _textbox(s, Inches(0.6), Inches(sy + 0.15), Inches(5.9), Inches(0.9),
             "Budget/cost data was not present in the source project plans, so that signal is flagged as "
             "unavailable rather than estimated, and its weight is redistributed across the other five.",
             size=10, italic=True, color=MUTED)

    _rounded_rect(s, Inches(7.0), Inches(1.75), Inches(5.75), Inches(5.0), CARD_BG)
    g_lo, a_lo = cfg.RAG_THRESHOLDS[GREEN][1], cfg.RAG_THRESHOLDS[AMBER][1]
    _textbox(s, Inches(7.3), Inches(1.95), Inches(5.2), Inches(0.4),
             f"0-{g_lo} = GREEN     {g_lo+1}-{a_lo} = AMBER     {a_lo+1}-100 = RED",
             size=12.5, bold=True, color=NAVY)
    guardrails = [
        f"Hard-trigger override: a Red Schedule Health flag, or {cfg.MIN_OVERDUE_CRITICAL_FOR_HARD_RED}+ "
        f"overdue critical-path tasks, forces RED regardless of the weighted score.",
        "Messy or missing data (blank cells, #UNPARSEABLE values) never crashes the agent — it's logged as "
        "a data-quality note and that signal defaults to neutral.",
        "Every explanation is generated from the same evidence shown in the signal scorecard — no black box.",
    ]
    _bullet_list(s, Inches(7.3), Inches(2.55), Inches(4.9), guardrails, size=11.5, gap=1.2)
    _footer(s)
    return s


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def generate_presentation(analysis, results, out_path: str) -> str:
    """Builds the executive deck and writes it to out_path. Returns out_path."""
    prs = Presentation()
    prs.slide_width = PW
    prs.slide_height = PH

    _slide_title(prs, analysis)
    _slide_snapshot(prs, analysis, results)
    _slide_insights(prs, analysis, results)
    _slide_schedule_trend(prs, analysis, results)
    _slide_phase_hotspots(prs, analysis)
    _slide_recommendations(prs, analysis)
    _slide_methodology(prs, analysis)

    prs.save(out_path)
    log.info(f"Executive presentation written to {out_path} ({len(prs.slides)} slides).")
    return out_path
