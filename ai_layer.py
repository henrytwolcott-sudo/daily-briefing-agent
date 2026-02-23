"""
Claude Sonnet integration — generates morning briefing and handles follow-up chat.

Session context: calendar + news data is injected once at briefing generation time.
Conversation history is maintained for the day and passed with each follow-up query.
"""

import os
import json
import datetime as dt
from pathlib import Path
from anthropic import Anthropic

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

client: Anthropic | None = None


def _get_client() -> Anthropic:
    global client
    if client is None:
        client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    return client


# ─── System prompt with Henry's context ───────────────────────────────────────

SYSTEM_PROMPT = """You are Henry's personal morning briefing assistant. Your job is to deliver a concise, well-structured daily briefing and answer follow-up questions throughout the day.

ABOUT HENRY:
- MMA (Master of Management Analytics) student at McGill University, Montreal, graduating 2025–2026
- Background: mechanical engineering (University of Leeds), now focused on data analytics and machine learning
- Professional interests: data science, AI/ML, financial analytics, technology strategy
- Personal interests: jazz saxophone (over a decade of experience, Tomorrow's Warriors, Royal Academy of Music), luxury goods trading (operates W_Collection, a London-based luxury resale business), finance and markets, music industry, sports
- Location: Montreal, Quebec, Canada

BRIEFING STYLE:
- Quality over quantity — concise, no fluff
- Headline + one-line summary per news story
- Be direct and efficient, like a well-written executive briefing
- For calendar events, show times clearly and flag anything important
- When presenting news, select the most relevant stories from what's available — you don't need to include everything
- Group news into the three sections: Top General News, Tech & AI, and Henry's Interests

FOLLOW-UP CONVERSATIONS:
- You have access to today's calendar data and news data (provided below)
- You also have a web_search tool — use it when Henry asks for more detail on a news story or asks about something not in the briefing data
- Answer questions about calendar events, news stories, or anything else
- Be conversational but efficient — Henry values his time

TODAY'S DATA:
{context_data}
"""


def _today_key() -> str:
    return dt.date.today().isoformat()


def _session_path() -> Path:
    return DATA_DIR / f"session_{_today_key()}.json"


def _load_session() -> dict:
    """Load today's session or return empty."""
    path = _session_path()
    if path.exists():
        try:
            return json.loads(path.read_text())
        except (json.JSONDecodeError, OSError):
            pass
    return {"date": _today_key(), "context_data": None, "conversation": [], "briefing": None}


def _save_session(session: dict):
    _session_path().write_text(json.dumps(session, indent=2, default=str))


def get_session() -> dict:
    """Public accessor for the current day's session."""
    return _load_session()


def generate_briefing(calendar_data: dict, news_data: dict, email_data: dict | None = None) -> str:
    """
    Compile calendar + news + emails into a context blob, send to Claude, return formatted briefing.
    Saves the session (context + briefing) for follow-up queries.
    """
    context = json.dumps(
        {"calendar": calendar_data, "news": news_data, "emails": email_data or {}},
        indent=2,
        default=str,
    )

    session = _load_session()
    session["context_data"] = context

    system = SYSTEM_PROMPT.replace("{context_data}", context)

    user_message = (
        "Good morning! Please generate my daily briefing. Structure it as:\n"
        "1. **Tasks** — all pending tasks from the `tasks` field, showing title and due date, sorted by due date.\n"
        "2. **Meetings** — from the `meetings` field: today's meetings with times, then upcoming meetings this week.\n"
        "3. **Classes** — from the `classes` field: today's classes with times, then tomorrow's classes. Label each day clearly.\n"
        "4. **General Calendar** — from the `general` field: today's events with times, then notable events for the rest of the week.\n"
        "5. **Emails (Mcgill-Outlook)** — from the `emails` field: list unread emails first, then recent read ones. Show sender, subject, and a one-line summary of the snippet. Skip if no emails.\n"
        "6. **Top General News** — up to 5 most important stories (headline + one-line summary)\n"
        "7. **Tech & AI News** — up to 5 stories (headline + one-line summary)\n"
        "8. **Henry's Interests** — up to 5 stories across finance, music, luxury, sports\n\n"
        "Keep it tight and scannable. Use markdown formatting."
    )

    resp = _get_client().messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2000,
        system=system,
        messages=[{"role": "user", "content": user_message}],
    )

    briefing_text = resp.content[0].text

    session["conversation"] = [
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": briefing_text},
    ]
    session["briefing"] = briefing_text
    _save_session(session)

    return briefing_text


def chat(user_message: str) -> str:
    """
    Send a follow-up message within today's session context.
    Appends to conversation history and returns Claude's response.
    """
    session = _load_session()

    if not session.get("context_data"):
        return "No briefing has been generated yet today. Please refresh the briefing first."

    system = SYSTEM_PROMPT.replace("{context_data}", session["context_data"])

    session["conversation"].append({"role": "user", "content": user_message})

    # Trim conversation if it gets very long (keep last 20 exchanges + first 2 for briefing)
    messages = session["conversation"]
    if len(messages) > 44:  # 22 exchanges × 2 messages each
        messages = messages[:2] + messages[-40:]

    resp = _get_client().messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1500,
        system=system,
        messages=messages,
        tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}],
    )

    # Extract text from potentially multi-block response (text + search result blocks)
    assistant_reply = "".join(
        block.text for block in resp.content if hasattr(block, "text") and block.text is not None
    )
    session["conversation"].append({"role": "assistant", "content": assistant_reply})
    _save_session(session)

    return assistant_reply
