"""
Google Calendar integration — fetches today's events and 7-day lookahead.

First-run: opens a browser for OAuth consent, saves token.json for future use.
"""

import os
import datetime as dt
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/tasks.readonly",
]

def _get_credentials() -> Credentials:
    """Load or refresh Google OAuth credentials."""
    creds_file = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
    token_file = os.getenv("GOOGLE_TOKEN_FILE", "token.json")

    creds = None
    if Path(token_file).exists():
        creds = Credentials.from_authorized_user_file(token_file, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(creds_file, SCOPES)
            creds = flow.run_local_server(port=0)
        Path(token_file).write_text(creds.to_json())

    return creds


def fetch_calendar_events() -> dict:
    """
    Returns {
        "today": [list of today's events],
        "upcoming": [events in next 7 days, excluding today],
        "generated_at": ISO timestamp
    }
    Each event: {"summary", "start", "end", "all_day", "location"}
    """
    try:
        creds = _get_credentials()
        service = build("calendar", "v3", credentials=creds)

        now = dt.datetime.now(dt.timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + dt.timedelta(days=1)
        week_end = today_start + dt.timedelta(days=7)

        ALLOWED_CALENDARS = {
            "H W", "Birthdays", "Classes", "Meetings", "Tasks",
            "Calendar", "Holidays in Canada",
        }
        CLASSES_CALENDAR = "Classes"
        MEETINGS_CALENDAR = "Meetings"
        # Classes: today + tomorrow only; everything else: full week
        tomorrow_end = today_start + dt.timedelta(days=2)

        calendar_list = service.calendarList().list().execute()
        calendars = [
            c for c in calendar_list.get("items", [])
            if c.get("summary", "") in ALLOWED_CALENDARS
        ]

        def _fetch(cal_id, time_min, time_max):
            result = (
                service.events()
                .list(
                    calendarId=cal_id,
                    timeMin=time_min.isoformat(),
                    timeMax=time_max.isoformat(),
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )
            return result.get("items", [])

        def _parse(event, calendar_name):
            start = event["start"].get("dateTime", event["start"].get("date", ""))
            end = event["end"].get("dateTime", event["end"].get("date", ""))
            all_day = "date" in event["start"] and "dateTime" not in event["start"]
            return {
                "summary": event.get("summary", "(No title)"),
                "start": start,
                "end": end,
                "all_day": all_day,
                "location": event.get("location", ""),
                "calendar": calendar_name,
            }

        seen = set()
        classes_events = []
        meetings_events = []
        general_events = []

        for cal in calendars:
            cal_id = cal["id"]
            cal_name = cal.get("summary", "")
            if cal_name == CLASSES_CALENDAR:
                # Fetch today + tomorrow only
                for e in _fetch(cal_id, today_start, tomorrow_end):
                    if e["id"] not in seen:
                        seen.add(e["id"])
                        classes_events.append(_parse(e, cal_name))
            elif cal_name == MEETINGS_CALENDAR:
                # Fetch full week
                for e in _fetch(cal_id, today_start, week_end):
                    if e["id"] not in seen:
                        seen.add(e["id"])
                        meetings_events.append(_parse(e, cal_name))
            else:
                # Fetch full week
                for e in _fetch(cal_id, today_start, week_end):
                    if e["id"] not in seen:
                        seen.add(e["id"])
                        general_events.append(_parse(e, cal_name))

        classes_events.sort(key=lambda e: e["start"])
        meetings_events.sort(key=lambda e: e["start"])
        general_events.sort(key=lambda e: e["start"])

        # Legacy fields kept for backwards compatibility
        today_events = [e for e in general_events if e["start"] < today_end.isoformat()]
        upcoming_events = [e for e in general_events if e["start"] >= today_end.isoformat()]

        # Fetch tasks from Google Tasks API
        tasks_service = build("tasks", "v1", credentials=creds)
        task_lists = tasks_service.tasklists().list().execute().get("items", [])
        pending_tasks = []
        for tl in task_lists:
            tasks = tasks_service.tasks().list(
                tasklist=tl["id"],
                showCompleted=False,
                showHidden=False,
            ).execute().get("items", [])
            for t in tasks:
                if t.get("status") == "needsAction":
                    due = t.get("due", "")
                    pending_tasks.append({
                        "title": t.get("title", "(No title)"),
                        "due": due[:10] if due else "",
                        "notes": t.get("notes", ""),
                    })

        pending_tasks.sort(key=lambda t: t["due"] or "9999")

        return {
            "classes": classes_events,
            "meetings": meetings_events,
            "general": general_events,
            "today": today_events,
            "upcoming": upcoming_events,
            "tasks": pending_tasks,
            "generated_at": now.isoformat(),
        }

    except FileNotFoundError:
        return {
            "classes": [],
            "meetings": [],
            "general": [],
            "today": [],
            "upcoming": [],
            "tasks": [],
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "error": "credentials.json not found. Complete the Google OAuth setup first.",
        }
    except Exception as e:
        return {
            "classes": [],
            "meetings": [],
            "general": [],
            "today": [],
            "upcoming": [],
            "tasks": [],
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "error": str(e),
        }
