"""Grounded query orchestrator for SQiL's constrained AI analyst."""

import re
import pandas as pd
from src.agent_helpers import extract_entities, polish_with_gemini
from src.agent_tools import tool_role_trend, tool_skill_gap, tool_top_roles

IN_SCOPE_KEYWORDS = {
    "role", "roles", "job", "jobs", "demand", "skill", "skills", "learn", "next",
    "python", "sql", "aws", "docker", "engineer", "analyst", "scientist", "developer",
    "security", "cloud", "internship", "junior", "senior", "australia", "us", "germany",
    "india", "uk", "canada", "south africa", "compare", "match", "coverage", "trend",
}

def answer_question(question: str, postings: pd.DataFrame, ps: pd.DataFrame, skills: pd.DataFrame, last_updated: str) -> dict:
    """Route a user prompt to one of three read-only tools or refuse out-of-scope queries."""
    tokens = set(re.findall(r"[a-z0-9+#.]+", question.lower()))
    if not (tokens & IN_SCOPE_KEYWORDS):
        return {
            "tool_used": "refusal_guardrail",
            "answer": "I can only answer questions about CS job demand, role trends, and skill coverage using SQiL's verified database.",
            "data": {},
        }
    country, role, user_skills, tier = extract_entities(question, postings, skills)
    q_low = question.lower()
    default_role = postings["canonical_role"].value_counts().index[0] if not postings.empty else "Data Analyst"

    if any(w in q_low for w in ["trend", "trajectory", "over time", "employers", "hiring breadth"]):
        target = role or default_role
        data = tool_role_trend(postings, target, country)
        base = f"For {target} in {country.upper()}, SQiL tracks {data['total_postings']} sampled postings across {data['unique_employers']} unique employers ({last_updated})."
        return {"tool_used": "role_trend", "answer": polish_with_gemini(question, base) or base, "data": data}

    if user_skills or any(w in q_low for w in ["fit", "match", "coverage", "missing", "learn next", "gap"]):
        target = role or default_role
        data = tool_skill_gap(postings, ps, skills, user_skills, target, country)
        nxt = data["next_best_skill"]
        nxt_txt = f"Adding {nxt['Skill']} unlocks +{nxt['Direct Full-Match Unlocks (+Postings)']} full-match postings." if nxt else "All sampled requirements are covered."
        base = f"Across {data['total_postings']} sampled {target} postings in {country.upper()}, {data['covered_postings']} ({data['covered_pct']}%) match your stack ({user_skills or ['none']}). {nxt_txt} ({last_updated})."
        return {"tool_used": "skill_gap", "answer": polish_with_gemini(question, base) or base, "data": data}

    data = tool_top_roles(postings, country, tier, limit=5)
    if not data["roles"]:
        base = f"No sampled postings found for country={country.upper()} and tier={tier} ({last_updated})."
    else:
        ranked = ", ".join(f"{r['role']} ({r['share_pct']}%, n={r['postings']})" for r in data["roles"])
        base = f"Top CS roles in {country.upper()} (tier: {tier}, total n={data['total_postings']}): {ranked}. ({last_updated})."
    return {"tool_used": "top_roles", "answer": polish_with_gemini(question, base) or base, "data": data}
