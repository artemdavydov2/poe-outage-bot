"""Надсилає в Telegram графік відключень вашої підчерги Полтаваобленерго, коли він змінюється.

Запуск: python bot.py            (живі дані)
        python bot.py data.json  (тест на збереженому файлі)
Змінні середовища: TG_TOKEN, TG_CHAT. Без них повідомлення лише друкуються.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

QUEUE = "1.2"  # ваша підчерга: 1.1 ... 6.2
DATA_URL = "https://raw.githubusercontent.com/findme88/poltava-outage-data/main/data/Poltavaoblenergo.json"
STATE = Path(__file__).with_name("state.json")
KYIV = ZoneInfo("Europe/Kyiv")
# Кожна година = дві половини: "+" світло є, "-" світла немає, "~" перемикання.
HALVES = {"yes": "++", "no": "--", "first": "-+", "second": "+-", "mfirst": "~+",
          "msecond": "-~", "mfirst_no": "~-", "yes_msecond": "+~", "maybe": "~~"}
MARKS = {"-": "🔴", "~": "🟡", "+": "🟢"}
WORDS = {"-": "немає", "~": "перехід", "+": "є світло"}
MONTHS = ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня",
          "серпня", "вересня", "жовтня", "листопада", "грудня"]


def human(dt):
    return f"{dt.day} {MONTHS[dt.month - 1]} {dt.year}"


def day_lines(hours):
    """Рядки графіка на день: '🔴 00:00-03:00 (3.0г) немає', порожній рядок після кожного 🟢."""
    s = "".join(HALVES.get(hours[str(h)], "~~") for h in range(1, 25))
    t = lambda i: f"{i // 2:02d}:{30 * (i % 2):02d}"
    lines = []
    for m in re.finditer(r"(.)\1*", s):
        c, a, b = m.group(1), m.start(), m.end()
        lines.append(f"{MARKS[c]} {t(a)}-{t(b)} ({(b - a) / 2:.1f}г) {WORDS[c]}")
        if c == "+" and b < len(s):
            lines.append("")
    return "\n".join(lines)


def schedules(data):
    """Повертає {дата: рядки графіка} для днів, які джерело підтвердило."""
    days = {datetime.fromtimestamp(int(ts), KYIV).strftime("%Y-%m-%d"): q
            for ts, q in data["fact"]["data"].items()}
    out = {}
    for day, meta in data["metadata"]["days"].items():
        if meta["status"] == "no_outages":
            out[day] = "🟢 Відключень не заплановано."
        elif meta["status"] == "scheduled" and day in days:
            out[day] = day_lines(days[day]["GPV" + QUEUE])
    return out


def send(text):
    token, chat = os.environ.get("TG_TOKEN"), os.environ.get("TG_CHAT")
    if not (token and chat):
        print("--- повідомлення (TG_TOKEN/TG_CHAT не задані) ---\n" + text)
        return
    data = urllib.parse.urlencode({"chat_id": chat, "text": text[:4000]}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=30)


def main():
    if len(sys.argv) > 1:
        raw = Path(sys.argv[1]).read_text(encoding="utf-8")
    else:
        req = urllib.request.Request(DATA_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
    data = json.loads(raw)
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    seen = state.get("gpv", {})  # у старому форматі state.json ключа gpv немає
    verified = datetime.fromisoformat(data["lastUpdated"].replace("Z", "+00:00")).astimezone(KYIV)
    now = datetime.now(KYIV)
    new = schedules(data)
    q, sub = QUEUE.split(".")
    for day in sorted(set(new) | set(seen)):
        if new.get(day) == seen.get(day):
            continue
        d = datetime.strptime(day, "%Y-%m-%d")
        if day in new:
            send(f"⏰ {now:%H:%M %d.%m.%Y}\n📍 Черга {q} / підчерга {sub}\n📅 Дата графіка: {human(d)}\n"
                 f"🕒 Звірено з сайтом: {human(verified)} {verified:%H:%M}\n\n📊 Графік на день:\n{new[day]}")
        elif day >= now.strftime("%Y-%m-%d"):
            send(f"⚠ Черга {QUEUE}: графік на {human(d)} джерело більше не підтверджує.")
    STATE.write_text(json.dumps({"gpv": new}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Днів у графіку: {len(new)}, звірено з сайтом: {verified:%d.%m %H:%M}")


if __name__ == "__main__":
    main()
