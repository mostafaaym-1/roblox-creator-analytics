from datetime import timedelta
import pandas as pd


def find_nearby_milestone(milestones_df, start_date, window_days=5):
    """Find the closest milestone within +-window_days of when an anomaly started."""
    if milestones_df.empty or start_date is None:
        return None
    diffs = (milestones_df["date"] - start_date).abs()
    closest_idx = diffs.idxmin()
    if diffs.loc[closest_idx] <= timedelta(days=window_days):
        row = milestones_df.loc[closest_idx]
        return f"'{row['label']}' ({row['date'].strftime('%Y-%m-%d')})"
    return None


def run_health_check(df, milestones_df):
    """Scan all metrics & devices and return a list of plain-English diagnostic findings."""
    findings = []

    checks = [
        ("DailyActiveUsers", "All", "Daily Active Users"),
        ("DailyActiveUsers", "Phone", "Phone DAU"),
        ("DailyActiveUsers", "Tablet", "Tablet DAU"),
        ("DailyActiveUsers", "Computer", "Computer DAU"),
        ("ForwardD1Retention", "All", "Day-1 Retention"),
        ("AverageSessionLengthMinutes", "All", "Avg Session Length"),
        ("DailyRevenue", "All", "Daily Revenue"),
    ]

    for metric_name, platform, display_name in checks:
        sub = df[(df["metric"] == metric_name) & (df["platform"] == platform)].sort_values("date")
        if len(sub) < 14:
            continue

        # Smooth out weekend spikes with a 7-day rolling average
        sub = sub.copy()
        sub["rolling_7d"] = sub["value"].rolling(7).mean()
        rolled = sub.dropna(subset=["rolling_7d"])
        if len(rolled) < 10:
            continue

        latest_date = rolled["date"].iloc[-1]
        latest_val = rolled["rolling_7d"].iloc[-1]

        # Use earlier history (before the last 21 days if available) as the "normal" baseline
        baseline = rolled[rolled["date"] <= latest_date - timedelta(days=21)]["rolling_7d"]
        if len(baseline) < 5:
            baseline = rolled.iloc[:-7]["rolling_7d"]

        mean = baseline.mean()
        std = baseline.std()
        if pd.isna(std) or std == 0 or mean == 0:
            continue

        z_score = (latest_val - mean) / std
        pct_change = ((latest_val - mean) / mean) * 100

        if abs(z_score) >= 2.0:
            direction = "down" if z_score < 0 else "up"
            severity = "alert" if z_score <= -2.0 else "positive"

            # Find approximately when the anomaly first crossed +-2 standard deviations
            recent_zone = rolled[rolled["date"] > latest_date - timedelta(days=28)]
            if z_score < 0:
                crossed = recent_zone[recent_zone["rolling_7d"] <= mean - 2 * std]
            else:
                crossed = recent_zone[recent_zone["rolling_7d"] >= mean + 2 * std]

            onset_date = crossed["date"].iloc[0] if not crossed.empty else None
            nearby = find_nearby_milestone(milestones_df, onset_date)

            msg = f"**{display_name}** is {direction} **{pct_change:+.1f}%** vs. normal baseline (z = {z_score:+.1f})."
            if nearby:
                msg += f" Likely linked to milestone **{nearby}**."

            findings.append({
                "severity": severity,
                "metric": display_name,
                "z_score": z_score,
                "message": msg,
            })

    # Sort biggest drops first so urgent problems appear at the top
    findings.sort(key=lambda item: item["z_score"])
    return findings