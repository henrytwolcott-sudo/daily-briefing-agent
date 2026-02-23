# Morning Briefing — Phase 1

A personal daily briefing app that aggregates Google Calendar events and curated news, presented via an AI-powered chat interface using Claude Sonnet.

## Project Structure

```
morning-briefing/
├── app.py                  # Flask backend — routes + server
├── calendar_fetcher.py     # Google Calendar API integration
├── news_fetcher.py         # NewsAPI integration
├── ai_layer.py             # Claude Sonnet — briefing generation + chat
├── templates/
│   └── index.html          # Frontend HTML
├── static/
│   ├── style.css           # Styles
│   └── app.js              # Frontend logic
├── data/                   # Auto-created — stores daily session JSON files
├── .env.example            # Environment variable template
├── .gitignore
├── requirements.txt
└── README.md
```

## Setup Guide

### 1. Python Environment

```bash
cd morning-briefing
python3 -m venv briefing-env
source briefing-env/bin/activate
pip install -r requirements.txt
```

### 2. Environment Variables

```bash
cp .env.example .env
```

Then fill in your API keys in `.env` (see sections below).

### 3. Anthropic API Key

1. Go to [console.anthropic.com](https://console.anthropic.com/)
2. Create an API key
3. Add to `.env`:
   ```
   ANTHROPIC_API_KEY=sk-ant-your-key-here
   ```

### 4. NewsAPI Key

1. Go to [newsapi.org](https://newsapi.org/) and create a free account
2. Copy your API key
3. Add to `.env`:
   ```
   NEWSAPI_KEY=your-key-here
   ```

Free tier: 100 requests/day — more than enough for once-daily use.

### 5. Google Calendar OAuth Setup

This is the most involved step, but it's one-time only.

**a) Create a Google Cloud Project:**
1. Go to [console.cloud.google.com](https://console.cloud.google.com/)
2. Create a new project (e.g. "Morning Briefing")
3. In the sidebar, go to **APIs & Services → Library**
4. Search for "Google Calendar API" and **Enable** it

**b) Configure OAuth Consent Screen:**
1. Go to **APIs & Services → OAuth consent screen**
2. Choose **External** user type
3. Fill in the required fields (app name, your email)
4. Under **Scopes**, add `https://www.googleapis.com/auth/calendar.readonly`
5. Under **Test users**, add your own Gmail address
6. Save

**c) Create OAuth Credentials:**
1. Go to **APIs & Services → Credentials**
2. Click **Create Credentials → OAuth 2.0 Client ID**
3. Application type: **Desktop app**
4. Download the JSON file
5. Rename it to `credentials.json` and place it in the project root

**d) First Run:**
The first time you run the app, it will open a browser window asking you to authorize access. Sign in with your Google account and grant calendar read access. A `token.json` file will be saved automatically for future runs.

### 6. Run the App

```bash
source briefing-env/bin/activate
python app.py
```

Open [http://localhost:5000](http://localhost:5000) in your browser.

## Daily Usage

- **Morning:** Open the tab → briefing generates automatically (calendar + news + Claude summary)
- **Throughout the day:** Type follow-up questions in the chat bar (e.g. "What time is my first meeting?", "Tell me more about that AI story")
- **Refresh:** Click the refresh button to regenerate with fresh data
- **Session persists:** Close and reopen the tab — your conversation is preserved for the day
- **Resets daily:** Each morning, fresh data is fetched and a new session starts

## Architecture Notes

- **Data fetching** is cleanly separated from the delivery layer (Flask routes). This makes the Phase 2 Telegram swap straightforward — the same `calendar_fetcher`, `news_fetcher`, and `ai_layer` modules are reused.
- **Session persistence** uses a JSON file per day in `data/`. Conversation history is trimmed if it exceeds ~20 exchanges to keep token costs low.
- **Cost:** With Claude Sonnet and this context structure, expect ~$0.01–0.05/day depending on chat usage.

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `credentials.json not found` | Complete Google OAuth setup (step 5 above) |
| `Token has been expired or revoked` | Delete `token.json` and re-run — it will re-auth |
| NewsAPI returns empty results | Check your API key; free tier only works from `localhost` |
| Claude API error | Verify your Anthropic key has credits loaded |
