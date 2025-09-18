from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from ..analysis.models import AnalysisReport, DatasetSummary, Insight, MetricSummary


class DeckBuilder:
    """Create a corporate-style deck from an AnalysisReport."""

    def __init__(self, template_path: Path | None = None) -> None:
        self.presentation = Presentation(str(template_path)) if template_path else Presentation()

    def build(self, report: AnalysisReport, output_path: Path) -> None:
        self._add_title_slide(report)
        self._add_agenda_slide()
        self._add_data_overview(report.data_summaries)
        self._add_insight_slides(report.top_insights(limit=6))
        self._add_recommendations_slide(report.recommendations)
        self._add_risks_slide(report.risks)
        self._add_opportunities_slide(report.opportunities)
        self._add_appendix_slide(report.appendix_notes)
        self.presentation.save(str(output_path))

    def _add_title_slide(self, report: AnalysisReport) -> None:
        slide_layout = self.presentation.slide_layouts[0]
        slide = self.presentation.slides.add_slide(slide_layout)
        self._set_title(slide, report.title)
        subtitle_shape = self._get_placeholder(slide, PP_PLACEHOLDER.SUBTITLE)
        if subtitle_shape is not None:
            subtitle_shape.text = "Automated insights generated from supplied data files."
        self._set_notes(
            slide,
            "Summarize the scope, the data sources reviewed, and the objective of the session.",
        )

    def _add_agenda_slide(self) -> None:
        slide_layout = self.presentation.slide_layouts[1]
        slide = self.presentation.slides.add_slide(slide_layout)
        self._set_title(slide, "Agenda")
        body = self._get_body_text_frame(slide, clear=True)
        body.paragraphs[0].text = "Project overview"
        for item in [
            "Data reviewed",
            "Key findings",
            "Risks & opportunities",
            "Recommendations",
            "Next steps",
        ]:
            paragraph = body.add_paragraph()
            paragraph.text = item
        self._set_notes(slide, "Walk through the structure and set expectations for the session.")

    def _add_data_overview(self, summaries: Sequence[DatasetSummary]) -> None:
        slide_layout = self.presentation.slide_layouts[5]
        slide = self.presentation.slides.add_slide(slide_layout)
        self._set_title(slide, "Data Reviewed")
        body = self._get_body_text_frame(slide, clear=True)
        if not summaries:
            body.paragraphs[0].text = "No datasets were detected in the data directory."
        else:
            for idx, summary in enumerate(summaries):
                paragraph = body.paragraphs[0] if idx == 0 else body.add_paragraph()
                paragraph.text = (
                    f"{summary.dataset.display_name}: {summary.row_count} rows, "
                    f"{summary.column_count} columns ({summary.numeric_column_count} numeric)"
                )
                paragraph.level = 0
        self._set_notes(
            slide,
            "Highlight coverage and any gaps in the supplied datasets.",
        )

    def _add_insight_slides(self, insights: Iterable[Insight]) -> None:
        for idx, insight in enumerate(insights, start=1):
            slide_layout = self.presentation.slide_layouts[5]
            slide = self.presentation.slides.add_slide(slide_layout)
            self._set_title(slide, f"Key Finding {idx}")
            text_frame = self._get_body_text_frame(slide, clear=True)
            title_paragraph = text_frame.paragraphs[0]
            title_paragraph.text = insight.title
            title_paragraph.font.size = Pt(20)
            detail_paragraph = text_frame.add_paragraph()
            detail_paragraph.text = insight.description
            detail_paragraph.level = 1
            if insight.metrics:
                metric = insight.metrics[0]
                if metric.top_values:
                    self._insert_chart(slide, metric)
                else:
                    self._insert_metric_table(slide, metric)
            self._set_notes(
                slide,
                "Explain why this finding matters, what is driving it, and potential actions.",
            )

    def _insert_chart(self, slide, metric: MetricSummary) -> None:
        chart_data = CategoryChartData()
        labels = [label for label, _ in metric.top_values]
        values = [value for _, value in metric.top_values]
        chart_data.categories = labels
        chart_data.add_series(metric.column_name, values)
        chart = slide.shapes.add_chart(
            XL_CHART_TYPE.COLUMN_CLUSTERED,
            Inches(1),
            Inches(3),
            Inches(8),
            Inches(3),
            chart_data,
        ).chart
        chart.has_legend = False
        chart.value_axis.has_major_gridlines = True
        chart.category_axis.tick_labels.font.size = Pt(12)

    def _insert_metric_table(self, slide, metric: MetricSummary) -> None:
        left = Inches(1.5)
        top = Inches(3.5)
        width = Inches(7)
        height = Inches(1.5)
        rows = 2
        cols = 4
        table_shape = slide.shapes.add_table(rows, cols, left, top, width, height)
        headings = ["Total", "Average", "Minimum", "Maximum"]
        values = [metric.total, metric.average, metric.minimum, metric.maximum]
        for col, heading in enumerate(headings):
            cell = table_shape.table.cell(0, col)
            cell.text = heading
            cell.text_frame.paragraphs[0].font.bold = True
            cell.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
            value_cell = table_shape.table.cell(1, col)
            value_cell.text = f"{values[col]:,.2f}"
            value_cell.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER

    def _add_recommendations_slide(self, recommendations: Sequence[str]) -> None:
        slide_layout = self.presentation.slide_layouts[1]
        slide = self.presentation.slides.add_slide(slide_layout)
        self._set_title(slide, "Recommendations")
        frame = self._get_body_text_frame(slide, clear=True)
        if recommendations:
            for idx, recommendation in enumerate(recommendations):
                paragraph = frame.paragraphs[0] if idx == 0 else frame.add_paragraph()
                paragraph.text = recommendation
                paragraph.level = 0
        else:
            frame.paragraphs[0].text = "No recommendations generated."
        self._set_notes(slide, "Outline the actions that follow from the analysis.")

    def _add_risks_slide(self, risks: Sequence[str]) -> None:
        slide_layout = self.presentation.slide_layouts[1]
        slide = self.presentation.slides.add_slide(slide_layout)
        self._set_title(slide, "Risks")
        frame = self._get_body_text_frame(slide, clear=True)
        if risks:
            for idx, risk in enumerate(risks):
                paragraph = frame.paragraphs[0] if idx == 0 else frame.add_paragraph()
                paragraph.text = risk
        else:
            frame.paragraphs[0].text = "No material risks identified from the current data."
        self._set_notes(slide, "Address mitigation strategies and monitoring plans.")

    def _add_opportunities_slide(self, opportunities: Sequence[str]) -> None:
        slide_layout = self.presentation.slide_layouts[1]
        slide = self.presentation.slides.add_slide(slide_layout)
        self._set_title(slide, "Opportunities")
        frame = self._get_body_text_frame(slide, clear=True)
        if opportunities:
            for idx, opportunity in enumerate(opportunities):
                paragraph = frame.paragraphs[0] if idx == 0 else frame.add_paragraph()
                paragraph.text = opportunity
        else:
            frame.paragraphs[0].text = "No immediate opportunities identified in the supplied data."
        self._set_notes(slide, "Emphasize growth initiatives enabled by the findings.")

    def _add_appendix_slide(self, notes: Sequence[str]) -> None:
        slide_layout = self.presentation.slide_layouts[1]
        slide = self.presentation.slides.add_slide(slide_layout)
        self._set_title(slide, "Appendix")
        frame = self._get_body_text_frame(slide, clear=True)
        if notes:
            for idx, note in enumerate(notes):
                paragraph = frame.paragraphs[0] if idx == 0 else frame.add_paragraph()
                paragraph.text = note
        else:
            frame.paragraphs[0].text = "No appendix notes available."
        self._set_notes(slide, "Provide reference details for the supporting data.")

    def _get_body_text_frame(self, slide, *, clear: bool = False):
        placeholder = self._get_placeholder(slide, PP_PLACEHOLDER.BODY)
        if placeholder is None:
            placeholder = self._get_first_text_placeholder(slide)
        if placeholder is None:
            placeholder = self._ensure_body_textbox(slide)
        if not getattr(placeholder, "has_text_frame", False):
            raise KeyError("Slide layout is missing a body placeholder.")
        text_frame = placeholder.text_frame
        if clear:
            text_frame.clear()
        return text_frame

    def _get_placeholder(self, slide, placeholder_type):
        for shape in slide.placeholders:
            try:
                if shape.placeholder_format.type == placeholder_type:
                    return shape
            except AttributeError:
                continue
        return None

    def _get_first_text_placeholder(self, slide):
        title_shape = slide.shapes.title
        for shape in slide.placeholders:
            if shape == title_shape:
                continue
            if getattr(shape, "has_text_frame", False):
                return shape
        for shape in slide.shapes:
            if shape == title_shape:
                continue
            if getattr(shape, "has_text_frame", False):
                return shape
        return None

    def _ensure_body_textbox(self, slide):
        left = Inches(1)
        top = Inches(1.5)
        width = Inches(8)
        height = Inches(4)
        return slide.shapes.add_textbox(left, top, width, height)

    def _set_title(self, slide, text: str) -> None:
        title_shape = slide.shapes.title
        if title_shape is not None:
            title_shape.text = text
        else:
            textbox = slide.shapes.add_textbox(Inches(1), Inches(0.5), Inches(8), Inches(1))
            textbox.text_frame.text = text

    @staticmethod
    def _set_notes(slide, text: str) -> None:
        notes_slide = slide.notes_slide
        notes_frame = notes_slide.notes_text_frame
        notes_frame.clear()
        notes_frame.text = text
