"""
Africa Skills Intelligence Dashboard
Dark-themed Streamlit app — 5 tabs:
  Overview · Skills Radar · Roles & Seniority · Employers & Salary · Job Explorer
"""

from __future__ import annotations

import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import psycopg2
import psycopg2.extras
import streamlit as st

# ── Page config ────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Africa Skills Intelligence",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Theme ──────────────────────────────────────────────────────────────────────

st.markdown("""
<style>
:root {
    --bg:       #080b14;
    --surface:  #111827;
    --card:     #161d2f;
    --border:   #1e2d47;
    --accent:   #3b82f6;
    --accent2:  #f59e0b;
    --accent3:  #10b981;
    --accent4:  #a78bfa;
    --text:     #f1f5f9;
    --muted:    #64748b;
    --danger:   #ef4444;
}

/* ── base ── */
.stApp                          { background: var(--bg); }
.block-container                { padding-top: 1.5rem !important; }

/* ── sidebar ── */
section[data-testid="stSidebar"]               { background: var(--surface); border-right: 1px solid var(--border); }
section[data-testid="stSidebar"] .stMarkdown   { color: var(--text); }

/* ── metrics ── */
div[data-testid="metric-container"] {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1rem 1.2rem;
}
div[data-testid="metric-container"] label               { color: var(--muted) !important; font-size: 0.78rem; letter-spacing: 0.05em; text-transform: uppercase; }
div[data-testid="metric-container"] [data-testid="stMetricValue"]  { color: var(--accent) !important; font-size: 1.65rem; font-weight: 700; }
div[data-testid="metric-container"] [data-testid="stMetricDelta"] { font-size: 0.8rem; }

/* ── tabs ── */
div[data-baseweb="tab-list"]                          { gap: 4px; border-bottom: 1px solid var(--border); }
button[data-baseweb="tab"]                            { background: transparent; color: var(--muted) !important; font-weight: 600; font-size: 0.88rem; border-radius: 6px 6px 0 0; padding: 0.5rem 1rem; }
button[data-baseweb="tab"]:hover                      { color: var(--text) !important; background: var(--card); }
button[data-baseweb="tab"][aria-selected="true"]      { color: var(--accent) !important; border-bottom: 2px solid var(--accent); background: transparent; }

/* ── headings ── */
h1, h2, h3, h4 { color: var(--text) !important; }

/* ── dataframes ── */
.stDataFrame  { border-radius: 10px; overflow: hidden; }
div[data-testid="stDataFrameResizable"] { border: 1px solid var(--border) !important; border-radius: 10px; }

/* ── divider ── */
hr { border-color: var(--border); margin: 1.2rem 0; }

/* ── section header ── */
.section-header {
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--muted);
    margin: 0 0 0.6rem 0;
}

/* ── KPI banner ── */
.kpi-row { display: flex; gap: 1px; margin-bottom: 1.4rem; background: var(--border); border-radius: 14px; overflow: hidden; }
.kpi-cell {
    flex: 1;
    background: var(--card);
    padding: 1.1rem 1.5rem;
}
.kpi-cell:first-child { border-radius: 14px 0 0 14px; }
.kpi-cell:last-child  { border-radius: 0 14px 14px 0; }
.kpi-label { font-size: 0.7rem; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; color: var(--muted); margin-bottom: 0.3rem; }
.kpi-value { font-size: 1.6rem; font-weight: 800; line-height: 1.1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kpi-sub   { font-size: 0.72rem; color: var(--muted); margin-top: 0.2rem; }
.c1 .kpi-value { color: var(--accent); }
.c2 .kpi-value { color: var(--accent2); }
.c3 .kpi-value { color: var(--accent3); }
.c4 .kpi-value { color: var(--accent4); }
.c5 .kpi-value { color: #f472b6; }
.c6 .kpi-value { color: #38bdf8; }

/* ── source pill ── */
.source-pill {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 4px 10px; border-radius: 20px; font-size: 0.75rem; font-weight: 600;
    border: 1px solid var(--border); background: var(--card); color: var(--text);
    margin: 2px;
}
.src-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }

/* ── stat chip ── */
.chip {
    display: inline-block;
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.35rem 0.75rem;
    font-size: 0.78rem;
    color: var(--muted);
    margin: 2px;
}
.chip b { color: var(--text); }
</style>
""", unsafe_allow_html=True)

# ── Plotly theme ───────────────────────────────────────────────────────────────

LAYOUT = dict(
    paper_bgcolor="#161d2f",
    plot_bgcolor="#161d2f",
    font=dict(color="#f1f5f9", family="Inter, system-ui, sans-serif", size=12),
    title_font=dict(size=14, color="#f1f5f9", family="Inter, system-ui, sans-serif"),
    margin=dict(l=12, r=12, t=38, b=12),
    showlegend=True,
    legend=dict(bgcolor="#161d2f", bordercolor="#1e2d47", font=dict(color="#f1f5f9", size=11)),
    xaxis=dict(gridcolor="#1e2d47", linecolor="#1e2d47", tickfont=dict(color="#94a3b8")),
    yaxis=dict(gridcolor="#1e2d47", linecolor="#1e2d47", tickfont=dict(color="#94a3b8")),
)

SOURCE_COLORS = {
    "BrighterMonday":   "#3b82f6",
    "MyJobMag":         "#f59e0b",
    "Fuzu":             "#10b981",
    "CorporateStaffing":"#a78bfa",
    "JobWebKenya":      "#f472b6",
    "RemoteOK":         "#38bdf8",
}
SOURCE_DOT_CSS = "".join(
    f'.dot-{src.lower().replace(" ","")} {{ background: {col}; }}'
    for src, col in SOURCE_COLORS.items()
)

PALETTE = list(SOURCE_COLORS.values()) + px.colors.qualitative.Plotly


def _apply(fig, height: int = 400, **kwargs):
    fig.update_layout(**{**LAYOUT, "height": height, **kwargs})
    return fig


# ── DB helpers ─────────────────────────────────────────────────────────────────

def _conn():
    c = psycopg2.connect(
        host=os.environ.get("APP_DB_HOST", "localhost"),
        port=int(os.environ.get("APP_DB_PORT", "5432")),
        dbname=os.environ.get("APP_DB_NAME", "africa_skills"),
        user=os.environ.get("APP_DB_USER", "africa_user"),
        password=os.environ.get("APP_DB_PASSWORD", "africa_pass"),
        cursor_factory=psycopg2.extras.RealDictCursor,
    )
    c.autocommit = True
    return c


def query(sql: str, params=None) -> pd.DataFrame:
    conn = None
    try:
        conn = _conn()
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        return pd.DataFrame(rows)
    except Exception as exc:
        st.error(f"Query error: {exc}")
        return pd.DataFrame()
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


# ── Data loaders ───────────────────────────────────────────────────────────────


@st.cache_data(ttl=300)
def load_kpis() -> dict:
    rows = {}
    parts = {
        "total_jobs":   "SELECT count(*) v FROM public.raw_jobs",
        "sources":      "SELECT count(DISTINCT source) v FROM public.raw_jobs",
        "companies":    "SELECT count(DISTINCT company) v FROM public.raw_jobs WHERE company NOT IN ('N/A','')",
        "skills":       "SELECT count(DISTINCT skill_name) v FROM public.raw_job_skills",
        "with_date":    "SELECT count(*) v FROM public.raw_jobs WHERE posted_date IS NOT NULL AND posted_date != ''",
        "with_salary":  "SELECT count(*) v FROM public.raw_jobs WHERE salary_kes_monthly IS NOT NULL",
    }
    for key, sql in parts.items():
        df = query(sql)
        rows[key] = int(df.iloc[0]["v"]) if not df.empty else 0
    return rows


@st.cache_data(ttl=300)
def load_source_breakdown() -> pd.DataFrame:
    return query("""
        SELECT source,
               count(*)                                          AS jobs,
               count(DISTINCT company) FILTER (WHERE company NOT IN ('N/A','')) AS companies,
               count(*) FILTER (WHERE posted_date IS NOT NULL AND posted_date != '') AS with_date,
               count(*) FILTER (WHERE salary_kes_monthly IS NOT NULL) AS with_salary
        FROM public.raw_jobs
        GROUP BY source
        ORDER BY jobs DESC
    """)


@st.cache_data(ttl=300)
def load_jobs_timeline() -> pd.DataFrame:
    return query("""
        SELECT posted_date::date AS day, source, count(*) AS jobs
        FROM public.raw_jobs
        WHERE posted_date IS NOT NULL AND posted_date != ''
          AND posted_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'
        GROUP BY 1, 2
        ORDER BY 1
    """)


@st.cache_data(ttl=300)
def load_skill_demand() -> pd.DataFrame:
    return query("""
        SELECT skill_name, skill_category, job_count, mention_count,
               total_jobs, pct_jobs_requiring, demand_rank
        FROM marts.mart_skill_demand
        ORDER BY demand_rank
    """)


@st.cache_data(ttl=300)
def load_role_distribution() -> pd.DataFrame:
    return query("""
        SELECT role_label, seniority_level, job_count, avg_skill_count,
               avg_salary_kes, role_total, pct_of_all_jobs, pct_within_role
        FROM marts.mart_role_distribution
        ORDER BY role_total DESC, seniority_level
    """)


@st.cache_data(ttl=300)
def load_employer_landscape() -> pd.DataFrame:
    return query("""
        SELECT company, job_count, distinct_roles, avg_salary_kes,
               min_salary_kes, max_salary_kes, primary_source,
               most_common_seniority, last_seen_date, employer_rank
        FROM marts.mart_employer_landscape
        ORDER BY employer_rank
        LIMIT 60
    """)


@st.cache_data(ttl=300)
def load_salary_ranges() -> pd.DataFrame:
    return query("""
        SELECT role_label, seniority_level, sample_size,
               min_kes, p25_kes, median_kes, mean_kes, p75_kes, max_kes
        FROM marts.mart_salary_ranges
    """)


@st.cache_data(ttl=300)
def load_location_analysis() -> pd.DataFrame:
    return query("""
        SELECT city, job_count, distinct_employers, avg_salary_kes,
               top_role, top_seniority, location_rank
        FROM marts.mart_location_analysis
        ORDER BY location_rank
    """)


@st.cache_data(ttl=300)
def load_jobs_explorer() -> pd.DataFrame:
    return query("""
        SELECT j.job_id, j.title, j.company, j.location,
               j.salary_text, j.salary_kes_monthly, j.posted_date,
               j.url, j.source, j.seniority_level, j.scraped_date,
               coalesce(r.role_label, 'Other')                           AS role_label,
               coalesce(sc.skill_list, '')                               AS skills
        FROM staging.stg_jobs j
        LEFT JOIN (SELECT job_id, role_label FROM public.raw_job_roles) r
               ON r.job_id = j.job_id
        LEFT JOIN (
            SELECT job_id, string_agg(skill_name, ', ' ORDER BY skill_name) AS skill_list
            FROM public.raw_job_skills GROUP BY job_id
        ) sc ON sc.job_id = j.job_id
        ORDER BY j.scraped_date DESC, j.job_id DESC
    """)


# ── Formatters ─────────────────────────────────────────────────────────────────

def fmt_kes(val) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return "—"
    v = float(val)
    if v >= 1_000_000:
        return f"KES {v/1_000_000:.1f}M"
    if v >= 1_000:
        return f"KES {v/1_000:.0f}K"
    return f"KES {v:.0f}"


def source_pill(name: str) -> str:
    col = SOURCE_COLORS.get(name, "#64748b")
    return (f'<span class="source-pill">'
            f'<span class="src-dot" style="background:{col}"></span>{name}</span>')


# ── Sidebar ────────────────────────────────────────────────────────────────────

kpis = load_kpis()
src_df = load_source_breakdown()

with st.sidebar:
    st.markdown("## 🌍 Africa Skills Intel")
    st.markdown('<p class="section-header">Live Pipeline</p>', unsafe_allow_html=True)

    st.metric("Jobs Indexed", f"{kpis.get('total_jobs', 0):,}")
    st.metric("Employers", f"{kpis.get('companies', 0):,}")
    st.metric("Skills Tracked", f"{kpis.get('skills', 0):,}")

    st.divider()
    st.markdown('<p class="section-header">Active Sources</p>', unsafe_allow_html=True)

    if not src_df.empty:
        for _, row in src_df.iterrows():
            col = SOURCE_COLORS.get(row["source"], "#64748b")
            st.markdown(
                f'<div style="display:flex;justify-content:space-between;align-items:center;'
                f'padding:5px 0;border-bottom:1px solid #1e2d47;">'
                f'<span style="display:flex;align-items:center;gap:6px;">'
                f'<span style="width:8px;height:8px;border-radius:50%;background:{col};display:inline-block;"></span>'
                f'<span style="color:#f1f5f9;font-size:0.82rem;">{row["source"]}</span></span>'
                f'<span style="color:#64748b;font-size:0.82rem;font-weight:600;">{int(row["jobs"])}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
    else:
        for src in ["BrighterMonday", "MyJobMag", "Fuzu", "CorporateStaffing", "JobWebKenya", "RemoteOK"]:
            st.markdown(f"- {src}")

    st.divider()
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.caption("Refreshes automatically every 5 min · Airflow runs daily")


# ── Header ─────────────────────────────────────────────────────────────────────

st.markdown(
    '<h1 style="margin-bottom:0.1rem;">Africa Skills Intelligence</h1>'
    '<p style="color:#64748b;font-size:0.92rem;margin-top:0;">Real-time tech job market analysis across Africa · '
    '6 sources · Updates daily</p>',
    unsafe_allow_html=True,
)

# ── KPI Banner ─────────────────────────────────────────────────────────────────

skills_df = load_skill_demand()
employers_df = load_employer_landscape()
salary_df = load_salary_ranges()

top_skill   = str(skills_df.iloc[0]["skill_name"]) if not skills_df.empty else "—"
top_employer = str(employers_df.iloc[0]["company"]) if not employers_df.empty else "—"
top_source  = str(src_df.iloc[0]["source"]) if not src_df.empty else "—"
top_src_n   = int(src_df.iloc[0]["jobs"]) if not src_df.empty else 0
median_sal  = fmt_kes(salary_df["median_kes"].median()) if not salary_df.empty and "median_kes" in salary_df.columns else "—"
pct_dated   = round(kpis.get("with_date", 0) / max(kpis.get("total_jobs", 1), 1) * 100)

st.markdown(f"""
<div class="kpi-row">
  <div class="kpi-cell c1">
    <div class="kpi-label">Jobs Indexed</div>
    <div class="kpi-value">{kpis.get('total_jobs', 0):,}</div>
    <div class="kpi-sub">{kpis.get('sources', 0)} active sources</div>
  </div>
  <div class="kpi-cell c2">
    <div class="kpi-label">Top In-Demand Skill</div>
    <div class="kpi-value">{top_skill}</div>
    <div class="kpi-sub">{len(skills_df)} skills tracked</div>
  </div>
  <div class="kpi-cell c3">
    <div class="kpi-label">Top Hiring Employer</div>
    <div class="kpi-value">{top_employer}</div>
    <div class="kpi-sub">{kpis.get('companies', 0):,} employers total</div>
  </div>
  <div class="kpi-cell c4">
    <div class="kpi-label">Median Salary</div>
    <div class="kpi-value">{median_sal}</div>
    <div class="kpi-sub">RemoteOK sample</div>
  </div>
  <div class="kpi-cell c5">
    <div class="kpi-label">Largest Source</div>
    <div class="kpi-value">{top_source}</div>
    <div class="kpi-sub">{top_src_n:,} postings</div>
  </div>
  <div class="kpi-cell c6">
    <div class="kpi-label">Date Coverage</div>
    <div class="kpi-value">{kpis.get('with_date', 0):,}</div>
    <div class="kpi-sub">{pct_dated}% of all jobs</div>
  </div>
</div>
""", unsafe_allow_html=True)

# ── Tabs ───────────────────────────────────────────────────────────────────────

tab_ov, tab_sk, tab_ro, tab_em, tab_ex = st.tabs([
    "📊 Overview",
    "🎯 Skills Radar",
    "👔 Roles & Seniority",
    "🏢 Employers & Salary",
    "🔍 Job Explorer",
])


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 0 — OVERVIEW
# ═══════════════════════════════════════════════════════════════════════════════

with tab_ov:
    if src_df.empty:
        st.info("No data yet — trigger the Airflow DAG to ingest jobs.")
        st.stop()

    col_l, col_r = st.columns([1, 1], gap="medium")

    # ── Source breakdown donut ─────────────────────────────────────────────────
    with col_l:
        st.markdown("#### Jobs by Source")
        fig_src = px.pie(
            src_df, names="source", values="jobs",
            hole=0.52,
            color="source",
            color_discrete_map=SOURCE_COLORS,
        )
        fig_src.update_traces(
            textinfo="label+value",
            textfont_size=12,
            pull=[0.03] * len(src_df),
        )
        _apply(fig_src, height=380, showlegend=False)
        st.plotly_chart(fig_src, use_container_width=True)

    # ── Source data-quality table ──────────────────────────────────────────────
    with col_r:
        st.markdown("#### Source Coverage")
        disp = src_df.copy()
        disp["Date %"] = (disp["with_date"] / disp["jobs"] * 100).round(0).astype(int).astype(str) + "%"
        disp["Salary %"] = (disp["with_salary"] / disp["jobs"] * 100).round(0).astype(int).astype(str) + "%"
        disp = disp.rename(columns={
            "source": "Source", "jobs": "Jobs",
            "companies": "Employers", "with_date": "w/ Date", "with_salary": "w/ Salary",
        })
        st.dataframe(
            disp[["Source", "Jobs", "Employers", "Date %", "Salary %"]],
            use_container_width=True, hide_index=True, height=380,
        )

    st.divider()

    # ── Timeline of dated jobs ─────────────────────────────────────────────────
    tl_df = load_jobs_timeline()
    if not tl_df.empty:
        st.markdown("#### Job Posting Timeline *(sources with date data)*")
        tl_df["day"] = pd.to_datetime(tl_df["day"])
        fig_tl = px.bar(
            tl_df, x="day", y="jobs", color="source",
            color_discrete_map=SOURCE_COLORS,
            labels={"day": "Date", "jobs": "Postings", "source": "Source"},
            barmode="stack",
        )
        _apply(fig_tl, height=280)
        fig_tl.update_layout(xaxis_title=None, legend_title_text=None)
        st.plotly_chart(fig_tl, use_container_width=True)
    else:
        st.info("No dated postings yet — CorporateStaffing and RemoteOK provide dates.")

    st.divider()

    # ── Location + top skills side by side ────────────────────────────────────
    col_loc, col_sk = st.columns([1, 1], gap="medium")

    with col_loc:
        loc_df = load_location_analysis()
        if not loc_df.empty:
            st.markdown("#### Jobs by City / Region")
            fig_loc = px.bar(
                loc_df.sort_values("job_count", ascending=True),
                x="job_count", y="city", orientation="h",
                color="job_count",
                color_continuous_scale=["#1e2d47", "#3b82f6"],
                text="job_count",
                labels={"job_count": "Jobs", "city": ""},
            )
            fig_loc.update_traces(textposition="outside")
            fig_loc.update_coloraxes(showscale=False)
            _apply(fig_loc, height=320, yaxis_title=None)
            st.plotly_chart(fig_loc, use_container_width=True)

    with col_sk:
        if not skills_df.empty:
            st.markdown("#### Top 10 In-Demand Skills")
            top10 = skills_df.head(10).sort_values("job_count", ascending=True)
            fig_sk = px.bar(
                top10, x="job_count", y="skill_name", orientation="h",
                color="skill_category",
                color_discrete_sequence=PALETTE,
                text="job_count",
                labels={"job_count": "Jobs", "skill_name": "", "skill_category": "Category"},
            )
            fig_sk.update_traces(textposition="outside")
            _apply(fig_sk, height=320, yaxis_title=None)
            st.plotly_chart(fig_sk, use_container_width=True)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 1 — SKILLS RADAR
# ═══════════════════════════════════════════════════════════════════════════════

with tab_sk:
    if skills_df.empty:
        st.info("No skill data yet. Run the pipeline first.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Skills Tracked", len(skills_df))
        c2.metric("Top Skill", str(skills_df.iloc[0]["skill_name"]))
        top_cat = skills_df["skill_category"].value_counts().idxmax()
        c3.metric("Dominant Category", top_cat)
        avg_pct = skills_df["pct_jobs_requiring"].mean()
        c4.metric("Avg Job Coverage", f"{avg_pct:.1f}%")

        st.divider()

        # ── Full bar chart ─────────────────────────────────────────────────────
        top_n = st.slider("Show top N skills", 10, min(50, len(skills_df)), 25, step=5, key="sk_n")
        chart_df = skills_df.head(top_n).sort_values("job_count")
        fig_bar = px.bar(
            chart_df, x="job_count", y="skill_name", orientation="h",
            color="skill_category", color_discrete_sequence=PALETTE,
            text="job_count",
            labels={"job_count": "Job Postings", "skill_name": "Skill", "skill_category": "Category"},
        )
        fig_bar.update_traces(textposition="outside")
        _apply(fig_bar, height=max(500, top_n * 28), yaxis_title=None)
        st.plotly_chart(fig_bar, use_container_width=True)

        st.divider()

        cl, cr = st.columns([1, 1], gap="medium")

        with cl:
            st.markdown("#### Demand by Category")
            cat_df = skills_df.groupby("skill_category")["job_count"].sum().reset_index()
            fig_cat = px.pie(
                cat_df, names="skill_category", values="job_count",
                hole=0.5, color_discrete_sequence=PALETTE,
            )
            fig_cat.update_traces(textinfo="label+percent", pull=[0.03] * len(cat_df))
            _apply(fig_cat, height=360, showlegend=False)
            st.plotly_chart(fig_cat, use_container_width=True)

        with cr:
            st.markdown("#### Explore by Category")
            sel_cat = st.selectbox(
                "Category", sorted(skills_df["skill_category"].unique()), key="sk_cat"
            )
            filt = skills_df[skills_df["skill_category"] == sel_cat].head(15).sort_values("job_count")
            fig_filt = px.bar(
                filt, x="job_count", y="skill_name", orientation="h",
                color_discrete_sequence=["#3b82f6"],
                text="job_count",
                labels={"job_count": "Jobs", "skill_name": ""},
            )
            fig_filt.update_traces(textposition="outside")
            _apply(fig_filt, height=360, yaxis_title=None, showlegend=False)
            st.plotly_chart(fig_filt, use_container_width=True)

        st.divider()
        st.markdown("#### Full Skills Table")
        tbl = skills_df[["demand_rank", "skill_name", "skill_category", "job_count", "pct_jobs_requiring"]].rename(columns={
            "demand_rank": "#", "skill_name": "Skill", "skill_category": "Category",
            "job_count": "Jobs", "pct_jobs_requiring": "% of All Jobs",
        })
        st.dataframe(tbl, use_container_width=True, hide_index=True)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 2 — ROLES & SENIORITY
# ═══════════════════════════════════════════════════════════════════════════════

with tab_ro:
    roles_df = load_role_distribution()

    if roles_df.empty:
        st.info("No role data yet.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        total_rc = int(roles_df["job_count"].sum())
        c1.metric("Jobs Classified", f"{total_rc:,}")
        top_role = roles_df.groupby("role_label")["job_count"].sum().idxmax()
        c2.metric("Most Common Role", top_role)
        top_sen = roles_df.groupby("seniority_level")["job_count"].sum().idxmax()
        c3.metric("Dominant Seniority", top_sen)
        avg_sk = roles_df["avg_skill_count"].mean()
        c4.metric("Avg Skills / Job", f"{avg_sk:.1f}")

        st.divider()

        cl, cr = st.columns([1, 1], gap="medium")

        with cl:
            st.markdown("#### Job Count by Role")
            role_totals = (
                roles_df.groupby("role_label")["job_count"].sum()
                .reset_index().sort_values("job_count", ascending=False)
            )
            fig_r = px.bar(
                role_totals, x="role_label", y="job_count",
                color="role_label", color_discrete_sequence=PALETTE,
                text="job_count",
                labels={"role_label": "", "job_count": "Jobs"},
            )
            fig_r.update_traces(textposition="outside")
            _apply(fig_r, height=380, showlegend=False, xaxis_tickangle=-30)
            st.plotly_chart(fig_r, use_container_width=True)

        with cr:
            st.markdown("#### Seniority Pyramid")
            sen_order = ["Junior", "Mid", "Senior", "Lead", "Manager"]
            sen_totals = (
                roles_df.groupby("seniority_level")["job_count"].sum()
                .reindex(sen_order).dropna().reset_index()
            )
            fig_sen = px.funnel(
                sen_totals, x="job_count", y="seniority_level",
                color_discrete_sequence=["#3b82f6"],
                labels={"seniority_level": "", "job_count": "Jobs"},
            )
            _apply(fig_sen, height=380)
            st.plotly_chart(fig_sen, use_container_width=True)

        st.divider()
        st.markdown("#### Role × Seniority Heatmap")
        pivot = roles_df.pivot_table(
            index="role_label", columns="seniority_level",
            values="job_count", aggfunc="sum", fill_value=0,
        ).reindex(columns=[c for c in sen_order if c in roles_df["seniority_level"].unique()])
        fig_heat = px.imshow(
            pivot, text_auto=True, aspect="auto",
            color_continuous_scale=[[0, "#111827"], [0.3, "#1e3a5f"], [1, "#3b82f6"]],
            labels=dict(x="Seniority", y="Role", color="Jobs"),
        )
        _apply(fig_heat, height=400)
        fig_heat.update_coloraxes(showscale=False)
        st.plotly_chart(fig_heat, use_container_width=True)

        # ── Salary by role if data exists ──────────────────────────────────────
        role_sal = (
            roles_df[roles_df["avg_salary_kes"].notna()]
            .groupby("role_label")["avg_salary_kes"].mean()
            .reset_index().sort_values("avg_salary_kes", ascending=False)
        )
        if not role_sal.empty:
            st.divider()
            st.markdown("#### Average Salary by Role")
            role_sal["fmt"] = role_sal["avg_salary_kes"].apply(fmt_kes)
            fig_rsal = px.bar(
                role_sal, x="role_label", y="avg_salary_kes",
                text="fmt", color="role_label", color_discrete_sequence=PALETTE,
                labels={"role_label": "", "avg_salary_kes": "Avg KES/month"},
            )
            fig_rsal.update_traces(textposition="outside")
            _apply(fig_rsal, height=340, showlegend=False, xaxis_tickangle=-30)
            st.plotly_chart(fig_rsal, use_container_width=True)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 3 — EMPLOYERS & SALARY
# ═══════════════════════════════════════════════════════════════════════════════

with tab_em:
    if employers_df.empty:
        st.info("No employer data yet.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Employers Tracked", f"{len(employers_df):,}")
        c2.metric("Top Employer", str(employers_df.iloc[0]["company"]))
        avg_sal_overall = salary_df["median_kes"].mean() if not salary_df.empty else None
        c3.metric("Overall Median Salary", fmt_kes(avg_sal_overall))
        jobs_w_sal = int(salary_df["sample_size"].sum()) if not salary_df.empty else 0
        c4.metric("Jobs with Salary Data", f"{jobs_w_sal:,}")

        st.divider()

        n_emp = st.slider("Show top N employers", 10, min(60, len(employers_df)), 25, step=5, key="emp_n")
        emp_chart = employers_df.head(n_emp).sort_values("job_count")

        fig_emp = px.bar(
            emp_chart, x="job_count", y="company", orientation="h",
            color="primary_source", color_discrete_map=SOURCE_COLORS,
            text="job_count",
            labels={"job_count": "Postings", "company": "", "primary_source": "Source"},
        )
        fig_emp.update_traces(textposition="outside")
        _apply(fig_emp, height=max(400, n_emp * 22), yaxis_title=None)
        st.plotly_chart(fig_emp, use_container_width=True)

        st.divider()

        if not salary_df.empty:
            cl, cr = st.columns([1, 1], gap="medium")

            with cl:
                st.markdown("#### Salary Distribution by Role")
                fig_box = go.Figure()
                for _, row in salary_df.iterrows():
                    fig_box.add_trace(go.Box(
                        name=row["role_label"],
                        q1=[row["p25_kes"]], median=[row["median_kes"]], q3=[row["p75_kes"]],
                        lowerfence=[row["min_kes"]], upperfence=[row["max_kes"]],
                        mean=[row["mean_kes"]], boxmean=True,
                    ))
                _apply(fig_box, height=420)
                fig_box.update_layout(yaxis_title="KES / month", xaxis_tickangle=-25, showlegend=False)
                st.plotly_chart(fig_box, use_container_width=True)

            with cr:
                st.markdown("#### Median Salary by Seniority")
                sen_sal = (
                    salary_df.groupby("seniority_level")["median_kes"].mean()
                    .reindex(["Junior", "Mid", "Senior", "Lead", "Manager"])
                    .dropna().reset_index()
                )
                if not sen_sal.empty:
                    sen_sal["fmt"] = sen_sal["median_kes"].apply(fmt_kes)
                    fig_ss = px.bar(
                        sen_sal, x="seniority_level", y="median_kes",
                        text="fmt", color="seniority_level",
                        color_discrete_sequence=PALETTE,
                        labels={"seniority_level": "", "median_kes": "Median KES/month"},
                    )
                    fig_ss.update_traces(textposition="outside")
                    _apply(fig_ss, height=420, showlegend=False)
                    st.plotly_chart(fig_ss, use_container_width=True)
                else:
                    st.info("Insufficient salary data per seniority level.")

            st.divider()
            st.markdown("#### Salary Statistics Table")
            sal_tbl = salary_df.copy()
            for col in ["min_kes", "p25_kes", "median_kes", "mean_kes", "p75_kes", "max_kes"]:
                sal_tbl[col] = sal_tbl[col].apply(fmt_kes)
            sal_tbl = sal_tbl.rename(columns={
                "role_label": "Role", "seniority_level": "Seniority", "sample_size": "n",
                "min_kes": "Min", "p25_kes": "P25", "median_kes": "Median",
                "mean_kes": "Mean", "p75_kes": "P75", "max_kes": "Max",
            })
            st.dataframe(sal_tbl, use_container_width=True, hide_index=True)

        else:
            st.info("Salary data comes from RemoteOK — run the pipeline to populate.")

        # ── Location breakdown ─────────────────────────────────────────────────
        loc_df2 = load_location_analysis()
        if not loc_df2.empty:
            st.divider()
            st.markdown("#### Hiring Hotspots")
            cl2, cr2 = st.columns([1, 1], gap="medium")
            with cl2:
                fig_loc2 = px.bar(
                    loc_df2.sort_values("job_count", ascending=False).head(10),
                    x="city", y="job_count",
                    color="top_role", color_discrete_sequence=PALETTE,
                    text="job_count",
                    labels={"city": "", "job_count": "Jobs", "top_role": "Top Role"},
                )
                fig_loc2.update_traces(textposition="outside")
                _apply(fig_loc2, height=340, xaxis_tickangle=-20)
                st.plotly_chart(fig_loc2, use_container_width=True)
            with cr2:
                st.dataframe(
                    loc_df2[["city", "job_count", "distinct_employers", "top_role", "top_seniority"]]
                    .rename(columns={
                        "city": "City", "job_count": "Jobs",
                        "distinct_employers": "Employers",
                        "top_role": "Top Role", "top_seniority": "Top Seniority",
                    }),
                    use_container_width=True, hide_index=True, height=340,
                )


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 4 — JOB EXPLORER
# ═══════════════════════════════════════════════════════════════════════════════

with tab_ex:
    jobs_df = load_jobs_explorer()

    if jobs_df.empty:
        st.info("No jobs yet. Trigger the Airflow pipeline.")
    else:
        # ── Filters ────────────────────────────────────────────────────────────
        fc1, fc2, fc3, fc4, fc5 = st.columns(5)

        with fc1:
            src_opts = ["All"] + sorted(jobs_df["source"].dropna().unique().tolist())
            sel_src = st.selectbox("Source", src_opts, key="ex_src")
        with fc2:
            role_opts = ["All"] + sorted(jobs_df["role_label"].dropna().unique().tolist())
            sel_role = st.selectbox("Role", role_opts, key="ex_role")
        with fc3:
            sen_opts = ["All", "Junior", "Mid", "Senior", "Lead", "Manager"]
            sel_sen = st.selectbox("Seniority", sen_opts, key="ex_sen")
        with fc4:
            # Company filter — top 50 by frequency + "All"
            top_companies = ["All"] + jobs_df["company"].value_counts().head(50).index.tolist()
            sel_co = st.selectbox("Company", top_companies, key="ex_co")
        with fc5:
            skill_q = st.text_input("Skill contains", placeholder="e.g. Python", key="ex_skill")

        filt = jobs_df.copy()
        if sel_src  != "All": filt = filt[filt["source"]       == sel_src]
        if sel_role != "All": filt = filt[filt["role_label"]   == sel_role]
        if sel_sen  != "All": filt = filt[filt["seniority_level"] == sel_sen]
        if sel_co   != "All": filt = filt[filt["company"]      == sel_co]
        if skill_q.strip():
            filt = filt[filt["skills"].str.contains(skill_q.strip(), case=False, na=False)]

        # ── Results bar ────────────────────────────────────────────────────────
        tags = "  ".join([
            f'<span class="chip"><b>{len(filt):,}</b> jobs matched</span>',
            *(
                [f'<span class="chip">Source: <b>{sel_src}</b></span>'] if sel_src != "All" else []
            ),
            *(
                [f'<span class="chip">Role: <b>{sel_role}</b></span>'] if sel_role != "All" else []
            ),
            *(
                [f'<span class="chip">Seniority: <b>{sel_sen}</b></span>'] if sel_sen != "All" else []
            ),
            *(
                [f'<span class="chip">Company: <b>{sel_co}</b></span>'] if sel_co != "All" else []
            ),
            *(
                [f'<span class="chip">Skill: <b>{skill_q}</b></span>'] if skill_q.strip() else []
            ),
        ])
        st.markdown(tags, unsafe_allow_html=True)
        st.markdown("")

        # ── Table ──────────────────────────────────────────────────────────────
        disp_cols = ["title", "company", "location", "source", "role_label",
                     "seniority_level", "posted_date", "salary_kes_monthly", "skills", "url"]
        avail = [c for c in disp_cols if c in filt.columns]
        tbl = filt[avail].copy()
        tbl["salary_kes_monthly"] = tbl["salary_kes_monthly"].apply(fmt_kes)
        tbl = tbl.rename(columns={
            "title": "Title", "company": "Company", "location": "Location",
            "source": "Source", "role_label": "Role", "seniority_level": "Seniority",
            "posted_date": "Posted", "salary_kes_monthly": "Salary",
            "skills": "Skills", "url": "URL",
        })
        st.dataframe(
            tbl, use_container_width=True, hide_index=True,
            height=500,
            column_config={
                "URL": st.column_config.LinkColumn("URL", display_text="↗ View"),
                "Skills": st.column_config.TextColumn("Skills", width="large"),
                "Title": st.column_config.TextColumn("Title", width="medium"),
            },
        )

        # ── Skill frequency for current filter ────────────────────────────────
        if not filt.empty and not skill_q.strip():
            st.divider()
            cl_sk, cr_src = st.columns([1, 1], gap="medium")

            with cl_sk:
                st.markdown("#### Skill Frequency in Filter")
                all_sk: list[str] = []
                for s in filt["skills"].dropna():
                    all_sk.extend(x.strip() for x in s.split(",") if x.strip())
                if all_sk:
                    freq = pd.Series(all_sk).value_counts().head(20).reset_index()
                    freq.columns = ["skill", "count"]
                    fig_freq = px.bar(
                        freq.sort_values("count"), x="count", y="skill",
                        orientation="h", color_discrete_sequence=["#f59e0b"],
                        text="count", labels={"count": "Occurrences", "skill": ""},
                    )
                    fig_freq.update_traces(textposition="outside")
                    _apply(fig_freq, height=460, yaxis_title=None, showlegend=False)
                    st.plotly_chart(fig_freq, use_container_width=True)

            with cr_src:
                st.markdown("#### Source Mix in Filter")
                src_mix = filt["source"].value_counts().reset_index()
                src_mix.columns = ["source", "count"]
                fig_mix = px.pie(
                    src_mix, names="source", values="count",
                    hole=0.45, color="source", color_discrete_map=SOURCE_COLORS,
                )
                fig_mix.update_traces(textinfo="label+value", pull=[0.03] * len(src_mix))
                _apply(fig_mix, height=460, showlegend=False)
                st.plotly_chart(fig_mix, use_container_width=True)


# ── Footer ──────────────────────────────────────────────────────────────────────

st.divider()
st.markdown(
    '<p style="color:#475569;font-size:0.76rem;text-align:center;">'
    'Africa Skills Intelligence · Sources: BrighterMonday · MyJobMag · Fuzu · '
    'CorporateStaffing · JobWebKenya · RemoteOK · '
    'NLP: spaCy EntityRuler · Stack: Python · PostgreSQL · dbt · Airflow 3 · Streamlit'
    '</p>',
    unsafe_allow_html=True,
)
