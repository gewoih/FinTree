"""Сценарии: просадка, налог при продаже, срок до независимости. Допущения берутся из политики."""

from dataclasses import replace

from finmetrics.config import Config
from finmetrics.metrics import months_to_fi

from .calc import Allocation
from .model import Policy, Scenario, Snapshot

MONTHS_PER_YEAR = 12


def stress(alloc: Allocation, policy: Policy) -> dict:
    """Просадка по сценариям политики. Сценарий — движение каждого класса в рублях за одно и то же окно
    (исторический кризис), поэтому учтено, что активы падают и растут вместе или порознь.
    Без сценариев — один сценарий «все классы падают одновременно на stress_drop». Резерв и замороженное
    считаются неподвижными. Отрицательная потеря — рост.

    `long_term_loss_pct` и `total_loss_pct` — худшие по сценариям (по классам с долями и по всему портфелю),
    `target_long_term_loss_pct` — худший при целевых долях (проверка самой политики)."""
    rows = [_scenario_loss(sc, alloc, policy) for sc in stress_scenarios(policy)]
    worst = max(rows, key=lambda r: r["total_loss_pct"])
    limit_pct = None if policy.max_drawdown is None else policy.max_drawdown * 100
    return {
        "loss": worst["loss"],
        "long_term_loss_pct": max(r["long_term_loss_pct"] for r in rows),
        "total_loss_pct": worst["total_loss_pct"],
        "target_long_term_loss_pct": max(r["target_long_term_loss_pct"] for r in rows),
        "worst_scenario": worst["name"],
        "limit_pct": limit_pct,
        "within_limit": None if limit_pct is None else worst["total_loss_pct"] <= limit_pct,
        "scenarios": rows,
    }


def stress_scenarios(policy: Policy) -> tuple[Scenario, ...]:
    if policy.scenarios:
        return policy.scenarios
    moves = {c.id: -c.stress_drop for c in policy.classes}
    return (Scenario("all_drop", "Все классы падают одновременно", "", "stress_drop из политики", moves),)


def _scenario_loss(sc: Scenario, alloc: Allocation, policy: Policy) -> dict:
    loss = -sum(s.value * sc.moves[s.id] for s in alloc.classes)
    return {
        "id": sc.id,
        "name": sc.name,
        "loss": loss,
        "long_term_loss_pct": loss / alloc.long_term * 100 if alloc.long_term > 0 else 0.0,
        "total_loss_pct": loss / alloc.total * 100 if alloc.total > 0 else 0.0,
        "target_long_term_loss_pct": -sum(c.target * sc.moves[c.id] for c in policy.classes) * 100,
    }


def sale_tax(snapshot: Snapshot, policy: Policy) -> list[dict]:
    """Налог при продаже каждой позиции по ставке по умолчанию и по альтернативной (убыток — налог 0)."""
    rows = []
    class_ids = {c.id for c in policy.classes}
    for p in snapshot.positions:
        if p.cls not in class_ids:  # резерв и замороженное не продаются
            continue
        if p.cost_rub is None:
            rows.append({"name": p.name, "gain": None, "tax_default": None, "tax_alt": None})
            continue
        gain = p.value_rub - p.cost_rub
        rows.append({"name": p.name, "gain": gain,
                     "tax_default": max(0.0, gain) * policy.tax.default_rate,
                     "tax_alt": max(0.0, gain) * policy.tax.alt_rate})
    return rows


def fi_compare(cfg: Config, alloc: Allocation, policy: Policy, monthly_saving: float,
               start_month: str | None = None) -> dict | None:
    """Срок до независимости при доходности по текущему составу и по целевым долям (допущения из политики).
    None, если в конфиге нет параметров модели независимости."""
    if cfg.fi is None:
        return None
    returns = {c.id: c.expected_real_return for c in policy.classes}
    current = sum(s.share * returns[s.id] for s in alloc.classes)
    target = sum(s.target * returns[s.id] for s in alloc.classes)

    def years(rate: float) -> float:
        tuned = replace(cfg, fi=replace(cfg.fi, real_return=rate))
        return months_to_fi(tuned, alloc.total, monthly_saving, start_month) / MONTHS_PER_YEAR

    return {"current_return": current, "target_return": target,
            "years_current": years(current), "years_target": years(target)}
