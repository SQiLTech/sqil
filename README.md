# SQiL: Global Computer Science Labour Market Intelligence

SQiL is an open-source data engineering and labour-market analytics platform tracking computer science role demand, seniority requirements, and technical skill coverage across global markets.

Unlike generic job boards or opaque resume-scoring tools, SQiL computes **exact set-intersection posting coverage** directly from structured job metadata: showing users how many sampled postings require *only* skills they already possess, and which single missing skill unlocks the largest number of additional roles.

## Architectural Decisions & Trade-Offs

- **Official APIs Only (Zero Scraping):** Ingests structured vacancy data exclusively through official endpoints (`USAJOBS` and `Adzuna`), governed by an explicit `data_sources` licensing table in PostgreSQL.
- **Transient RAM Processing for Copyright Safety:** Full job descriptions are inspected in Python memory during ingestion to extract roles, experience tiers, and technical skills, and are never persisted to disk or database tables.
- **Deterministic Word-Boundary Extraction:** Uses compiled regex patterns with alias dictionaries (`config.yaml`) rather than LLM calls during ingestion, keeping daily runs reproducible at $0 token cost.
- **Country-Normalised Demand:** Uses SQL window functions (`SUM(...) OVER (PARTITION BY country, experience_tier)`) in `sql/views.sql` so markets of different sizes can be compared fairly.
- **4-Tier Experience Classifier:** Separates `Internship / Vacation Programs`, `Junior / Graduate`, `Mid / Unspecified`, and `Senior / Lead` postings so entry-level candidates see realistic skill expectations.


## AI Analyst Evaluation & Guardrails

- **Deterministic Tool Routing:** The analyst agent has zero access to raw SQL generation or external web search. It routes prompts exclusively to `top_roles`, `skill_gap`, or `role_trend`.
- **Benchmark Pass Rate:** `20/20 (100%)` across role ranking, skill-gap calculation, trend lookup, and out-of-scope refusal test cases (`tests/eval_agent.py`).

## Known Limitations

- **Keyword Overlap vs. Hiring Probability:** Skill coverage counts reflect explicit keyword presence in sampled descriptions, not holistic candidate evaluation.
- **Salary Exclusion:** Salary figures are intentionally excluded in v1 to avoid cross-currency distortion and missing-range bias.
- **Aggregator Sampling:** Daily pulls sample recent IT postings per country rather than indexing every job board globally.

## Local Quickstart

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests
PYTHONPATH=. python src/ingest.py --dry-run
PYTHONPATH=. uvicorn src.api:app --reload --port 8000
```
