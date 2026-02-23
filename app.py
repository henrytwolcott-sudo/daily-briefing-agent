"""
Morning Briefing App — Flask Backend

Routes:
  GET  /              → Serve the frontend
  POST /api/briefing  → Fetch data + generate briefing (or return cached for today)
  POST /api/chat      → Send a follow-up message
  GET  /api/status    → Check if today's briefing exists
"""

import os
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv

load_dotenv()

from calendar_fetcher import fetch_calendar_events
from news_fetcher import fetch_news
from email_fetcher import fetch_emails
from ai_layer import generate_briefing, chat, get_session

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/status")
def status():
    """Check if today's briefing has already been generated."""
    session = get_session()
    return jsonify({
        "has_briefing": session.get("briefing") is not None,
        "date": session.get("date"),
        "message_count": len(session.get("conversation", [])) // 2,
    })


@app.route("/api/briefing", methods=["POST"])
def briefing():
    """
    Generate (or regenerate) the morning briefing.
    Query param ?force=true to regenerate even if one exists for today.
    """
    force = request.args.get("force", "false").lower() == "true"
    session = get_session()

    if session.get("briefing") and not force:
        return jsonify({"briefing": session["briefing"], "cached": True})

    # Fetch fresh data
    calendar_data = fetch_calendar_events()
    news_data = fetch_news()
    email_data = fetch_emails()

    try:
        briefing_text = generate_briefing(calendar_data, news_data, email_data)
        return jsonify({"briefing": briefing_text, "cached": False})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/chat", methods=["POST"])
def chat_endpoint():
    """Send a follow-up message to Claude with today's context."""
    data = request.get_json()
    message = data.get("message", "").strip()

    if not message:
        return jsonify({"error": "Empty message"}), 400

    try:
        reply = chat(message)
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5001)
