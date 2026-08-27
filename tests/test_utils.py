from __future__ import annotations

import json

import pandas as pd
import pytest
import requests

import src.utils as utils
from src.utils import (
    date_range,
    filter_by_period,
    get_currency_rates,
    get_stock_prices,
    load_user_settings,
    read_transactions,
)


def test_date_ranges() -> None:
    assert date_range("2021-12-15", "M")[0] == pd.Timestamp("2021-12-01")
    assert date_range("2021-12-15", "Y")[0] == pd.Timestamp("2021-01-01")
    assert date_range("2021-12-15", "W")[0] == pd.Timestamp("2021-12-13")
    with pytest.raises(ValueError):
        date_range("2021-12-15", "Q")


def test_filter_by_month(transactions: pd.DataFrame) -> None:
    result = filter_by_period(transactions, "2021-12-31 23:59:59")
    assert len(result) == 3


def test_read_transactions_rejects_incomplete_file(tmp_path) -> None:
    path = tmp_path / "bad.xlsx"
    pd.DataFrame({"Дата операции": ["2021-01-01"]}).to_excel(path, index=False)
    with pytest.raises(ValueError):
        read_transactions(path)


def test_load_user_settings_uses_supported_keys(tmp_path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"user_currencies": ["USD"], "user_stocks": ["AAPL"]}),
        encoding="utf-8",
    )

    assert load_user_settings(path) == {
        "user_currencies": ["USD"],
        "user_stocks": ["AAPL"],
    }


def test_market_data_uses_cache_when_request_fails(tmp_path, monkeypatch) -> None:
    cache_path = tmp_path / "market_cache.json"
    cache_path.write_text(
        json.dumps({"currency_rates": {"USD": 90.0}, "stock_prices": {"AAPL": 200.0}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(utils, "MARKET_CACHE_PATH", cache_path)

    def raise_request_error(*args, **kwargs):
        raise requests.RequestException("network unavailable")

    monkeypatch.setattr(utils.requests, "get", raise_request_error)

    assert get_currency_rates(["usd"]) == [{"currency": "USD", "rate": 90.0}]
    assert get_stock_prices(["aapl"]) == [{"stock": "AAPL", "price": 200.0}]
