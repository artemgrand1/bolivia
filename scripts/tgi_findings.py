#!/usr/bin/env python3
"""Выгрузка наблюдений по рынку Боливии в общий банк TraderGo Intelligence (раздел «Находки»).

Читает:
  log.md            — журнал наблюдений: разделы «## ГГГГ-ММ-ДД …», каждый пункт списка — отдельная находка;
  reports/*.md      — таблица ниш из ежедневного отчёта (раздел с заголовком «Таблица ниш»), если она есть.
Вид находки определяется по смыслу пункта: кандидат/ниша → niche, пошлины и курс → fact,
объявления и спрос → trend, остальное → fact. Пробные дни помечаются тегом «пробный».

Запуск:
  python3 scripts/tgi_findings.py --print          # показать JSON, ничего не отправлять
  TGI_HUB_KEY=tgh_… python3 scripts/tgi_findings.py --post

Ключ выдаётся в пульте app.tgaweb.com (Настройки → Подключения API, право «находки») и хранится
только в секрете репозитория TGI_HUB_KEY. Повтор безопасен: находка обновляется по external_id.
Только стандартная библиотека Python.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUB_URL = os.environ.get("TGI_HUB_URL", "https://app.tgaweb.com/api/ext/data/v1/findings")
NICHE = "Рынок Боливии: товары из Китая и услуги Китай/Гонконг"
URL_RE = re.compile(r"https?://[^\s)\]>,]+")
DATE_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})(.*)$")


def ext_id(kind: str, date: str, text: str) -> str:
    return f"bolivia:{kind}:{hashlib.sha1(f'{date}|{text[:160]}'.encode('utf-8')).hexdigest()[:12]}"


def clean(s: str) -> str:
    return re.sub(r"\*\*|__|`", "", s).strip()


def title_of(text: str, limit: int = 220) -> str:
    t = clean(text)
    return t if len(t) <= limit else t[: limit - 1].rstrip() + "…"


def classify(text: str) -> tuple[str, list[str]]:
    t = text.lower()
    tags: list[str] = []
    if any(w in t for w in ("гонконг", "hong kong")):
        tags.append("гонконг")
    if any(w in t for w in ("китай", "china", "chin")):
        tags.append("китай")
    if re.search(r"кандидат|ниша|nicho", t):
        return "niche", tags + ["кандидат"]
    if re.search(r":\s*~\s?\d+", t) or re.search(r"объявлени|реклам|ads?\b|спрос|запрос|тренд|trends|tiktok|роликов", t):
        # «запрос: ~N» — число активных объявлений по запросу (Meta Ad Library)
        return "trend", tags + (["реклама"] if re.search(r":\s*~\s?\d+|объявлен|реклам", t) else [])
    if re.search(r"пошлин|\bds\s?\d|таможн|арансел|arancel|курс|tipo de cambio|налог", t):
        return "fact", tags + ["пошлины"]
    if re.search(r"конкурент|competidor", t):
        return "competitor", tags
    return "fact", tags


def from_log() -> list[dict]:
    path = ROOT / "log.md"
    if not path.exists():
        return []
    out: list[dict] = []
    date, trial = None, False
    for raw in path.read_text(encoding="utf-8").splitlines():
        m = DATE_RE.match(raw.strip())
        if m:
            date, trial = m.group(1), "пробн" in m.group(2).lower()
            continue
        line = raw.strip()
        if not date or not re.match(r"^[-*]\s+", line):
            continue
        text = re.sub(r"^[-*]\s+", "", line)
        if len(clean(text)) < 8:
            continue
        kind, tags = classify(text)
        urls = URL_RE.findall(text)
        out.append({
            "kind": kind,
            "title": title_of(text),
            "body": f"{clean(text)}\n\nЖурнал наблюдений {date}{' (пробный день)' if trial else ''}, репозиторий artemgrand1/bolivia.",
            "url": urls[0] if urls else None,
            "niche": NICHE,
            "agent": "bolivia-market-daily",
            "evidence": [{"url": u} for u in urls] + [{"text": f"log.md, {date}"}],
            "tags": sorted(set(tags + ["боливия"] + (["пробный"] if trial else []))),
            "confidence": 0.5 if trial else 0.6,
            "observed_at": date,
            "external_id": ext_id("log", date, text),
            "data": {"file": "log.md", "date": date, "trial": trial},
        })
    return out


def from_reports() -> list[dict]:
    """Таблица ниш (спрос, конкуренция, маржа, вход; 1–5) из отчётов, если Claude её туда записал."""
    out: list[dict] = []
    for path in sorted((ROOT / "reports").glob("*.md")):
        date = path.stem[:10]
        lines = path.read_text(encoding="utf-8").splitlines()
        in_table, header = False, []
        for line in lines:
            s = line.strip()
            if s.startswith("#"):
                in_table = "таблица ниш" in s.lower()
                header = []
                continue
            if not in_table or not s.startswith("|"):
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            if not header:
                header = [c.lower() for c in cells]
                continue
            row = dict(zip(header, cells))
            name = next((row[k] for k in row if "ниш" in k), cells[0] if cells else "")
            if not name or len(name) < 3:
                continue
            scores = {k: row[k] for k in row if k not in ("#",) and re.fullmatch(r"\d(?:[.,]\d)?", row[k] or "")}
            out.append({
                "kind": "niche",
                "title": f"Ниша Боливии: {clean(name)}",
                "body": "Оценки из ежедневного отчёта (1–5): " + ", ".join(f"{k} — {v}" for k, v in scores.items()) + f"\nОтчёт {date}, репозиторий artemgrand1/bolivia.",
                "niche": NICHE,
                "agent": "bolivia-market-daily",
                "evidence": [{"text": f"reports/{path.name}, таблица ниш"}],
                "tags": ["боливия", "оценка ниши"],
                "observed_at": date if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else None,
                "external_id": ext_id("niche", "", clean(name)),  # одна находка на нишу, оценки обновляются
                "data": {"file": f"reports/{path.name}", "scores": scores},
            })
    # по каждой нише — последняя оценка
    last: dict[str, dict] = {}
    for it in out:
        last[it["external_id"]] = it
    return list(last.values())


def collect() -> list[dict]:
    items = from_log() + from_reports()
    for it in items:
        for k in [k for k, v in it.items() if v is None]:
            del it[k]
    return items


def post(items: list[dict]) -> None:
    key = os.environ.get("TGI_HUB_KEY", "").strip()
    if not key:
        print("TGI_HUB_KEY не задан — отправка пропущена (добавьте секрет репозитория).")
        return
    saved = dup = 0
    for i in range(0, len(items), 50):
        req = urllib.request.Request(
            HUB_URL, data=json.dumps({"items": items[i:i + 50]}, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "Accept": "application/json",
                     "User-Agent": "bolivia-tgi-sync/1.0 (+https://github.com/artemgrand1/bolivia)"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            sys.exit(f"Data Hub ответил {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")
        saved += res.get("saved", 0)
        dup += sum(1 for x in res.get("items", []) if x.get("duplicate"))
    print(f"Отправлено в общий банк TraderGo Intelligence: {saved} (совпали с уже известными: {dup}).")


def main() -> None:
    items = collect()
    if "--post" in sys.argv:
        post(items)
    else:
        print(json.dumps({"items": items}, ensure_ascii=False, indent=2))
        print(f"# находок: {len(items)}", file=sys.stderr)


if __name__ == "__main__":
    main()
