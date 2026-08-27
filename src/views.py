"""JSON-представления страниц «Главная» и «События»."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import pandas as pd

from src.utils import (
    filter_by_period,
    get_currency_rates,
    get_stock_prices,
    load_user_settings,
    parse_date,
    read_transactions,
    to_json,
)

logger = logging.getLogger(__name__)


def greeting(date_time: str | datetime | pd.Timestamp) -> str:
    """Вернуть приветствие по часу входящей даты."""
    hour = parse_date(date_time).hour
    if 6 <= hour < 12:
        return "Доброе утро"
    if 12 <= hour < 18:
        return "Добрый день"
    if 18 <= hour < 23:
        return "Добрый вечер"
    return "Доброй ночи"


def _completed(data: pd.DataFrame) -> pd.DataFrame:
    if "Статус" not in data:
        return data.copy()
    return data.loc[data["Статус"].astype(str).str.upper().eq("OK")].copy()


def card_summary(data: pd.DataFrame) -> list[dict[str, Any]]:
    """Посчитать расходы и условный кешбэк отдельно по каждой карте."""
    frame = _completed(data)
    frame = frame.loc[frame["Сумма платежа"] < 0].copy()
    frame["spent"] = frame["Сумма платежа"].abs()
    grouped = frame.groupby("Номер карты", dropna=True)["spent"].sum()
    return [
        {
            "last_digits": str(card)[-4:],
            "total_spent": round(float(total), 2),
            "cashback": round(float(total) / 100, 2),
        }
        for card, total in grouped.items()
    ]


def top_transactions(data: pd.DataFrame, count: int = 5) -> list[dict[str, Any]]:
    """Вернуть крупнейшие операции по модулю суммы платежа."""
    frame = _completed(data)
    frame = frame.assign(_amount=frame["Сумма платежа"].abs()).nlargest(count, "_amount")
    return [
        {
            "date": pd.Timestamp(row["Дата операции"]).strftime("%d.%m.%Y"),
            "amount": round(float(row["_amount"]), 2),
            "category": str(row["Категория"]),
            "description": str(row["Описание"]),
        }
        for _, row in frame.iterrows()
    ]


def main_page(
    date_time: str,
    data: pd.DataFrame | None = None,
    settings: dict[str, list[str]] | None = None,
) -> str:
    """Сформировать JSON страницы «Главная» за месяц по входящую дату."""
    source = read_transactions() if data is None else data
    selected = filter_by_period(source, date_time, "M")
    user_settings = load_user_settings() if settings is None else settings
    payload = {
        "greeting": greeting(date_time),
        "cards": card_summary(selected),
        "top_transactions": top_transactions(selected),
        "currency_rates": get_currency_rates(user_settings.get("user_currencies", [])),
        "stock_prices": get_stock_prices(user_settings.get("user_stocks", [])),
    }
    logger.info("Сформирована главная страница за %s", date_time)
    return to_json(payload)


def _category_rows(series: pd.Series) -> list[dict[str, Any]]:
    return [
        {"category": str(category), "amount": int(round(float(amount)))}
        for category, amount in series.sort_values(ascending=False).items()
    ]


def events_page(
    date: str,
    period: str = "M",
    data: pd.DataFrame | None = None,
    settings: dict[str, list[str]] | None = None,
) -> str:
    """Сформировать JSON страницы «События» для W/M/Y/ALL."""
    source = read_transactions() if data is None else data
    selected = _completed(filter_by_period(source, date, period))
    amounts = pd.to_numeric(selected["Сумма платежа"], errors="coerce").fillna(0.0)
    expense = selected.loc[amounts < 0].copy()
    expense["amount"] = expense["Сумма платежа"].abs()
    income = selected.loc[amounts > 0].copy()
    income["amount"] = income["Сумма платежа"]

    special_names = {"Наличные", "Переводы"}
    transfers = (
        expense.loc[expense["Категория"].isin(special_names)].groupby("Категория")["amount"].sum()
    )
    main_expenses = (
        expense.loc[~expense["Категория"].isin(special_names)].groupby("Категория")["amount"].sum()
    )
    sorted_expenses = main_expenses.sort_values(ascending=False)
    top = sorted_expenses.head(7)
    other = sorted_expenses.iloc[7:].sum()
    expense_rows = _category_rows(top)
    if other > 0:
        expense_rows.append({"category": "Остальное", "amount": int(round(float(other)))})

    user_settings = load_user_settings() if settings is None else settings
    payload = {
        "expenses": {
            "total_amount": int(round(float(expense["amount"].sum()))),
            "main": expense_rows,
            "transfers_and_cash": _category_rows(transfers),
        },
        "income": {
            "total_amount": int(round(float(income["amount"].sum()))),
            "main": _category_rows(income.groupby("Категория")["amount"].sum()),
        },
        "currency_rates": get_currency_rates(user_settings.get("user_currencies", [])),
        "stock_prices": get_stock_prices(user_settings.get("user_stocks", [])),
    }
    logger.info("Сформирована страница событий: %s, %s", date, period)
    return to_json(payload)


# Удобные имена, совпадающие с названиями страниц.
main = main_page
events = events_page
