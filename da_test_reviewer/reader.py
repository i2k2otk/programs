import warnings
from pathlib import Path

import pandas as pd

from .models import TestItem

COLUMN_MAP = {
    "test_id": ["テストid", "テストno", "no", "id", "number", "番号"],
    "feature": ["機能", "大項目", "feature", "category", "module", "カテゴリ"],
    "sub_feature": ["サブ機能", "中項目", "sub-feature", "subcategory", "sub_feature"],
    "test_name": ["テスト名", "テスト項目", "小項目", "test name", "title", "item", "項目名"],
    "preconditions": ["前提条件", "preconditions", "setup", "事前条件"],
    "procedure": ["手順", "テスト手順", "steps", "procedure", "操作手順"],
    "expected_result": ["期待結果", "期待値", "expected", "expected result", "結果"],
    "priority": ["優先度", "priority", "重要度"],
}


def _normalize_columns(columns: list[str]) -> dict[str, str]:
    """Map DataFrame column names to canonical field names."""
    mapping = {}
    for col in columns:
        col_lower = col.lower().strip()
        for canonical, variants in COLUMN_MAP.items():
            if canonical in mapping:
                continue
            for v in variants:
                if v in col_lower or col_lower in v:
                    mapping[canonical] = col
                    break
    return mapping


def _cell(row: dict, col: str | None) -> str:
    if col is None or col not in row:
        return ""
    val = row[col]
    if pd.isna(val):
        return ""
    return str(val).strip()


def load_test_items(
    path: str,
    sheet: str | int = 0,
    encoding: str = "utf-8",
) -> list[TestItem]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"ファイルが見つかりません: {path}")

    ext = p.suffix.lower()
    if ext in (".xlsx", ".xls"):
        df = pd.read_excel(path, sheet_name=sheet, dtype=str)
    elif ext == ".csv":
        df = pd.read_csv(path, dtype=str, encoding=encoding)
    else:
        raise ValueError(f"未対応のファイル形式です: {ext}  (.xlsx / .csv のみ対応)")

    df = df.fillna("")
    col_map = _normalize_columns(list(df.columns))

    unmapped = [c for c in COLUMN_MAP if c not in col_map]
    if unmapped:
        warnings.warn(
            f"以下のカラムが見つかりませんでした（空文字として扱います）: {', '.join(unmapped)}"
        )

    items = []
    for idx, row in df.iterrows():
        row_dict = row.to_dict()
        item = TestItem(
            row_index=int(idx) + 2,  # Excel行番号（ヘッダー=1行目）
            test_id=_cell(row_dict, col_map.get("test_id")),
            feature=_cell(row_dict, col_map.get("feature")),
            sub_feature=_cell(row_dict, col_map.get("sub_feature")),
            test_name=_cell(row_dict, col_map.get("test_name")),
            preconditions=_cell(row_dict, col_map.get("preconditions")),
            procedure=_cell(row_dict, col_map.get("procedure")),
            expected_result=_cell(row_dict, col_map.get("expected_result")),
            priority=_cell(row_dict, col_map.get("priority")),
            raw_row={k: v for k, v in row_dict.items() if k not in col_map.values()},
        )
        items.append(item)

    return items
