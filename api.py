import os
from datetime import timedelta
import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ai_summary import generate_action_plan
from diagnostics import run_health_check
from reports import build_weekly_report
from roblox_api import fetch_game_metrics

load_dotenv()

app = FastAPI(title="RoLytics Analytics API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

METRIC_KEYS = [
    "DailyActiveUsers",
    "AverageSessionLengthMinutes",
    "ForwardD1Retention",
    "DailyRevenue",
]


def _compare_window(df, metric_name, platform, target_date, days=7):
    sub = df[(df["metric"] == metric_name) & (df["platform"] == platform)]
    before = sub[(sub["date"] >= target_date - timedelta(days=days)) & (sub["date"] < target_date)]["value"]
    after = sub[(sub["date"] >= target_date) & (sub["date"] < target_date + timedelta(days=days))]["value"]
    if before.empty or after.empty or float(before.mean()) == 0:
        return None
    b_avg, a_avg = float(before.mean()), float(after.mean())
    pct = ((a_avg - b_avg) / b_avg) * 100
    return {"before_avg": round(b_avg, 4), "after_avg": round(a_avg, 4), "pct_change": round(pct, 1)}


def _build_dashboard_payload(df, milestones_df, z_threshold, game_label):
    raw_findings = run_health_check(df, milestones_df, z_threshold=z_threshold) if not df.empty else []
    findings = [
        {
            "severity": f["severity"],
            "metric": f["metric"],
            "z_score": round(float(f["z_score"]), 2),
            "message": f["message"],
        }
        for f in raw_findings
    ]

    kpis = {}
    series = {}
    for m_key in METRIC_KEYS:
        sub = df[(df["metric"] == m_key) & (df["platform"] == "All")].sort_values("date") if not df.empty else pd.DataFrame()
        if sub.empty:
            continue
        kpis[m_key] = {
            "latest": round(float(sub["value"].iloc[-1]), 4),
            "avg_7d": round(float(sub["value"].tail(7).mean()), 4),
            "peak": round(float(sub["value"].max()), 4),
        }
        series[m_key] = [
            {"date": row["date"].strftime("%Y-%m-%d"), "value": round(float(row["value"]), 4)}
            for _, row in sub.iterrows()
        ]

    devices_series = []
    if not df.empty:
        platform_df = df[(df["metric"] == "DailyActiveUsers") & (df["platform"] != "All")]
        if not platform_df.empty:
            pivoted = platform_df.pivot(index="date", columns="platform", values="value").fillna(0).sort_index()
            for dt, row in pivoted.iterrows():
                entry = {"date": dt.strftime("%Y-%m-%d")}
                for col in pivoted.columns:
                    entry[str(col)] = int(row[col])
                devices_series.append(entry)

    milestones = []
    if not milestones_df.empty and not df.empty:
        devices_list = sorted([str(p) for p in df["platform"].unique() if p != "All"])
        for _, m_row in milestones_df.sort_values("date", ascending=False).iterrows():
            t_date = m_row["date"]
            metric_impact = {m: _compare_window(df, m, "All", t_date) for m in METRIC_KEYS}
            device_impact = {d: _compare_window(df, "DailyActiveUsers", d, t_date) for d in devices_list}
            milestones.append({
                "date": t_date.strftime("%Y-%m-%d"),
                "label": str(m_row["label"]),
                "category": str(m_row["category"]),
                "metric_impact": metric_impact,
                "device_impact": device_impact,
            })

    report_md, _ = build_weekly_report(df, raw_findings, game_label) if not df.empty else (f"### Weekly Health Report — {game_label}\n\nNo data points returned for this period.", {})

    return {
        "game_label": game_label,
        "days_available": int(df["date"].nunique()) if not df.empty else 0,
        "kpis": kpis,
        "series": series,
        "devices_series": devices_series,
        "milestones": milestones,
        "findings": findings,
        "weekly_report_md": report_md,
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/demo")
def get_demo_dashboard(z_threshold: float = 2.0):
    df = pd.read_csv("demo_metrics.csv")
    df["date"] = pd.to_datetime(df["date"])
    milestones_df = pd.read_csv("milestones.csv")
    milestones_df["date"] = pd.to_datetime(milestones_df["date"])
    return _build_dashboard_payload(df, milestones_df, z_threshold, "Demo Game")


class LiveGameRequest(BaseModel):
    universe_id: str
    api_key: str
    days: int = 30
    z_threshold: float = 2.0


@app.post("/api/live")
def get_live_dashboard(req: LiveGameRequest):
    df, err = fetch_game_metrics(req.universe_id, req.api_key, days=req.days)
    if err:
        raise HTTPException(status_code=400, detail=err)
    empty_milestones = pd.DataFrame(columns=["date", "label", "category"])
    return _build_dashboard_payload(df, empty_milestones, req.z_threshold, f"Universe {req.universe_id.strip()}")


class AIPlanRequest(BaseModel):
    report_md: str
    api_key: str = ""


@app.post("/api/ai-plan")
def create_ai_plan(req: AIPlanRequest):
    key = req.api_key.strip() or os.getenv("GEMINI_API_KEY", "")
    plan_text, err = generate_action_plan(req.report_md, key)
    if err:
        raise HTTPException(status_code=400, detail=err)
    return {"plan": plan_text}