"""Страница месячного отчёта (навык fin-monthly).

Цифры, графики и суммы групп считает этот модуль по JSON из `month-report`; агент присылает только тексты
и разбиение расходов на группы (индексы операций). Так числа на странице всегда сходятся с отчётом.

Формат текстов (texts.json):
{
  "lead": "вывод консультанта, 1–3 предложения",
  "good": ["что получилось", ...],          # 1–3 пункта
  "fix": ["что стоит поправить", ...],      # 0–3 пункта
  "groups": [                               # 2–4 группы; каждая расходная операция — ровно в одной
    {"name": "Обязательные", "note": "аренда, связь, подписки", "kind": "fixed", "ops": [3, 17]},
    {"name": "Сборы в походы", "note": "7 категорий", "kind": "series", "ops": [15, 16]},
    {"name": "Повседневное", "note": "продукты, кафе, досуг", "kind": "rest"}
  ],
  "series": {"title": "на походное снаряжение", "text": "…"},   # необязательно; про группу kind=series
  "lifestyle": "…",                         # необязательно; одна фраза к блоку «цена образа жизни»
  "questions": ["вопрос к себе", ...]       # 3–5 вопросов для ретроспективы
}
`ops` — индексы в массиве `ops` отчёта. Группа `rest` (ровно одна) забирает все не распределённые расходы.
В текстах допустимы только <b> и <i>; остальное экранируется.
"""

import html
import re

WEEKS_PER_MONTH = 4.33
KINDS = ("fixed", "series", "other", "rest")
MONTHS = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь",
          "декабрь"]
MONTHS_SHORT = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
_ALLOWED = re.compile(r"&lt;(/?)(b|i)&gt;")


def render(report: dict, texts: dict) -> tuple[str, dict]:
    """HTML страницы и сводка посчитанных чисел (для сообщения в Telegram)."""
    groups = _groups(report, texts.get("groups"))
    for key in ("lead", "good", "questions"):
        if not texts.get(key):
            raise ValueError(f"В текстах нет поля {key}")
    view = _View(report, texts, groups)
    return view.page(), view.summary()


# --- проверка и подсчёт групп ------------------------------------------------------------

def _groups(report: dict, raw) -> list[dict]:
    if not isinstance(raw, list) or not 2 <= len(raw) <= 4:
        raise ValueError("groups: нужно от 2 до 4 групп")
    ops = report["ops"]
    # Возврат можно отнести в группу его покупки; не отнесённый уходит в rest. Сумма группы чистая.
    expense_ids = {i for i, o in enumerate(ops) if o["kind"] in ("Expense", "Refund")}
    taken: dict[int, str] = {}
    rest = [g for g in raw if g.get("kind") == "rest"]
    if len(rest) != 1:
        raise ValueError("groups: нужна ровно одна группа kind=rest")
    result = []
    for g in raw:
        name, kind = str(g.get("name") or "").strip(), g.get("kind")
        if not name or kind not in KINDS:
            raise ValueError(f"groups: у группы нужно имя и kind из {', '.join(KINDS)}")
        if kind == "series" and any(x["kind"] == "series" for x in result):
            raise ValueError("groups: группа kind=series может быть только одна")
        ids = [] if kind == "rest" else g.get("ops")
        if not isinstance(ids, list) or (kind != "rest" and not ids):
            raise ValueError(f"groups: у группы «{name}» нет списка ops")
        for i in ids:
            if not isinstance(i, int) or i not in expense_ids:
                raise ValueError(f"groups: «{name}» — индекс {i!r} не расход и не возврат из ops")
            if i in taken:
                raise ValueError(f"groups: операция {i} уже в группе «{taken[i]}»")
            taken[i] = name
        result.append({"name": name, "note": str(g.get("note") or ""), "kind": kind, "ids": list(ids)})
    for g in result:
        if g["kind"] == "rest":
            g["ids"] = sorted(expense_ids - taken.keys())
        g["amount"] = sum(-ops[i]["amount"] if ops[i]["kind"] == "Refund" else ops[i]["amount"] for i in g["ids"])
        g["count"] = sum(ops[i]["kind"] == "Expense" for i in g["ids"])
    return result


# --- форматирование ---------------------------------------------------------------------

def _k(value: float) -> str:
    return f"{round(value / 1000):,}".replace(",", " ")


def _k1(value: float) -> str:
    return f"{value / 1000:.1f}".replace(".", ",")


def _pct(part: float, whole: float) -> int:
    return round(part / whole * 100) if whole else 0


def _text(value) -> str:
    return _ALLOWED.sub(lambda m: f"<{m.group(1)}{m.group(2)}>", html.escape(str(value), quote=False))


def _note(value: str) -> str:
    return f' <span class="muted">· {_text(value)}</span>' if value else ""


def _items(values) -> str:
    return "".join(f"<li>{_text(v)}</li>" for v in values)


def _month_name(month: str, short: bool = False) -> str:
    index = int(month[5:]) - 1
    return (MONTHS_SHORT if short else MONTHS)[index]


class _View:
    def __init__(self, report: dict, texts: dict, groups: list[dict]):
        self.r, self.t, self.groups = report, texts, groups
        self.totals, self.next = report["totals"], report["next_month"]
        self.fi = report.get("fi_monthly_expenses")
        self.fixed = sum(g["amount"] for g in groups if g["kind"] == "fixed")
        self.rest = sum(g["amount"] for g in groups if g["kind"] == "rest")
        self.flex_week = (self.next["budget"] - self.fixed) / WEEKS_PER_MONTH
        self.next_free = self.next["budget"] - self.fixed - self.rest  # после обязательных и повседневных

    def summary(self) -> dict:
        return {
            "groups": [{"name": g["name"], "kind": g["kind"], "amount": round(g["amount"]), "count": g["count"]}
                       for g in self.groups],
            "flexible": round(self.totals["expenses"] - self.fixed),
            "next_budget": round(self.next["budget"]),
            "next_weekly_flexible": round(self.flex_week),
            "next_free_after_fixed_and_rest": round(self.next_free),
        }

    # --- блоки ---

    def verdict(self) -> str:
        if not self.r["rule_active"]:
            return '<span class="pill">Правило ещё не действует</span>'
        t, rate = self.totals, round(self.r["save_rate_rule"] * 100)
        if t["salary"] <= 0:
            return '<span class="pill warn">Зарплаты в этом месяце не было</span>'
        cls = "pill" if t["saved"] >= t["target"] else "pill warn"
        return f'<span class="{cls}">Отложено {_pct(t["saved"], t["salary"])}% при ориентире {rate}%</span>'

    def income_bar(self) -> str:
        t = self.totals
        if t["income"] <= 0:
            return ""
        scale = max(t["income"], t["expenses"])
        limit = t["income"] - t["target"]  # сколько можно было потратить и сохранить долю правила
        what = f"вся зарплата, {_k(t['income'])} тыс." if abs(t["income"] - t["salary"]) < 1 else \
            f"все доходы, {_k(t['income'])} тыс. (зарплата {_k(t['salary'])})"
        rate = round(self.r["save_rate_rule"] * 100)
        marker = ""
        caption = f"Полоса — {what}".rstrip(".") + "."
        if self.r["rule_active"] and t["salary"] > 0:
            marker = f'<i class="sb-limit" style="left:{limit / scale * 100:.2f}%"><em>предел {_k(limit)}</em></i>'
            caption += f" Чёрточка — предел трат по правилу ({_k(limit)} тыс.): всё, что левее, оставляет в накоплениях {rate}% зарплаты и больше."
        saved = max(0.0, t["saved"])
        saved_label = f'<b class="num accent">{_k(t["saved"])}</b> отложено' + (
            f" · {_pct(t['saved'], t['salary'])}%" if t["salary"] > 0 else "")
        return f"""<figure class="salary" aria-label="Доходы {_k(t['income'])} тыс.: потрачено {_k(t['expenses'])}, отложено {_k(t['saved'])}">
  <div class="sb"><span class="sb-spent" style="width:{t['expenses'] / scale * 100:.2f}%"></span><span class="sb-saved" style="width:{saved / scale * 100:.2f}%"></span>{marker}</div>
  <div class="sb-labels"><span><b class="num">{_k(t['expenses'])}</b> потрачено</span><span class="r">{saved_label}</span></div>
  <figcaption>{caption}</figcaption>
</figure>"""

    def assessment(self) -> str:
        fix = self.t.get("fix") or []
        fix_panel = f'<div class="panel fix"><h3>Стоит поправить</h3><ul>{_items(fix)}</ul></div>' if fix else ""
        return f"""<section><div class="eyebrow">Оценка месяца</div><div class="two{'' if fix else ' one'}">
<div class="panel good"><h3>Получилось</h3><ul>{_items(self.t['good'])}</ul></div>{fix_panel}</div></section>"""

    def structure(self) -> str:
        total = self.totals["expenses"]
        if total <= 0:
            return ""
        # Группа может уйти в минус, если в неё отнесён возврат покупки прошлого месяца: такую не рисуем,
        # а доли считаем от суммы показанных групп, чтобы легенда давала 100%.
        shown = [g for g in self.groups if g["amount"] > 0]
        shown_total = sum(g["amount"] for g in shown)
        segs = "".join(f'<span class="seg {g["kind"]}" style="flex:{g["amount"] / shown_total:.4f}">{_k(g["amount"])}</span>'
                       for g in shown)
        legend = "".join(
            f'<div class="lg"><span class="sw {g["kind"]}"></span><span><b>{_text(g["name"])}</b>{_note(g["note"])}</span>'
            f'<span class="num">{_pct(g["amount"], shown_total)}%</span></div>' for g in shown)
        head = f"{_k(total)} тыс. за месяц" + (f", из них {_k(self.fixed)} — обязательные" if self.fixed else "")
        return f"""<section><div class="eyebrow">Куда ушли деньги</div><h2>{head}</h2>
<div class="stack" role="img" aria-label="Структура трат">{segs}</div><div class="legend">{legend}</div></section>"""

    def series(self) -> str:
        group = next((g for g in self.groups if g["kind"] == "series"), None)
        info = self.t.get("series") or {}
        if not group or not info:
            return ""
        ops = self.r["ops"]
        purchases = [i for i in group["ids"] if ops[i]["kind"] == "Expense"]
        top = sorted(purchases, key=lambda i: -ops[i]["amount"])[:4]
        buys = "".join(f'<li><span>{_text(ops[i]["description"] or ops[i]["category"])}</span>'
                       f'<span class="num">{_k1(ops[i]["amount"])}</span></li>' for i in top)
        text = f"<p>{_text(info['text'])}</p>" if info.get("text") else ""
        return f"""<section><div class="eyebrow">Серия месяца</div>
<div class="series-head"><span class="big num">{_k(group['amount'])} тыс.</span><h2>{_text(info.get('title') or group['name'])}</h2></div>
{text}<p class="note">{group['count']} покупок, крупнее всего:</p><ul class="buys">{buys}</ul></section>"""

    def lifestyle(self) -> str:
        if not self.fi:
            return ""
        spent, name = self.totals["expenses"], _month_name(self.r["month"]).capitalize()
        diff = self.fi - spent
        head = f"{name} {'дешевле' if diff >= 0 else 'дороже'} плана независимости на {_k(abs(diff))} тыс."
        extra = f" {_text(self.t['lifestyle'])}" if self.t.get("lifestyle") else ""
        return f"""<section><div class="eyebrow">Цена образа жизни</div><h2>{head}</h2>
<p>План рассчитан на {_k(self.fi)} тыс. в месяц. Месяц дешевле допущения приближает срок, дороже — отдаляет.{extra}</p>
{self.chart()}</section>"""

    def chart(self, w: int = 440, h: int = 200) -> str:
        hist = self.r["history"]
        top = max([m["expenses"] for m in hist] + [self.fi or 0]) * 1.15 or 1
        step = 100000 if top > 250000 else 50000
        pl, pb, pt = 30, 26, 18
        cw = (w - pl) / len(hist)
        y = lambda v: pt + (h - pt - pb) * (1 - v / top)
        parts = [f'<line x1="{pl}" x2="{w}" y1="{y(0):.1f}" y2="{y(0):.1f}" class="axis"/>']
        tick = step
        while tick < top:
            parts.append(f'<line x1="{pl}" x2="{w}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" class="grid"/>'
                         f'<text x="{pl - 6}" y="{y(tick) + 4:.1f}" text-anchor="end">{tick // 1000}</text>')
            tick += step
        for i, m in enumerate(hist):
            bw = cw * 0.5
            x = pl + i * cw + (cw - bw) / 2
            cls = "ref" if m["before_rule"] else "cur"
            value_cls = "v-cur" if m["month"] == self.r["month"] else ""
            parts.append(
                f'<rect x="{x:.1f}" y="{y(m["expenses"]):.1f}" width="{bw:.1f}" height="{y(0) - y(m["expenses"]):.1f}" rx="3" class="{cls}"/>'
                f'<text x="{x + bw / 2:.1f}" y="{y(m["expenses"]) - 6:.1f}" text-anchor="middle" class="{value_cls}">{_k(m["expenses"])}</text>'
                f'<text x="{x + bw / 2:.1f}" y="{h - 6}" text-anchor="middle">{_month_name(m["month"], short=True)}</text>')
        if self.fi:
            parts.append(f'<line x1="{pl}" x2="{w}" y1="{y(self.fi):.1f}" y2="{y(self.fi):.1f}" class="fi"/>')
        ref = '<span><i class="k-ref"></i>до правила, для справки</span>' if any(m["before_rule"] for m in hist) else ""
        return f"""<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Траты по месяцам, тыс. ₽">{''.join(parts)}</svg>
<div class="chart-key"><span><i class="k-cur"></i>месяцы с правилом</span>{ref}<span><i class="k-fi"></i>план независимости, {_k(self.fi)} тыс./мес</span></div>"""

    def next_month(self) -> str:
        n = self.next
        name = _month_name(n["month"]).capitalize()
        if n["expected_salary"] <= 0:
            return f"""<section><div class="eyebrow">{name}</div><p>Ожидаемая зарплата на {name.lower()} не задана в конфиге, бюджет не посчитан.</p></section>"""
        rate = round(self.r["save_rate_rule"] * 100)
        fixed = f'<span>из бюджета обязательные ≈ <b>{_k(self.fixed)}</b></span>' if self.fixed else ""
        weekly = f"На всё остальное — около <b>{_k(self.flex_week)} тыс. в неделю</b>. " if self.fixed else ""
        return f"""<section><div class="eyebrow">{name}</div><div class="plan">
<div class="series-head"><span class="big num">{_k(n['budget'])} тыс.</span><span>можно потратить при ориентире правила</span></div>
<div class="plan-row"><span>Ожидаемая зарплата <b>{_k(n['expected_salary'])}</b></span><span>− {rate}% в накопления <b>{_k(n['target'])}</b></span>{fixed}</div>
<p>{weekly}Всё, что останется сверх, пойдёт в инвестиции.</p></div></section>"""

    def questions(self) -> str:
        return f"""<section><div class="eyebrow">Вопросы к себе</div><h2>Ретроспектива месяца</h2>
<ol class="q">{_items(self.t['questions'])}</ol></section>"""

    def page(self) -> str:
        month = self.r["month"]
        title = f"{_month_name(month).capitalize()} {month[:4]}"
        body = "".join([
            f"""<header><div class="eyebrow">Итоги месяца</div><h1>{title}</h1><div class="verdict">{self.verdict()}</div>
<p class="lead">{_text(self.t['lead'])}</p>{self.income_bar()}</header>""",
            self.assessment(), self.structure(), self.series(), self.lifestyle(), self.next_month(), self.questions(),
        ])
        return f"""<title>Финансы · {_month_name(month)} {month[:4]}</title>{_HEAD}<div class="wrap">{body}</div>"""


_HEAD = """<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Onest:wght@400;500;600;700&family=Unbounded:wght@600&display=swap">
<style>
/* Лента-разбор: одна колонка, вывод консультанта сверху, цифры объясняются графикой; хвойный акцент, охра — для серии */
:root{
  --bg:#f5f6f2; --surface:#ffffff; --fg:#18201b; --muted:#5d6a62; --line:#dde3dc;
  --accent:#2c6a4c; --accent-soft:#dcebe1; --spent:#9aa89f; --series:#c0782a; --other:#5b7fa6;
  --good:#2c7a4c; --warn:#a8691b; --warn-soft:#f6e7d4; --ref:#d3dad4; --ink:#18201b;
  --display:"Unbounded","Onest",system-ui,sans-serif; --body:"Onest",system-ui,-apple-system,"Segoe UI",sans-serif;
}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){
  --bg:#111613; --surface:#18201b; --fg:#e6ece7; --muted:#97a69c; --line:#29332d;
  --accent:#79c29a; --accent-soft:#1f3529; --spent:#5c6a62; --series:#e2a55f; --other:#8fb0d6;
  --good:#79c29a; --warn:#e2a55f; --warn-soft:#3a2c1b; --ref:#333d37; --ink:#e6ece7; color-scheme:dark}}
:root[data-theme="dark"]{
  --bg:#111613; --surface:#18201b; --fg:#e6ece7; --muted:#97a69c; --line:#29332d;
  --accent:#79c29a; --accent-soft:#1f3529; --spent:#5c6a62; --series:#e2a55f; --other:#8fb0d6;
  --good:#79c29a; --warn:#e2a55f; --warn-soft:#3a2c1b; --ref:#333d37; --ink:#e6ece7; color-scheme:dark}
body{background:var(--bg);color:var(--fg);font-family:var(--body);font-size:16px;line-height:1.55;
  padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:36px 56px}
p,figure,ul,ol{margin:0} ul,ol{padding:0;list-style:none}
.num{font-variant-numeric:tabular-nums}
.muted{color:var(--muted)} .accent{color:var(--accent)}
.wrap{max-width:680px;margin:0 auto;display:grid;grid-template-columns:minmax(0,1fr);gap:48px}
section,header{display:grid;gap:16px;min-width:0}
.eyebrow{font-size:.75rem;font-weight:500;letter-spacing:.09em;text-transform:uppercase;color:var(--muted)}
h1{font-family:var(--display);font-weight:600;font-size:clamp(2rem,7vw,2.75rem);line-height:1.1;margin:0;letter-spacing:-.01em}
h2{font-family:var(--body);font-weight:700;font-size:1.3rem;line-height:1.25;margin:0;text-wrap:balance}
section>.eyebrow{border-top:1px solid var(--line);padding-top:20px}
.verdict{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.pill{display:inline-flex;align-items:center;gap:8px;padding:5px 12px;border-radius:999px;background:var(--accent-soft);color:var(--good);font-weight:600;font-size:.9rem}
.pill.warn{background:var(--warn-soft);color:var(--warn)}
.pill::before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor}
.lead{font-size:1.2rem;line-height:1.5;max-width:60ch;text-wrap:pretty}
.note{font-size:.85rem;color:var(--muted)}
.salary{display:grid;gap:10px;padding-top:22px}
.sb{position:relative;display:flex;gap:3px;height:40px}
.sb span{display:block;border-radius:6px} .sb-spent{background:var(--spent)} .sb-saved{background:var(--accent)}
.sb-limit{position:absolute;top:-6px;bottom:-6px;width:3px;margin-left:-1.5px;background:var(--ink);border-radius:2px}
.sb-limit em{position:absolute;bottom:100%;left:50%;transform:translateX(-50%);margin-bottom:4px;font-style:normal;font-size:.75rem;white-space:nowrap;color:var(--muted)}
.sb-labels{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.sb-labels b{font-family:var(--display);font-weight:600;font-size:1.4rem;margin-right:4px}
.sb-labels .r{text-align:right}
figcaption{font-size:.85rem;color:var(--muted);max-width:60ch}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;align-items:start}
.two.one{grid-template-columns:minmax(0,1fr)}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:18px;display:grid;gap:12px;align-content:start;min-width:0}
.panel h3{margin:0;font-size:.8rem;letter-spacing:.09em;text-transform:uppercase;display:flex;gap:8px;align-items:center}
.panel.good h3{color:var(--good)} .panel.fix h3{color:var(--warn)}
.panel h3::before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor}
.panel ul{display:grid;gap:12px} .panel li{font-size:.95rem;line-height:1.5}
@media (max-width:620px){.two{grid-template-columns:minmax(0,1fr)}}
.stack{display:flex;gap:3px;height:34px}
.seg{display:flex;align-items:center;justify-content:center;border-radius:6px;font-weight:600;font-size:.85rem;font-variant-numeric:tabular-nums;color:var(--bg);min-width:0;overflow:hidden}
.seg.fixed,.sw.fixed{background:var(--spent)} .seg.series,.sw.series{background:var(--series)}
.seg.rest,.sw.rest{background:var(--accent)} .seg.other,.sw.other{background:var(--other)}
.legend{display:grid;gap:8px}
.lg{display:grid;grid-template-columns:12px minmax(0,1fr) auto;gap:10px;align-items:baseline}
.sw{width:10px;height:10px;border-radius:3px}
.buys{display:grid;border-top:1px solid var(--line)}
.buys li{display:flex;justify-content:space-between;gap:16px;padding:9px 0;border-bottom:1px solid var(--line)}
.buys li .num{white-space:nowrap}
.buys li .num::after{content:" тыс.";color:var(--muted)}
.series-head{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
.big{font-family:var(--display);font-weight:600;font-size:2rem;color:var(--series)}
section>svg{max-width:540px}
svg text{fill:var(--muted);font-family:var(--body);font-size:12px;font-variant-numeric:tabular-nums}
svg .v-cur{fill:var(--fg);font-weight:600}
svg .ref{fill:var(--ref)} svg .cur{fill:var(--accent)}
svg .grid{stroke:var(--line)} svg .axis{stroke:var(--muted);stroke-width:1}
svg .fi{stroke:var(--warn);stroke-width:1.5;stroke-dasharray:5 4}
.chart-key{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:.85rem;color:var(--muted)}
.chart-key span{display:inline-flex;align-items:center;gap:6px}
.chart-key i{display:inline-block;width:12px;height:10px;border-radius:2px}
.k-cur{background:var(--accent)} .k-ref{background:var(--ref)}
.k-fi{height:0!important;border-top:2px dashed var(--warn);border-radius:0!important}
.plan{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:22px;display:grid;gap:14px}
.plan .big{color:var(--accent);font-size:2.4rem;line-height:1}
.plan-row{display:flex;flex-wrap:wrap;gap:8px 24px;font-size:.95rem}
.plan-row b{font-variant-numeric:tabular-nums}
.q{display:grid;gap:10px;counter-reset:q}
.q li{display:grid;grid-template-columns:28px minmax(0,1fr);gap:8px;counter-increment:q}
.q li::before{content:counter(q);width:24px;height:24px;border-radius:50%;background:var(--accent-soft);color:var(--accent);font-weight:700;font-size:.8rem;display:grid;place-items:center}
</style>
"""
