from __future__ import annotations

import math
import re
from typing import Any


def inr(value: Any, decimals: int = 0, signed: bool = False) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(number):
        return "—"
    prefix = "−" if number < 0 else ("+" if signed and number > 0 else "")
    return f"{prefix}₹{abs(number):,.{decimals}f}"


def number(value: Any, decimals: int = 0) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(number):
        return "—"
    return f"{number:,.{decimals}f}"


def percent(value: Any, decimals: int = 1, fraction: bool = False) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(number):
        return "—"
    return f"{number * 100 if fraction else number:,.{decimals}f}%"


def metric_value(answer_rows, question_number: int) -> str:
    row = answer_rows.loc[answer_rows["question_number"].astype(str) == str(question_number)]
    return "" if row.empty else str(row.iloc[0]["answer"])


def parse_labeled_number(text: str, label: str, pattern: str = r"(?:INR\s*)?([+-]?[\d,]+(?:\.\d+)?)") -> float | None:
    match = re.search(rf"{re.escape(label)}\s*:\s*{pattern}", str(text), flags=re.IGNORECASE)
    if not match:
        return None
    return float(match.group(1).replace(",", ""))


def safe_ratio(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator else None

