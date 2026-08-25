from __future__ import annotations

import json

import pandas as pd
import pytest

from src.services import (
    cashback_categories,
    investment_bank,
    person_transfer_search,
    phone_number_search,
    simple_search,
)


def test_cashback_categories(transactions: pd.DataFrame) -> None:
    result = json.loads(cashback_categories(transactions, 2021, 12))
    assert result["Супермаркеты"] == 17.12
    assert result["Переводы"] == 5.0


def test_investment_bank() -> None:
    data = [
        {"Дата операции": "2021-12-01", "Сумма операции": -1712},
        {"Дата операции": "2021-12-02", "Сумма операции": -100},
        {"Дата операции": "2021-11-01", "Сумма операции": -1712},
    ]
    assert investment_bank("2021-12", data, 50) == 38.0
    with pytest.raises(ValueError):
        investment_bank("2021-12", data, 15)


def test_case_insensitive_search(transactions: pd.DataFrame) -> None:
    result = json.loads(simple_search(transactions, "СУПЕР"))
    assert len(result) == 1


def test_phone_search_supports_formats(transactions: pd.DataFrame) -> None:
    result = json.loads(phone_number_search(transactions))
    assert len(result) == 2


def test_person_transfer_search(transactions: pd.DataFrame) -> None:
    result = json.loads(person_transfer_search(transactions))
    assert len(result) == 1
    assert result[0]["Описание"] == "Валерий А."
