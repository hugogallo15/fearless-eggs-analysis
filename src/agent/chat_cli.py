from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Set

from .analysis import data_loader, insight_engine, serialization


KEYWORD_SYNONYMS: Dict[str, Set[str]] = {
    "revenue": {"sales", "turnover", "income", "topline"},
    "sales": {"revenue", "turnover"},
    "turnover": {"revenue", "sales"},
    "income": {"revenue", "earnings"},
    "earnings": {"income", "profit"},
    "profit": {"earnings", "margin", "net"},
    "margin": {"profit"},
    "cost": {"expense", "spend", "costs", "expenses"},
    "costs": {"cost", "expense", "spend", "expenses"},
    "expense": {"cost", "spend", "expenses"},
    "expenses": {"cost", "spend", "expense"},
    "spend": {"cost", "expense"},
    "customer": {"client", "buyer", "account"},
    "customers": {"clients", "buyers", "accounts"},
    "clients": {"customers"},
    "growth": {"increase", "improvement", "improve", "uplift"},
    "increase": {"growth", "improvement", "improve"},
    "risk": {"threat", "issue", "concern", "challenge"},
    "risks": {"threats", "issues", "concerns", "challenges"},
    "opportunity": {"upside", "potential", "improvement"},
    "opportunities": {"upside", "potential", "improvements"},
    "insight": {"finding", "highlight", "observation"},
    "insights": {"findings", "highlights", "observations"},
    "recommendation": {"suggestion", "advice", "proposal"},
    "recommendations": {"suggestions", "advice", "proposals"},
    "average": {"mean"},
    "total": {"sum", "overall"},
    "top": {"leading", "best"},
}


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Answer questions about the uploaded datasets.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        required=True,
        help="Directory containing the uploaded data files.",
    )
    parser.add_argument(
        "--question",
        required=True,
        help="Natural language question to answer.",
    )
    parser.add_argument(
        "--history",
        help="Optional JSON array of prior chat messages for context.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    data_dir: Path = args.data_dir
    if not data_dir.exists() or not data_dir.is_dir():
        raise SystemExit(f"Data directory {data_dir} does not exist or is not a directory")

    datasets = data_loader.load_tabular_datasets(data_dir)
    if not datasets:
        raise SystemExit("No supported data files found. Upload spreadsheets or CSV files to the workspace.")

    report = insight_engine.build_analysis_report(datasets, title="Workspace Data Overview")
    report_dict = serialization.report_to_dict(report)
    history = _parse_history(args.history)

    response = build_chat_response(report_dict, args.question, history)
    print(json.dumps(response))
    return 0


def _parse_history(raw: str | None) -> List[Dict[str, str]]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    entries: List[Dict[str, str]] = []
    if not isinstance(data, list):
        return entries
    for item in data[-10:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if isinstance(role, str) and isinstance(content, str):
            entries.append({"role": role, "content": content})
    return entries


def build_chat_response(
    report: Dict[str, Any],
    question: str,
    history: Sequence[Dict[str, str]] | None,
) -> Dict[str, Any]:
    question_clean = question.strip()
    context_parts = [question_clean]
    if history:
        for entry in history:
            if isinstance(entry, dict) and entry.get("role") == "user":
                content = entry.get("content")
                if isinstance(content, str) and content.strip():
                    context_parts.append(content)
    context_text = " ".join(part for part in context_parts if part)
    question_lower = context_text.lower()
    question_tokens = _tokenize(context_text)

    dataset_summaries = report.get("data_summaries", []) or []
    insights = report.get("insights", []) or []
    recommendations = report.get("recommendations", []) or []
    risks = report.get("risks", []) or []
    opportunities = report.get("opportunities", []) or []

    highlights: List[str] = []
    metric_highlights: List[str] = []
    dataset_highlights: List[str] = []
    insight_highlights: List[str] = []
    recommendation_highlights: List[str] = []
    risk_highlights: List[str] = []
    opportunity_highlights: List[str] = []

    included_metrics: set[tuple[str, str]] = set()
    dataset_names: List[str] = []

    wants_rows = bool({"row", "rows", "record", "records", "entry", "entries"} & question_tokens)
    wants_columns = bool({"column", "columns", "field", "fields"} & question_tokens)
    wants_top = bool({"top", "highest", "largest", "biggest", "leading", "best", "peak", "maximum"} & question_tokens)
    wants_insights = bool({"insight", "insights", "finding", "findings", "highlight", "highlights", "trend", "trends"} & question_tokens)
    wants_recommendations = bool({"recommendation", "recommendations", "suggestion", "suggestions", "advice", "plan", "plans", "action", "actions", "next", "steps"} & question_tokens)
    wants_risks = bool({"risk", "risks", "threat", "threats", "issue", "issues", "concern", "concerns", "challenge", "challenges", "downside"} & question_tokens)
    wants_opportunities = bool({"opportunity", "opportunities", "growth", "improvement", "improve", "upside", "potential", "optimize", "optimise"} & question_tokens)
    wants_files = bool({"file", "files", "dataset", "datasets", "data", "spreadsheet", "sheet", "sheets", "worksheet", "upload"} & question_tokens)

    for summary in dataset_summaries:
        if not isinstance(summary, dict):
            continue
        dataset_info = summary.get("dataset", {}) or {}
        display_name = str(dataset_info.get("display_name") or dataset_info.get("name") or "Dataset")
        dataset_names.append(display_name)
        dataset_aliases = _collect_aliases(display_name)
        raw_name = dataset_info.get("name")
        if isinstance(raw_name, str):
            dataset_aliases.add(raw_name.lower())
        sheet_name = dataset_info.get("sheet_name")
        if isinstance(sheet_name, str):
            dataset_aliases.add(sheet_name.lower())

        dataset_mentioned = any(
            _alias_in_question(alias, question_lower, question_tokens) for alias in dataset_aliases
        )

        top_metrics = summary.get("top_metrics", []) or []
        metric_matches = []
        for metric in top_metrics:
            if not isinstance(metric, dict):
                continue
            column_name = metric.get("column_name")
            if not isinstance(column_name, str) or not column_name:
                continue
            column_aliases = _collect_aliases(column_name)
            if any(_alias_in_question(alias, question_lower, question_tokens) for alias in column_aliases):
                metric_matches.append(metric)
        if metric_matches:
            for metric in metric_matches:
                key = (str(metric.get("dataset_name", "")), str(metric.get("column_name", "")))
                if key in included_metrics:
                    continue
                metric_highlights.append(_format_metric(metric))
                included_metrics.add(key)

        if dataset_mentioned or wants_rows or wants_columns:
            dataset_highlights.append(_format_dataset_summary(display_name, summary))

    if wants_top and not metric_highlights:
        for summary in dataset_summaries:
            if not isinstance(summary, dict):
                continue
            top_metrics = summary.get("top_metrics", []) or []
            if not top_metrics:
                continue
            metric = top_metrics[0]
            if not isinstance(metric, dict):
                continue
            key = (str(metric.get("dataset_name", "")), str(metric.get("column_name", "")))
            if key in included_metrics:
                continue
            metric_highlights.append(_format_metric(metric))
            included_metrics.add(key)

    if wants_files and dataset_names:
        dataset_highlights.insert(0, "Available datasets: " + ", ".join(dataset_names))

    if wants_insights or not metric_highlights:
        sorted_insights = sorted(
            (ins for ins in insights if isinstance(ins, dict)),
            key=lambda item: item.get("priority", 0),
            reverse=True,
        )
        for insight in sorted_insights[:3]:
            title = str(insight.get("title", "Insight"))
            description = str(insight.get("description", ""))
            insight_highlights.append(f"{title}: {description}")

    if wants_recommendations:
        for item in recommendations[:3]:
            if isinstance(item, str):
                recommendation_highlights.append(item)

    if wants_risks:
        for item in risks[:3]:
            if isinstance(item, str):
                risk_highlights.append(item)

    if wants_opportunities:
        for item in opportunities[:3]:
            if isinstance(item, str):
                opportunity_highlights.append(item)

    highlights.extend(metric_highlights)
    highlights.extend(dataset_highlights)
    highlights.extend(insight_highlights)
    highlights.extend(recommendation_highlights)
    highlights.extend(risk_highlights)
    highlights.extend(opportunity_highlights)

    if not highlights:
        highlights = _fallback_highlights(report)
        answer = "I could not match that directly, so here is a quick overview of the workspace data."
    else:
        answer = "Here's what I found"
        if question_clean:
            answer += f" for \"{question_clean}\""
        answer += "."

    return {
        "answer": answer,
        "highlights": highlights[:8],
    }


def _tokenize(text: str) -> Set[str]:
    tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    expanded = set(tokens)
    for token in tokens:
        expanded.update(KEYWORD_SYNONYMS.get(token, set()))
    return expanded


def _alias_in_question(alias: str, question_lower: str, question_tokens: Set[str]) -> bool:
    candidate = alias.strip().lower()
    if not candidate:
        return False
    if candidate in question_lower:
        return True
    alias_tokens = set(re.findall(r"[a-z0-9]+", candidate))
    if alias_tokens and alias_tokens.issubset(question_tokens):
        return True
    return any(token in question_tokens for token in alias_tokens)


def _collect_aliases(label: str) -> Set[str]:
    lowered = label.lower()
    pieces = re.split(r"[\s()/_-]+", lowered)
    aliases: Set[str] = {lowered}
    for piece in pieces:
        if not piece:
            continue
        aliases.add(piece)
        aliases.update(KEYWORD_SYNONYMS.get(piece, set()))
    compact = lowered.replace(" ", "")
    if compact:
        aliases.add(compact)
    return {alias for alias in aliases if alias}


def _format_metric(metric: Dict[str, Any]) -> str:
    dataset_name = str(metric.get("dataset_name", "Dataset"))
    column_name = str(metric.get("column_name", "Metric"))
    total = metric.get("total")
    average = metric.get("average")
    minimum = metric.get("minimum")
    maximum = metric.get("maximum")
    pieces: List[str] = []
    if isinstance(total, (int, float)):
        pieces.append(f"total {total:,.2f}")
    if isinstance(average, (int, float)):
        pieces.append(f"avg {average:,.2f}")
    if isinstance(minimum, (int, float)) and isinstance(maximum, (int, float)):
        pieces.append(f"range {minimum:,.2f} to {maximum:,.2f}")
    summary = ", ".join(pieces) if pieces else "no numeric summary available"
    highlight = f"{column_name} in {dataset_name}: {summary}"
    top_values = metric.get("top_values")
    if isinstance(top_values, list) and top_values:
        top = top_values[0]
        if isinstance(top, dict):
            label = top.get("label")
            value = top.get("value")
            if isinstance(label, str) and isinstance(value, (int, float)):
                highlight += f"; top contributor {label} ({value:,.2f})"
    return highlight


def _format_dataset_summary(display_name: str, summary: Dict[str, Any]) -> str:
    row_count = summary.get("row_count")
    column_count = summary.get("column_count")
    numeric_count = summary.get("numeric_column_count")
    pieces: List[str] = []
    if isinstance(row_count, int):
        pieces.append(f"{row_count:,} rows")
    if isinstance(column_count, int):
        label = f"{column_count} columns"
        if isinstance(numeric_count, int):
            label += f" ({numeric_count} numeric)"
        pieces.append(label)
    detail = ", ".join(pieces) if pieces else "structure unavailable"
    return f"{display_name}: {detail}"


def _fallback_highlights(report: Dict[str, Any]) -> List[str]:
    highlights: List[str] = []
    dataset_summaries = report.get("data_summaries", []) or []
    for summary in dataset_summaries[:3]:
        if not isinstance(summary, dict):
            continue
        dataset_info = summary.get("dataset", {}) or {}
        display_name = str(dataset_info.get("display_name") or dataset_info.get("name") or "Dataset")
        highlights.append(_format_dataset_summary(display_name, summary))
        top_metrics = summary.get("top_metrics", []) or []
        if top_metrics:
            metric = top_metrics[0]
            if isinstance(metric, dict):
                highlights.append(_format_metric(metric))
    insights = report.get("insights", []) or []
    sorted_insights = sorted(
        (ins for ins in insights if isinstance(ins, dict)),
        key=lambda item: item.get("priority", 0),
        reverse=True,
    )
    for insight in sorted_insights[:2]:
        title = str(insight.get("title", "Insight"))
        description = str(insight.get("description", ""))
        highlights.append(f"{title}: {description}")
    return highlights[:8]


if __name__ == "__main__":
    sys.exit(main())
