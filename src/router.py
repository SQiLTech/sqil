"""Deterministic entity extraction and scope guardrails for SQiL queries."""

import re
from typing import List, Optional, Tuple
import pandas as pd

COUNTRY_ALIASES = {
    "australia": "au", "au": "au", "melbourne": "au", "sydney": "au",
    "united states": "us", "usa": "us", "us": "us", "america": "us",
    "united kingdom": "gb", "uk": "gb", "gb": "gb", "britain": "gb",
    "germany": "de", "de": "de", "berlin": "de",
    "india": "in", "in": "in", "bengaluru": "in", "bangalore": "in",
    "south africa": "za", "za": "za", "johannesburg": "za",
    "canada": "ca", "ca": "ca", "toronto": "ca",
}

IN_SCOPE_KEYWORDS = {
    "role", "roles", "job", "jobs", "demand", "skill", "skills", "learn", "next",
    "python", "sql", "aws", "docker", "engineer", "analyst", "scientist", "developer",
    "security", "cloud", "internship", "junior", "senior", "australia", "us", "germany",
    "india", "uk", "canada", "south africa", "compare", "match", "coverage", "trend",
}

def is_question_in_scope(question: str) -> bool:
    """Return True only when the prompt relates to CS roles, skills, or hiring data."""
    tokens = set(re.findall(r"[a-z0-9+#.]+", question.lower()))
    return bool(tokens & IN_SCOPE_KEYWORDS)

def extract_query_entities(question: str, postings: pd.DataFrame, skills: pd.DataFrame) -> Tuple[str, Optional[str], List[str], str]:
    """Parse country code, canonical role, technical skills, and seniority tier from a prompt."""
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
