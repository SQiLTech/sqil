"""FastAPI backend serving live SQiL labour-market data, job listings, and AI analyst answers."""

from typing import List
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from src.agent import answer_question
from src.queries import get_db_connection, load_market_snapshot

app = FastAPI(title="SQiL Labour Market Intelligence API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])

class AskRequest(BaseModel):
    question: str

class TelemetryRequest(BaseModel):
    country: str
    target_role: str
    experience_tier: str
    selected_skills: List[str]

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/market")
def get_market_data():
    """Return postings with extracted skills, raw_title, location, redirect_url, and freshness."""
    conn = None
    try:
        conn = get_db_connection()
        if conn is not None:
            with conn.cursor() as cur:
                cur.execute("SELECT id, name, category FROM skills ORDER BY category, name;")
                skill_rows = cur.fetchall()
                skill_map = {r[0]: r[1] for r in skill_rows}
                all_skills = [{"name": r[1], "category": r[2]} for r in skill_rows]

                cur.execute("SELECT posting_id, skill_id FROM posting_skills;")
                ps_map = {}
                for pid, sid in cur.fetchall():
                    if sid in skill_map:
                        ps_map.setdefault(pid, []).append(skill_map[sid])

                cur.execute(
                    "SELECT id, source_id, country, canonical_role, experience_tier, raw_title, company, location, posted_date, redirect_url "
                    "FROM postings WHERE posted_date >= CURRENT_DATE - INTERVAL '90 days' ORDER BY posted_date DESC, id DESC LIMIT 1000;"
                )
                items = []
                for r in cur.fetchall():
                    pid = int(r[0])
                    items.append({
                        "id": pid, "source": r[1], "country": r[2], "role": r[3], "tier": r[4],
                        "title": r[5] or f"{r[3]} ({r[4]})", "company": r[6] or "Distinct Employer",
                        "location": r[7] or r[2].upper(), "posted_date": str(r[8]),
                        "redirect_url": r[9] or "", "skills": sorted(ps_map.get(pid, [])),
                    })

                cur.execute("SELECT MAX(fetched_at) FROM postings;")
                max_ts = cur.fetchone()[0]
                last_updated = str(max_ts)[:19] + " UTC" if max_ts else "Live DB"
                if items:
                    return {"last_updated": last_updated, "is_live": True, "skills": all_skills, "postings": items}
    except Exception:
        pass
    finally:
        if conn is not None:
            conn.close()

    postings, ps, skills, last_updated, is_live = load_market_snapshot()
    s_map = dict(zip(skills["id"], skills["name"]))
    ps_g = ps.groupby("posting_id")["skill_id"].apply(list).to_dict() if not ps.empty else {}
    items = [
        {
            "id": int(r["id"]), "source": r["source_id"], "country": r["country"],
            "role": r["canonical_role"], "tier": r["experience_tier"],
            "title": f"{r['canonical_role']} ({r['experience_tier']})",
            "company": r["company"] or "Distinct Employer", "location": r["country"].upper(),
            "posted_date": str(r["posted_date"]), "redirect_url": "",
            "skills": sorted([s_map[s] for s in ps_g.get(int(r["id"]), []) if s in s_map]),
        }
        for _, r in postings.iterrows()
    ]
    all_skills = [{"name": r["name"], "category": r["category"]} for _, r in skills.iterrows()]
    return {"last_updated": last_updated, "is_live": is_live, "skills": all_skills, "postings": items}

@app.post("/api/ask")
def ask_analyst(req: AskRequest):
    q = req.question.strip()
    if not q or len(q) > 300:
        raise HTTPException(status_code=400, detail="Question must be between 1 and 300 characters.")
    postings, ps, skills, last_updated, _ = load_market_snapshot()
    return answer_question(q, postings, ps, skills, last_updated)

@app.post("/api/telemetry")
def log_supply_telemetry(req: TelemetryRequest):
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
