-- SQiL PostgreSQL Database Schema
-- Source-independent, idempotent, and designed around strict copyright compliance.
-- Full employer job descriptions are processed transiently in RAM and never stored here.

-- 1. Licensing and governance registry for every external data feed
CREATE TABLE IF NOT EXISTS data_sources (
    source_id VARCHAR(30) PRIMARY KEY,
    source_name VARCHAR(100) NOT NULL,
    licence_status VARCHAR(30) NOT NULL,
    permitted_use TEXT NOT NULL,
    attribution_required BOOLEAN DEFAULT TRUE,
    attribution_text VARCHAR(255) NOT NULL,
    attribution_url TEXT NOT NULL,
    enabled BOOLEAN DEFAULT TRUE
);

INSERT INTO data_sources (
    source_id, source_name, licence_status, permitted_use,
    attribution_required, attribution_text, attribution_url, enabled
) VALUES
(
    'usajobs',
    'USAJOBS Official API',
    'approved_commercial',
    'Public domain US federal vacancy data; unrestricted analytical and commercial display with attribution.',
    TRUE,
    'US federal job data via USAJOBS.gov',
    'https://developer.usajobs.gov',
    TRUE
),
(
    'adzuna',
    'Adzuna Job Search API',
    'research_evaluation',
    'Permitted for personal and academic research; commercial marketing requires Publisher agreement.',
    TRUE,
    'Job market data powered by Adzuna',
    'https://https://adzuna.com',
    TRUE
)
,
(
    'jooble',
    'Jooble Partner REST API',
    'research_evaluation',
    'Aggregated global vacancy metadata for UAE, China, and Singapore with source attribution.',
    TRUE,
    'Global job listings aggregated via Jooble',
    'https://jooble.org',
    TRUE
)
,
('remotive', 'Remotive Public API', 'approved_commercial', 'Public remote tech listings with direct attribution link.', TRUE, 'Remote listings via Remotive', 'https://remotive.com', TRUE),
('arbeitnow', 'Arbeitnow Public API', 'approved_commercial', 'Public European and global tech listings with attribution.', TRUE, 'Tech listings via Arbeitnow', 'https://arbeitnow.com', TRUE),
('jobicy', 'Jobicy Public API', 'approved_commercial', 'Public global tech job feed with direct attribution.', TRUE, 'Global tech jobs via Jobicy', 'https://jobicy.com', TRUE)
ON CONFLICT (source_id) DO NOTHING;

-- 2. Cleaned, deduplicated, role-mapped job postings (metadata only, zero full descriptions)
CREATE TABLE IF NOT EXISTS postings (
    id SERIAL PRIMARY KEY,
    source_id VARCHAR(30) NOT NULL REFERENCES data_sources(source_id),
    external_id VARCHAR(120) NOT NULL,
    country VARCHAR(5) NOT NULL,
    canonical_role VARCHAR(100) NOT NULL,
    experience_tier VARCHAR(30) NOT NULL CHECK (
        experience_tier IN ('internship', 'junior', 'mid_unspecified', 'senior')
    ),
    raw_title TEXT NOT NULL,
    company VARCHAR(255),
    location VARCHAR(255),
    posted_date DATE NOT NULL,
    redirect_url TEXT,
    is_sponsored BOOLEAN DEFAULT FALSE,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (source_id, external_id)
);

CREATE INDEX IF NOT EXISTS idx_postings_country_role_tier
    ON postings (country, canonical_role, experience_tier, posted_date);

-- 3. Curated technical skills taxonomy
CREATE TABLE IF NOT EXISTS skills (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    category VARCHAR(50) NOT NULL
);

-- 4. Many-to-many link between each posting and its extracted technical skills
CREATE TABLE IF NOT EXISTS posting_skills (
    posting_id INTEGER NOT NULL REFERENCES postings(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    PRIMARY KEY (posting_id, skill_id)
);

CREATE INDEX IF NOT EXISTS idx_posting_skills_skill_id
    ON posting_skills (skill_id);

-- 5. Daily UTC snapshots of role demand by country and experience tier
CREATE TABLE IF NOT EXISTS daily_role_counts (
    snapshot_date DATE NOT NULL,
    country VARCHAR(5) NOT NULL,
    canonical_role VARCHAR(100) NOT NULL,
    experience_tier VARCHAR(30) NOT NULL,
    posting_count INTEGER NOT NULL,
    PRIMARY KEY (snapshot_date, country, canonical_role, experience_tier)
);

-- 6. Pipeline observability, data quality metrics, and freshness timestamps
CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id SERIAL PRIMARY KEY,
    source_id VARCHAR(30) NOT NULL REFERENCES data_sources(source_id),
    country VARCHAR(5) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    rows_fetched INTEGER DEFAULT 0,
    rows_inserted INTEGER DEFAULT 0,
    unmapped_count INTEGER DEFAULT 0,
    duplicate_count INTEGER DEFAULT 0,
    notes TEXT
);

-- 7. Privacy-safe anonymous talent-supply telemetry (day-level only, zero PII or cookies)
CREATE TABLE IF NOT EXISTS skill_supply_events (
    id SERIAL PRIMARY KEY,
    event_date DATE NOT NULL DEFAULT CURRENT_DATE,
    country VARCHAR(5) NOT NULL,
    target_role VARCHAR(100) NOT NULL,
    experience_tier VARCHAR(30) NOT NULL,
    selected_skills TEXT[] NOT NULL,
    skill_count SMALLINT NOT NULL
);

-- Least-privilege web role: read-only analytics + append-only anonymous supply telemetry
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'web_reader') THEN
        CREATE ROLE web_reader NOLOGIN;
    END IF;
END
$$;
GRANT SELECT ON postings, skills, posting_skills, daily_role_counts, data_sources TO web_reader;
GRANT INSERT ON skill_supply_events TO web_reader;
