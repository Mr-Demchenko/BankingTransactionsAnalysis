"""Отчёты по расходам и декоратор сохранения результата."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any, Callable, TypeVar, overload

import pandas as pd

from src.utils import ROOT_DIR, parse_date, parse_date_series, to_json

logger = logging.getLogger(__name__)
REPORTS_DIR = ROOT_DIR / "reports"
F = TypeVar("F", bound=Callable[..., Any])


def _write_result(result: Any, filename: str) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / filename
    if isinstance(result, str):
        content = result
    else:
        content = json.dumps(result, ensure_ascii=False, indent=2, default=str)
    path.write_text(content, encoding="utf-8")
    logger.info("Отчёт сохранён в %s", path)


@overload
def save_report(function: F) -> F: ...


@overload
def save_report(function: str | None = None) -> Callable[[F], F]: ...


def save_report(function: F | str | None = None):
    """Сохранить результат отчёта; поддерживает @save_report и @save_report('name.json')."""

    def decorator(func: F, filename: str | None = None) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            result = func(*args, **kwargs)
            _write_result(result, filename or f"{func.__name__}_report.json")
            return result

        return wrapper  # type: ignore[return-value]

    if callable(function):
        return decorator(function)
    return lambda func: decorator(func, function)


def _three_month_expenses(data: pd.DataFrame, date: str | datetime | None) -> pd.DataFrame:
    end = parse_date(date or datetime.now())
    start = end - pd.DateOffset(months=3)
    frame = data.copy()
    dates = parse_date_series(frame["Дата операции"])
    amounts = pd.to_numeric(frame["Сумма платежа"], errors="coerce").fillna(0.0)
    end_of_day = end.normalize() + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    selected = frame.loc[dates.between(start, end_of_day) & (amounts < 0)].copy()
    selected["date"] = dates.loc[selected.index]
    selected["expense"] = amounts.loc[selected.index].abs()
    return selected


@save_report
def spending_by_category(
    data: pd.DataFrame, category: str, date: str | datetime | None = None
) -> str:
    """Вернуть сумму трат заданной категории за последние три месяца."""
    selected = _three_month_expenses(data, date)
    amount = selected.loc[selected["Категория"] == category, "expense"].sum()
    return to_json({"category": category, "amount": round(float(amount), 2)})


@save_report("spending_by_weekday.json")
def spending_by_weekday(data: pd.DataFrame, date: str | datetime | None = None) -> str:
    """Вернуть средние траты по каждому дню недели за три месяца."""
    selected = _three_month_expenses(data, date)
    names = {
        0: "Понедельник",
        1: "Вторник",
        2: "Среда",
        3: "Четверг",
        4: "Пятница",
        5: "Суббота",
        6: "Воскресенье",
    }
    grouped = selected.groupby(selected["date"].dt.weekday)["expense"].mean()
    result = {names[index]: round(float(grouped.get(index, 0)), 2) for index in range(7)}
    return to_json(result)


@save_report("spending_by_workday.json")
def spending_by_workday(data: pd.DataFrame, date: str | datetime | None = None) -> str:
    """Сравнить средний размер операции в рабочие и выходные дни."""
    selected = _three_month_expenses(data, date)
    is_workday = selected["date"].dt.weekday < 5
    workday_mean = selected.loc[is_workday, "expense"].mean()
    weekend_mean = selected.loc[~is_workday, "expense"].mean()
    result = {
        "Рабочий день": round(float(0 if pd.isna(workday_mean) else workday_mean), 2),
        "Выходной день": round(float(0 if pd.isna(weekend_mean) else weekend_mean), 2),
    }
    return to_json(result)


# Вариант названия, часто используемый в формулировке задания.
spending_by_workday_weekend = spending_by_workday
