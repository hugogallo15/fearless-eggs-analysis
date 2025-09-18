from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analysis import data_loader, insight_engine, serialization
from .analysis.models import TabularDataset
from .presentation.deck_builder import DeckBuilder


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a PowerPoint deck summarising key insights from spreadsheet data.",
    )
    parser.add_argument(
        "--data-dir",
        default="data",
        type=Path,
        help="Directory containing spreadsheets, CSV, Word or PDF files.",
    )
    parser.add_argument(
        "--output",
        default=Path("output.pptx"),
        type=Path,
        help="Where to write the generated PowerPoint deck.",
    )
    parser.add_argument(
        "--title",
        default="Data Insights Overview",
        help="Deck title to display on the cover slide.",
    )
    parser.add_argument(
        "--template",
        type=Path,
        help="Optional PowerPoint template (.potx or .pptx) to control styling.",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        help="Optional path to write the structured analysis summary as JSON.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data_dir: Path = args.data_dir
    if not data_dir.exists() or not data_dir.is_dir():
        raise SystemExit(f"Data directory {data_dir} does not exist or is not a directory")

    datasets = _load_datasets(data_dir)
    if not datasets:
        raise SystemExit("No supported data files found. Add spreadsheets or CSV files to the data directory.")

    report = insight_engine.build_analysis_report(datasets, title=args.title)
    builder = DeckBuilder(template_path=args.template)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    builder.build(report, args.output)

    if args.json_output:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        summary = serialization.report_to_dict(report)
        args.json_output.write_text(json.dumps(summary, indent=2))

    return 0


def _load_datasets(data_dir: Path) -> list[TabularDataset]:
    try:
        return data_loader.load_tabular_datasets(data_dir)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":  # pragma: no cover - script entry point
    sys.exit(main())
