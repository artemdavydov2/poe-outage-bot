"""Стежить за дописами про ГПВ/ГАВ у каналі Полтаваобленерго і пише в Telegram.

Запуск: python bot.py            (бере сторінку t.me/s/poltavaoe)
        python bot.py page.html  (тест на збереженому HTML)
Змінні середовища: TG_TOKEN, TG_CHAT. Без них повідомлення лише друкуються.
"""
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://t.me/s/poltavaoe"
STATE = Path(__file__).with_name("state.json")
KEYWORDS = re.compile(r"\bС?Г[ПА]В\b")  # ГПВ, ГАВ, СГАВ


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def parse(page):
    """Повертає {номер_допису: текст} для дописів зі сторінки t.me/s/..."""
    posts = {}
    for chunk in page.split('data-post="')[1:]:
        post_id = chunk.split("/", 1)[1].split('"', 1)[0]
        m = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', chunk, re.S)
        if m:
            text = re.sub(r"<br\s*/?>", "\n", m.group(1))
            posts[post_id] = html.unescape(re.sub(r"<[^>]+>", "", text)).strip()
    return posts


def send(text):
    token, chat = os.environ.get("TG_TOKEN"), os.environ.get("TG_CHAT")
    if not (token and chat):
        print("--- повідомлення (TG_TOKEN/TG_CHAT не задані) ---\n" + text)
        return
    data = urllib.parse.urlencode({"chat_id": chat, "text": text[:4000]}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=30)


def main():
    page = Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else fetch(URL)
    posts = parse(page)
    if not posts:
        sys.exit("На сторінці не знайдено жодного допису: розмітка змінилась або сторінка не та.")
    found = {i: t for i, t in posts.items() if KEYWORDS.search(t)}

    first_run = not STATE.exists()
    seen = {} if first_run else json.loads(STATE.read_text(encoding="utf-8"))
    changed = [i for i in found if seen.get(i) != found[i]]
    if first_run:
        changed = changed[-1:]  # при першому запуску лише найновіший, щоб перевірити зв'язок

    for i in sorted(changed, key=int):
        note = "змінено допис" if i in seen else "новий допис"
        send(f"⚡ Полтаваобленерго, {note}:\n\n{found[i]}\n\nhttps://t.me/poltavaOE/{i}")

    STATE.write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Дописів на сторінці: {len(posts)}, про ГПВ/ГАВ: {len(found)}, надіслано: {len(changed)}")


if __name__ == "__main__":
    main()
