import os
from datetime import timedelta
import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from ai_summary import generate_action_plan
from diagnostics import run_health_check
from reports import build_weekly_report, send_discord_report
from roblox_api import fetch_game_metrics

load_dotenv()

APP_NAME = "RoLytics"

st.set_page_config(page_title=f"{APP_NAME} — Roblox Creator Analytics", layout="wide")


def get_default_gemini_key():
    """Safely check Streamlit Cloud Secrets first, then local .env."""
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY", "")


# --- Header ---
st.title(APP_NAME)
st.caption("Turn raw Roblox Open Cloud metrics into plain-English update impact, device health alerts, and weekly creator reports.")

# --- 1. Sidebar: Data Source & Setup Guide ---
st.sidebar.header(APP_NAME)
source = st.sidebar.radio(
    "Data Source",
    ["Demo Game (60 days)", "Connect Your Roblox Game"],
)

if source.startswith("Demo"):
    df = pd.read_csv("demo_metrics.csv")
    df["date"] = pd.to_datetime(df["date"])
else:
    st.sidebar.caption("Privacy: your read-only key stays in temporary browser memory and is never stored.")
    with st.sidebar.expander("How to get a read-only API key (30 sec)"):
        st.markdown(
            "1. Open [Creator Hub Credentials](https://create.roblox.com/dashboard/credentials) → **Create API Key**.\n"
            "2. Under **Access Permissions**, pick `universe-analytics` → **`universe.analytics:read`** only.\n"
            "3. Under **Accepted IP Addresses**, add `0.0.0.0/0`.\n"
            "4. Copy your **Universe ID** from your experience's Overview URL."
        )

    user_universe_id = st.sidebar.text_input("Universe ID", placeholder="e.g. 10790041346")
    user_api_key = st.sidebar.text_input("Open Cloud API Key (read-only)", type="password")
    days_back = st.sidebar.slider("Days of History", min_value=7, max_value=90, value=30)

    if st.sidebar.button("Fetch Live Analytics", type="primary"):
        if not user_universe_id.strip() or not user_api_key.strip():
            st.sidebar.error("Enter both a Universe ID and API key.")
        else:
            with st.spinner("Pulling metrics from Roblox Open Cloud..."):
                fetched_df, err = fetch_game_metrics(user_universe_id, user_api_key, days=days_back)
            if err:
                st.sidebar.error(err)
            else:
                st.session_state["live_df"] = fetched_df
                st.sidebar.success(f"Loaded {len(fetched_df)} rows!")

    if "live_df" in st.session_state and not st.session_state["live_df"].empty:
        df = st.session_state["live_df"]
    else:
        st.info("Enter your Universe ID and read-only Open Cloud API key in the sidebar, then click **Fetch Live Analytics**—or switch to **Demo Game (60 days)** to explore immediately.")
        st.stop()

# --- 2. Load or Create Milestones ---
MILESTONES_FILE = "milestones.csv"
if not os.path.isfile(MILESTONES_FILE):
    starter = pd.DataFrame([
        {"date": "2026-11-12", "label": "TikTok Promo #1", "category": "Promo"},
        {"date": "2026-12-04", "label": "v1.2 Mobile UI Update", "category": "Update"},
    ])
    starter.to_csv(MILESTONES_FILE, index=False)

milestones_df = pd.read_csv(MILESTONES_FILE)
milestones_df["date"] = pd.to_datetime(milestones_df["date"])

with st.sidebar.expander("Log a New Milestone"):
    with st.form("milestone_form"):
        m_date = st.date_input("Date")
        m_label = st.text_input("Label", placeholder="e.g. v1.3 New Boss Map")
        m_category = st.selectbox("Type", ["Update", "Promo", "Bugfix", "Event"])
        submitted = st.form_submit_button("Save Milestone")
        if submitted and m_label.strip():
            new_row = pd.DataFrame([{"date": pd.to_datetime(m_date), "label": m_label.strip(), "category": m_category}])
            milestones_df = pd.concat([milestones_df, new_row], ignore_index=True)
            milestones_df.assign(date=milestones_df["date"].dt.strftime("%Y-%m-%d")).to_csv(MILESTONES_FILE, index=False)
            st.success(f"Saved: {m_label}")
            st.rerun()

sensitivity_map = {"Low (fewer alerts)": 2.5, "Normal": 2.0, "High (early warnings)": 1.5}
sensitivity = st.sidebar.select_slider(
    "Alert Sensitivity",
    options=list(sensitivity_map.keys()),
    value="Normal",
)

metric_labels = {
    "DailyActiveUsers": "Daily Active Users (DAU)",
    "AverageSessionLengthMinutes": "Avg Session Length (min)",
    "ForwardD1Retention": "Day-1 Retention",
    "DailyRevenue": "Daily Revenue (Robux)",
}
selected_metric = st.sidebar.selectbox(
    "Primary Metric",
    list(metric_labels.keys()),
    format_func=lambda m: metric_labels[m],
)

def fmt(val, metric_name):
    if metric_name == "ForwardD1Retention":
        return f"{val * 100:.1f}%"
    if metric_name == "AverageSessionLengthMinutes":
        return f"{val:.1f} min"
    return f"{val:,.0f}"

findings = run_health_check(df, milestones_df, z_threshold=sensitivity_map[sensitivity])

# --- 3. Three Clean Tabs ---
tab_overview, tab_impact, tab_report = st.tabs([
    "Overview & Health",
    "Update Impact & Devices",
    "Weekly Report & AI",
])

with tab_overview:
    st.subheader("Automated Health Check")
    if len(df["date"].unique()) < 14:
        st.info("Needs at least 14 days of history to run statistical anomaly detection.")
    elif not findings:
        st.success("All tracked metrics and devices look healthy (within normal range).")
    else:
        for item in findings:
            if item["severity"] == "alert":
                st.error(item["message"])
            else:
                st.success(item["message"])

    metric_df = df[(df["metric"] == selected_metric) & (df["platform"] == "All")].sort_values("date")
    if metric_df.empty:
        st.warning("No data found for this metric yet.")
    else:
        col1, col2, col3 = st.columns(3)
        col1.metric("Latest Day", fmt(metric_df["value"].iloc[-1], selected_metric))
        col2.metric("Last 7-Day Avg", fmt(metric_df["value"].tail(7).mean(), selected_metric))
        col3.metric("Period Peak", fmt(metric_df["value"].max(), selected_metric))

        st.subheader(metric_labels[selected_metric])
        line = alt.Chart(metric_df).mark_line(point=True, color="#3B82F6").encode(
            x=alt.X("date:T", title="Date"),
            y=alt.Y("value:Q", title=metric_labels[selected_metric]),
            tooltip=[alt.Tooltip("date:T", title="Date"), alt.Tooltip("value:Q", title="Value")],
        )

        in_range = milestones_df[
            (milestones_df["date"] >= metric_df["date"].min())
            & (milestones_df["date"] <= metric_df["date"].max())
        ]
        if not in_range.empty:
            rules = alt.Chart(in_range).mark_rule(color="#F97316", strokeDash=[5, 5], size=2).encode(
                x="date:T",
                tooltip=["date:T", "label:N", "category:N"],
            )
            labels = alt.Chart(in_range).mark_text(
                align="left", dx=6, dy=-4, color="#F97316", fontSize=12
            ).encode(x="date:T", y=alt.value(14), text="label:N")
            chart = (line + rules + labels).properties(height=360).interactive()
        else:
            chart = line.properties(height=360).interactive()

        st.altair_chart(chart, use_container_width=True)

with tab_impact:
    st.subheader("Update Impact Analysis (7 Days Before vs. 7 Days After)")

    def compare_window(data_df, metric_name, platform, target_date, days=7):
        sub = data_df[(data_df["metric"] == metric_name) & (data_df["platform"] == platform)]
        before = sub[(sub["date"] >= target_date - timedelta(days=days)) & (sub["date"] < target_date)]["value"]
        after = sub[(sub["date"] >= target_date) & (sub["date"] < target_date + timedelta(days=days))]["value"]
        if before.empty or after.empty or before.mean() == 0:
            return None, None, None
        b_avg, a_avg = before.mean(), after.mean()
        pct = ((a_avg - b_avg) / b_avg) * 100
        return b_avg, a_avg, pct

    if not milestones_df.empty:
        sorted_m = milestones_df.sort_values("date", ascending=False)
        milestone_options = [
            f"{row['date'].strftime('%Y-%m-%d')} — {row['label']} ({row['category']})"
            for _, row in sorted_m.iterrows()
        ]
        chosen_idx = st.selectbox("Inspect Milestone:", range(len(milestone_options)), format_func=lambda i: milestone_options[i])
        target_date = sorted_m.iloc[chosen_idx]["date"]

        cols = st.columns(4)
        for idx, (m_key, m_title) in enumerate(metric_labels.items()):
            _, a_avg, pct = compare_window(df, m_key, "All", target_date)
            if pct is not None:
                cols[idx].metric(m_title, fmt(a_avg, m_key), delta=f"{pct:+.1f}% vs prior 7d")
            else:
                cols[idx].metric(m_title, "Not enough data")

        st.caption("DAU Impact by Device")
        devices = sorted([p for p in df["platform"].unique() if p != "All"])
        if devices:
            d_cols = st.columns(len(devices))
            for idx, dev in enumerate(devices):
                _, a_avg, pct = compare_window(df, "DailyActiveUsers", dev, target_date)
                if pct is not None:
                    d_cols[idx].metric(dev, f"{a_avg:,.0f} DAU", delta=f"{pct:+.1f}%")
                else:
                    d_cols[idx].metric(dev, "Not enough data")

    st.subheader("Daily Active Users by Device")
    platform_df = df[(df["metric"] == "DailyActiveUsers") & (df["platform"] != "All")]
    if not platform_df.empty:
        pivoted = platform_df.pivot(index="date", columns="platform", values="value").fillna(0)
        st.line_chart(pivoted)
    else:
        st.info("No device breakdown data available yet.")

with tab_report:
    st.subheader("Weekly Health Report")
    game_label = "Demo Game" if source.startswith("Demo") else "Connected Roblox Game"
    report_md, discord_payload = build_weekly_report(df, findings, game_label)

    col_preview, col_actions = st.columns([2, 1])
    with col_preview:
        st.markdown(report_md)
        st.download_button(
            "Download Report (.md)",
            data=report_md,
            file_name="weekly_health_report.md",
            mime="text/markdown",
        )

    with col_actions:
        st.caption("Send directly to a Discord channel (webhook URL is never saved):")
        webhook_url = st.text_input("Discord Webhook URL", type="password", placeholder="https://discord.com/api/webhooks/...")
        if st.button("Send Report to Discord"):
            ok, msg = send_discord_report(webhook_url, discord_payload)
            if ok:
                st.success(msg)
            else:
                st.error(msg)

    st.subheader("AI Action Plan (Grounded in Verified Stats)")
    default_key = get_default_gemini_key()
    st.caption("Reads ONLY the verified report above—never guesses raw math.")

    if default_key:
        active_key = default_key
    else:
        active_key = st.text_input("Gemini API Key (optional, kept in browser memory only)", type="password")

    if "ai_runs" not in st.session_state:
        st.session_state["ai_runs"] = 0

    if st.button("Generate AI Action Plan", type="primary"):
        if st.session_state["ai_runs"] >= 3:
            st.warning("Demo limit reached (3 AI plans per session). Refresh the page to reset.")
        else:
            with st.spinner("Writing action plan from verified stats..."):
                plan_text, err = generate_action_plan(report_md, active_key)
            if err:
                st.error(err)
            else:
                st.session_state["ai_runs"] += 1
                st.markdown(plan_text)