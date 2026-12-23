from datetime import timedelta
import numpy as np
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


def run_health_check(df, milestones_df, z_threshold=2.0):
    """Scan all metrics & devices for (1) sudden z-score shifts and (2) slow multi-week trends."""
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

        sub = sub.copy()
        sub["rolling_7d"] = sub["value"].rolling(7).mean()
        rolled = sub.dropna(subset=["rolling_7d"])
        if len(rolled) < 10:
            continue

        latest_date = rolled["date"].iloc[-1]
        latest_val = rolled["rolling_7d"].iloc[-1]

        # --- Check 1: Sudden / Sustained Shift (Z-Score) ---
        baseline = rolled[rolled["date"] <= latest_date - timedelta(days=21)]["rolling_7d"]
        if len(baseline) < 5:
            baseline = rolled.iloc[:-7]["rolling_7d"]

        mean = baseline.mean()
        std = baseline.std()
        flagged_shift = False

        if not pd.isna(std) and std > 0 and mean != 0:
            z_score = (latest_val - mean) / std
            pct_change = ((latest_val - mean) / mean) * 100

            if abs(z_score) >= z_threshold:
                flagged_shift = True
                direction = "down" if z_score < 0 else "up"
                severity = "alert" if z_score <= -z_threshold else "positive"

                recent_zone = rolled[rolled["date"] > latest_date - timedelta(days=28)]
                if z_score < 0:
                    crossed = recent_zone[recent_zone["rolling_7d"] <= mean - z_threshold * std]
                else:
                    crossed = recent_zone[recent_zone["rolling_7d"] >= mean + z_threshold * std]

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

        # --- Check 2: Slow Multi-Week Trend (Linear Regression + R^2) ---
        if not flagged_shift and len(rolled) >= 21:
            recent_28 = rolled.tail(28)
            y = recent_28["rolling_7d"].values
            x = np.arange(len(y))
            slope, intercept = np.polyfit(x, y, 1)

            y_pred = slope * x + intercept
            ss_res = np.sum((y - y_pred) ** 2)
            ss_tot = np.sum((y - np.mean(y)) ** 2)
            r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
            weekly_pct = (slope * 7 / np.mean(y)) * 100 if np.mean(y) != 0 else 0.0

            if r_squared >= 0.45 and abs(weekly_pct) >= 3.0:
                direction = "declining" if weekly_pct < 0 else "growing"
                severity = "alert" if weekly_pct < 0 else "positive"
                findings.append({
                    "severity": severity,
                    "metric": display_name,
                    "z_score": -1.5 if weekly_pct < 0 else 1.5,
                    "message": (
                        f"**{display_name}** is steadily {direction} at **{weekly_pct:+.1f}% per week** "
                        f"over the last {len(y)} days ($R^2 = {r_squared:.2f}$)."
                    ),
                })

    findings.sort(key=lambda item: item["z_score"])
    return findings