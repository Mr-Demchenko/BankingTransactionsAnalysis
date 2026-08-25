"""Сервисы поиска, кешбэка и «Инвесткопилки»."""

from __future__ import annotations

import json
import logging
import math
import re
from functools import reduce
from typing import Any, Iterable

import pandas as pd

from src.utils import parse_date_series, to_json

logger = logging.getLogger(__name__)


def _records(data: pd.DataFrame | Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    if isinstance(data, pd.DataFrame):
        return json.loads(data.to_json(orient="records", force_ascii=False, date_format="iso"))
    return list(data)


def cashback_categories(data: pd.DataFrame, year: int, month: int) -> str:
    """Рассчитать потенциальный кешбэк 1% по категориям заданного месяца."""
    frame = data.copy()
    dates = parse_date_series(frame["Дата операции"])
    amounts = pd.to_numeric(frame["Сумма платежа"], errors="coerce").fillna(0.0)
    filtered = frame.loc[(dates.dt.year == year) & (dates.dt.month == month) & (amounts < 0)].copy()
    filtered["cashback"] = amounts.loc[filtered.index].abs() / 100
    grouped = filtered.groupby("Категория")["cashback"].sum().sort_values(ascending=False)
    result = {str(category): round(float(value), 2) for category, value in grouped.items()}
    logger.info("Рассчитан кешбэк за %04d-%02d", year, month)
    return to_json(result)


def investment_bank(month: str, transactions: list[dict[str, Any]], limit: int) -> float:
    """Рассчитать сумму округления расходов до шага 10, 50 или 100 рублей."""
    if limit not in {10, 50, 100}:
        raise ValueError("Порог округления должен быть 10, 50 или 100")

    def saving(transaction: dict[str, Any]) -> float:
        date = pd.to_datetime(transaction.get("Дата операции"), errors="coerce")
        amount = float(transaction.get("Сумма операции", 0) or 0)
        if pd.isna(date) or date.strftime("%Y-%m") != month or amount >= 0:
            return 0.0
        spent = abs(amount)
        return math.ceil(spent / limit) * limit - spent

    total = reduce(lambda left, right: left + right, map(saving, transactions), 0.0)
    return round(total, 2)


def simple_search(data: pd.DataFrame | Iterable[dict[str, Any]], query: str) -> str:
    """Найти подстроку в описании или категории без учёта регистра."""
    needle = query.casefold()
    result = list(
        filter(
            lambda item: needle in str(item.get("Описание", "")).casefold()
            or needle in str(item.get("Категория", "")).casefold(),
            _records(data),
        )
    )
    logger.info("Простой поиск: найдено %d операций", len(result))
    return to_json(result)


PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+7|8)[\s(-]*\d{3}[)\s-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}(?!\d)"
)


def phone_number_search(data: pd.DataFrame | Iterable[dict[str, Any]]) -> str:
    """Найти операции, в описании которых указан российский мобильный номер."""
    result = list(
        filter(
            lambda item: bool(PHONE_PATTERN.search(str(item.get("Описание", "")))),
            _records(data),
        )
    )
    logger.info("Поиск телефонов: найдено %d операций", len(result))
    return to_json(result)


PERSON_PATTERN = re.compile(r"\b[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.\s*$")


def person_transfer_search(data: pd.DataFrame | Iterable[dict[str, Any]]) -> str:
    """Найти переводы физлицам по категории и шаблону имени."""
    result = list(
        filter(
            lambda item: str(item.get("Категория", "")).casefold() == "переводы"
            and bool(PERSON_PATTERN.search(str(item.get("Описание", "")).strip())),
            _records(data),
        )
    )
    logger.info("Поиск переводов физлицам: найдено %d операций", len(result))
    return to_json(result)


# Алиасы с краткими именами для внешнего использования.
search = simple_search
phone_search = phone_number_search
person_search = person_transfer_search
