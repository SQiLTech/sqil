"""Entity extraction and optional response formatting helpers for SQiL."""

import os
import re
from typing import List, Optional, Tuple
import pandas as pd
import requests

COUNTRY_ALIASES = {
    "australia": "au", "au": "au", "melbourne": "au", "sydney": "au",
    "united states": "us", "usa": "us", "us": "us", "america": "us",
    "united kingdom": "gb", "uk": "gb", "gb": "gb", "britain": "gb",
    "germany": "de", "de": "de", "berlin": "de",
    "india": "in", "in": "in", "bengaluru": "in", "bangalore": "in",
    "south africa": "za", "za": "za", "johannesburg": "za",
    "canada": "ca", "ca": "ca", "toronto": "ca",
}

def extract_entities(question: str, postings: pd.DataFrame, skills: pd.DataFrame) -> Tuple[str, Optional[str], List[str], str]:
    """Extract country code, canonical role, skill names, and tier from user text."""
    q_low = question.lower()
    country = "ALL"
    for alias, code in COUNTRY_ALIASES.items():
        if re.search(rf"\\b{re.escape(alias)}\\b", q_low):
            country = code
            break
    tier = "ALL"
    if re.search(r"\\b(intern|internship|vacation)\\b", q_low):
        tier = "internship"
    elif re.search(r"\\b(junior|graduate|grad|entry)\\b", q_low):
        tier = "junior"
    elif re.search(r"\\b(senior|lead|principal)\\b", q_low):
        tier = "senior"
    matched_role = None
    for r_name in sorted(postings["canonical_role"].unique(), key=len, reverse=True):
        if r_name.lower() in q_low:
            matched_role = r_name
            break
    matched_skills = []
    for s_name in skills["name"].unique():
        flags = 0 if s_name == "R" else re.IGNORECASE
        if re.search(rf"\\b{re.escape(s_name)}\\b", question, flags):
            matched_skills.append(s_name)
    return country, matched_role, sorted(set(matched_skills)), tier

def polish_with_gemini(question: str, factual_summary: str) -> Optional[str]:
    """Optionally refine tool output via Gemini free tier when GEMINI_API_KEY is set."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = "https://" + "https://googleapis.com" + "/v1beta/models/gemini-2.0-flash:generateContent"
    prompt = (
        "Rewrite the verified database output below into a concise 2-sentence answer. "
        "Never invent numbers and never use em dashes.\n"
        f"Question: {question}\nFacts: {factual_summary}"
    )
    try:
        resp = requests.post(url, params={"key": api_key}, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=12)
        resp.raise_for_status()
        cands = resp.json().get("candidates", [])
        if cands:
            txt = cands[0]["content"]["parts"][0]["text"].strip()
            return txt.replace("\u2014", "-").replace("\u2013", "-")
    except Exception:
        return None
    return None
