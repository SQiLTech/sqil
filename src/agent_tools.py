"""Three fixed, read-only analytical tools callable by the SQiL AI analyst."""

from typing import List
import pandas as pd
from src.queries import compute_factual_coverage

def tool_top_roles(postings: pd.DataFrame, country: str = "ALL", tier: str = "ALL", limit: int = 5) -> dict:
    """Return normalised role demand rankings for a country and experience tier."""
    df = postings.copy()
    if country != "ALL":
        df = df[df["country"] == country.lower()]
    if tier != "ALL":
        df = df[df["experience_tier"] == tier]
    total = len(df)
    if total == 0:
        return {"country": country, "tier": tier, "total_postings": 0, "roles": []}
    counts = df["canonical_role"].value_counts().head(limit)
    roles = [{"role": r, "postings": int(c), "share_pct": round((c / total) * 100, 1)} for r, c in counts.items()]
    return {"country": country, "tier": tier, "total_postings": total, "roles": roles}

def tool_skill_gap(postings: pd.DataFrame, ps: pd.DataFrame, skills: pd.DataFrame, user_skills: List[str], role: str, country: str = "ALL") -> dict:
    """Return exact 100% posting coverage and top missing skill unlock for a role."""
    df = postings[postings["canonical_role"].str.lower() == role.lower()].copy()
    if country != "ALL":
        df = df[df["country"] == country.lower()]
    res = compute_factual_coverage(df, ps, skills, set(user_skills))
    top_next = res["unlocks"][0] if res["unlocks"] else None
    return {
        "role": role, "country": country, "total_postings": res["total"],
        "covered_postings": res["covered"], "covered_pct": res["covered_pct"],
        "next_best_skill": top_next,
    }

def tool_role_trend(postings: pd.DataFrame, role: str, country: str = "ALL") -> dict:
    """Return daily posting trajectory and unique employer breadth for a role."""
    df = postings[postings["canonical_role"].str.lower() == role.lower()].copy()
    if country != "ALL":
        df = df[df["country"] == country.lower()]
    if df.empty:
        return {"role": role, "country": country, "total_postings": 0, "unique_employers": 0, "daily": []}
    daily = df.groupby("posted_date").size().reset_index(name="postings").sort_values("posted_date")
    return {
        "role": role, "country": country, "total_postings": int(len(df)),
        "unique_employers": int(df["company"].fillna("Unknown").nunique()),
        "daily": daily.tail(14).to_dict(orient="records"),
    }
