import requests
from bs4 import BeautifulSoup
import os

# Configuration
URL = "https://www.wg-vorwaerts.de/leben-und-wohnen/wohnungsangebote/"
SEARCH_TEXT = "Wir bitten um Ihr Verständnis"

# Home Assistant notification config (set these as env vars or replace directly)
HOME_ASSISTANT_URL = os.environ.get("HA_URL", "https://home.gurkenbruehe.de")
HA_TOKEN = os.environ.get("HA_TOKEN", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiI2YTY2ODYyYTEzMDA0N2ZjYTEwYmM0OTExMTRjNjA4ZSIsImlhdCI6MTc2NDUwNzMxMCwiZXhwIjoyMDc5ODY3MzEwfQ.irFHdrscrrVEvQfA8bPenneRFWGBrD_hXaJeSnfUndA")
HA_NOTIFY_SERVICE = os.environ.get("HA_NOTIFY_SERVICE", "notify.mobile_app_your_device")

# Telegram notification config (set these as env vars)
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "8100938756:AAGspUilImbZT7cTxsIXy8F5SOfhRQe9YV0")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "332768312")
TELEGRAM_API_URL = os.environ.get("TELEGRAM_API_URL", "https://api.telegram.org")


def page_has_text(url, text):
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.content, "html.parser")
        return text in soup.get_text()
    except Exception as e:
        print(f"Error fetching page: {e}")
        return None


def send_ha_notification(message, url):
    api_url = f"{HOME_ASSISTANT_URL}/api/services/{HA_NOTIFY_SERVICE.replace('.', '/')}"
    headers = {
        "Authorization": f"Bearer {HA_TOKEN}",
        "Content-Type": "application/json",
    }
    data = {"message": message + f"\n{url}"}
    try:
        resp = requests.post(api_url, headers=headers, json=data, timeout=10)
        if resp.status_code == 200:
            print("Home Assistant notification sent!")
        else:
            print(f"Failed to send Home Assistant notification: {resp.status_code} {resp.text}")
    except Exception as e:
        print(f"Error sending Home Assistant notification: {e}")


def send_telegram_notification(message, url):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram configuration missing (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID); skipping Telegram notification.")
        return

    api_url = f"{TELEGRAM_API_URL}/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message + f"\n{url}",
    }
    try:
        resp = requests.post(api_url, json=data, timeout=10)
        if resp.status_code == 200:
            print("Telegram notification sent!")
        else:
            print(f"Failed to send Telegram notification: {resp.status_code} {resp.text}")
    except Exception as e:
        print(f"Error sending Telegram notification: {e}")


import time


def main():
    last_present = None
    while True:
        present = page_has_text(URL, SEARCH_TEXT)
        if present is False:
            if last_present is not False:
                message = "Wohnungsangebote-Seite ist wieder verfügbar!"
                send_ha_notification(message, URL)
                send_telegram_notification(message, URL)
            else:
                print("Text is still absent. No new notification.")
        elif present is True:
            print("Text is still present. No notification sent.")
        else:
            print("Could not determine page state.")
        last_present = present
        time.sleep(1800)  # 30 minutes


if __name__ == "__main__":
    main()
