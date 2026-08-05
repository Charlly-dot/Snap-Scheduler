# Snap Scheduler 👻

A desktop application for scheduling Snapchat messages, built with
CustomTkinter, Playwright, APScheduler, and SQLite.

> **A note on scope and risk.** Snap Scheduler automates the Snapchat Web
> *user interface* (no private/unofficial APIs). Automating a social
> platform's UI to send messages generally sits outside that platform's
> acceptable-use policy, and accounts used this way can be flagged or
> restricted. This project is built for personal use and as a portfolio
> piece demonstrating desktop app architecture, scheduling, and browser
> automation patterns — not for bulk or commercial messaging.

---

## Features

- Modern dark-themed desktop UI (CustomTkinter), with Dashboard, Compose,
  Scheduled Messages, Logs, and Settings pages
- Schedule one-off or recurring (daily/weekly/monthly) messages
- Background scheduling via APScheduler with a persistent job store
  (jobs survive app restarts)
- Playwright-driven Snapchat Web automation with retry logic and
  popup/timeout handling
- SQLite-backed storage for messages, settings, and logs
- Desktop notifications for send success/failure and scheduler state
- Rotating log files plus an in-app searchable log viewer
- Export/import schedules as JSON, database backup, settings export
- Keyboard shortcuts: `Ctrl+N` compose, `Ctrl+S` quick-save, `Ctrl+F`
  find in scheduled messages, `Ctrl+Q` quit

## Requirements

- Python 3.12+
- A Chromium browser (installed automatically by Playwright's setup step)
- An active Snapchat account you're authorized to use

## Installation

```bash
git clone <your-fork-url> SnapScheduler
cd SnapScheduler
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

## Running

```bash
python app.py
```

On first run, click **Start Scheduler** on the Dashboard. A Chromium
window will open to Snapchat Web — log in there once. The session is
stored in a local persistent browser profile (`.browser_profile/`) so
you won't need to log in again on future runs.

## How scheduling works

1. Compose a message and pick a recipient, date/time, optional delay,
   and recurrence.
2. The message is saved to SQLite and handed to `SchedulerService`,
   which registers an APScheduler `DateTrigger` job persisted to a
   SQLite job store (`database/jobs.sqlite`).
3. On app restart, `SchedulerService` reloads any `pending` messages
   from the database and re-registers jobs that aren't already in the
   job store, so nothing is lost if the app was closed.
4. When a job fires, `SchedulerService` hands off to `SnapchatBot` to
   perform the actual send, then updates the message's status
   (`sent`/`failed`) and fires a desktop notification.
5. Recurring messages automatically queue their next occurrence once
   the current one sends successfully.

## How browser automation works

`automation/snapchat_bot.py` wraps Playwright's sync API:

- Launches a **persistent browser context** so login sessions are reused
  across runs, the same way a normal browser remembers you.
- Waits for a logged-in state (rather than a fixed `sleep()`) before
  attempting to send.
- Opens the recipient's conversation via the search box, waits for the
  chat input to become visible, types the message, and sends it.
- Falls back from a "Send" button to pressing `Enter` if the button
  isn't found, and does a best-effort check that the input cleared
  after sending.
- Retries a configurable number of times on timeouts or transient
  failures, dismissing common popups (cookie banners, "not now"
  prompts) between attempts.
- Returns a `SendResult(success, error)` so the scheduler can update
  message status without needing to know automation internals.

## Project structure

```
SnapScheduler/
├── app.py                     # Entry point
├── requirements.txt
├── README.md
├── assets/                    # Icons / images (add your own)
├── config/
│   └── settings.py            # Paths, theme, constants, AppSettings
├── database/
│   ├── db_manager.py          # SQLite access layer
│   └── models.py              # ScheduledMessage, LogEntry dataclasses
├── scheduler/
│   └── job_scheduler.py       # APScheduler wrapper + recovery + recurrence
├── automation/
│   └── snapchat_bot.py        # Playwright automation of Snapchat Web
├── ui/
│   ├── main_window.py         # Root window, page routing, AppContext
│   ├── components/
│   │   ├── sidebar.py
│   │   └── edit_dialog.py
│   └── pages/
│       ├── dashboard.py
│       ├── compose.py
│       ├── scheduled_messages.py
│       ├── settings_page.py
│       └── logs_page.py
├── utils/
│   ├── logger.py               # Rotating file + DB-backed logging
│   ├── notifications.py        # plyer wrapper
│   ├── validators.py           # Form validation
│   ├── export_import.py        # JSON schedule export/import
│   ├── tray.py                 # Optional system tray (pystray)
│   └── updater.py              # Auto-update architecture placeholder
└── logs/                       # Rotating log files (created at runtime)
```

## Screenshots

_Add screenshots here once you've run the app:_

- `assets/screenshot_dashboard.png`
- `assets/screenshot_compose.png`
- `assets/screenshot_scheduled.png`

## Future improvements

- Real auto-update implementation (`utils/updater.py` is a stub)
- Multi-account support with per-account browser profiles
- Media attachments (image/video) in scheduled messages
- Calendar/agenda view of scheduled messages
- Unit + integration test suite (pytest, with a mocked `SnapchatBot`)
- Package as a standalone executable (PyInstaller) with a proper app icon

## License

For personal/portfolio use. Review Snapchat's Terms of Service before
using this against any production account.
