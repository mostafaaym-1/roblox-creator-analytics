import os
from datetime import timedelta
import altair as alt
import pandas as pd
import streamlit as st
from diagnostics import run_health_check 
from roblox_api import fetch_game_metrics
from reports import build_weekly_report, send_discord_report
from ai_summary import generate_action_plan

st.set_page_config(page_title="Creator Analytics", layout="wide")
st.title("Creator Analytics Dashboard")

# --- 1. Load Metrics Data ---
source = st.sidebar.radio(
    "Data Source",
    ["Demo Game (60 days)", "Connect Your Roblox Game"],
)

if source.startswith("Demo"):
    df = pd.read_csv("demo_metrics.csv")
    df["date"] = pd.to_datetime(df["date"])
else:
    st.sidebar.caption("Your API key stays in temporary browser memory and is never saved.")
    user_universe_id = st.sidebar.text_input("Universe ID", placeholder="e.g. 10790041346")
    user_api_key = st.sidebar.text_input("Open Cloud API Key (read-only)", type="password")
    days_back = st.sidebar.slider("Days of History", min_value=7, max_value=90, value=30)

    if st.sidebar.button("Fetch Live Analytics"):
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
        st.info("Enter your Universe ID and read-only Open Cloud API key in the sidebar, then click **Fetch Live Analytics** (or switch to Demo Mode to explore).")
        st.stop()

# --- 2. Load or Create Milestones File ---
MILESTONES_FILE = "milestones.csv"
if not os.path.isfile(MILESTONES_FILE):
    starter = pd.DataFrame([
        {"date": "2026-11-12", "label": "TikTok Promo #1", "category": "Promo"},
        {"date": "2026-12-04", "label": "v1.2 Mobile UI Update", "category": "Update"},
    ])
    starter.to_csv(MILESTONES_FILE, index=False)

milestones_df = pd.read_csv(MILESTONES_FILE)
milestones_df["date"] = pd.to_datetime(milestones_df["date"])

# Sidebar form to log a new game update or promo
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
# --- Automated Health Check ---
st.subheader("Automated Health Check")
sensitivity_map = {"Low (fewer alerts)": 2.5, "Normal": 2.0, "High (early warnings)": 1.5}
sensitivity = st.sidebar.select_slider(
    "Alert Sensitivity",
    options=list(sensitivity_map.keys()),
    value="Normal",
)
findings = run_health_check(df, milestones_df, z_threshold=sensitivity_map[sensitivity])
findings = run_health_check(df, milestones_df)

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

# --- 3. Metric Selector & Headline KPIs ---
metric_labels = {
    "DailyActiveUsers": "Daily Active Users (DAU)",
    "AverageSessionLengthMinutes": "Avg Session Length (min)",
    "ForwardD1Retention": "Day-1 Retention",
    "DailyRevenue": "Daily Revenue (Robux)",
}
selected_metric = st.sidebar.selectbox(
    "Metric",
    list(metric_labels.keys()),
    format_func=lambda m: metric_labels[m],
)

def fmt(val, metric_name):
    if metric_name == "ForwardD1Retention":
        return f"{val * 100:.1f}%"
    if metric_name == "AverageSessionLengthMinutes":
        return f"{val:.1f} min"
    return f"{val:,.0f}"

metric_df = df[(df["metric"] == selected_metric) & (df["platform"] == "All")].sort_values("date")

if metric_df.empty:
    st.warning("No data found for this metric yet.")
else:
    col1, col2, col3 = st.columns(3)
    col1.metric("Latest Day", fmt(metric_df["value"].iloc[-1], selected_metric))
    col2.metric("Last 7-Day Avg", fmt(metric_df["value"].tail(7).mean(), selected_metric))
    col3.metric("Period Peak", fmt(metric_df["value"].max(), selected_metric))

    # --- 4. Layered Altair Chart (Metric Line + Milestone Markers) ---
    st.subheader(metric_labels[selected_metric])
    line = alt.Chart(metric_df).mark_line(point=True, color="#4da6ff").encode(
        x=alt.X("date:T", title="Date"),
        y=alt.Y("value:Q", title=metric_labels[selected_metric]),
        tooltip=[alt.Tooltip("date:T", title="Date"), alt.Tooltip("value:Q", title="Value")],
    )

    in_range = milestones_df[
        (milestones_df["date"] >= metric_df["date"].min())
        & (milestones_df["date"] <= metric_df["date"].max())
    ]

    if not in_range.empty:
        rules = alt.Chart(in_range).mark_rule(color="#ff6b6b", strokeDash=[5, 5], size=2).encode(
            x="date:T",
            tooltip=["date:T", "label:N", "category:N"],
        )
        labels = alt.Chart(in_range).mark_text(
            align="left", dx=6, dy=-4, color="#ff6b6b", fontSize=12
        ).encode(
            x="date:T",
            y=alt.value(14),
            text="label:N",
        )
        chart = (line + rules + labels).properties(height=360).interactive()
    else:
        chart = line.properties(height=360).interactive()

    st.altair_chart(chart, use_container_width=True)

# --- 5. Update Impact Card (7 Days Before vs. 7 Days After) ---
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
    milestone_options = [
        f"{row['date'].strftime('%Y-%m-%d')} — {row['label']} ({row['category']})"
        for _, row in milestones_df.sort_values("date", ascending=False).iterrows()
    ]
    chosen_idx = st.selectbox("Inspect Milestone:", range(len(milestone_options)), format_func=lambda i: milestone_options[i])
    chosen = milestones_df.sort_values("date", ascending=False).iloc[chosen_idx]
    target_date = chosen["date"]

    # Overall impact across all 4 core metrics
    cols = st.columns(4)
    for idx, (m_key, m_title) in enumerate(metric_labels.items()):
        b_avg, a_avg, pct = compare_window(df, m_key, "All", target_date)
        if pct is not None:
            cols[idx].metric(m_title, fmt(a_avg, m_key), delta=f"{pct:+.1f}% vs prior 7d")
        else:
            cols[idx].metric(m_title, "Not enough data")

    # Device-level DAU impact (catches platform-specific bugs!)
    st.caption("DAU Impact by Device")
    devices = sorted([p for p in df["platform"].unique() if p != "All"])
    if devices:
        d_cols = st.columns(len(devices))
        for idx, dev in enumerate(devices):
            b_avg, a_avg, pct = compare_window(df, "DailyActiveUsers", dev, target_date)
            if pct is not None:
                d_cols[idx].metric(dev, f"{a_avg:,.0f} DAU", delta=f"{pct:+.1f}%")
            else:
                d_cols[idx].metric(dev, "Not enough data")

# --- 6. Device Breakdown Chart ---
st.subheader("Daily Active Users by Device")
platform_df = df[(df["metric"] == "DailyActiveUsers") & (df["platform"] != "All")]
if not platform_df.empty:
    pivoted = platform_df.pivot(index="date", columns="platform", values="value").fillna(0)
    st.line_chart(pivoted)

    # --- 7. Weekly Health Report & Discord Webhook (Chapter 7B) ---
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

            # --- 8. Grounded AI Action Plan ---
st.subheader("AI Action Plan (Grounded in Verified Stats)")
with st.expander("Generate a 3-bullet 'What to Fix First' plan using Gemini"):
    st.caption("Uses ONLY the verified report above—never guesses raw math. Get a free key at aistudio.google.com.")
    gemini_key = st.text_input("Gemini API Key (kept in browser memory only)", type="password")
    if st.button("Generate AI Action Plan"):
        with st.spinner("Writing action plan from verified stats..."):
            plan_text, err = generate_action_plan(report_md, gemini_key)
        if err:
            st.error(err)
        else:
            st.markdown(plan_text)