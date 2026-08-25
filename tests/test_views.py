from __future__ import annotations

import json
from unittest.mock import patch

import pandas as pd

from src.views import card_summary, events_page, greeting, main_page, top_transactions


def test_greeting_boundaries() -> None:
    assert greeting("2021-01-01 06:00:00") == "Доброе утро"
    assert greeting("2021-01-01 12:00:00") == "Добрый день"
    assert greeting("2021-01-01 18:00:00") == "Добрый вечер"
    assert greeting("2021-01-01 23:00:00") == "Доброй ночи"


def test_cards_and_top_transactions(transactions: pd.DataFrame) -> None:
    cards = card_summary(transactions)
    assert cards[0] == {"last_digits": "1234", "total_spent": 2312.0, "cashback": 23.12}
    top = top_transactions(transactions)
    assert top[0]["amount"] == 3000.0
    assert set(top[0]) == {"date", "amount", "category", "description"}


@patch("src.views.get_stock_prices", return_value=[{"stock": "AAPL", "price": 10.0}])
@patch("src.views.get_currency_rates", return_value=[{"currency": "USD", "rate": 90.0}])
def test_main_page(mock_rates, mock_stocks, transactions: pd.DataFrame) -> None:
    result = json.loads(
        main_page(
            "2021-12-31 13:00:00",
            transactions,
            {"user_currencies": ["USD"], "user_stocks": ["AAPL"]},
        )
    )
    assert result["greeting"] == "Добрый день"
    assert len(result["top_transactions"]) == 3
    assert result["currency_rates"][0]["rate"] > 0


@patch("src.views.get_stock_prices", return_value=[])
@patch("src.views.get_currency_rates", return_value=[])
def test_events_page(mock_rates, mock_stocks, transactions: pd.DataFrame) -> None:
    result = json.loads(events_page("2021-12-31", "M", transactions, {}))
    assert set(result) == {"expenses", "income", "currency_rates", "stock_prices"}
    assert result["expenses"]["total_amount"] == 2212
    assert result["expenses"]["transfers_and_cash"][0]["category"] == "Переводы"
    assert result["income"]["total_amount"] == 3000
