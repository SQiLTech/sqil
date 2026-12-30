"""Read-only analytics queries and factual skill-coverage engine for SQiL.

All SQL queries use parameterized placeholders (%s) and read from pre-defined
views or aggregated tables. If SUPABASE_DB_URL is not configured yet, a small
representative sample dataset is returned so the UI can be previewed offline.
"""

import os
from dotenv import load_dotenv
load_dotenv(override=True)
from typing import Dict, List, Set, Tuple
import pandas as pd

def get_db_connection():
    """Return a PostgreSQL connection if SUPABASE_DB_URL is set, else None."""
    db_url = os.getenv("SUPABASE_DB_URL", "").strip()
    if not db_url:
        return None
    import psycopg2
    return psycopg2.connect(db_url, connect_timeout=8)

def load_market_snapshot() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, str, bool]:
    """Load postings, posting_skills, skills, last_updated stamp, and is_live flag."""
    conn = None
    try:
        conn = get_db_connection()
        if conn is not None:
            postings = pd.read_sql(
                "SELECT id, source_id, country, canonical_role, experience_tier, company, posted_date FROM postings WHERE posted_date >= CURRENT_DATE - INTERVAL '90 days';",
                conn,
            )
            ps = pd.read_sql("SELECT posting_id, skill_id FROM posting_skills;", conn)
            skills = pd.read_sql("SELECT id, name, category FROM skills;", conn)
            ts_df = pd.read_sql("SELECT MAX(fetched_at) AS last_ts FROM postings;", conn)
            last_ts = str(ts_df.iloc[0]["last_ts"])[:19] + " UTC" if pd.notna(ts_df.iloc[0]["last_ts"]) else "Awaiting first live run"
            if not postings.empty:
                return postings, ps, skills, last_ts, True
    except Exception:
        pass
    finally:
        if conn is not None:
            conn.close()

    # Fallback preview dataset so UI layout and factual math can be inspected before DB setup
    skills_df = pd.DataFrame([
        {"id": 1, "name": "Python", "category": "Languages"},
        {"id": 2, "name": "SQL", "category": "Languages"},
        {"id": 3, "name": "Power BI", "category": "BI & Visualization"},
        {"id": 4, "name": "Excel", "category": "BI & Visualization"},
        {"id": 5, "name": "AWS", "category": "Cloud & DevOps"},
        {"id": 6, "name": "Docker", "category": "Cloud & DevOps"},
        {"id": 7, "name": "PostgreSQL", "category": "Databases"},
        {"id": 8, "name": "Git", "category": "Web & Engineering"},
    ])
    postings_rows = []
    ps_rows = []
    pid = 1
    templates = [
        ("au", "Data Analyst", "junior", "VicHealth Analytics", [1, 2, 4]),
        ("au", "Data Analyst", "junior", "Melbourne FinTech", [1, 2, 3, 4]),
        ("au", "Data Analyst", "internship", "Southern Cross Data", [2, 4]),
        ("au", "Data Engineer", "mid_unspecified", "CloudScale AU", [1, 2, 5, 6, 7, 8]),
        ("au", "Software Engineer", "junior", "Yarra Systems", [1, 6, 8]),
        ("us", "Data Analyst", "junior", "Department of Treasury", [1, 2, 3]),
        ("us", "Cybersecurity Engineer", "mid_unspecified", "Department of Energy", [1, 5, 6]),
        ("us", "Data Engineer", "senior", "Federal Cloud Office", [1, 2, 5, 6, 7]),
    ]
    for _ in range(4):
        for country, role, tier, comp, s_ids in templates:
            postings_rows.append({
                "id": pid, "source_id": "usajobs" if country == "us" else "adzuna",
                "country": country, "canonical_role": role, "experience_tier": tier,
                "company": comp, "posted_date": "2026-12-28",
            })
            for sid in s_ids:
                ps_rows.append({"posting_id": pid, "skill_id": sid})
            pid += 1
    return pd.DataFrame(postings_rows), pd.DataFrame(ps_rows), skills_df, "Preview Mode (Connect Supabase in .env)", False

def compute_factual_coverage(
    postings: pd.DataFrame, ps: pd.DataFrame, skills: pd.DataFrame, user_skills: Set[str]
) -> Dict[str, object]:
    """Compute exact set-intersection posting coverage and marginal skill unlock counts.

    Instead of inventing an arbitrary percentage weight, this checks every posting in the
    filtered slice and counts how many require zero skills outside user_skills.
    """
    total_ads = len(postings)
    if total_ads == 0:
        return {"total": 0, "covered": 0, "covered_pct": 0.0, "unlocks": []}

    merged = ps.merge(skills, left_on="skill_id", right_on="id", how="inner")
    req_map: Dict[int, Set[str]] = merged.groupby("posting_id")["name"].apply(set).to_dict()

    covered_count = 0
    single_missing_counts: Dict[str, int] = {}
    any_missing_counts: Dict[str, int] = {}

    evaluable_ads = 0
    for pid in postings["id"]:
        needed = req_map.get(pid, set())
        if not needed:
            continue
        evaluable_ads += 1
        missing = needed - user_skills
        if len(missing) == 0:
            covered_count += 1
        else:
            for m_skill in missing:
                any_missing_counts[m_skill] = any_missing_counts.get(m_skill, 0) + 1
            if len(missing) == 1:
                sole_blocker = next(iter(missing))
                single_missing_counts[sole_blocker] = single_missing_counts.get(sole_blocker, 0) + 1

    unlock_rows = []
    all_missing = set(any_missing_counts.keys()) | set(single_missing_counts.keys())
    for skill_name in all_missing:
        direct_unlocks = single_missing_counts.get(skill_name, 0)
        mentions = any_missing_counts.get(skill_name, 0)
        new_total = covered_count + direct_unlocks
        unlock_rows.append({
            "Skill": skill_name,
            "Direct Full-Match Unlocks (+Postings)": direct_unlocks,
            "New 100% Coverage (%)": round((new_total / evaluable_ads) * 100 if evaluable_ads else 0.0, 1),
            "Appears in Uncovered Ads": mentions,
        })

    unlock_rows.sort(key=lambda r: (r["Direct Full-Match Unlocks (+Postings)"], r["Appears in Uncovered Ads"]), reverse=True)
    return {
        "total": evaluable_ads, "sampled_total": total_ads,
        "covered": covered_count,
        "covered_pct": round((covered_count / evaluable_ads) * 100 if evaluable_ads else 0.0, 1),
        "unlocks": unlock_rows[:10],
    }
