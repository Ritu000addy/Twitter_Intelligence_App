import sys
import os
import time
import streamlit as st
from streamlit_autorefresh import st_autorefresh
import hmac
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import sqlite3
import json
import pandas as pd
import streamlit as st
import plotly.express as px

# Load Streamlit Cloud secrets into environment variables
for key in ["GEMINI_API_KEY"]:
    try:
        if key in st.secrets:
            os.environ[key] = str(st.secrets[key])
    except Exception:
        pass

from backend.database import DB_NAME, get_posts, get_source_reliability, initialize_database
from backend.intelligence.duplicate_detector import detect_group_duplicates
from backend.intelligence.report_generator import generate_pdf_report

from backend.intelligence.claim_extractor import analyze_post
from backend.intelligence.claim_grouping import group_claims
from backend.collectors.scheduler import schedule_active_sources, schedule_source_check
from backend.collectors.source_registry import run_active_sources, add_source, get_sources, set_source_status, delete_source, run_source_by_id
from backend.collectors.source_detector import detect_source_method

initialize_database()

st.set_page_config(
    page_title="Web Intelligence Dashboard",
    page_icon="🔎",
    layout="wide"
)


st.markdown("""
<style>
    .stApp {
        background-color: #0b1120;
        color: #e5e7eb;
    }

    [data-testid="stHeader"] {
        background: #0b1120;
    }

    [data-testid="stSidebar"] {
        background: #101a2b;
        border-right: 1px solid #26364b;
    }

    [data-testid="stSidebar"] > div:first-child {
        padding: 24px 16px;
    }

    [data-testid="stSidebar"] [role="radiogroup"] {
        gap: 8px;
    }

    [data-testid="stSidebar"] [role="radiogroup"] label {
        background: transparent;
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 10px 12px;
        color: #94a3b8;
        transition: 0.2s ease;
    }

    [data-testid="stSidebar"] [role="radiogroup"] label:hover {
        background: #1b2a40;
        color: #f8fafc;
    }

    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
        background: #1e3a5f;
        border-color: #2563eb;
        color: #ffffff;
    }

    [data-testid="stSidebar"] [role="radiogroup"] label > div:first-child {
        display: none;
    }


    h1, h2, h3 {
        color: #f8fafc;
        font-weight: 650;
    }

    [data-testid="stMetric"] {
        background: linear-gradient(145deg, #17263d, #111c2d);
        border: 1px solid #2b405d;
        border-radius: 12px;
        padding: 20px;
        min-height: 120px;
    }

    [data-testid="stMetricLabel"] {
        color: #94a3b8;
        font-size: 12px;
        font-weight: 650;
    }

    [data-testid="stMetricValue"] {
        color: #60a5fa;
        font-size: 30px;
        font-weight: 750;
    }

    .stButton > button {
        border-radius: 8px;
        min-height: 40px;
        font-weight: 650;
        border: 1px solid #334155;
        background: #172338;
        color: #e2e8f0;
    }

    .stButton > button[kind="primary"] {
        background: #2563eb;
        color: white;
        border: none;
    }

    .stButton > button:hover {
        border-color: #60a5fa;
        color: white;
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid #26364b;
        border-radius: 10px;
        overflow: hidden;
    }

    div[data-testid="stForm"] {
        background: #111c2d;
        border: 1px solid #26364b;
        padding: 20px;
        border-radius: 12px;
    }

    div[data-testid="stExpander"] {
        background: #111c2d;
        border: 1px solid #26364b;
        border-radius: 10px;
    }

    hr {
        border-color: #26364b;
    }

    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 1600px;
    }
    
</style>
""", unsafe_allow_html=True)


if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.title("Web Intelligence Dashboard - Login")

    username = st.text_input("Username")
    password = st.text_input("Password", type="password")

    if st.button("Login"):
        if (
            hmac.compare_digest(username, st.secrets["APP_USERNAME"])
            and hmac.compare_digest(password, st.secrets["APP_PASSWORD"])
        ):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Invalid username or password.")

    st.stop()

if not st.session_state.get("scheduler_started", False):
    schedule_active_sources()
    st.session_state.scheduler_started = True

#st.title("Web Intelligence Dashboard")
st_autorefresh(interval=60000, key="dashboard_refresh")
#st.caption("Public web intelligence and cross-source claim monitoring")


header_left, header_right = st.columns([4, 1])

with header_left:
    st.markdown("""
    <div style="padding: 8px 0 18px 0;">
        <div style="font-size:30px; color:#60a5fa;
                    letter-spacing:2px; font-weight:700;">
            WEB INTELLIGENCE PLATFORM
        </div>
        <div style="font-size:14px; color:#94a3b8;
                    margin-top:5px;">
            Public web monitoring · AI-powered claim analysis · Risk intelligence
        </div>
    </div>
    """, unsafe_allow_html=True)

with header_right:
    st.markdown("""
    <div style="text-align:right; padding-top:15px;">
        <span style="background:#123c32; color:#4ade80;
        padding:7px 12px; border-radius:20px;
        font-size:12px; font-weight:700;">
        ● SYSTEM ONLINE
        </span>
    </div>
    """, unsafe_allow_html=True)


st.markdown("""
<div style="font-size:21px; font-weight:700; color:#f1f5f9;
            margin:10px 0 16px 0;">
    Website Monitoring
</div>
""", unsafe_allow_html=True)

if st.button(
    "▶ Run All Active Sources",
    type="primary",
    use_container_width=True
):
    with st.spinner("Collecting data from registered sources..."):
        results = run_active_sources()

    st.markdown("""
    <div style="font-size:18px; font-weight:700; color:#f1f5f9;
                margin:16px 0 12px 0;">
        Collection Summary
    </div>
    """, unsafe_allow_html=True)

    success_count = sum(
        1 for item in results
        if str(item.get("status", "")).upper() in ["SUCCESS", "UNCHANGED"]
    )

    failed_count = len(results) - success_count

    r1, r2, r3 = st.columns(3)

    r1.metric("Sources Processed", len(results))
    r2.metric("Successful", success_count)
    r3.metric("Needs Attention", failed_count)
    with st.expander("View Technical Collection Details"):
        st.json(results)

    for source_result in results:
        collection_result = source_result.get("result", {}) or {}
        documents = collection_result.get("documents", {})

        if documents:
            st.markdown("""
            <div style="font-size:16px; font-weight:650; color:#60a5fa;
                        margin:16px 0 10px 0;">
                Document Extraction Summary
            </div>
            """, unsafe_allow_html=True)
            st.write("Source:", source_result.get("source_name", "Unknown"))

            d1, d2, d3 = st.columns(3)

            d1.metric("DISCOVERED", documents.get("documents_discovered", 0))
            d2.metric("PROCESSED", documents.get("documents_processed", 0))
            d3.metric("REMAINING", documents.get("documents_remaining", 0))

            if documents.get("results"):
                with st.expander("View Individual Document Results"):
                    st.dataframe(
                        pd.DataFrame(documents["results"]),
                        use_container_width=True,
                        hide_index=True
                    )


st.markdown("""
<div style="font-size:20px; font-weight:700; color:#f1f5f9;
            margin:22px 0 14px 0;">
    Register a New Source
</div>
""", unsafe_allow_html=True)

with st.form("register_source_form"):
    source_name = st.text_input("Source Name")
    source_url = st.text_input("Source URL")

    topic = st.text_input("Topic")

    interval = st.number_input(
        "Collection Interval (minutes)",
        min_value=5,
        value=30
    )

    submitted = st.form_submit_button("Detect and Register Source")

    if submitted:
        try:
            if not source_name.strip() or not source_url.strip():
                st.error("Please enter both Source Name and Source URL.")
            else:
                detection = detect_source_method(source_url.strip())

                collection_method = detection.get("method")

                if detection.get("access_restricted"):
                    st.warning(
                        "Access restrictions detected. This source may requir                e "
                        "authorized authentication or manual access approval."
                    )

                    st.json({
                        "requires_login": detection.get("requires_login"),
                        "has_captcha": detection.get("has_captcha"),
                        "access_restricted": detection.get("access_restricted"),
                        "http_status": detection.get("http_status"),
                        "signals": detection.get("signals")
                    })
                    st.stop()

                if not collection_method:
                    st.error(
                        f"Source detection failed: {detection.get('reason')}"
                    )
                else:
                    source_type = {
                        "feed": "feed",
                        "sitemap": "sitemap",
                        "pdf": "pdf"
                    }.get(collection_method, "website")

                    detected_url = detection.get(
                        "feed_url",
                        source_url.strip()
                    )

                    st.info(
                        f"Detected method: {collection_method} | "
                        f"Confidence: {detection.get('confidence')} | "
                        f"Reason: {detection.get('reason')}"
                    )
                        
                    result = add_source(
                        source_name=source_name.strip(),
                        source_url=source_url,
                        source_type=source_type,
                        collection_method=collection_method,
                        topic=topic or None,
                        interval_minutes=int(interval),
                        selector=None
                    )

                    if result:
                        source = next(
                            (
                                item for item in get_sources(active_only=True)
                                if item["source_url"] == detected_url
                                and item["collection_method"] == collection_method
                            ),
                            None
                        )

                        if source:
                            schedule_source_check(source)

                        st.success("Source detected, registered and scheduled successfully.")
                    else:
                        st.warning("This source is already registered.")

        except Exception as e:
            st.error(f"Registration failed: {e}")


st.divider()

if sources := get_sources():

    total_sources = len(sources)

    successful = sum(
        1 for source in sources
        if (source.get("last_status") or "").upper()
        in ("SUCCESS", "UNCHANGED")
    )

    failed = sum(
        1 for source in sources
        if (source.get("last_status") or "").upper()
        in ("FAILED", "ERROR", "NO_CONTENT")
    )

    restricted = sum(
        1 for source in sources
        if (source.get("last_status") or "").upper()
        == "ACCESS_RESTRICTED"
    )

    pending = sum(
        1 for source in sources
        if (source.get("last_status") or "").upper()
        in ("", "PENDING", "NONE")
    )

    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric("Total Sources", total_sources)
    c2.metric("Healthy", successful)
    c3.metric("Needs Attention", failed)
    c4.metric("Restricted", restricted)
    c5.metric("Not Yet Assessed", pending)

st.markdown("""
<div style="font-size:20px; font-weight:700; color:#f1f5f9;
            margin:22px 0 14px 0;">
    Registered Sources
</div>
""", unsafe_allow_html=True)


if sources:
    source_df = pd.DataFrame(sources)

    source_display_df = source_df.copy()

    if not source_display_df.empty:
        source_display_df["last_status"] = (
            source_display_df["last_status"]
            .fillna("PENDING")
            .astype(str)
            .str.upper()
            .replace({
                "SUCCESS": "🟢 SUCCESS",
                "UNCHANGED": "🔵 UNCHANGED",
                "NO_CONTENT": "🟡 NO CONTENT",
                "ERROR": "🔴 ERROR"
            })
        )

    reliability_data = {
        source["source_id"]: source["reliability"]
        for source in get_source_reliability()
    }

    source_display_df["reliability"] = source_display_df["source_id"].map(
        reliability_data
    )

    st.dataframe(
        source_display_df[
            [
                "source_id",
                "source_name",
                "source_url",
                "collection_method",
                "interval_minutes",
                "is_active",
                "last_status",
                "reliability",
                "last_error",
                "last_attempt_at",
                "last_collected_at"
            ]
        ].rename(columns={
        "source_id": "ID",
        "source_name": "SOURCE",
        "source_url": "URL",
        "collection_method": "METHOD",
        "interval_minutes": "INTERVAL (MIN)",
        "is_active": "ACTIVE",
        "last_status": "STATUS",
        "reliability": "RELIABILITY",
        "last_error": "LAST ERROR",
        "last_attempt_at": "LAST ATTEMPT",
        "last_collected_at": "LAST COLLECTED"
    }),
        use_container_width=True,
        hide_index=True,
        height=400
    )

    total_sources = len(sources)
    active_count = sum(1 for s in sources if s["is_active"])
    inactive_count = total_sources - active_count

    source_kpi1, source_kpi2, source_kpi3 = st.columns(3)

    source_kpi1.metric("TOTAL SOURCES", total_sources)
    source_kpi2.metric("ACTIVE SOURCES", active_count)
    source_kpi3.metric("INACTIVE SOURCES", inactive_count)

    active_sources = [
        s for s in sources if s["is_active"]
    ]

    if active_sources:
        selected_source = st.selectbox(
            "Select source to run immediately",
            active_sources,
            format_func=lambda s: f'{s["source_id"]} - {s["source_name"]}',
            key="run_source_select"
        )

        if st.button(
            "▶ Run Selected Source",
            type="primary",
            use_container_width=True
        ):
            with st.spinner("Collecting data..."):
                result = run_source_by_id(
                    selected_source["source_id"]
                )

            if result["status"] == "SUCCESS":
                st.success("Collection completed successfully.")

            elif result["status"] == "UNCHANGED":
                st.info("Collection completed. No new or changed content found.")

            elif result["status"] == "ACCESS_RESTRICTED":
                st.warning("Access restricted. Login or permission may be required.")

            else:
                st.error("Collection failed.")
                st.write(result.get("error", "An unknown collection error occurred."))


            st.markdown("### Collection Result")

            result_status = str(result.get("status", "UNKNOWN")).upper()

            if result_status == "SUCCESS":
                st.success(f"Source: {result.get('source_name', 'Unknown')} · Status: SUCCESS")
            elif result_status == "UNCHANGED":
                st.info(f"Source: {result.get('source_name', 'Unknown')} · Status: UNCHANGED")
            elif result_status == "ACCESS_RESTRICTED":
                st.warning(f"Source: {result.get('source_name', 'Unknown')} · Status: ACCESS RESTRICTED")
            else:
                st.error(f"Source: {result.get('source_name', 'Unknown')} · Status: {result_status}")

            collection_result = result.get("result", {}) or {}

            with st.expander("View Technical Collection Details"):
                st.json(collection_result)

            documents = collection_result.get("documents", {})

            if documents:
                st.markdown("**Document Extraction Summary**")

                d1, d2, d3 = st.columns(3)

                d1.metric(
                    "Documents Discovered",
                    documents.get("documents_discovered", 0)
                )

                d2.metric(
                    "Documents Processed",
                    documents.get("documents_processed", 0)
                )

                d3.metric(
                    "Documents Remaining",
                    documents.get("documents_remaining", 0)
                )

                document_results = documents.get("results", [])

                if document_results:
                    st.dataframe(
                        pd.DataFrame(document_results),
                        use_container_width=True,
                        hide_index=True
                    )
                
    else:
        st.info("No active sources available.")

    st.markdown("""
<div style="font-size:20px; font-weight:700; color:#f1f5f9;
            margin:24px 0 14px 0;">
    Manage a Source
</div>
""", unsafe_allow_html=True)

    source_options = {
        f"{s["source_id"]} - {s["source_name"]}": s 
        for s in sources
    }

    selected_label = st.selectbox(
        "SELECT SOURCE TO MANAGE",
        list(source_options.keys())
    )

    selected_source = source_options[selected_label]

    st.caption(
        f'Method: {selected_source.get("collection_method", "Unknown")} '
        f'· Status: {"ACTIVE" if selected_source["is_active"] else "INACTIVE"}'
    )

    col1, col2 = st.columns(2)

    with col1:
        if selected_source["is_active"]:
            if st.button(
                "Deactivate Source",
                use_container_width=True
            ):
                set_source_status(
                    selected_source["source_id"],
                    False
                )
                schedule_active_sources()
                st.success("Source deactivated.")
                st.rerun()

        else:
            if st.button(
                "Activate Source",
                type="primary",
                use_container_width=True
            ):
                set_source_status(
                    selected_source["source_id"],
                    True
                )
                schedule_active_sources()
                st.success("Source activated and scheduled.")
                st.rerun()

    with col2:
        confirm_delete = st.checkbox(
            "Confirm permanent deletion"
        )

        if st.button(
            "Delete Source",
            disabled=not confirm_delete,
            use_container_width=True
        ):
            delete_source(selected_source["source_id"])
            schedule_active_sources()
            st.success("Source deleted.")
            st.rerun()

else:
    st.info("No sources registered yet.")


st.subheader("Analyze New Posts")

if st.button("Run Claim Analysis"):
    try:
        from backend.ai_pipeline import process_pending_posts

        with st.spinner("Analyzing pending posts with Gemini..."):
            result = process_pending_posts(
                batch_size=10,
                delay_seconds=5
            )

        if result.get("status") == "QUOTA_PAUSED":
            st.warning(
                f"Gemini is temporarily unavailable. "
                f"Analysis paused until {result.get('retry_at', 'later')}."
            )

        else:
            analyzed_count = result.get("analyzed", 0)
            failed_count = result.get("failed", 0)

            st.success(
                f"Analysis completed. "
                f"Successfully analyzed: {analyzed_count} posts. "
                f"Failed: {failed_count}."
            )

            if analyzed_count > 0:
                st.info("Claim grouping has been updated.")

        st.rerun()

    except Exception as e:
        st.error(f"Analysis failed: {e}")

conn = sqlite3.connect(DB_NAME)

posts = pd.read_sql_query("""
    SELECT p.*, a.result_json, pcg.group_id
    FROM posts p
    LEFT JOIN post_analyses a ON p.post_id = a.post_id
    LEFT JOIN post_claim_groups pcg ON p.post_id = pcg.post_id
""", conn)

groups = pd.read_sql_query("""
    SELECT * FROM claim_groups
    ORDER BY total_posts DESC
""", conn)

conn.close()

sources = get_sources()
 
analyses = []
for value in posts["result_json"]:
    try:
        analyses.append(json.loads(value) if value else {})
    except (json.JSONDecodeError, TypeError):
        analyses.append({})

for field in [
    "main_claim", "detected_topic", "entities",
    "language", "stance", "sentiment", 
    "risk_level", "evidence_quote",
    "human_verification_required"
]:
    posts[field] = [a.get(field) for a in analyses]

st.sidebar.markdown("""
<div style="padding:10px 0 18px 0;">
    <div style="font-size:19px; font-weight:750; color:#f1f5f9;">
        WEB INTELLIGENCE
    </div>
    <div style="font-size:11px; letter-spacing:1.5px;
                color:#64748b; margin-top:4px;">
        ANALYTICS & MONITORING
    </div>
    <hr style="border-color:#26364b; margin-top:16px;">
    <div style="font-size:15px; font-weight:650; color:#cbd5e1;">
        FILTERS
    </div>
</div>
""", unsafe_allow_html=True)

st.sidebar.markdown("""
<hr style="border-color:#26364b; margin:16px 0;">
<div style="font-size:15px; font-weight:650; color:#cbd5e1;">
    INTELLIGENCE FILTERS
</div>
""", unsafe_allow_html=True)


st.sidebar.caption("Dashboard · Intelligence Overview")

topics = ["All"] + sorted(posts["topic"].dropna().unique().tolist())
selected_topic = st.sidebar.selectbox(
    "INTELLIGENCE TOPIC",
    topics,
    help="Filter collected intelligence by detected topic."
)

if selected_topic != "All":
    posts = posts[posts["topic"] == selected_topic]
    groups = groups[groups["topic"] == selected_topic]

search = st.sidebar.text_input(
    "SEARCH INTELLIGENCE",
    placeholder="Enter keywords...",
    help="Search collected posts and extracted claims."
)

st.sidebar.markdown("""
<hr style="border-color:#26364b; margin:22px 0 12px 0;">
<div style="font-size:11px; color:#64748b; letter-spacing:1px;">
    WEB INTELLIGENCE PLATFORM
</div>
""", unsafe_allow_html=True)

if search:
    mask = (
        posts["text"].fillna("").str.contains(search, case=False)
        | posts["main_claim"].fillna("").str.contains(search, case=False)
    )
    posts = posts[mask]


total = len(posts)
analysed = int(posts["result_json"].notna().sum())
claims = int(posts["main_claim"].notna().sum())
high_risk = int((posts["risk_level"] == "high").sum())


kpi1, kpi2, kpi3, kpi4 = st.columns(4)

with kpi1:
    st.metric("COLLECTED POSTS", total)

with kpi2:
    st.metric("ANALYSED POSTS", analysed)

with kpi3:
    st.metric("EXTRACTED CLAIMS", claims)

with kpi4:
    st.metric("HIGH-RISK POSTS", high_risk)

st.divider()

st.markdown("""
<div style="font-size:21px; font-weight:700; color:#f1f5f9;
            margin:10px 0 16px 0;">
    Intelligence Overview
</div>
""", unsafe_allow_html=True)

left, right = st.columns(2)

with left:
    stance_data = (
        posts["stance"].fillna("Unknown")
        .value_counts()
        .rename_axis("Stance")
        .reset_index(name="Posts")
    )
    if not stance_data.empty:
        fig = px.pie(
            stance_data, names="Stance", values="Posts",
            title="Post Stance Distribution", hole=0.48
        )

        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#cbd5e1"),
            title_font=dict(size=17, color="#f1f5f9"),
            margin=dict(l=20, r=20, t=55, b=20),
            legend_title_text="Stance"
        )

        st.plotly_chart(fig, use_container_width=True)

with right:
    risk_data = (
        posts["risk_level"].fillna("Unknown")
        .value_counts()
        .rename_axis("Risk")
        .reset_index(name="Posts")
    )
    if not risk_data.empty:
        fig = px.bar(
            risk_data, x="Risk", y="Posts",
            title="Risk Level Distribution", text="Posts"
        )

        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#cbd5e1"),
            title_font=dict(size=17, color="#f1f5f9"),
            margin=dict(l=20, r=20, t=55, b=20),
            xaxis_title="Risk Level",
            yaxis_title="Number of Posts"
        )

        fig.update_traces(
            textposition="outside",
            marker_line_width=0
        )

        st.plotly_chart(fig, use_container_width=True)

st.divider()


st.markdown("""
<div style="font-size:21px; font-weight:700; color:#f1f5f9;
            margin:10px 0 16px 0;">
    Top Claim Groups
</div>
""", unsafe_allow_html=True)

if groups.empty:
    st.info("No multi-post claim groups available.")
else:
    st.dataframe(
        groups[[
            "group_id", "claim_title", "total_posts",
            "total_authors", "total_languages",
            "total_engagement", "risk_level"
        ]],
        use_container_width=True,
        hide_index=True,
        height=320
    )

st.divider()

st.markdown("""
<div style="font-size:21px; font-weight:700; color:#f1f5f9;
            margin:10px 0 16px 0;">
    Claim Group Details
</div>
""", unsafe_allow_html=True)

if not groups.empty:
    group_options = groups["group_id"].tolist()
    selected_group = st.selectbox(
        "Choose an intelligence cluster",
        group_options,
        help="Select a claim cluster to inspect related posts and evidence."
    )

    conn = sqlite3.connect(DB_NAME)
    group_posts = pd.read_sql_query("""
        SELECT p.*, pcg.similarity_score, a.result_json
        FROM posts p
        JOIN post_claim_groups pcg ON p.post_id = pcg.post_id
        LEFT JOIN post_analyses a ON p.post_id = a.post_id
        WHERE pcg.group_id = ?
        ORDER BY p.date ASC
    """, conn, params=(selected_group,))
    conn.close()

    selected_data = groups.loc[groups["group_id"] == selected_group].iloc[0]

    st.write(f"**Claim:** {selected_data['claim_title']}")
    st.write(f"**Summary:** {selected_data['claim_summary']}")
    st.write(f"**Risk Level:** {selected_data['risk_level'].upper()}")
    st.info(f"**Why this claim may be risky:** {selected_data['risk_explanation']}")
    st.write(f"**Human verification required:** {'Yes' if selected_data['human_verification_required'] else 'No'}")
    
    group_analyses = []
    for value in group_posts["result_json"]:
        try:
            group_analyses.append(json.loads(value) if value else {})
        except (json.JSONDecodeError, TypeError):
            group_analyses.append({})

    group_posts["stance"] = [a.get("stance") for a in group_analyses]
    group_posts["language"] = [a.get("language") for a in group_analyses]
    group_posts["risk_level"] = [a.get("risk_level") for a in group_analyses]
    group_posts["evidence_quote"] = [a.get("evidence_quote") for a in group_analyses]

    spread = (
        group_posts.assign(day=group_posts["date"].str[:10])
        .groupby("day").size().reset_index(name="Posts")
    )

    if not spread.empty:
        fig = px.line(
            spread, x="day", y="Posts",
            markers=True, title="Claim Spread Over Time"
        )
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Supporting and Denying Posts**")
    st.dataframe(
        group_posts[[
            "author", "language", "stance",
            "text", "evidence_quote", "date", "url"
        ]],
        use_container_width=True,
        hide_index=True
    )

    st.markdown("**Potential Duplicate / Coordinated Posts**")

    duplicate_pairs = detect_group_duplicates(selected_group)

    if duplicate_pairs:
        duplicate_df = pd.DataFrame(duplicate_pairs)
        st.dataframe(
            duplicate_df,
            use_container_width=True,
            hide_index=True
        )
        st.caption(
            "Similarity flags are indicators only; they do not prove coordination."
            )
    else:
        st.info("No near-identical posts detected in this group.")

st.divider()



st.markdown("""
<div style="font-size:21px; font-weight:700; color:#f1f5f9;
            margin:10px 0 16px 0;">
    High-Risk Posts
</div>
""", unsafe_allow_html=True)

high_risk_posts = posts[posts["risk_level"].isin(["high", "medium"])]

st.dataframe(
    high_risk_posts[[
        "topic", "author", "text", "risk_level",
        "stance", "date", "url"
    ]],
    use_container_width=True,
    hide_index=True
)

st.divider()



st.markdown("""
<div style="font-size:21px; font-weight:700; color:#f1f5f9;
            margin:10px 0 16px 0;">
    All Posts
</div>
""", unsafe_allow_html=True)

st.dataframe(
    posts[[
        "topic", "detected_topic", "entities",
        "author", "language", "main_claim",
        "stance", "sentiment", "risk_level", 
        "date", "url"
    ]],
    use_container_width=True,
    hide_index=True
)

st.divider()



st.subheader("Download PDF Intelligence Report")

available_topics = sorted(
    posts["topic"].dropna().unique().tolist()
)

if not available_topics:
    st.info("No analysed posts available yet. PDF reports will be available after data collection.")

else:
    report_topic = st.selectbox(
        "Select report topic",
        available_topics
    )

if st.button("Generate PDF Report"):
    try:
        report_path = generate_pdf_report(report_topic)

        with open(report_path, "rb") as pdf_file:
            pdf_data = pdf_file.read()

        filename = report_topic.replace(" ", "_").replace("&", "and") + "_Report.pdf"

        st.download_button(
            label="Download PDF",
            data=pdf_data,
            file_name=filename,
            mime="application/pdf"
        )

    except Exception as e:
        st.error(f"PDF report generation failed: {e}")