from __future__ import annotations

from typing import Any, Dict, List

from .models import AnalysisReport, DatasetSummary, Insight, MetricSummary


def report_to_dict(report: AnalysisReport) -> Dict[str, Any]:
    """Convert an AnalysisReport into a JSON-serialisable dictionary."""

    return {
        "title": report.title,
        "data_summaries": [dataset_summary_to_dict(summary) for summary in report.data_summaries],
        "insights": [insight_to_dict(insight) for insight in report.insights],
        "recommendations": list(report.recommendations),
        "risks": list(report.risks),
        "opportunities": list(report.opportunities),
        "appendix_notes": list(report.appendix_notes),
    }


def dataset_summary_to_dict(summary: DatasetSummary) -> Dict[str, Any]:
    dataset = summary.dataset
    return {
        "dataset": {
            "name": dataset.name,
            "display_name": dataset.display_name,
            "source": str(dataset.source_path),
            "sheet_name": dataset.sheet_name,
        },
        "row_count": summary.row_count,
        "column_count": summary.column_count,
        "numeric_column_count": summary.numeric_column_count,
        "top_metrics": [metric_summary_to_dict(metric) for metric in summary.top_metrics],
    }


def insight_to_dict(insight: Insight) -> Dict[str, Any]:
    return {
        "title": insight.title,
        "description": insight.description,
        "priority": insight.priority,
        "tags": list(insight.tags),
        "metrics": [metric_summary_to_dict(metric) for metric in insight.metrics],
    }


def metric_summary_to_dict(metric: MetricSummary) -> Dict[str, Any]:
    return {
        "dataset_name": metric.dataset_name,
        "column_name": metric.column_name,
        "total": metric.total,
        "average": metric.average,
        "minimum": metric.minimum,
        "maximum": metric.maximum,
        "top_values": [
            {"label": label, "value": value}
            for label, value in metric.top_values
        ],
    }

