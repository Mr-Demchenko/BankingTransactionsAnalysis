"""Пример запуска приложения из командной строки."""

from __future__ import annotations

import argparse
import logging

from src.views import events_page, main_page


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def run() -> None:
    parser = argparse.ArgumentParser(description="Анализ банковских транзакций")
    parser.add_argument("date", help="Дата в формате YYYY-MM-DD или YYYY-MM-DD HH:MM:SS")
    parser.add_argument("--page", choices=("main", "events"), default="main")
    parser.add_argument("--period", choices=("W", "M", "Y", "ALL"), default="M")
    args = parser.parse_args()
    configure_logging()
    page = main_page(args.date) if args.page == "main" else events_page(args.date, args.period)
    print(page)


if __name__ == "__main__":
    run()
