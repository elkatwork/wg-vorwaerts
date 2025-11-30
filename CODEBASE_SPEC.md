# wg-vorwaerts Codebase Specification

## Overview

This repository contains a single Python script, `wg_vorwaerts_monitor.py`, that periodically monitors the WG Vorwärts apartment offers web page and sends a Home Assistant notification when the page content changes in a specific way.

The primary use case is to detect when a maintenance/placeholder text disappears from the offers page, which suggests that new apartment offers might be available again.

## Components

### `wg_vorwaerts_monitor.py`

#### Purpose
- Poll a configured URL at regular intervals.
- Check if a given text snippet is present in the page body.
- Notify a Home Assistant instance when the text becomes absent after previously being present.

#### Key Constants
- `URL` (str):
  - Default: `"https://www.wg-vorwaerts.de/leben-und-wohnen/wohnungsangebote/"`
  - The page to monitor.
- `SEARCH_TEXT` (str):
  - Default: `"Wir bitten um Ihr Verständnis"`
  - The text whose presence/absence indicates the page status.
- `HOME_ASSISTANT_URL` (str):
  - Source: environment variable `HA_URL`, default `"https://home.gurkenbruehe.de"`.
  - Base URL of the Home Assistant instance.
- `HA_TOKEN` (str):
  - Source: environment variable `HA_TOKEN`, default is a hard-coded long-lived access token string.
  - Used as Bearer token for Home Assistant REST API auth.
- `HA_NOTIFY_SERVICE` (str):
  - Source: environment variable `HA_NOTIFY_SERVICE`, default `"notify.mobile_app_your_device"`.
  - Name of the Home Assistant notify service to call.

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
  - On success (`status_code == 200`), prints `"Notification sent!"`.
  - On non-200 response, prints `"Failed to send notification: {status_code} {resp.text}"`.
  - On exceptions, prints `"Error sending notification: {e}"`.

##### `main() -> None`
- **Responsibility**: Run the monitoring loop.
- **Logic**:
  - Initializes `last_present = None`.
  - Enters an infinite `while True` loop:
    1. Calls `present = page_has_text(URL, SEARCH_TEXT)`.
    2. If `present is False` (text absent):
       - If `last_present is not False` (i.e., first time seeing it absent), call:
         - `send_ha_notification("Wohnungsangebote-Seite ist wieder verfügbar!", URL)`.
       - Else (still absent), print `"Text is still absent. No new notification."`.
    3. Elif `present is True` (text present):
       - Print `"Text is still present. No notification sent."`.
    4. Else (`present is None`):
       - Print `"Could not determine page state."`.
    5. Update `last_present = present`.
    6. Sleep for 300 seconds (5 minutes) using `time.sleep(300)`.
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

- `HA_URL`:
  - Base URL of Home Assistant, including scheme (e.g., `https://home.example.com`).
  - Default: `https://home.gurkenbruehe.de`.
- `HA_TOKEN`:
  - Long-lived access token for Home Assistant REST API.
  - Default: hard-coded token string in the script (should be overridden in production).
- `HA_NOTIFY_SERVICE`:
  - Notify service entity id, e.g. `notify.mobile_app_<device_name>`.
  - Default: `notify.mobile_app_your_device`.

Optionally, `URL` and `SEARCH_TEXT` can be modified in the source to monitor a different page or text.

## Usage

```bash
python wg_vorwaerts_monitor.py
```

- Ensure the Python dependencies are installed.
- Ensure the Home Assistant URL, token, and notification service are correctly configured (via environment variables or constant overrides in the file).

## Error Handling and Limitations

- Network/HTTP/parse errors in `page_has_text` and failures in `send_ha_notification` are logged via `print` to stdout/stderr only; there is no retry/backoff beyond the 5-minute loop interval.
- The in-memory `last_present` flag means that after a restart:
  - If the text is already absent, a notification will be sent once on the next check, even if the state changed before the restart.
- The default embedded `HA_TOKEN` is sensitive and should generally be removed or overridden via environment variables in a real deployment.
