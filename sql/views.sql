-- SQiL Analytical SQL Views
-- Keeps statistical definitions auditable and version-controlled inside /sql.

-- 1. Country-normalised role demand share (%)
-- Raw posting counts cannot be compared directly across countries of different market sizes.
-- Partitioning a window sum by country and experience tier expresses each role as a local share (%).
CREATE OR REPLACE VIEW v_role_demand AS
WITH recent_postings AS (
    SELECT
        country,
        canonical_role,
        experience_tier,
        COUNT(*) AS posting_count,
        COUNT(DISTINCT LOWER(TRIM(COALESCE(company, 'unknown')))) AS unique_employers
    FROM postings
    WHERE posted_date >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY country, canonical_role, experience_tier
),
with_totals AS (
    SELECT
        country,
        canonical_role,
        experience_tier,
        posting_count,
        unique_employers,
        SUM(posting_count) OVER (PARTITION BY country, experience_tier) AS total_country_postings
    FROM recent_postings
)
SELECT
    country,
    canonical_role,
    experience_tier,
    posting_count,
    unique_employers,
    total_country_postings,
    ROUND((posting_count::NUMERIC / NULLIF(total_country_postings, 0)) * 100, 1) AS demand_share_pct
FROM with_totals
ORDER BY country, experience_tier, posting_count DESC;


-- 2. Skill frequency weight per role, country, and experience tier
CREATE OR REPLACE VIEW v_role_skill_weights AS
WITH role_totals AS (
    SELECT
        country,
        canonical_role,
        experience_tier,
        COUNT(*) AS total_role_postings
    FROM postings
    WHERE posted_date >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY country, canonical_role, experience_tier
),
skill_counts AS (
    SELECT
        p.country,
        p.canonical_role,
        p.experience_tier,
        s.name AS skill_name,
        s.category AS skill_category,
        COUNT(*) AS postings_with_skill
    FROM postings p
    JOIN posting_skills ps ON p.id = ps.posting_id
    JOIN skills s ON ps.skill_id = s.id
    WHERE p.posted_date >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY p.country, p.canonical_role, p.experience_tier, s.name, s.category
)
SELECT
    sc.country,
    sc.canonical_role,
    sc.experience_tier,
    sc.skill_name,
    sc.skill_category,
    sc.postings_with_skill,
    rt.total_role_postings,
    ROUND((sc.postings_with_skill::NUMERIC / NULLIF(rt.total_role_postings, 0)) * 100, 1) AS skill_share_pct
FROM skill_counts sc
JOIN role_totals rt
    ON sc.country = rt.country
    AND sc.canonical_role = rt.canonical_role
    AND sc.experience_tier = rt.experience_tier
ORDER BY sc.country, sc.canonical_role, sc.skill_share_pct DESC;


-- 3. Skill co-occurrence pairs (market-basket analysis)
-- Self-joins posting_skills (a.skill_id < b.skill_id) to identify technical skills
-- frequently requested together within the same job advertisement.
CREATE OR REPLACE VIEW v_skill_cooccurrence AS
SELECT
    p.country,
    p.canonical_role,
    s1.name AS skill_a,
    s2.name AS skill_b,
    COUNT(*) AS pair_count
FROM posting_skills ps1
JOIN posting_skills ps2
    ON ps1.posting_id = ps2.posting_id
    AND ps1.skill_id < ps2.skill_id
JOIN postings p ON ps1.posting_id = p.id
JOIN skills s1 ON ps1.skill_id = s1.id
JOIN skills s2 ON ps2.skill_id = s2.id
WHERE p.posted_date >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY p.country, p.canonical_role, s1.name, s2.name
HAVING COUNT(*) >= 3
ORDER BY p.country, p.canonical_role, pair_count DESC;
