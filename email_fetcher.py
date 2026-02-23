"""
Gmail IMAP integration — fetches recent unread emails under the Mcgill-Outlook label.

Requires in .env:
  GMAIL_ADDRESS   — your Gmail address (henrytwolcott@gmail.com)
  GMAIL_APP_PASSWORD — 16-char App Password from Google Account > Security > App Passwords

Gmail must have IMAP enabled: Settings > See all settings > Forwarding and POP/IMAP > Enable IMAP
"""

import os
import imaplib
import email
import datetime as dt
from email.header import decode_header
from email.utils import parseaddr, parsedate_to_datetime


IMAP_HOST = "imap.gmail.com"
IMAP_PORT = 993
LABEL = "Mcgill-Outlook"
MAX_EMAILS = 20  # max to fetch per run


def _decode_str(value: str | bytes | None) -> str:
    """Decode an encoded email header string."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    parts = decode_header(value)
    decoded = []
    for fragment, charset in parts:
        if isinstance(fragment, bytes):
            decoded.append(fragment.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(fragment)
    return "".join(decoded)


def _get_body(msg: email.message.Message) -> str:
    """Extract plain-text body from a (possibly multipart) email."""
    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            cd = part.get("Content-Disposition", "")
            if ct == "text/plain" and "attachment" not in cd:
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    return payload.decode(charset, errors="replace").strip()
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            return payload.decode(charset, errors="replace").strip()
    return ""


def fetch_emails() -> dict:
    """
    Returns {
        "emails": [list of email dicts],
        "label": str,
        "generated_at": ISO timestamp,
        "error": str or None,
    }
    Each email: {"subject", "from", "date", "snippet", "unread"}
    """
    now = dt.datetime.now(dt.timezone.utc)

    address = os.getenv("GMAIL_ADDRESS")
    app_password = os.getenv("GMAIL_APP_PASSWORD")

    if not address or not app_password:
        return {
            "emails": [],
            "label": LABEL,
            "generated_at": now.isoformat(),
            "error": "GMAIL_ADDRESS or GMAIL_APP_PASSWORD not set in .env",
        }

    try:
        mail = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
        mail.login(address, app_password)

        # Gmail exposes labels as IMAP folders
        status, _ = mail.select(f'"{LABEL}"')
        if status != "OK":
            mail.logout()
            return {
                "emails": [],
                "label": LABEL,
                "generated_at": now.isoformat(),
                "error": f'Label "{LABEL}" not found or inaccessible. Check it exists in Gmail.',
            }

        # Fetch up to MAX_EMAILS most recent messages (read + unread)
        status, data = mail.search(None, "ALL")
        if status != "OK" or not data or not data[0]:
            mail.logout()
            return {
                "emails": [],
                "label": LABEL,
                "generated_at": now.isoformat(),
                "error": None,
            }

        all_ids = data[0].split()
        # Take the most recent MAX_EMAILS
        ids_to_fetch = all_ids[-MAX_EMAILS:][::-1]  # newest first

        # Also check which are unread
        status, unread_data = mail.search(None, "UNSEEN")
        unread_ids = set()
        if status == "OK" and unread_data and unread_data[0]:
            unread_ids = set(unread_data[0].split())

        emails = []
        for msg_id in ids_to_fetch:
            status, msg_data = mail.fetch(msg_id, "(RFC822)")
            if status != "OK" or not msg_data or not msg_data[0]:
                continue
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)

            subject = _decode_str(msg.get("Subject", "(No subject)"))
            from_raw = _decode_str(msg.get("From", ""))
            _, from_addr = parseaddr(from_raw)
            from_display = from_raw if from_raw else from_addr

            date_str = msg.get("Date", "")
            try:
                date_parsed = parsedate_to_datetime(date_str).isoformat()
            except Exception:
                date_parsed = date_str

            body = _get_body(msg)
            snippet = body[:300].replace("\n", " ").strip() if body else ""

            emails.append({
                "subject": subject,
                "from": from_display,
                "date": date_parsed,
                "snippet": snippet,
                "unread": msg_id in unread_ids,
            })

        mail.logout()

        return {
            "emails": emails,
            "label": LABEL,
            "generated_at": now.isoformat(),
            "error": None,
        }

    except imaplib.IMAP4.error as e:
        return {
            "emails": [],
            "label": LABEL,
            "generated_at": now.isoformat(),
            "error": f"IMAP error: {e}",
        }
    except Exception as e:
        return {
            "emails": [],
            "label": LABEL,
            "generated_at": now.isoformat(),
            "error": str(e),
        }
