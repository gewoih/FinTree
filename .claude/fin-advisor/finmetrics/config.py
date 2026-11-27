"""Конфиг советника. Личные значения живут в .claude/finance/config.json (gitignored)
или в переменной окружения FIN_CONFIG_JSON (облачные задачи)."""

import json
import os
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class FiParams:
    target_capital: float
    salary_growth: float
    # Реальные траты в месяц. Заданы — взнос = зарплата − траты (прибавки идут в накопления);
    # не заданы — взнос растёт вместе с зарплатой, то есть траты растут тоже.
    monthly_expenses: float | None = None
    real_return: float | None = None  # разбор портфеля берёт доходность из долей политики
    start_capital: float | None = None  # расчётом не используется: капитал берётся из снимка портфеля


@dataclass(frozen=True)
class Config:
    save_rate: float
    start_date: date
    tz_offset_hours: int
    paydays: list[int]
    salary_category: str
    expected_salary: list[tuple[str, float]]
    fi: FiParams | None = None  # модель независимости: нужна только разбору портфеля, сводкам по тратам — нет


def load_config(path: str | None) -> Config:
    if path:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    else:
        env = os.environ.get("FIN_CONFIG_JSON")
        if not env:
            raise SystemExit("Нет конфига: передайте --config PATH или задайте FIN_CONFIG_JSON")
        raw = json.loads(env)
    return _from_dict(raw)


def _from_dict(raw: dict) -> Config:
    fi = raw.get("fi")
    return Config(
        save_rate=float(raw["save_rate"]),
        start_date=date.fromisoformat(raw["start_date"]),
        tz_offset_hours=int(raw.get("tz_offset_hours", 5)),
        paydays=[int(d) for d in raw.get("paydays", [])],
        salary_category=raw["salary_category"],
        expected_salary=sorted((e["from"], float(e["monthly"])) for e in raw.get("expected_salary", [])),
        fi=FiParams(
            target_capital=float(fi["target_capital"]),
            salary_growth=float(fi["salary_growth"]),
            monthly_expenses=_optional_float(fi.get("monthly_expenses")),
            real_return=_optional_float(fi.get("real_return")),
            start_capital=_optional_float(fi.get("start_capital")),
        ) if fi else None,
    )


def _optional_float(value) -> float | None:
    return None if value is None else float(value)
