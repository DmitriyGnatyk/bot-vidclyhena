"""Сторінка графіка відключень (/view).

Її відкриває screenshot-api.org і знімає елемент #schedule — це і є картинка в Telegram.
Pillow більше не використовується: якщо API недоступний, бот шле текстову версію.

Формат даних (days) — список днів:
    [{"date": "19.10.2026", "slots": [["1.1", "08:00-12:00"], ["1.2", ""], ...]}, ...]
Порожній рядок = відключень немає.

Подивитись дизайн без бота й токена:
    python render.py        → створить preview.html, відкрий його в браузері
"""
from __future__ import annotations

import html
import random
import re
from datetime import date, datetime, timedelta

MAX_DAYS = 3  # більше днів — картинка стає занадто високою для Telegram

WEEKDAYS = ["Понеділок", "Вівторок", "Середа", "Четвер", "П’ятниця", "Субота", "Неділя"]
MONTHS = [
    "січня", "лютого", "березня", "квітня", "травня", "червня",
    "липня", "серпня", "вересня", "жовтня", "листопада", "грудня",
]

# ───────────────────────── Парсинг ─────────────────────────
_RANGE = re.compile(r"(\d{1,2}):(\d{2})\s*[-–—]\s*(\d{1,2}):(\d{2})")


def parse_intervals(text: str) -> list[tuple[int, int]]:
    """'00:00-04:00, 22:00-24:00' → [(0, 240), (1320, 1440)] (хвилини від початку доби)."""
    out: list[tuple[int, int]] = []
    for h1, m1, h2, m2 in _RANGE.findall(text or ""):
        a, b = int(h1) * 60 + int(m1), int(h2) * 60 + int(m2)
        a, b = min(a, 1440), min(b, 1440)
        if b > a:
            out.append((a, b))
        elif b < a:  # через північ: 22:00-02:00
            out += [(a, 1440), (0, b)]
    return out


def fmt_min(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def interval_labels(raw: str, intervals: list[tuple[int, int]]) -> list[str]:
    """['08:00–12:00', '18:00–22:00']; якщо формат незрозумілий — сирий текст; якщо порожньо — []."""
    if intervals:
        return [f"{fmt_min(a)}–{fmt_min(b)}" for a, b in intervals]
    raw = (raw or "").strip()
    return [raw] if raw and raw != "—" else []


def fmt_duration(intervals: list[tuple[int, int]]) -> str:
    """Сумарна тривалість відключень: '4 год', '2 год 30 хв', '45 хв'."""
    total = sum(b - a for a, b in intervals)
    h, m = divmod(total, 60)
    if h and m:
        return f"{h} год {m} хв"
    return f"{h} год" if h else f"{m} хв"


def parse_date(text: str) -> date | None:
    try:
        return datetime.strptime(text.strip()[:10], "%d.%m.%Y").date()
    except ValueError:
        return None


def weekday_name(text: str) -> str:
    d = parse_date(text)
    return WEEKDAYS[d.weekday()] if d else ""


# ───────────────────────── Тестові дані ─────────────────────────
def demo_days(seed: int, today: date) -> list[dict]:
    """Тестові дані. Однаковий seed → однакові дані."""
    days = []
    for d in range(2):
        rnd = random.Random(seed * 10 + d)
        slots = []
        for q in range(1, 7):
            for s in (1, 2):
                ranges = []
                if rnd.random() > 0.15:
                    t = rnd.randrange(0, 10)
                    for _ in range(rnd.choice([1, 1, 2])):
                        end = min(t + rnd.choice([2, 3, 4]), 24)
                        ranges.append(f"{t:02d}:00-{end:02d}:00")
                        t = end + rnd.randrange(2, 6)
                        if t >= 22:
                            break
                slots.append([f"{q}.{s}", ", ".join(ranges)])
        days.append({"date": (today + timedelta(days=d)).strftime("%d.%m.%Y"), "slots": slots})
    return days


# ───────────────────────── Дизайн ─────────────────────────
CSS = """
:root{
  --bg:#0b1020; --card:#131a2e; --line:rgba(255,255,255,.08);
  --text:#f5f7ff; --muted:#8d99b8;
  --ok:#34d399; --ok-bg:rgba(52,211,153,.08); --ok-line:rgba(52,211,153,.22);
  --off:#ff6b81; --off-bg:rgba(255,107,129,.10); --off-line:rgba(255,107,129,.35);
  --chip:rgba(255,107,129,.18); --chip-text:#ffb3c0;
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg)}
body{
  font-family:Inter,"Segoe UI",Roboto,"Helvetica Neue","DejaVu Sans",Arial,sans-serif;
  color:var(--text);-webkit-font-smoothing:antialiased;padding:24px 0;
}
#schedule{
  width:720px;margin:0 auto;padding:28px 24px 22px;
  background:linear-gradient(180deg,#101a3a 0,var(--bg) 280px);
}
.top{display:flex;align-items:center;gap:14px;margin-bottom:22px}
.logo{width:52px;height:52px;border-radius:16px;display:grid;place-items:center;
  background:linear-gradient(135deg,#fbbf24,#f97316)}
.top h1{font-size:28px;font-weight:800;letter-spacing:-.01em;line-height:1.1}
.top p{color:var(--muted);font-size:15px;margin-top:4px}
.stamp{margin-left:auto;text-align:right}
.stamp small{display:block;color:var(--muted);font-size:13px}
.stamp strong{font-size:26px;font-weight:700;font-variant-numeric:tabular-nums}

.day{background:var(--card);border:1px solid var(--line);border-radius:24px;
  padding:20px 18px 18px;margin-bottom:16px}
.dh{display:flex;align-items:center;gap:10px;margin:0 4px 16px}
.dh h2{font-size:25px;font-weight:800}
.dh .dt{color:var(--muted);font-size:18px}
.pill{font-size:12px;font-weight:800;padding:5px 11px;border-radius:99px;
  background:rgba(251,191,36,.16);color:#fbbf24;text-transform:uppercase;letter-spacing:.05em}
.dh .cnt{margin-left:auto;color:var(--muted);font-size:14px}

.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.tile{position:relative;border-radius:16px;padding:12px 14px 13px 18px;overflow:hidden;
  border:1px solid var(--ok-line);background:var(--ok-bg)}
.tile::before{content:"";position:absolute;left:0;top:0;bottom:0;width:5px;background:var(--ok)}
.tile.off{border-color:var(--off-line);background:var(--off-bg)}
.tile.off::before{background:var(--off)}
.th{display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin-bottom:8px}
.th b{font-size:19px;font-weight:800;letter-spacing:-.01em}
.th span{font-size:13px;font-weight:600;color:var(--muted)}
.tm{display:flex;flex-direction:column;align-items:flex-start;gap:6px}
.tm span{font-size:20px;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap;
  padding:4px 11px;border-radius:10px;background:var(--chip);color:var(--chip-text)}
.tm.ok span{background:none;padding:4px 0;color:var(--ok);font-size:18px;font-weight:600}

.foot{display:flex;align-items:center;gap:20px;color:var(--muted);font-size:13px;padding:2px 4px 0}
.foot div{display:flex;align-items:center;gap:7px}
.foot u{display:inline-block;width:14px;height:14px;border-radius:4px;text-decoration:none}
.foot .src{margin-left:auto}
@media (max-width:760px){#schedule{width:100%}}
"""

BOLT = (
    '<svg width="28" height="28" viewBox="0 0 24 24" fill="#0b1020">'
    '<path d="M13.2 2 4.5 13.6h6.1L9.8 22l8.7-11.6h-6.1z"/></svg>'
)


def _tile_html(queue: str, raw: str) -> str:
    iv = parse_intervals(raw)
    labels = interval_labels(raw, iv)
    name = f"Черга {html.escape(queue)}"
    if not labels:
        return (
            f'<div class="tile"><div class="th"><b>{name}</b></div>'
            '<div class="tm ok"><span>✓ світло є</span></div></div>'
        )
    if iv:  # красиві інтервали з пробілами навколо тире
        chips = [f"{fmt_min(a)} – {fmt_min(b)}" for a, b in iv]
        dur = f"<span>{fmt_duration(iv)}</span>"
    else:  # незрозумілий формат — показуємо текст як є
        chips, dur = labels, ""
    spans = "".join(f"<span>{html.escape(c)}</span>" for c in chips)
    return (
        f'<div class="tile off"><div class="th"><b>{name}</b>{dur}</div>'
        f'<div class="tm">{spans}</div></div>'
    )


def _day_html(day: dict, today: date) -> str:
    d = parse_date(day["date"])
    title = weekday_name(day["date"]) or day["date"]
    sub = f"{d.day} {MONTHS[d.month - 1]}" if d else ""
    pill = ""
    if d == today:
        pill = '<span class="pill">Сьогодні</span>'
    elif d == today + timedelta(days=1):
        pill = '<span class="pill">Завтра</span>'

    total = len(day["slots"])
    with_outage = sum(1 for _, raw in day["slots"] if parse_intervals(raw))
    cnt = f"відключення: {with_outage} з {total} черг" if with_outage else "відключень немає"

    tiles = "".join(_tile_html(q, raw) for q, raw in day["slots"])
    return (
        f'<section class="day"><div class="dh"><h2>{html.escape(title)}</h2>'
        f'<span class="dt">{html.escape(sub)}</span>{pill}<span class="cnt">{cnt}</span></div>'
        f'<div class="grid">{tiles}</div></section>'
    )


def render_html(days: list[dict], stamp: str, today: date | None = None) -> str:
    today = today or datetime.now().date()
    body = "".join(_day_html(d, today) for d in days[:MAX_DAYS])
    return f"""<!doctype html>
<html lang="uk"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Графік відключень</title>
<style>{CSS}</style></head>
<body>
<div id="schedule">
  <div class="top">
    <div class="logo">{BOLT}</div>
    <div><h1>Графік відключень</h1><p>Рівненська область · за чергами</p></div>
    <div class="stamp"><small>Оновлено</small><strong>{html.escape(stamp)}</strong></div>
  </div>
  {body}
  <div class="foot">
    <div><u style="background:var(--off)"></u>немає світла</div>
    <div><u style="background:var(--ok)"></u>світло є</div>
    <span class="src">⚡ Дорожній Прогноз</span>
  </div>
</div>
</body></html>"""


if __name__ == "__main__":  # python render.py → preview.html
    from pathlib import Path
    from zoneinfo import ZoneInfo

    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    out = Path(__file__).with_name("preview.html")
    out.write_text(render_html(demo_days(1, today), "15:32", today), encoding="utf-8")
    print(f"Готово: {out}")
