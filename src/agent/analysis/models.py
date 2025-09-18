from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional

import pandas as pd


@dataclass(slots=True)
class TabularDataset:
    """Container for a tabular dataset loaded from a spreadsheet or CSV file."""

    name: str
    source_path: Path
    frame: pd.DataFrame
    sheet_name: Optional[str] = None

    @property
    def display_name(self) -> str:
        if self.sheet_name:
            return f"{self.name} ({self.sheet_name})"
        return self.name


@dataclass(slots=True)
class MetricSummary:
    """Summaries of a numeric column across the dataset."""

    dataset_name: str
    column_name: str
    total: float
    average: float
    minimum: float
    maximum: float
    top_values: List[tuple[str | float, float]] = field(default_factory=list)

    def headline(self) -> str:
        top = self.top_values[0] if self.top_values else None
        if top:
            label, value = top
            return f"{self.column_name} peaks at {value:,.2f} for {label}"
        return f"{self.column_name} totals {self.total:,.2f}"


@dataclass(slots=True)
class DatasetSummary:
    """Describes a dataset at a glance."""

    dataset: TabularDataset
    row_count: int
    column_count: int
    numeric_column_count: int
    top_metrics: List[MetricSummary] = field(default_factory=list)


@dataclass(slots=True)
class Insight:
    """Single insight that will be surfaced in the presentation."""

    title: str
    description: str
    metrics: List[MetricSummary] = field(default_factory=list)
    priority: int = 0
    tags: List[str] = field(default_factory=list)


@dataclass(slots=True)
class AnalysisReport:
    """Aggregated analysis outcome used to drive the presentation."""

    title: str
    data_summaries: List[DatasetSummary]
    insights: List[Insight]
    recommendations: List[str]
    risks: List[str]
    opportunities: List[str]
    appendix_notes: List[str] = field(default_factory=list)

    def top_insights(self, limit: int = 5) -> Iterable[Insight]:
        return sorted(self.insights, key=lambda ins: ins.priority, reverse=True)[:limit]
