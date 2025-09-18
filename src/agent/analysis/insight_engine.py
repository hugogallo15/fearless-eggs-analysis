from __future__ import annotations

from dataclasses import dataclass
from statistics import fmean
from typing import Iterable, List, Sequence

import numpy as np
import pandas as pd

from .models import AnalysisReport, DatasetSummary, Insight, MetricSummary, TabularDataset


def build_analysis_report(
    datasets: Sequence[TabularDataset],
    *,
    title: str,
) -> AnalysisReport:
    summaries = [summarize_dataset(dataset) for dataset in datasets]
    insights = list(generate_insights(summaries))
    recommendations = derive_recommendations(insights)
    risks, opportunities = derive_risks_and_opportunities(insights)
    appendix_notes = [
        f"Source: {summary.dataset.display_name} — {summary.row_count} rows, {summary.column_count} columns"
        for summary in summaries
    ]
    return AnalysisReport(
        title=title,
        data_summaries=summaries,
        insights=insights,
        recommendations=recommendations,
        risks=risks,
        opportunities=opportunities,
        appendix_notes=appendix_notes,
    )


def summarize_dataset(dataset: TabularDataset) -> DatasetSummary:
    frame = dataset.frame
    numeric_frame = frame.select_dtypes(include=[np.number])
    numeric_metrics: List[MetricSummary] = []

    for column in numeric_frame.columns:
        series = numeric_frame[column].dropna()
        if series.empty:
            continue
        metric = _build_metric_summary(dataset, column, series)
        numeric_metrics.append(metric)

    numeric_metrics.sort(key=lambda metric: metric.total, reverse=True)
    return DatasetSummary(
        dataset=dataset,
        row_count=len(frame),
        column_count=len(frame.columns),
        numeric_column_count=len(numeric_frame.columns),
        top_metrics=numeric_metrics[:5],
    )


def _build_metric_summary(
    dataset: TabularDataset,
    column: str,
    series: pd.Series,
) -> MetricSummary:
    total = float(series.sum())
    average = float(series.mean())
    minimum = float(series.min())
    maximum = float(series.max())
    top_values = _top_values(dataset.frame, column, series)
    return MetricSummary(
        dataset_name=dataset.display_name,
        column_name=column,
        total=total,
        average=average,
        minimum=minimum,
        maximum=maximum,
        top_values=top_values,
    )


def _top_values(
    frame: pd.DataFrame,
    column: str,
    series: pd.Series,
) -> List[tuple[str | float, float]]:
    categorical_columns = [
        col
        for col in frame.columns
        if col != column and frame[col].dtype == object
    ]
    if categorical_columns:
        group_field = categorical_columns[0]
        grouped = frame.groupby(group_field)[column].sum().dropna()
        sorted_grouped = grouped.sort_values(ascending=False).head(3)
        return [(_stringify_index(idx), float(value)) for idx, value in sorted_grouped.items()]
    top_entries = series.sort_values(ascending=False).head(3)
    return [(_stringify_index(idx), float(value)) for idx, value in top_entries.items()]


def _stringify_index(value: object) -> str:
    if isinstance(value, (str, int, float)):
        return str(value)
    return repr(value)


def generate_insights(summaries: Sequence[DatasetSummary]) -> Iterable[Insight]:
    for summary in summaries:
        for idx, metric in enumerate(summary.top_metrics):
            priority = max(0, 100 - idx * 5)
            title = metric.headline()
            description = _describe_metric(metric)
            yield Insight(
                title=title,
                description=description,
                metrics=[metric],
                priority=priority,
                tags=[summary.dataset.name],
            )


def _describe_metric(metric: MetricSummary) -> str:
    pieces = [
        f"Total {metric.column_name.lower()} of {metric.total:,.2f}",
        f"Average of {metric.average:,.2f}",
        f"Range {metric.minimum:,.2f} to {metric.maximum:,.2f}",
    ]
    if metric.top_values:
        top_label, top_value = metric.top_values[0]
        pieces.append(f"Top performer {top_label} contributing {top_value:,.2f}")
    return ". ".join(pieces) + "."


def derive_recommendations(insights: Sequence[Insight]) -> List[str]:
    recommendations: List[str] = []
    for insight in insights[:5]:
        if not insight.metrics:
            continue
        metric = insight.metrics[0]
        recommendations.append(
            f"Investigate drivers behind {metric.column_name} in {metric.dataset_name} to sustain performance."
        )
    if not recommendations:
        recommendations.append("Collect additional structured data to enable meaningful recommendations.")
    return recommendations


def derive_risks_and_opportunities(
    insights: Sequence[Insight],
) -> tuple[List[str], List[str]]:
    risks: List[str] = []
    opportunities: List[str] = []
    for insight in insights[:5]:
        if not insight.metrics:
            continue
        metric = insight.metrics[0]
        risks.append(
            f"If {metric.column_name} declines, the organisation may miss targets tied to {metric.dataset_name}."
        )
        opportunities.append(
            f"Leverage strengths in {metric.column_name} ({metric.dataset_name}) to expand the top-performing segments."
        )
    if not risks:
        risks.append("Limited quantitative insights increase the risk of misaligned strategy.")
        opportunities.append("Establish consistent data capture to surface growth opportunities.")
    return risks, opportunities
