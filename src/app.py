"""SQiL: Global Computer Science Labour Market Intelligence Platform."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from src.agent import answer_question
from src.queries import compute_factual_coverage, load_market_snapshot
from src.ui import build_base_css, get_theme, render_header_html

st.set_page_config(page_title="SQiL | CS Labour Market Intelligence", page_icon="📊", layout="wide", initial_sidebar_state="collapsed")

hdr_l, hdr_r = st.columns([5, 1])
with hdr_r:
    dark_mode = st.toggle("Dark mode", value=False)

t = get_theme(dark_mode)
st.markdown(build_base_css(t), unsafe_allow_html=True)

postings, ps, skills, last_updated, is_live = load_market_snapshot()

with hdr_l:
    st.markdown(render_header_html(last_updated, t), unsafe_allow_html=True)

if not is_live:
    st.info("Preview mode active: showing representative sample postings. Add SUPABASE_DB_URL and API keys in .env to stream live daily records.")

COUNTRY_LABELS = {"ALL": "All Countries (Global View)", "au": "Australia (AU)", "us": "United States (US)", "gb": "United Kingdom (GB)", "de": "Germany (DE)", "in": "India (IN)", "za": "South Africa (ZA)", "ca": "Canada (CA)"}
TIER_LABELS = {"ALL": "All Experience Levels", "internship": "Internships & Vacation Programs", "junior": "Junior / Graduate", "mid_unspecified": "Mid-Level / Unspecified", "senior": "Senior / Lead"}

f1, f2 = st.columns(2)
with f1:
    avail_countries = ["ALL"] + sorted(postings["country"].unique().tolist())
    sel_country = st.selectbox("Market / Country", avail_countries, format_func=lambda c: COUNTRY_LABELS.get(c, c.upper()))
with f2:
    sel_tier = st.selectbox("Experience Tier", list(TIER_LABELS.keys()), format_func=lambda k: TIER_LABELS[k])

filtered = postings.copy()
if sel_country != "ALL":
    filtered = filtered[filtered["country"] == sel_country]
if sel_tier != "ALL":
    filtered = filtered[filtered["experience_tier"] == sel_tier]

if 0 < len(filtered) < 15:
    st.warning(f"Small sample notice (n = {len(filtered)} postings in this slice). Interpret percentages cautiously.")

unique_emp = filtered["company"].fillna("Unknown").nunique() if not filtered.empty else 0
top_role = filtered["canonical_role"].value_counts().index[0] if not filtered.empty else "N/A"

st.markdown(
    f"<div class='kpi-grid'>"
    f"<div class='kpi-card'><div class='kpi-label'>Sampled CS Postings (30d)</div><div class='kpi-val'>{len(filtered):,}</div></div>"
    f"<div class='kpi-card'><div class='kpi-label'>Unique Employers</div><div class='kpi-val'>{unique_emp:,}</div></div>"
    f"<div class='kpi-card'><div class='kpi-label'>Highest Demand Role</div><div class='kpi-val-role'>{top_role}</div></div>"
    "</div>",
    unsafe_allow_html=True,
)

tab_checker, tab_demand, tab_agent, tab_method = st.tabs(["Skill Coverage Checker", "Role Demand & Skill Weights", "AI Market Analyst", "Methodology & Governance"])

with tab_checker:
    if filtered.empty:
        st.write("No postings match the current filter combination.")
    else:
        c1, c2 = st.columns([1, 2])
        with c1:
            target_role = st.selectbox("Target Role", sorted(filtered["canonical_role"].unique().tolist()), key="chk_role")
        with c2:
            all_skill_names = sorted(skills["name"].unique().tolist())
            default_sel = [s for s in ["Python", "SQL", "Git"] if s in all_skill_names]
            chosen_skills = st.multiselect("Your Technical Stack", all_skill_names, default=default_sel)

        target_ads = filtered[filtered["canonical_role"] == target_role]
        res = compute_factual_coverage(target_ads, ps, skills, set(chosen_skills))
        top_unlock = res["unlocks"][0]["Skill"] if res["unlocks"] else "All sampled requirements covered"
        unlock_gain = res["unlocks"][0]["Direct Full-Match Unlocks (+Postings)"] if res["unlocks"] else 0
        bar_w = min(100.0, res["covered_pct"])

        st.markdown(
            f"<div class='hero-box'>"
            "<div style='display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px;'>"
            f"<div><span class='kpi-label'>Exact 100% Technical Requirement Coverage</span><div class='kpi-val'>{res['covered']} of {res['total']} postings ({res['covered_pct']}%)</div></div>"
            f"<div><span class='kpi-label'>Highest-Leverage Next Skill</span><div class='kpi-val-role'>{top_unlock} (+{unlock_gain} ads)</div></div>"
            "</div>"
            f"<div class='prog-track'><div class='prog-fill' style='width:{bar_w}%;'></div></div>"
            f"<div style='font-size:0.82rem;color:{t['mute']};'>Measures exact set-intersection keyword overlap across sampled {target_role} postings, not hiring probability.</div>"
            "</div>",
            unsafe_allow_html=True,
        )

        if res["unlocks"]:
            st.markdown("#### Missing Skills Ranked by Direct Posting Unlock")
            st.dataframe(pd.DataFrame(res["unlocks"]), use_container_width=True, hide_index=True)

with tab_demand:
    if filtered.empty:
        st.write("No postings match the current filter combination.")
    else:
        role_counts = filtered["canonical_role"].value_counts().reset_index()
        role_counts.columns = ["Role", "Postings"]
        role_counts["Share"] = (role_counts["Postings"] / len(filtered) * 100).round(1)
        rc_sorted = role_counts.sort_values("Share", ascending=True)

        fig = go.Figure(go.Bar(
            x=rc_sorted["Share"], y=rc_sorted["Role"], orientation="h",
            marker=dict(color=t["accent"], cornerradius=6),
            text=[f"{v}%  ({n})" for v, n in zip(rc_sorted["Share"], rc_sorted["Postings"])],
            textposition="outside", cliponaxis=False,
        ))
        fig.update_layout(
            title=dict(text="Within-Market Role Share (%)", font=dict(size=15, color=t["ink"])),
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[0, max(rc_sorted["Share"]) * 1.25]),
            yaxis=dict(showgrid=False, tickfont=dict(size=13, color=t["ink"])),
            margin=dict(l=10, r=40, t=42, b=10), height=max(260, len(rc_sorted) * 46),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Plus Jakarta Sans, sans-serif", color=t["ink"]),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False, "responsive": True})

        st.markdown("#### Technical Skill Frequency by Role")
        role_pick = st.selectbox("Select role to inspect", role_counts["Role"].tolist())
        role_ads = filtered[filtered["canonical_role"] == role_pick]
        role_ps = ps[ps["posting_id"].isin(role_ads["id"])].merge(skills, left_on="skill_id", right_on="id")
        if not role_ps.empty:
            sk_df = role_ps["name"].value_counts().reset_index()
            sk_df.columns = ["Skill", "Postings"]
            sk_df["Frequency (%)"] = (sk_df["Postings"] / len(role_ads) * 100).round(1)
            st.dataframe(sk_df, use_container_width=True, hide_index=True)


with tab_agent:
    st.markdown("#### Constrained Labour Market Analyst")
    st.caption("Answers questions strictly by calling three read-only database tools (top_roles, skill_gap, role_trend). Capped at 8 queries per session.")
    if "agent_queries" not in st.session_state:
        st.session_state["agent_queries"] = 0
    q_input = st.text_input("Ask a question about CS roles, countries, or skill gaps", placeholder="e.g., I know Python and SQL. What should I learn next for Data Engineer?")
    if st.button("Run Grounded Query", type="primary") and q_input.strip():
        if st.session_state["agent_queries"] >= 8:
            st.warning("Session query limit reached (8/8). Refresh the page to start a new session.")
        else:
            st.session_state["agent_queries"] += 1
            out = answer_question(q_input.strip(), postings, ps, skills, last_updated)
            st.markdown(f"<div class='hero-box'><div class='kpi-label'>Tool Called: {out['tool_used']}</div><p style='margin-top:8px;font-size:1rem;'>{out['answer']}</p></div>", unsafe_allow_html=True)
            if out["data"]:
                with st.expander("Inspect raw tool JSON payload"):
                    st.json(out["data"])
with tab_method:
    st.markdown("### Glass-Box Analytical Methodology")
    st.markdown("- **Country Normalisation:** Raw posting counts are converted into within-country shares (%) using SQL window functions so large markets do not distort smaller ones.")
    st.markdown("- **Deterministic Skill Extraction:** Technical skills are matched via compiled word-boundary regular expressions (`config.yaml`) rather than black-box AI scoring.")
    st.markdown("- **4-Tier Seniority Classifier:** Postings are separated into `Internship`, `Junior`, `Mid / Unspecified`, and `Senior` using priority regex rules so entry-level expectations stay visible.")
    st.markdown("- **Copyright & Privacy Compliance:** Full employer descriptions are inspected transiently in RAM and never saved to disk or database tables. Zero user cookies or personal identifiers are stored.")
    st.markdown("- **Intentional Salary Exclusion:** Salary numbers are omitted in v1 to avoid cross-currency distortion and undisclosed-range reporting bias.")

st.markdown(f"<div style='margin-top:2.5rem;padding-top:1rem;border-top:1px solid {t['border']};font-size:0.82rem;color:{t['mute']};'>SQiL Labour Market Intelligence &middot; Market data powered by Adzuna and official US federal listings via USAJOBS.gov.</div>", unsafe_allow_html=True)
