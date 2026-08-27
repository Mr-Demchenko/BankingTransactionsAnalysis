from __future__ import annotations

from unittest.mock import patch

from src.main import run


@patch("src.main.configure_logging")
@patch("src.main.main_page", return_value='{"page": "main"}')
def test_run_main_page(mock_main_page, mock_logging, monkeypatch, capsys) -> None:
    monkeypatch.setattr("sys.argv", ["main.py", "2021-12-31"])

    run()

    assert capsys.readouterr().out == '{"page": "main"}\n'
    mock_main_page.assert_called_once_with("2021-12-31")
    mock_logging.assert_called_once()


@patch("src.main.configure_logging")
@patch("src.main.events_page", return_value='{"page": "events"}')
def test_run_events_page(mock_events_page, mock_logging, monkeypatch, capsys) -> None:
    monkeypatch.setattr("sys.argv", ["main.py", "2021-12-31", "--page", "events", "--period", "Y"])

    run()

    assert capsys.readouterr().out == '{"page": "events"}\n'
    mock_events_page.assert_called_once_with("2021-12-31", "Y")
    mock_logging.assert_called_once()
