"""Сборка JSON-отчётов: недельного (fin-weekly / fin-payday / fin-monthly-review) и месячного (fin-monthly)."""

from dataclasses import asdict
from datetime import date, timedelta

from .config import Config
from .metrics import (
    Tx,
    category_history,
    month_bounds,
    month_category_history,
    month_operations,
    month_totals,
    monthly_history,
    month_outlook,
    ops_context,
    weekly_totals,
    expected_monthly_salary,
    week_operations,
    week_summary,
    _add_months,
)

WEEKS_PER_MONTH = 4.33
RECENT_SALARY_DAYS = 3  # сегодня и 2 предыдущих дня



INVEST_MARKER = "[пополнения]"  # служебная строка плана пополнений в nextMonthPlan ретроспективы


def parse_invest_split(plan_text: str | None) -> list[tuple[str, int]] | None:
    """Доли пополнения из последней строки `[пополнения] Имя=17; Имя=83`; None, если строки нет или она испорчена."""
    if not isinstance(plan_text, str):
        return None
    lines = [ln.strip() for ln in plan_text.splitlines() if ln.strip().startswith(INVEST_MARKER)]
    if not lines:
        return None
    pairs: list[tuple[str, int]] = []
    for part in lines[-1][len(INVEST_MARKER):].split(";"):
        name, sep, value = part.rpartition("=")
        value = value.strip()
        if not sep or not name.strip() or not (value.isascii() and value.isdigit()):
            return None
        pairs.append((name.strip(), int(value)))
    return pairs if sum(p for _, p in pairs) == 100 else None


def month_budget(cfg: Config, month: str) -> float:
    """Сколько можно потратить за месяц, сохранив долю правила: ожидаемая зарплата без доли накоплений.
    Месяцы независимы: недобор и перевыполнение на следующий месяц не переносятся."""
    return expected_monthly_salary(cfg, month) * (1 - cfg.save_rate)


def _round(value):
    return round(value, 2) if isinstance(value, float) else value


def _plain(obj):
    if isinstance(obj, dict):
        return {k: _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if isinstance(obj, date):
        return obj.isoformat()
    return _round(obj)


def build_report(txs: list[Tx], cfg: Config, today: date, invest_plan: str | None = None) -> dict:
    outlook = month_outlook(txs, cfg, today)
    recent_start = today - timedelta(days=RECENT_SALARY_DAYS - 1)
    recent_salary = sum(t.amount for t in txs if t.kind == "Income" and t.category == cfg.salary_category
                        and recent_start <= t.day <= today)

    split = parse_invest_split(invest_plan)
    invest_split = None if split is None else [
        {"name": name, "percent": percent, "amount": recent_salary * cfg.save_rate * percent / 100}
        for name, percent in split]

    return _plain({
        "today": today,
        "recent_salary": recent_salary,
        "recent_salary_to_save": recent_salary * cfg.save_rate,
        "outlook": asdict(outlook),
        "week": asdict(week_summary(txs, cfg, today)),
        "invest_split": invest_split,
        "ops": [asdict(o) for o in week_operations(txs, today)],
        "ops_context": ops_context(txs, today),
        "weekly_totals": weekly_totals(txs, today),
        "category_history": category_history(txs, today),
        "rule_active": today >= cfg.start_date,
    })


def build_month_report(txs: list[Tx], cfg: Config, month: str) -> dict:
    """Итоги месяца `YYYY-MM` для навыка fin-monthly. Только факты: что считать обычным месяцем,
    регулярным платежом или серией покупок, решает агент."""
    _, end = month_bounds(month)
    rule_active = end >= cfg.start_date
    next_month = _add_months(month, 1)
    budget = month_budget(cfg, next_month)
    return _plain({
        "month": month,
        "rule_active": rule_active,
        "save_rate_rule": cfg.save_rate,
        "totals": month_totals(txs, cfg, month),
        "history": monthly_history(txs, cfg, month),
        "categories": month_category_history(txs, month),
        "ops": [asdict(o) for o in month_operations(txs, month)],
        "next_month": {
            "month": next_month,
            "expected_salary": expected_monthly_salary(cfg, next_month),
            "target": expected_monthly_salary(cfg, next_month) * cfg.save_rate,
            "budget": budget,
            "weekly_budget": budget / WEEKS_PER_MONTH,
        },
        "fi_monthly_expenses": cfg.fi.monthly_expenses if cfg.fi else None,
    })
