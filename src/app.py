"""SQiL: Global Computer Science Labour Market Intelligence Platform."""

import pandas as pd
import plotly.express as px
import streamlit as st
from src.queries import compute_factual_coverage, load_market_snapshot

st.set_page_config(
    page_title="SQiL | CS Labour Market Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Top navigation and theme switch
hdr_left, hdr_right = st.columns([4, 1])
with hdr_right:
    dark_mode = st.toggle("Dark mode", value=False)

if dark_mode:
    bg_canvas, bg_card, border_col = "#0B0F19", "#111827", "#1F2937"
    text_main, text_mute, accent = "#F9FAFB", "#9CA3AF", "#38BDF8"
    plotly_tpl = "plotly_dark"
else:
    bg_canvas, bg_card, border_col = "#F8FAFC", "#FFFFFF", "#E2E8F0"
    text_main, text_mute, accent = "#0F172A", "#475569", "#0284C7"
    plotly_tpl = "plotly_white"

st.markdown(
    f"""<style>
    html, body, .stApp {{ background-color: {bg_canvas}; color: {text_main}; overflow-x: hidden !important; }}
    .block-container {{ max-width: 1120px !important; padding-top: 1.25rem !important; padding-bottom: 3rem !important; }}
    div[data-testid="stMetric"] {{ background: {bg_card}; border: 1px solid {border_col}; border-radius: 12px; padding: 0.9rem 1.1rem; }}
    .sqil-badge {{ display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 0.78rem; font-weight: 600; background: {bg_card}; border: 1px solid {border_col}; color: {accent}; }}
    @media (max-width: 640px) {{
        div[data-testid="column"] {{ min-width: 100% !important; flex: 1 1 100% !important; margin-bottom: 0.5rem !important; }}
    }}
    </style>""",
    unsafe_allow_html=True,
)

postings, ps, skills, last_updated, is_live = load_market_snapshot()

with hdr_left:
    st.markdown(f"### SQiL <span class='sqil-badge'>Updated: {last_updated}</span>", unsafe_allow_html=True)
    st.caption("Factual computer science role demand, skill weights, and exact posting coverage.")

if not is_live:
    st.info("Running on built-in preview sample. Add SUPABASE_DB_URL and API keys in .env to display live daily database records.")

# Global Filter Bar
COUNTRY_LABELS = {
    "ALL": "All Countries", "au": "Australia (AU)", "us": "United States (US)",
    "gb": "United Kingdom (GB)", "de": "Germany (DE)", "in": "India (IN)",
    "za": "South Africa (ZA)", "ca": "Canada (CA)",
}
TIER_LABELS = {
    "ALL": "All Experience Levels",
    "internship": "Internships & Vacation Programs",
    "junior": "Junior / Graduate",
    "mid_unspecified": "Mid-Level / Unspecified",
    "senior": "Senior / Lead",
}

f1, f2 = st.columns(2)
with f1:
    avail_countries = ["ALL"] + sorted(postings["country"].unique().tolist())
    sel_country = st.selectbox("Country / Market", avail_countries, format_func=lambda c: COUNTRY_LABELS.get(c, c.upper()))
with f2:
    sel_tier = st.selectbox("Experience Level", list(TIER_LABELS.keys()), format_func=lambda t: TIER_LABELS[t])

filtered = postings.copy()
if sel_country != "ALL":
    filtered = filtered[filtered["country"] == sel_country]
if sel_tier != "ALL":
    filtered = filtered[filtered["experience_tier"] == sel_tier]

if 0 < len(filtered) < 15:
    st.warning(f"Small sample notice (n = {len(filtered)} postings in this filter slice). Interpret percentages cautiously.")

# KPI Strip
k1, k2, k3 = st.columns(3)
k1.metric("Sampled CS Postings (30d)", f"{len(filtered):,}")
unique_emp = filtered["company"].fillna("Unknown").nunique() if not filtered.empty else 0
k2.metric("Unique Employers", f"{unique_emp:,}")
top_role = filtered["canonical_role"].value_counts().index[0] if not filtered.empty else "N/A"
k3.metric("Top Role in Filter", top_role)

tab_demand, tab_checker, tab_method = st.tabs(["Role Demand & Skills", "Factual Skill Coverage Checker", "Methodology & Data Governance"])

with tab_demand:
    if filtered.empty:
        st.write("No postings match the current filter combination.")
    else:
        role_counts = filtered["canonical_role"].value_counts().reset_index()
        role_counts.columns = ["Role", "Postings"]
        role_counts["Share (%)"] = (role_counts["Postings"] / len(filtered) * 100).round(1)
        fig = px.bar(
            role_counts.sort_values("Share (%)"),
            x="Share (%)", y="Role", orientation="h",
            text="Share (%)", template=plotly_tpl,
            color_discrete_sequence=[accent],
            title="Normalised Role Share (%) Within Selected Market",
        )
        fig.update_layout(margin=dict(l=10, r=10, t=40, b=10), height=360, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False, "responsive": True})

        st.subheader("Most Requested Technical Skills by Role")
        role_pick = st.selectbox("Inspect role skill frequency", role_counts["Role"].tolist())
        role_ads = filtered[filtered["canonical_role"] == role_pick]
        role_ps = ps[ps["posting_id"].isin(role_ads["id"])].merge(skills, left_on="skill_id", right_on="id")
        if not role_ps.empty:
            sk_df = role_ps["name"].value_counts().reset_index()
            sk_df.columns = ["Skill", "Postings"]
            sk_df["Frequency (%)"] = (sk_df["Postings"] / len(role_ads) * 100).round(1)
            st.dataframe(sk_df, use_container_width=True, hide_index=True)

with tab_checker:
    st.subheader("Exact Posting Coverage & Marginal Skill Unlock")
    st.write("Select your current technical skills to see exact counts of sampled postings where 100% of extracted technical requirements are covered by your stack.")
    if filtered.empty:
        st.write("Adjust the country or experience filter above to evaluate a role.")
    else:
        c1, c2 = st.columns([1, 2])
        with c1:
            target_role = st.selectbox("Target Role", sorted(filtered["canonical_role"].unique().tolist()), key="chk_role")
        with c2:
            all_skill_names = sorted(skills["name"].unique().tolist())
            default_sel = [s for s in ["Python", "SQL", "Git"] if s in all_skill_names]
            chosen_skills = st.multiselect("Your Current Technical Skills", all_skill_names, default=default_sel)

        target_ads = filtered[filtered["canonical_role"] == target_role]
        res = compute_factual_coverage(target_ads, ps, skills, set(chosen_skills))

        m1, m2 = st.columns(2)
        m1.metric(
            "Postings 100% Covered by Your Stack",
            f"{res['covered']} / {res['total']} ({res['covered_pct']}%)",
        )
        top_unlock = res["unlocks"][0]["Skill"] if res["unlocks"] else "None needed"
        m2.metric("Highest-Impact Next Skill", top_unlock)

        if res["unlocks"]:
            st.markdown("#### Ranked Missing Skills by Direct Posting Unlock")
            st.dataframe(pd.DataFrame(res["unlocks"]), use_container_width=True, hide_index=True)
        st.caption("Disclaimer: Coverage counts measure deterministic keyword overlap across sampled postings, not hiring probability.")

with tab_method:
    st.markdown(
        """### How SQiL Works (Glass-Box Methodology)
        - **Country Normalisation:** Raw posting counts are converted into within-country shares (%) so large markets (such as the US) do not distort smaller markets.
        - **Deterministic Skill Extraction:** Skills are detected using compiled word-boundary regular expressions (`config.yaml`) rather than black-box scoring.
        - **4-Tier Experience Classifier:** Postings are tagged into `Internship`, `Junior`, `Mid / Unspecified`, or `Senior` using strict priority rules so entry-level requirements stay visible.
        - **Copyright & Privacy Compliance:** Full job descriptions are processed transiently in RAM and never stored. Zero user cookies, IP addresses, or personal identifiers are collected.
        - **Salary Exclusion:** Salary numbers are intentionally omitted in v1 to avoid cross-currency distortion and undisclosed-range bias.
        """
    )

st.divider()
st.caption("SQiL Labour Market Intelligence | Market data powered by Adzuna and official US federal listings via USAJOBS.gov.")
