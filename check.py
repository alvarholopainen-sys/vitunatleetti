"""Tarkistaa atleetti.fi:n Päivän veto -kategorian ja lähettää uudet postaukset Telegramiin."""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

FEED_URL = "https://atleetti.fi/category/paivan-veto/feed/"
PAGE_URL = "https://atleetti.fi/category/paivan-veto/"
STATE_FILE = "seen.json"
UA = {"User-Agent": "Mozilla/5.0 (paivanveto-botti)"}

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


def items_from_feed():
    """Palauttaa listan (otsikko, linkki) RSS-syötteestä, uusin ensin."""
    root = ET.fromstring(fetch(FEED_URL))
    out = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        if link:
            out.append((title, link))
    return out


def items_from_page():
    """Varasuunnitelma: etsii kategoriasivulta linkit, joiden tekstissä on 'Päivän veto'."""
    html = fetch(PAGE_URL)
    out, seen = [], set()
    for link, text in re.findall(r'<a[^>]+href="(https://atleetti\.fi/[^"#?]+)"[^>]*>(.*?)</a>', html, re.S):
        title = re.sub(r"<[^>]+>", "", text).strip()
        if "Päivän veto" in title and link not in seen:
            seen.add(link)
            out.append((title, link))
    return out


def send(text):
    data = urllib.parse.urlencode({"chat_id": CHAT_ID, "text": text, "disable_web_page_preview": "false"}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=data, timeout=30)


def main():
    try:
        items = items_from_feed()
    except Exception as e:
        print("Syöte ei toiminut, käytetään kategoriasivua:", e)
        items = []
    if not items:
        items = items_from_page()
    if not items:
        print("Postauksia ei löytynyt.")
        return

    first_run = not os.path.exists(STATE_FILE)
    seen = set() if first_run else set(json.load(open(STATE_FILE, encoding="utf-8")))

    if first_run:
        title, link = items[0]
        send(f"✅ Botti käynnissä. Uusin päivän veto:\n{title}\n{link}")
    else:
        for title, link in reversed(items):
            if link not in seen:
                send(f"🔔 Uusi päivän veto!\n{title}\n{link}")

    seen.update(link for _, link in items)
    json.dump(sorted(seen)[-200:], open(STATE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main()
