import os
import re
import json
import requests
from datetime import datetime, timezone, timedelta

TARGET_URL = "https://student.bsonline.lk/student/live_lessons"
COOKIE = os.environ.get("BSONLINE_COOKIE", "").strip()

if not COOKIE:
    print("Error: BSONLINE_COOKIE secret is missing!")
    exit(1)

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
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

    # Login page එකට redirect වෙලා නම් cookie expire වෙලා
    if "login" in response.url.lower() and "live_lessons" not in response.url.lower():
        print("Session cookie has expired! Update BSONLINE_COOKIE in GitHub Secrets.")
        exit(0)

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
            history.insert(0, {
                "zoom_link": latest_link,
                "updated_at": sl_time
            })
            history = history[:10]  # අන්තිම links 10 විතරක් තියාගන්න

        data = {
            "zoom_link": latest_link,
            "updated_at": sl_time,
            "history": history
        }

        with open("link.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        print(f"Found {len(cleaned_links)} link(s). Latest: {latest_link} | Changed: {changed}")
    else:
        print("No Zoom link found on the page right now.")

except Exception as e:
    print(f"Error: {e}")
