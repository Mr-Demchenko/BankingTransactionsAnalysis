from __future__ import annotations

import pandas as pd
import pytest

from src.utils import date_range, filter_by_period, read_transactions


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
