from __future__ import annotations

import json

import pandas as pd

import src.reports as reports


def test_spending_by_category(transactions: pd.DataFrame, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(reports, "REPORTS_DIR", tmp_path)
    result = json.loads(reports.spending_by_category(transactions, "Супермаркеты", "2021-12-31"))
    assert result == {"category": "Супермаркеты", "amount": 1712.0}
    assert (tmp_path / "spending_by_category_report.json").exists()


def test_weekday_report(transactions: pd.DataFrame, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(reports, "REPORTS_DIR", tmp_path)
    result = json.loads(reports.spending_by_weekday(transactions, "2021-12-31"))
    assert set(result) == {
        "Понедельник",
        "Вторник",
        "Среда",
        "Четверг",
        "Пятница",
        "Суббота",
        "Воскресенье",
    }


def test_workday_report(transactions: pd.DataFrame, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(reports, "REPORTS_DIR", tmp_path)
    result = json.loads(reports.spending_by_workday(transactions, "2021-12-31"))
    assert result["Рабочий день"] > 0
    assert result["Выходной день"] == 0
