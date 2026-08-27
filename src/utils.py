"""Чтение данных, фильтрация дат и получение рыночных котировок."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

import pandas as pd
import requests

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATA_PATH = ROOT_DIR / "data" / "operations.xlsx"
DEFAULT_SETTINGS_PATH = ROOT_DIR / "user_settings.json"
MARKET_CACHE_PATH = ROOT_DIR / "data" / "market_cache.json"

logger = logging.getLogger(__name__)


def parse_date_series(values: pd.Series) -> pd.Series:
    """Разобрать смешанные ISO- и российские форматы дат."""
    text = values.astype(str)
    year_first = text.str.match(r"^\d{4}[-/.]")
    result = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    result.loc[year_first] = pd.to_datetime(
        values.loc[year_first], errors="coerce", format="mixed", dayfirst=False
    )
    result.loc[~year_first] = pd.to_datetime(
        values.loc[~year_first], errors="coerce", format="mixed", dayfirst=True
    )
    return result


def read_transactions(path: str | Path = DEFAULT_DATA_PATH) -> pd.DataFrame:
    """Прочитать Excel и привести даты и числовые поля к рабочим типам."""
    frame = pd.read_excel(path)
    required = {
        "Дата операции",
        "Дата платежа",
        "Номер карты",
        "Статус",
        "Сумма операции",
        "Сумма платежа",
        "Категория",
        "Описание",
    }
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"В файле отсутствуют обязательные колонки: {sorted(missing)}")
    frame = frame.copy()
    frame["Дата операции"] = parse_date_series(frame["Дата операции"])
    frame["Дата платежа"] = parse_date_series(frame["Дата платежа"])
    for column in ("Сумма операции", "Сумма платежа", "Кэшбэк"):
        if column in frame:
            frame[column] = pd.to_numeric(frame[column], errors="coerce").fillna(0.0)
    return frame


def load_user_settings(path: str | Path = DEFAULT_SETTINGS_PATH) -> dict[str, list[str]]:
    """Загрузить перечень валют и акций пользователя."""
    with Path(path).open(encoding="utf-8") as file:
        settings = json.load(file)
    return {
        "user_currencies": list(settings.get("user_currencies", [])),
        "user_stocks": list(settings.get("user_stocks", [])),
    }


def parse_date(value: str | datetime | pd.Timestamp) -> pd.Timestamp:
    """Преобразовать поддерживаемую дату в Timestamp."""
    result = pd.to_datetime(value, errors="raise", dayfirst=False)
    return pd.Timestamp(result)


def date_range(
    date: str | datetime | pd.Timestamp, period: str = "M"
) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Вернуть начало и конец диапазона W/M/Y/ALL."""
    end = parse_date(date)
    period = period.upper()
    if period == "W":
        start = end.normalize() - pd.DateOffset(days=end.weekday())
    elif period == "M":
        start = end.replace(day=1).normalize()
    elif period == "Y":
        start = end.replace(month=1, day=1).normalize()
    elif period == "ALL":
        start = pd.Timestamp.min + pd.Timedelta(days=1)
    else:
        raise ValueError("Диапазон должен быть одним из: W, M, Y, ALL")
    return start, end


def filter_by_period(
    data: pd.DataFrame, date: str | datetime | pd.Timestamp, period: str = "M"
) -> pd.DataFrame:
    """Отфильтровать операции включительно по заданному диапазону."""
    start, end = date_range(date, period)
    dates = parse_date_series(data["Дата операции"])
    end_of_day = end.normalize() + pd.DateOffset(days=1) - pd.DateOffset(microseconds=1)
    return data.loc[dates.between(start, end_of_day)].copy()


def _market_cache() -> dict[str, dict[str, float]]:
    try:
        with MARKET_CACHE_PATH.open(encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return {"currency_rates": {}, "stock_prices": {}}


def get_currency_rates(currencies: Iterable[str]) -> list[dict[str, Any]]:
    """Получить стоимость валют в рублях; при ошибке использовать локальный кэш."""
    symbols = [str(item).upper() for item in currencies]
    if not symbols:
        return []
    cache = _market_cache().get("currency_rates", {})
    result: list[dict[str, Any]] = []
    timeout = float(os.getenv("REQUEST_TIMEOUT", "8"))
    url = os.getenv("CURRENCY_API_URL", "https://api.frankfurter.app/latest")
    try:
        response = requests.get(
            url, params={"from": "RUB", "to": ",".join(symbols)}, timeout=timeout
        )
        response.raise_for_status()
        rates = response.json().get("rates", {})
    except (requests.RequestException, ValueError, TypeError) as error:
        logger.warning("Не удалось получить курсы валют: %s", error)
        rates = {}
    for currency in symbols:
        foreign_per_ruble = float(rates.get(currency, 0) or 0)
        rate = 1 / foreign_per_ruble if foreign_per_ruble > 0 else float(cache.get(currency, 1.0))
        result.append({"currency": currency, "rate": round(max(rate, 0.01), 2)})
    return result


def get_stock_prices(stocks: Iterable[str]) -> list[dict[str, Any]]:
    """Получить цены акций; недоступные значения заменить локальным кэшем."""
    cache = _market_cache().get("stock_prices", {})
    timeout = float(os.getenv("REQUEST_TIMEOUT", "8"))
    template = os.getenv(
        "STOCK_API_URL", "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    )
    result: list[dict[str, Any]] = []
    for value in stocks:
        symbol = str(value).upper()
        price = 0.0
        try:
            response = requests.get(template.format(symbol=symbol), timeout=timeout)
            response.raise_for_status()
            chart = response.json()["chart"]["result"][0]
            price = float(chart["meta"]["regularMarketPrice"])
        except (requests.RequestException, ValueError, TypeError, KeyError, IndexError) as error:
            logger.warning("Не удалось получить цену %s: %s", symbol, error)
            price = float(cache.get(symbol, 1.0))
        result.append({"stock": symbol, "price": round(max(price, 0.01), 2)})
    return result


def to_json(payload: Any) -> str:
    """Сериализовать данные в читаемый JSON."""
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)
