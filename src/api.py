"""FastAPI backend serving live SQiL labour-market data, job listings, and AI analyst answers."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from typing import List
from pydantic import BaseModel
from src.agent import answer_question
from src.queries import get_db_connection, load_market_snapshot

app = FastAPI(title="SQiL Labour Market Intelligence API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])

class AskRequest(BaseModel):
    question: str

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/market")
def get_market_data():
    """Return postings with extracted skills, raw_title, location, redirect_url, and freshness."""
    postings, ps, skills, last_updated, is_live = load_market_snapshot()
    skill_id_to_name = dict(zip(skills["id"], skills["name"]))
    skill_id_to_cat = dict(zip(skills["id"], skills["category"]))

    # Fetch extra listing columns (raw_title, location, redirect_url) when connected to live DB
    extra_map = {}
    conn = None
    try:
        conn = get_db_connection()
        if conn is not None:
            with conn.cursor() as cur:
                cur.execute("SELECT id, raw_title, location, redirect_url FROM postings WHERE posted_date >= CURRENT_DATE - INTERVAL '90 days';")
                for pid, rtitle, loc, rurl in cur.fetchall():
                    extra_map[pid] = {"raw_title": rtitle, "location": loc or "", "redirect_url": rurl or ""}
    except Exception:
        pass
    finally:
        if conn is not None:
            conn.close()

    # Map posting_id -> sorted list of skill names
    ps_grouped = ps.groupby("posting_id")["skill_id"].apply(list).to_dict() if not ps.empty else {}

    items = []
    for _, row in postings.iterrows():
        pid = int(row["id"])
        ext = extra_map.get(pid, {})
        s_names = sorted([skill_id_to_name[sid] for sid in ps_grouped.get(pid, []) if sid in skill_id_to_name])
        items.append({
            "id": pid,
            "source": row["source_id"],
            "country": row["country"],
            "role": row["canonical_role"],
            "tier": row["experience_tier"],
            "title": ext.get("raw_title") or f"{row['canonical_role']} ({row['experience_tier']})",
            "company": row["company"] or "Confidential Employer",
            "location": ext.get("location") or row["country"].upper(),
            "posted_date": str(row["posted_date"]),
            "redirect_url": ext.get("redirect_url") or "",
            "skills": s_names,
        })

    all_skills = [
        {"name": row["name"], "category": row["category"]}
        for _, row in skills.sort_values(["category", "name"]).iterrows()
    ]
    return {"last_updated": last_updated, "is_live": is_live, "skills": all_skills, "postings": items}

@app.post("/api/ask")
def ask_analyst(req: AskRequest):
    """Run the 3-tool constrained AI analyst against live database records."""
    q = req.question.strip()
    if not q or len(q) > 300:
        raise HTTPException(status_code=400, detail="Question must be between 1 and 300 characters.")
    postings, ps, skills, last_updated, _ = load_market_snapshot()
    return answer_question(q, postings, ps, skills, last_updated)


class TelemetryRequest(BaseModel):
    country: str
    target_role: str
    experience_tier: str
    selected_skills: List[str]

@app.post("/api/telemetry")
def log_supply_telemetry(req: TelemetryRequest):
    """Record day-level, zero-PII talent-supply skill combinations into skill_supply_events."""
    clean_skills = sorted({s.strip()[:60] for s in req.selected_skills if s.strip()})[:30]
    if not clean_skills or not req.target_role.strip():
        return {"recorded": False}
    conn = None
    try:
        conn = get_db_connection()
        if conn is not None:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO skill_supply_events (country, target_role, experience_tier, selected_skills, skill_count) VALUES (%s, %s, %s, %s, %s);",
                        (req.country.lower()[:10], req.target_role.strip()[:100], req.experience_tier.strip()[:30], clean_skills, len(clean_skills)),
                    )
            return {"recorded": True}
    except Exception:
        pass
    finally:
        if conn is not None:
            conn.close()
    return {"recorded": False}

app.mount("/static", StaticFiles(directory="web"), name="static")

@app.get("/")
def serve_home():
    return FileResponse("web/index.html")
