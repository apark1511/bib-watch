"""Bib watch: alerts you on Telegram when a bib appears on the race's resale marketplace.

Runs on GitHub Actions every few minutes. Uses only the Python standard library.

Modes (set with the MODE environment variable):
  check    (default) look at the marketplace and send an alert for any new listing
  test     send a test message, to prove Telegram works
  chat-id  print the chat IDs that have messaged your bot, to find yours
"""

import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser

RACE = "Hyundai Mitja Marató Barcelona 2027"
URL = ("https://inscripciones.rpmsports.es/en/event/"
       "hyundai-mitja-marato-barcelona-by-brooks-2027/transfer-registration")
STOP_AFTER = dt.date(2027, 2, 8)  # registration system closes Feb 7, 2027
HEARTBEAT_HOUR_UTC = 8            # daily "still watching" note, about 9:00 in Barcelona
FAIL_ALERT_AFTER = 6              # warn after this many failed checks in a row
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
UA = "Mozilla/5.0 (compatible; bib-watch/1.0)"


class MarketplaceParser(HTMLParser):
    """Collects the rows of the 'Available bibs' table (table.table-listados > tbody)."""

    def __init__(self):
        super().__init__()
        self.found_table = False
        self.in_table = self.in_tbody = self.in_row = self.in_cell = False
        self.rows, self.row, self.cell, self.links = [], [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table" and "table-listados" in (a.get("class") or ""):
            self.in_table = self.found_table = True
        elif self.in_table and tag == "tbody":
            self.in_tbody = True
        elif self.in_tbody and tag == "tr":
            self.in_row, self.row, self.links = True, [], []
        elif self.in_row and tag in ("td", "th"):
            self.in_cell, self.cell = True, []
        elif self.in_row and tag == "a" and a.get("href"):
            self.links.append(a["href"])

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.in_cell:
            self.row.append(" ".join("".join(self.cell).split()))
            self.in_cell = False
        elif tag == "tr" and self.in_row:
            self.rows.append({"cells": self.row, "links": self.links})
            self.in_row = False
        elif tag == "tbody" and self.in_tbody:
            self.in_tbody = False
        elif tag == "table" and self.in_table:
            self.in_table = False

    def handle_data(self, data):
        if self.in_cell:
            self.cell.append(data)


def parse_listings(html):
    """Return (table_found, listings). Each listing has ref, fee, amount, validation, link."""
    p = MarketplaceParser()
    p.feed(html)
    listings = []
    for r in p.rows:
        cells = [c for c in r["cells"]]
        if len([c for c in cells if c]) < 2:  # skip "no results" style rows
            continue
        cells += [""] * (4 - len(cells))
        link = urllib.parse.urljoin(URL, r["links"][0]) if r["links"] else URL
        listings.append({
            "id": cells[0] or " | ".join(cells),
            "ref": cells[0], "fee": cells[1], "amount": cells[2],
            "validation": cells[3], "link": link,
        })
    return p.found_table, listings


def fetch(url, tries=2):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                       "Accept-Language": "en"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(5 * (i + 1))
    raise last


def telegram(method, payload=None):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("[no TELEGRAM_BOT_TOKEN set] would call", method, payload or "")
        return None
    data = urllib.parse.urlencode(payload or {}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=data)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())


def send(text):
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not chat:
        print("[no TELEGRAM_CHAT_ID set] message would be:\n" + text)
        return
    telegram("sendMessage", {"chat_id": chat, "text": text,
                             "disable_web_page_preview": "true"})


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write("\n")


def describe(l):
    lines = [f"Ref: {l['ref']}" if l["ref"] else None,
             f"Fee type: {l['fee']}" if l["fee"] else None,
             f"Price: {l['amount']}" if l["amount"] else None,
             f"Needs validation: {l['validation']}" if l["validation"] else None]
    return "\n".join(x for x in lines if x)


def check():
    now = dt.datetime.now(dt.timezone.utc)
    if now.date() > STOP_AFTER:
        print("Past the registration deadline; nothing to do.")
        return
    state = load_state()
    try:
        found, listings = parse_listings(fetch(URL))
        if not found:
            raise RuntimeError("marketplace table not found (page layout may have changed)")
    except Exception as e:  # noqa: BLE001
        state["failures"] = state.get("failures", 0) + 1
        print("Check failed:", e)
        if state["failures"] == FAIL_ALERT_AFTER:
            send(f"⚠️ Bib watch: the last {FAIL_ALERT_AFTER} checks failed ({e}). "
                 f"Open the marketplace yourself to be safe:\n{URL}")
        save_state(state)
        return

    state["failures"] = 0
    seen = set(state.get("seen", []))
    current = {l["id"] for l in listings}
    new = [l for l in listings if l["id"] not in seen]
    print(f"{now:%Y-%m-%d %H:%M} UTC: {len(listings)} listing(s), {len(new)} new")

    if new:
        parts = [f"🏃 BIB AVAILABLE – {RACE}",
                 f"{len(new)} new listing(s). Claim fast: open the link, click the bib, "
                 "fill in your details and pay.", ""]
        for l in new:
            parts += [describe(l), l["link"], ""]
        if any(l["link"] != URL for l in new):
            parts.append(f"Marketplace: {URL}")
        send("\n".join(parts).strip())

    state["seen"] = sorted(current)
    today = now.date().isoformat()
    if now.hour >= HEARTBEAT_HOUR_UTC and state.get("heartbeat") != today:
        state["heartbeat"] = today
        send(f"✅ Bib watch is running. {len(listings)} bib(s) listed right now. "
             "Checking every few minutes.")
    save_state(state)


def main():
    mode = (os.environ.get("MODE") or "check").strip().lower()
    if mode == "test":
        send(f"✅ Bib watch test: Telegram alerts work. Watching {RACE}.")
    elif mode == "chat-id":
        res = telegram("getUpdates") or {}
        chats = {}
        for u in res.get("result", []):
            msg = u.get("message") or u.get("edited_message") or {}
            c = msg.get("chat") or {}
            if c.get("id"):
                chats[c["id"]] = c.get("first_name") or c.get("title") or ""
        if chats:
            for cid, name in chats.items():
                print(f"Chat ID: {cid}  ({name})")
        else:
            print("No messages found. Send your bot any message in Telegram, then run this again.")
    else:
        check()


if __name__ == "__main__":
    sys.exit(main())
