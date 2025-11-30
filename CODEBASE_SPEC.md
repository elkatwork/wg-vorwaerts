# wg-vorwaerts Codebase Specification

## Overview

This repository contains a single Python script, `wg_vorwaerts_monitor.py`, that periodically monitors the WG Vorwärts apartment offers web page and sends notifications when the page content changes in a specific way.

The primary use case is to detect when a maintenance/placeholder text disappears from the offers page, which suggests that new apartment offers might be available again.

Notifications are delivered via:
- Home Assistant (REST API `notify` service).
- A Telegram chat bot (Telegram Bot API).

## Components

### `wg_vorwaerts_monitor.py`

#### Purpose
- Poll a configured URL at regular intervals.
- Check if a given text snippet is present in the page body.
- Notify a Home Assistant instance when the text becomes absent after previously being present.
- Additionally, send a notification to a Telegram chat via a bot when the text becomes absent after previously being present.

#### Key Constants
- `URL` (str):
  - Default: `"https://www.wg-vorwaerts.de/leben-und-wohnen/wohnungsangebote/"`
  - The page to monitor.
- `SEARCH_TEXT` (str):
  - Default: `"Wir bitten um Ihr Verständnis"`
  - The text whose presence/absence indicates the page status.

##### Home Assistant-related Constants
- `HOME_ASSISTANT_URL` (str):
  - Source: environment variable `HA_URL`, default `"https://home.gurkenbruehe.de"`.
  - Base URL of the Home Assistant instance.
- `HA_TOKEN` (str):
  - Source: environment variable `HA_TOKEN`, default is a hard-coded long-lived access token string.
  - Used as Bearer token for Home Assistant REST API auth.
- `HA_NOTIFY_SERVICE` (str):
  - Source: environment variable `HA_NOTIFY_SERVICE`, default `"notify.mobile_app_your_device"`.
  - Name of the Home Assistant notify service to call.

##### Telegram-related Constants
- `TELEGRAM_BOT_TOKEN` (str):
  - Source: environment variable `TELEGRAM_BOT_TOKEN`.
  - Token for the Telegram bot used to send messages.
- `TELEGRAM_CHAT_ID` (str or int):
  - Source: environment variable `TELEGRAM_CHAT_ID`.
  - Identifier of the chat (user or group) that receives notifications.
- `TELEGRAM_API_URL` (str, optional):
  - Source: environment variable `TELEGRAM_API_URL`, default `"https://api.telegram.org"`.
  - Base URL of the Telegram Bot API.

#### Functions

##### `page_has_text(url: str, text: str) -> bool | None`
- **Responsibility**: Fetch a web page and check whether the given text occurs in its full text content.
- **Behavior**:
  - Performs an HTTP GET using `requests.get(url, timeout=10)`.
  - Calls `resp.raise_for_status()` to fail on non-2xx status codes.
  - Parses the response body with `BeautifulSoup(..., "html.parser")` and extracts full text via `soup.get_text()`.
  - Returns `True` if `text` is a substring of the page text, `False` otherwise.
  - On any exception (network errors, invalid HTTP status, HTML parsing issues, etc.), prints an error message and returns `None`.

##### `send_ha_notification(message: str, url: str) -> None`
- **Responsibility**: Send a notification via a Home Assistant `notify` service.
- **Behavior**:
  - Builds the service URL: `f"{HOME_ASSISTANT_URL}/api/services/{HA_NOTIFY_SERVICE.replace('.', '/')}"`.
  - Uses HTTP POST with headers:
    - `Authorization: Bearer {HA_TOKEN}`
    - `Content-Type: application/json`
  - JSON payload:
    - `{"message": message + "\n" + url}`
  - On success (`status_code == 200`), prints `"Home Assistant notification sent!"`.
  - On non-200 response, prints `"Failed to send Home Assistant notification: {status_code} {resp.text}"`.
  - On exceptions, prints `"Error sending Home Assistant notification: {e}"`.

##### `send_telegram_notification(message: str, url: str) -> None`
- **Responsibility**: Send a notification message to a configured Telegram chat using a bot.
- **Behavior**:
  - If either `TELEGRAM_BOT_TOKEN` or `TELEGRAM_CHAT_ID` is missing, prints a message and returns without sending.
  - Builds the endpoint URL using the bot token: `f"{TELEGRAM_API_URL}/bot{TELEGRAM_BOT_TOKEN}/sendMessage"`.
  - Uses HTTP POST with JSON payload:
    - `{"chat_id": TELEGRAM_CHAT_ID, "text": message + "\n" + url}`
  - On success (`status_code == 200`), prints `"Telegram notification sent!"`.
  - On non-200 response, prints `"Failed to send Telegram notification: {status_code} {resp.text}"`.
  - On exceptions, prints `"Error sending Telegram notification: {e}"`.

##### `main() -> None`
- **Responsibility**: Run the monitoring loop.
- **Logic**:
  - Initializes `last_present = None`.
  - Enters an infinite `while True` loop:
    1. Calls `present = page_has_text(URL, SEARCH_TEXT)`.
    2. If `present is False` (text absent):
       - If `last_present is not False` (i.e., first time seeing it absent), it:
         - Sets `message = "Wohnungsangebote-Seite ist wieder verfügbar!"`.
         - Calls `send_ha_notification(message, URL)`.
         - Calls `send_telegram_notification(message, URL)`.
       - Else (still absent), prints `"Text is still absent. No new notification."`.
    3. Elif `present is True` (text present):
       - Prints `"Text is still present. No notification sent."`.
    4. Else (`present is None`):
       - Prints `"Could not determine page state."`.
    5. Updates `last_present = present`.
    6. Sleeps for 1800 seconds (30 minutes) using `time.sleep(1800)`.
- **Startup**:
  - When executed as a script (`if __name__ == "__main__"`), `main()` is called.

## Execution Model

- The script is designed to run continuously (e.g., as a systemd service, Docker container, cron job with `while` loop, or similar supervisor).
- It polls every 5 minutes and uses in-memory state (`last_present`) to determine whether to send a notification when the monitored text transitions from present to absent.
- The state is not persisted; restarts reset `last_present` to `None`.

## Dependencies

- Python 3.x.
- Third-party libraries:
  - `requests`
  - `beautifulsoup4` (for `bs4.BeautifulSoup`)

Example `pip` install:

```bash
pip install requests beautifulsoup4
```

## Configuration

Configuration is primarily via environment variables, with fallbacks to sensible defaults for development/testing.

### Home Assistant Configuration

- `HA_URL`:
  - Base URL of Home Assistant, including scheme (e.g., `https://home.example.com`).
  - Default: `https://home.gurkenbruehe.de`.
- `HA_TOKEN`:
  - Long-lived access token for Home Assistant REST API.
  - Default: hard-coded token string in the script (should be overridden in production).
- `HA_NOTIFY_SERVICE`:
  - Notify service entity id, e.g. `notify.mobile_app_<device_name>`.
  - Default: `notify.mobile_app_your_device`.

### Telegram Configuration

- `TELEGRAM_BOT_TOKEN`:
  - Token for the Telegram bot that sends notifications.
  - Required for Telegram integration.
- `TELEGRAM_CHAT_ID`:
  - Target chat id (user or group) that should receive notifications.
  - Required for Telegram integration.
- `TELEGRAM_API_URL` (optional):
  - Base URL of the Telegram Bot API.
  - Default: `https://api.telegram.org`.

Optionally, `URL` and `SEARCH_TEXT` can be modified in the source to monitor a different page or text.

## Usage

```bash
python wg_vorwaerts_monitor.py
```

- Ensure the Python dependencies are installed.
- Ensure the Home Assistant URL, token, and notification service are correctly configured (via environment variables or constant overrides in the file).
- For Telegram notifications, set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in the environment.

## Error Handling and Limitations

- Network/HTTP/parse errors in `page_has_text` and failures in `send_ha_notification` / `send_telegram_notification` are logged via `print` to stdout/stderr only; there is no retry/backoff beyond the 5-minute loop interval.
- The in-memory `last_present` flag means that after a restart:
  - If the text is already absent, a notification will be sent once on the next check, even if the state changed before the restart.
- The default embedded `HA_TOKEN` is sensitive and should generally be removed or overridden via environment variables in a real deployment.
- Telegram configuration secrets (bot token, chat id) must also be treated as sensitive and should be provided via environment variables or a secure secret store.
