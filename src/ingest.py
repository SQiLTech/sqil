"""Daily job-market ETL runner for SQiL."""

import argparse
import os
import sys
from typing import Dict, List
from dotenv import load_dotenv
import psycopg2
import yaml
from src.classifier import TaxonomyMatcher, clean_text
from src.fetchers import fetch_adzuna, fetch_jooble, fetch_free_public_feeds, fetch_usajobs, get_sample_dry_run_records

load_dotenv()

def ensure_skills_seeded(cur, config: dict) -> Dict[str, int]:
    """Sync curated skills from config.yaml into PostgreSQL and return a name->id lookup."""
    for category, skill_map in config.get("skills", {}).items():
        for skill_name in skill_map.keys():
            cur.execute("INSERT INTO skills (name, category) VALUES (%s, %s) ON CONFLICT (name) DO NOTHING;", (skill_name, category))
    cur.execute("SELECT name, id FROM skills;")
    return dict(cur.fetchall())

def process_records(records: List[dict], config: dict, dry_run: bool = False) -> dict:
    """Validate, deduplicate, classify, and optionally commit transformed records."""
    matcher = TaxonomyMatcher(config)
    seen = set()
    cleaned_batch = []
    unmapped_count = 0
    duplicate_count = 0
    total_skills = 0

    for rec in records:
        title = clean_text(rec.get("raw_title", ""))
        country = (rec.get("country") or "").lower().strip()
        posted_date = rec.get("posted_date", "")
        if not title or not country or not posted_date:
            continue
        fp = (country, title.lower(), clean_text(rec.get("company", "")).lower(), clean_text(rec.get("location", "")).lower(), posted_date)
        if fp in seen:
            duplicate_count += 1
            continue
        seen.add(fp)
        role = matcher.classify_role(title)
        if not role:
            unmapped_count += 1
            continue
        desc = rec.get("transient_text", "")
        exp_tier = matcher.classify_experience(title, desc)
        matched_skills = matcher.extract_skills(title, desc)
        total_skills += len(matched_skills)
        cleaned_batch.append({
            "source_id": rec["source_id"], "external_id": rec["external_id"], "country": country,
            "canonical_role": role, "experience_tier": exp_tier, "raw_title": title,
            "company": clean_text(rec.get("company", "")) or None,
            "location": clean_text(rec.get("location", "")) or None,
            "posted_date": posted_date, "redirect_url": rec.get("redirect_url", ""),
            "skills": [name for name, _ in matched_skills],
        })

    if records and cleaned_batch and total_skills == 0:
        raise RuntimeError("Circuit breaker triggered: zero skills extracted across batch.")

    summary = {"fetched": len(records), "accepted": len(cleaned_batch), "unmapped": unmapped_count, "duplicates": duplicate_count, "skills_extracted": total_skills}
    if dry_run:
        return summary

    db_url = os.getenv("SUPABASE_DB_URL")
    if not db_url:
        raise RuntimeError("SUPABASE_DB_URL is not set in environment.")
    conn = psycopg2.connect(db_url)
    try:
        with conn:
            with conn.cursor() as cur:
                skill_lookup = ensure_skills_seeded(cur, config)
                inserted = 0
                sql_ins = "INSERT INTO postings (source_id, external_id, country, canonical_role, experience_tier, raw_title, company, location, posted_date, redirect_url) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (source_id, external_id) DO NOTHING RETURNING id;"
                for item in cleaned_batch:
                    cur.execute(sql_ins, (item["source_id"], item["external_id"], item["country"], item["canonical_role"], item["experience_tier"], item["raw_title"], item["company"], item["location"], item["posted_date"], item["redirect_url"]))
                    row = cur.fetchone()
                    if row:
                        inserted += 1
                        for s_name in item["skills"]:
                            s_id = skill_lookup.get(s_name)
                            if s_id:
                                cur.execute("INSERT INTO posting_skills (posting_id, skill_id) VALUES (%s, %s) ON CONFLICT DO NOTHING;", (row[0], s_id))
                summary["inserted"] = inserted
    finally:
        conn.close()
    return summary

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run SQiL daily job-market ingestion.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline sample validation without DB writes.")
    args = parser.parse_args()
    with open("config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if args.dry_run:
        print("Dry-run validation passed:", process_records(get_sample_dry_run_records(), cfg, dry_run=True))
        sys.exit(0)
    all_records = fetch_free_public_feeds()
    if os.getenv("USAJOBS_API_KEY") and os.getenv("USAJOBS_USER_AGENT"):
        all_records.extend(fetch_usajobs(os.getenv("USAJOBS_API_KEY"), os.getenv("USAJOBS_USER_AGENT")))
    if os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY"):
        for c in cfg.get("countries", []):
            if c.get("enabled") and c.get("provider") == "adzuna":
                all_records.extend(fetch_adzuna(c["code"], os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY"), pages=2))
    if os.getenv("JOOBLE_API_KEY"):
        for c in cfg.get("countries", []):
            if c.get("enabled") and c.get("provider") == "jooble":
                all_records.extend(fetch_jooble(c["code"], os.getenv("JOOBLE_API_KEY"), page=1))
    if not all_records:
        print("No API credentials found in environment. Copy .env.example to .env or run with --dry-run.")
        sys.exit(1)
    print("Ingestion completed:", process_records(all_records, cfg, dry_run=False))
