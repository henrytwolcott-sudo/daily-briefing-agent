"""
NewsAPI integration — fetches headlines across three topic areas.

Free tier: 100 requests/day, articles from past month.
We make 3 requests per morning fetch (one per category).
"""

import os
import datetime as dt
import requests

NEWSAPI_BASE = "https://newsapi.org/v2"


def _fetch_headlines(params: dict) -> list[dict]:
    """Generic NewsAPI request. Returns list of {title, source, url, description}."""
    api_key = os.getenv("NEWSAPI_KEY", "")
    if not api_key:
        return []

    params["apiKey"] = api_key
    params["pageSize"] = params.get("pageSize", 10)
    params["language"] = "en"

    try:
        resp = requests.get(f"{NEWSAPI_BASE}/top-headlines", params=params, timeout=15)
        if resp.status_code != 200:
            # Fall back to /everything for topic queries
            resp = requests.get(f"{NEWSAPI_BASE}/everything", params=params, timeout=15)
        data = resp.json()
        articles = data.get("articles", [])
        return [
            {
                "title": a.get("title", ""),
                "source": a.get("source", {}).get("name", ""),
                "url": a.get("url", ""),
                "description": a.get("description", "") or "",
            }
            for a in articles
            if a.get("title") and "[Removed]" not in a.get("title", "")
        ]
    except Exception as e:
        return [{"title": f"Error fetching news: {e}", "source": "", "url": "", "description": ""}]


def fetch_news() -> dict:
    """
    Returns {
        "general": [...],
        "tech_ai": [...],
        "interests": [...],
        "generated_at": ISO timestamp
    }
    """
    # 1. Top general headlines
    general = _fetch_headlines({"category": "general", "pageSize": 10, "country": "us"})

    # 2. Tech & AI — use /everything for better coverage
    api_key = os.getenv("NEWSAPI_KEY", "")
    tech_ai = []
    if api_key:
        try:
            params = {
                "apiKey": api_key,
                "q": "artificial intelligence OR machine learning OR tech industry",
                "sortBy": "publishedAt",
                "pageSize": 10,
                "language": "en",
            }
            resp = requests.get(f"{NEWSAPI_BASE}/everything", params=params, timeout=15)
            data = resp.json()
            tech_ai = [
                {
                    "title": a.get("title", ""),
                    "source": a.get("source", {}).get("name", ""),
                    "url": a.get("url", ""),
                    "description": a.get("description", "") or "",
                }
                for a in data.get("articles", [])
                if a.get("title") and "[Removed]" not in a.get("title", "")
            ]
        except Exception:
            pass

    # 3. Henry's interest areas — finance, music, luxury, sports
    interests = []
    if api_key:
        try:
            params = {
                "apiKey": api_key,
                "q": "financial markets OR music industry OR luxury goods OR LVMH OR sports",
                "sortBy": "publishedAt",
                "pageSize": 10,
                "language": "en",
            }
            resp = requests.get(f"{NEWSAPI_BASE}/everything", params=params, timeout=15)
            data = resp.json()
            interests = [
                {
                    "title": a.get("title", ""),
                    "source": a.get("source", {}).get("name", ""),
                    "url": a.get("url", ""),
                    "description": a.get("description", "") or "",
                }
                for a in data.get("articles", [])
                if a.get("title") and "[Removed]" not in a.get("title", "")
            ]
        except Exception:
            pass

    return {
        "general": general[:10],
        "tech_ai": tech_ai[:10],
        "interests": interests[:10],
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
