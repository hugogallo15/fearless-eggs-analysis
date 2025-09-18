from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

import pandas as pd

from .models import TabularDataset

SUPPORTED_EXCEL_SUFFIXES = {".xlsx", ".xlsm", ".xls"}
SUPPORTED_CSV_SUFFIXES = {".csv"}
SUPPORTED_SUFFIXES = SUPPORTED_EXCEL_SUFFIXES | SUPPORTED_CSV_SUFFIXES


def discover_data_files(data_dir: Path) -> Iterable[Path]:
    """Yield every supported data file under the provided directory."""

    if not data_dir.exists():
        return []
    for path in sorted(data_dir.iterdir()):
        if path.suffix.lower() in SUPPORTED_SUFFIXES:
            yield path


def load_tabular_datasets(data_dir: Path) -> List[TabularDataset]:
    """Load spreadsheets and CSV files into memory ready for analysis."""

    datasets: List[TabularDataset] = []
    for path in discover_data_files(data_dir):
        suffix = path.suffix.lower()
        if suffix in SUPPORTED_EXCEL_SUFFIXES:
            datasets.extend(_load_excel(path))
        elif suffix in SUPPORTED_CSV_SUFFIXES:
            datasets.append(_load_csv(path))
    return datasets


def _load_excel(path: Path) -> List[TabularDataset]:
    datasets: List[TabularDataset] = []
    try:
        workbook = pd.ExcelFile(path)
    except Exception as exc:  # pragma: no cover - defensive logging path
        raise RuntimeError(f"Failed to open Excel file {path.name}: {exc}") from exc

    for sheet_name in workbook.sheet_names:
        frame = workbook.parse(sheet_name)
        if frame.empty:
            continue
        datasets.append(
            TabularDataset(
                name=path.stem,
                source_path=path,
                frame=frame,
                sheet_name=sheet_name,
            )
        )
    return datasets


def _load_csv(path: Path) -> TabularDataset:
    frame = pd.read_csv(path)
    if frame.empty:
        raise RuntimeError(f"CSV file {path.name} contains no data")
    return TabularDataset(name=path.stem, source_path=path, frame=frame)
