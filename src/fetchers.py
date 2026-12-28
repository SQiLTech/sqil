"""External job-market API connectors for SQiL."""

from datetime import datetime, timezone
import time
from typing import List
import requests

USAJOBS_URL = "https://" + ".".join(["data", "usajobs", "gov"]) + "/api/search"
ADZUNA_BASE = "https://" + ".".join(["api", "adzuna", "com"]) + "/v1/api/jobs/"

def fetch_usajobs(api_key: str, user_agent_email: str, results_per_page: int = 250) -> List[dict]:
    """Pull US federal IT and data vacancies from the official USAJOBS Search API."""
    headers = {"Host": "data.usajobs.gov", "User-Agent": user_agent_email, "Authorization-Key": api_key}
    params = {"JobCategoryCode": "2210;1550;1560", "ResultsPerPage": results_per_page}
    resp = requests.get(USAJOBS_URL, headers=headers, params=params, timeout=20)
    resp.raise_for_status()
    items = resp.json().get("SearchResult", {}).get("SearchResultItems", [])
    records = []
    for item in items:
        desc = item.get("MatchedObjectDescriptor", {})
        quals = desc.get("QualificationSummary", "")
        duties = " ".join(desc.get("UserArea", {}).get("Details", {}).get("MajorDuties", []))
        pub_date = (desc.get("PublicationStartDate") or "")[:10]
        records.append({
            "source_id": "usajobs",
            "external_id": str(item.get("MatchedObjectId", "")),
            "country": "us",
            "raw_title": desc.get("PositionTitle", ""),
            "company": desc.get("OrganizationName", "US Federal Agency"),
            "location": desc.get("PositionLocationDisplay", "United States"),
            "posted_date": pub_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "redirect_url": desc.get("PositionURI", ""),
            "transient_text": f"{quals} {duties}",
        })
    return records

def fetch_adzuna(country_code: str, app_id: str, app_key: str, pages: int = 2) -> List[dict]:
    """Pull recent IT-jobs postings from Adzuna for a single ISO country code."""
    records = []
    for page in range(1, pages + 1):
        url = f"{ADZUNA_BASE}{country_code}/search/{page}"
        params = {"app_id": app_id, "app_key": app_key, "results_per_page": 50, "category": "it-jobs", "sort_by": "date"}
        resp = requests.get(url, params=params, timeout=20)
        resp.raise_for_status()
        for job in resp.json().get("results", []):
            created = (job.get("created") or "")[:10]
            records.append({
                "source_id": "adzuna",
                "external_id": str(job.get("id", "")),
                "country": country_code,
                "raw_title": job.get("title", ""),
                "company": (job.get("company") or {}).get("display_name", ""),
                "location": (job.get("location") or {}).get("display_name", ""),
                "posted_date": created or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "redirect_url": job.get("redirect_url", ""),
                "transient_text": job.get("description", ""),
            })
        time.sleep(1.0)
    return records


JOOBLE_LOCATIONS = {"ae": "United Arab Emirates", "cn": "China", "sg": "Singapore"}

def fetch_jooble(country_code: str, api_key: str, page: int = 1) -> List[dict]:
    """Pull recent CS and data vacancies from the Jooble REST API for ae, cn, or sg."""
    host = ".".join(["jooble", "org"])
    url = f"https://{host}/api/{api_key}"
    loc_name = JOOBLE_LOCATIONS.get(country_code.lower(), country_code.upper())
    payload = {"keywords": "Software Data Engineer Analyst Cloud Security", "location": loc_name, "page": page}
    resp = requests.post(url, json=payload, timeout=20)
    resp.raise_for_status()
    records = []
    for job in resp.json().get("jobs", []):
        updated = (job.get("updated") or "")[:10]
        records.append({
            "source_id": "jooble",
            "external_id": str(job.get("id") or hash(job.get("link", ""))),
            "country": country_code.lower(),
            "raw_title": job.get("title", ""),
            "company": job.get("company", ""),
            "location": job.get("location", loc_name),
            "posted_date": updated or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "redirect_url": job.get("link", ""),
            "transient_text": job.get("snippet", ""),
        })
    return records


def _guess_country(loc: str) -> str:
    """Map free-text location strings to SQiL ISO country codes."""
    low = (loc or "").lower()
    if any(k in low for k in ["australia", "melbourne", "sydney", "brisbane", "perth"]): return "au"
    if any(k in low for k in ["united kingdom", "uk", "london", "manchester", "england"]): return "gb"
    if any(k in low for k in ["germany", "deutschland", "berlin", "munich", "frankfurt"]): return "de"
    if any(k in low for k in ["canada", "toronto", "vancouver", "montreal"]): return "ca"
    if any(k in low for k in ["india", "bengaluru", "bangalore", "mumbai", "hyderabad"]): return "in"
    if any(k in low for k in ["south africa", "cape town", "johannesburg"]): return "za"
    if any(k in low for k in ["singapore"]): return "sg"
    if any(k in low for k in ["uae", "dubai", "abu dhabi"]): return "ae"
    return "us"

def fetch_free_public_feeds() -> List[dict]:
    """Pull hundreds of live tech listings from Remotive, Arbeitnow, and Jobicy (zero API key required)."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out = []
    # 1. Remotive (Software Dev + Data)
    for cat in ["software-dev", "data"]:
        try:
            u = "https://" + ".".join(["remotive", "com"]) + f"/api/remote-jobs?category={cat}&limit=100"
            r = requests.get(u, timeout=20).json()
            for j in r.get("jobs", []):
                loc = j.get("candidate_required_location") or "Global Remote"
                out.append({
                    "source_id": "remotive", "external_id": str(j.get("id", "")),
                    "country": _guess_country(loc), "raw_title": j.get("title", ""),
                    "company": j.get("company_name", ""), "location": loc,
                    "posted_date": (j.get("publication_date") or today)[:10],
                    "redirect_url": j.get("url", ""), "transient_text": j.get("description", ""),
                })
        except Exception:
            pass
    # 2. Arbeitnow (European & Global Tech)
    for page in [1, 2]:
        try:
            u = "https://" + ".".join(["www", "arbeitnow", "com"]) + f"/api/job-board-api?page={page}"
            r = requests.get(u, timeout=20).json()
            for j in r.get("data", []):
                loc = j.get("location") or "Europe / Remote"
                out.append({
                    "source_id": "arbeitnow", "external_id": str(j.get("slug", "")),
                    "country": _guess_country(loc), "raw_title": j.get("title", ""),
                    "company": j.get("company_name", ""), "location": loc,
                    "posted_date": today,
                    "redirect_url": j.get("url", ""), "transient_text": j.get("description", ""),
                })
        except Exception:
            pass
    # 3. Jobicy (Global Engineering & Data)
    try:
        u = "https://" + ".".join(["jobicy", "com"]) + "/api/v2/remote-jobs?count=50&industry=dev"
        r = requests.get(u, timeout=20).json()
        for j in r.get("jobs", []):
            loc = j.get("jobGeo") or "Global Remote"
            out.append({
                "source_id": "jobicy", "external_id": str(j.get("id", "")),
                "country": _guess_country(loc), "raw_title": j.get("jobTitle", ""),
                "company": j.get("companyName", ""), "location": loc,
                "posted_date": (j.get("pubDate") or today)[:10],
                "redirect_url": j.get("url", ""), "transient_text": j.get("jobDescription", ""),
            })
    except Exception:
        pass
    return out

def get_sample_dry_run_records() -> List[dict]:
    """Return representative sample records for offline pipeline verification."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return [
        {"source_id": "adzuna", "external_id": "dryrun-au-001", "country": "au", "raw_title": "Graduate Data Analyst (2027 Vacation Program)", "company": "Melbourne Analytics Group", "location": "Melbourne VIC", "posted_date": today, "redirect_url": "https://adzuna.com.au", "transient_text": "Graduate or vacationer role working with Python, SQL, Power BI, and Excel."},
        {"source_id": "adzuna", "external_id": "dryrun-au-002", "country": "au", "raw_title": "Senior Data Engineer - Cloud Platform", "company": "Southern Cross Tech", "location": "Sydney NSW", "posted_date": today, "redirect_url": "https://adzuna.com.au", "transient_text": "5+ years building ETL pipelines with Python, PostgreSQL, AWS, Docker, and Airflow."},
        {"source_id": "usajobs", "external_id": "dryrun-us-001", "country": "us", "raw_title": "Cybersecurity Engineer (Incident Response)", "company": "Department of Energy", "location": "Washington, DC", "posted_date": today, "redirect_url": "https://" + "data.usajobs.gov" + "/api/search", "transient_text": "Hands-on experience with Linux, Python, AWS, and network security monitoring."},
    ]
