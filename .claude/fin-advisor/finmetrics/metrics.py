"""Детерминированные расчёты советника. ИИ только объясняет эти цифры, но не считает их сам."""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from .config import Config

@dataclass(frozen=True)
class Tx:
    day: date
    kind: Literal["Income", "Expense", "Refund"]  # Refund — возврат денег за покупку
    amount: float  # всегда положительная; знак задаёт kind
    category: str
    description: str
    currency: str = ""  # валюта операции (код); пусто — неизвестна
    original: float = 0.0  # сумма в этой валюте


@dataclass(frozen=True)
class Outlook:
    month_income: float
    month_expenses: float
    salary_received: float
    salary_expected_remaining: float
    month_target: float
    can_spend: float


@dataclass(frozen=True)
class Week:
    start: date
    end: date
    spent: float
    top: list[tuple[str, float]]


# --- разбор данных ---------------------------------------------------------------

def parse_transactions(raw: list[dict], categories: dict[str, str], tz_offset_hours: int) -> list[Tx]:
    tz = timezone(timedelta(hours=tz_offset_hours))
    result = []
    for item in raw:
        if item.get("isTransfer"):
            continue
        local = _parse_utc(item.get("occurredAt") or item.get("occuredAt")).astimezone(tz)
        result.append(Tx(
            day=local.date(),
            kind=item["type"],
            amount=float(item["amountInBaseCurrency"]),
            category=categories.get(item.get("categoryId") or "", "-"),
            description=(item.get("description") or "").strip(),
            currency=item.get("originalCurrencyCode") or "",
            original=float(item.get("originalAmount") or 0.0),
        ))
    return result


# --- вспомогательное -------------------------------------------------------------

_FRACTION = re.compile(r"\.(\d+)")


def _parse_utc(stamp: str) -> datetime:
    # Python 3.10 принимает только 3 или 6 знаков дробной части; .NET обрезает хвостовые нули.
    stamp = stamp.replace("Z", "+00:00")
    stamp = _FRACTION.sub(lambda m: "." + (m.group(1) + "000000")[:6], stamp, count=1)
    return datetime.fromisoformat(stamp)


def month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _prev_month_end(d: date) -> date:
    return _month_start(d) - timedelta(days=1)


def _sum(txs, kind, pred=lambda t: True) -> float:
    return sum(t.amount for t in txs if t.kind == kind and pred(t))


def net_expense(t: Tx) -> float:
    """Вклад операции в расходы: возврат уменьшает расходы своей категории в день, когда пришли деньги.
    Так же считает FinTree: доходом возврат не считается, прошлые месяцы не меняются."""
    if t.kind == "Expense":
        return t.amount
    if t.kind == "Refund":
        return -t.amount
    return 0.0


def _expenses(txs) -> float:
    return sum(net_expense(t) for t in txs)


def _between(txs, start: date, end: date) -> list[Tx]:
    return [t for t in txs if start <= t.day <= end]


# --- правило сбережений (ориентир доли накоплений; месяцы независимы) ------------------------------------------------------------

def expected_monthly_salary(cfg: Config, month: str) -> float:
    value = 0.0
    for start_month, monthly in cfg.expected_salary:
        if start_month <= month:
            value = monthly
    return value


def month_outlook(txs: list[Tx], cfg: Config, today: date) -> Outlook:
    month = _between(txs, _month_start(today), today)
    month_income = _sum(month, "Income")
    month_expenses = _expenses(month)
    salary_received = _sum(month, "Income", lambda t: t.category == cfg.salary_category)
    remaining = max(0.0, expected_monthly_salary(cfg, month_key(today)) - salary_received)
    target = (salary_received + remaining) * cfg.save_rate
    return Outlook(
        month_income=month_income,
        month_expenses=month_expenses,
        salary_received=salary_received,
        salary_expected_remaining=remaining,
        month_target=target,
        can_spend=month_income + remaining - target - month_expenses,
    )


def week_summary(txs: list[Tx], cfg: Config, today: date) -> Week:
    end = today - timedelta(days=today.weekday() + 1)  # прошлое воскресенье
    start = end - timedelta(days=6)
    week = _between(txs, start, end)
    by_category: dict[str, float] = defaultdict(float)
    for t in week:
        if t.kind != "Income":
            by_category[t.category] += net_expense(t)
    # Категория, где возвраты больше покупок, — не «главная трата недели».
    top = sorted(((c, v) for c, v in by_category.items() if v > 0), key=lambda kv: kv[1], reverse=True)[:3]
    return Week(start=start, end=end, spent=_expenses(week), top=top)


HISTORY_WEEKS = 8
HISTORY_MAX_CATEGORIES = 12


@dataclass(frozen=True)
class WeekOp:
    day: date
    kind: str
    category: str
    amount: float
    description: str
    currency: str | None  # валюта операции, только если был пересчёт
    original: float | None  # сумма в этой валюте


def _last_full_week(today: date) -> tuple[date, date]:
    end = today - timedelta(days=today.weekday() + 1)  # прошлое воскресенье
    return end - timedelta(days=6), end


def week_operations(txs: list[Tx], today: date) -> list[WeekOp]:
    """Все операции прошлой полной недели (расходы и доходы) с заметками — сырьё для поиска паттернов."""
    return _operations(txs, *_last_full_week(today))


def _operations(txs: list[Tx], start: date, end: date) -> list[WeekOp]:
    ops = []
    for t in sorted(_between(txs, start, end), key=lambda t: t.day):
        converted = t.original > 0 and abs(t.original - t.amount) > 0.5
        ops.append(WeekOp(t.day, t.kind, t.category, t.amount, t.description,
                          t.currency if converted else None, t.original if converted else None))
    return ops


CONTEXT_DAYS = 91  # 13 недель


def ops_context(txs: list[Tx], today: date, days: int = CONTEXT_DAYS) -> list[str]:
    """Операции за `days` дней до прошлой полной недели одной строкой каждая — контекст для поиска связей и серий.
    Формат: «2026-11-02 -1200 Кафе: кофе» (минус — расход, плюс — доход, заметка после двоеточия, если есть).
    Возврат: «2026-12-05 +5000 Одежда (возврат): ботинки» — деньги за покупку вернулись, расходы категории меньше."""
    week_start, _ = _last_full_week(today)
    lines = []
    for t in sorted(_between(txs, week_start - timedelta(days=days), week_start - timedelta(days=1)), key=lambda t: t.day):
        sign = "-" if t.kind == "Expense" else "+"
        mark = " (возврат)" if t.kind == "Refund" else ""
        note = f": {t.description}" if t.description else ""
        lines.append(f"{t.day.isoformat()} {sign}{round(t.amount)} {t.category}{mark}{note}")
    return lines


def weekly_totals(txs: list[Tx], today: date, weeks: int = CONTEXT_DAYS // 7) -> list[dict]:
    """Расходы по каждой из `weeks` недель до прошлой полной недели (от старой к новой). Что считать «обычной» неделей,
    решает агент по этим фактам: скрипт никакой нормы не задаёт."""
    last_start, _ = _last_full_week(today)
    first_start = last_start - timedelta(days=7 * weeks)
    rows = []
    for i in range(weeks):
        start = first_start + timedelta(days=7 * i)
        spent = _expenses(_between(txs, start, start + timedelta(days=6)))
        rows.append({"week_start": start.isoformat(), "spent": spent})
    return rows


def category_history(txs: list[Tx], today: date, weeks: int = HISTORY_WEEKS) -> dict:
    """Число и сумма расходов по категориям за последние `weeks` полных недель (от старой к новой), крупнейшие категории."""
    last_start, last_end = _last_full_week(today)
    first_start = last_start - timedelta(days=7 * (weeks - 1))
    counts: dict[str, list[int]] = defaultdict(lambda: [0] * weeks)
    sums: dict[str, list[float]] = defaultdict(lambda: [0.0] * weeks)
    for t in _between(txs, first_start, last_end):
        if t.kind == "Income":
            continue
        index = (t.day - first_start).days // 7
        counts[t.category][index] += t.kind == "Expense"  # число покупок; возврат покупкой не считается
        sums[t.category][index] += net_expense(t)
    top = sorted(sums, key=lambda c: sum(sums[c]), reverse=True)[:HISTORY_MAX_CATEGORIES]
    return {
        "weeks": [(first_start + timedelta(days=7 * i)).isoformat() for i in range(weeks)],
        "categories": {c: {"count": counts[c], "spent": sums[c]} for c in top},
    }


def _last_full_months(today: date, count: int) -> list[str]:
    months, cursor = [], _prev_month_end(today)
    for _ in range(count):
        months.append(month_key(cursor))
        cursor = _prev_month_end(cursor)
    return list(reversed(months))


# --- месяц целиком (месячный отчёт) -------------------------------------------------

MONTH_HISTORY = 6


def month_bounds(month: str) -> tuple[date, date]:
    """Первый и последний день месяца `YYYY-MM`."""
    start = date.fromisoformat(f"{month}-01")
    return start, date.fromisoformat(f"{_add_months(month, 1)}-01") - timedelta(days=1)


def month_operations(txs: list[Tx], month: str) -> list[WeekOp]:
    """Все операции месяца (расходы и доходы) с заметками."""
    return _operations(txs, *month_bounds(month))


def month_totals(txs: list[Tx], cfg: Config, month: str) -> dict:
    """Итоги месяца: «отложено» = все доходы − все расходы, ориентир = зарплата × доля правила."""
    start, end = month_bounds(month)
    period = _between(txs, start, end)
    salary = _sum(period, "Income", lambda t: t.category == cfg.salary_category)
    income = _sum(period, "Income")
    expenses = _expenses(period)
    saved = income - expenses
    target = salary * cfg.save_rate
    return {
        "month": month,
        "income": income,
        "salary": salary,
        "expenses": expenses,
        "saved": saved,
        "save_rate": saved / salary if salary else None,  # доля зарплаты, которая осталась
        "target": target,  # ориентир: доля правила от зарплаты месяца
        "before_rule": end < cfg.start_date,
    }


def history_months(month: str, months: int = MONTH_HISTORY) -> list[str]:
    """`months` месяцев до `month` включительно, от старого к новому."""
    return [_add_months(month, -i) for i in reversed(range(months))]


def monthly_history(txs: list[Tx], cfg: Config, month: str, months: int = MONTH_HISTORY) -> list[dict]:
    """Итоги каждого из `months` месяцев до `month` включительно; `before_rule` — месяц до старта правила."""
    return [month_totals(txs, cfg, m) for m in history_months(month, months)]


def month_category_history(txs: list[Tx], month: str, months: int = MONTH_HISTORY) -> dict:
    """Число и сумма расходов по категориям за `months` месяцев до `month` включительно (от старого к новому).
    Категории — все, у которых есть расходы в разбираемом месяце или в истории, по убыванию суммы месяца."""
    keys = history_months(month, months)
    counts: dict[str, list[int]] = defaultdict(lambda: [0] * months)
    sums: dict[str, list[float]] = defaultdict(lambda: [0.0] * months)
    first, _ = month_bounds(keys[0])
    _, last = month_bounds(month)
    for t in _between(txs, first, last):
        if t.kind == "Income":
            continue
        index = keys.index(month_key(t.day))
        counts[t.category][index] += t.kind == "Expense"  # число покупок; возврат покупкой не считается
        sums[t.category][index] += net_expense(t)
    order = sorted(sums, key=lambda c: (sums[c][-1], sum(sums[c])), reverse=True)
    return {"months": keys, "categories": {c: {"count": counts[c], "spent": sums[c]} for c in order}}


# --- срок до финансовой независимости (используется разбором портфеля) --------------

def months_to_fi(cfg: Config, capital: float, monthly_saving: float, start_month: str | None = None) -> float:
    """Месяцев до целевого капитала.

    Если в конфиге заданы траты (`fi.monthly_expenses`) и известен месяц старта, взнос каждого месяца —
    ожидаемая зарплата минус траты: траты постоянны в реальных деньгах, прибавки идут в накопления.
    Иначе взнос `monthly_saving` раз в год растёт вместе с зарплатой."""
    fi = cfg.fi
    if fi.real_return is None:
        raise ValueError("Модель независимости: не задана реальная доходность")
    rate = fi.real_return / 12
    by_salary = fi.monthly_expenses is not None and start_month is not None and bool(cfg.expected_salary)
    for month in range(1, 12 * 100 + 1):
        before = capital
        if by_salary:
            salary = projected_salary(cfg, _add_months(start_month, month - 1))
            monthly_saving = max(0.0, salary - fi.monthly_expenses)
        capital = capital * (1 + rate) + monthly_saving
        if capital >= fi.target_capital:
            return month - 1 + (fi.target_capital - before) / (capital - before)
        if not by_salary and month % 12 == 0:
            monthly_saving *= 1 + fi.salary_growth
    return float(12 * 100)


def projected_salary(cfg: Config, month: str) -> float:
    """Ожидаемая зарплата месяца: по `expected_salary`, после последней записи — с ростом `salary_growth` раз в год."""
    last_from, last_value = cfg.expected_salary[-1]
    if month < last_from:
        return expected_monthly_salary(cfg, month)
    return last_value * (1 + cfg.fi.salary_growth) ** (_months_between(last_from, month) // 12)


def _add_months(month: str, count: int) -> str:
    year, mon = map(int, month.split("-"))
    index = year * 12 + mon - 1 + count
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _months_between(start: str, end: str) -> int:
    (y1, m1), (y2, m2) = (map(int, start.split("-")), map(int, end.split("-")))
    return (y2 - y1) * 12 + (m2 - m1)
