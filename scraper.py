import json
import os
import re
from datetime import datetime, timedelta, timezone
import requests

TARGET_URL = "https://student.bsonline.lk/student/live_lessons"
COOKIE = os.environ.get("BSONLINE_COOKIE", "").strip()
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
NOTIFY_OK = os.environ.get("NOTIFY_OK", "").strip().lower() == "true"


def send_telegram(message: str) -> None:
  if not TG_TOKEN or not TG_CHAT_ID:
    print("Telegram secrets missing; skipping notification.")
    return
  try:
    url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
    payload = {
        "chat_id": TG_CHAT_ID,
        "text": message,
        "disable_web_page_preview": True,
    }
    res = requests.post(url, json=payload, timeout=15)
    if res.status_code != 200:
      print(f"Telegram send failed: {res.status_code} {res.text}")
  except Exception as err:
    print(f"Telegram error: {err}")


if not COOKIE:
  msg = "⚠️ BSONLINE_COOKIE secret is missing in GitHub Secrets!"
  print(f"Error: {msg}")
  send_telegram(msg)
  exit(1)

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML,"
        " like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Cookie": COOKIE,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def load_existing():
  if os.path.exists("link.json"):
    try:
      with open("link.json", "r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, dict):
          data.setdefault("zoom_link", "")
          data.setdefault("updated_at", "")
          data.setdefault("history", [])
          return data
    except Exception:
      pass
  return {"zoom_link": "", "updated_at": "", "history": []}


try:
  response = requests.get(TARGET_URL, headers=headers, timeout=20)
  html_content = response.text

  # Login page එකට redirect වෙලා නම් හෝ 401/403 නම් cookie expire වෙලා
  if (
      response.status_code in [401, 403]
      or (
          "login" in response.url.lower()
          and "live_lessons" not in response.url.lower()
      )
      or (
          "enter mobile" in html_content.lower()
          or "otp" in html_content.lower()
      )
  ):
    msg = (
        "🚨 BSOnline Session Expired!\n"
        "BSONLINE_COOKIE එක GitHub Secrets වලට update කරන්න.\n"
        "Repo: mevindu2008acc/learn"
    )
    print(f"ERROR: {msg}")
    send_telegram(msg)
    exit(1)  # GitHub Action එක fail කරලා email + Telegram alert එවනවා

  # Zoom links සියල්ල හොයාගන්න (zoom.us/j/... හෝ zoom.us/my/... හෝ zoom.us/wc/...)
  raw_links = re.findall(
      r'https?://[^\s"\'<>]*zoom\.us/(?:j|my|wc/join)/[^\s"\'<>]+',
      html_content,
      flags=re.IGNORECASE,
  )

  cleaned_links = []
  for link in raw_links:
    link = link.replace("&amp;", "&").rstrip(".,);\"'")
    if link not in cleaned_links:
      cleaned_links.append(link)

  sl_now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
  sl_time = sl_now.strftime("%Y-%m-%d %I:%M %p")

  existing = load_existing()

  if cleaned_links:
    latest_link = cleaned_links[-1]  # අලුත්ම link එක (පිටුවේ අවසානයට එන එක)
    changed = latest_link != existing.get("zoom_link", "")

    history = existing.get("history", [])
    if changed:
      history.insert(0, {"zoom_link": latest_link, "updated_at": sl_time})
      history = history[:10]  # අන්තිම links 10 විතරක් තියාගන්න

    data = {"zoom_link": latest_link, "updated_at": sl_time, "history": history}

    with open("link.json", "w", encoding="utf-8") as f:
      json.dump(data, f, indent=2, ensure_ascii=False)

    print(
        f"Found {len(cleaned_links)} link(s). Latest: {latest_link} | Changed:"
        f" {changed}"
    )

    if changed:
      send_telegram(f"🔴 New Live Zoom Link!\n\n{latest_link}\n\n🕒 {sl_time}")

    if NOTIFY_OK:
      send_telegram(
          f"✅ BSOnline Session Active!\n\n"
          f"🔗 Latest Link: {latest_link}\n"
          f"🕒 {sl_time}"
      )
  else:
    print("No Zoom link found on the page right now.")
    if NOTIFY_OK:
      send_telegram(
          f"✅ BSOnline Session Active!\n\n"
          f"ℹ️ දැනට live Zoom link එකක් page එකේ නැහැ.\n"
          f"🕒 {sl_time}"
      )

except SystemExit:
  raise
except Exception as e:
  print(f"Error: {e}")
  exit(1)
