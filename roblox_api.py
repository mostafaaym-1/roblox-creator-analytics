from datetime import datetime, timedelta, timezone
import pandas as pd
import requests


def fetch_game_metrics(universe_id, api_key, days=30):
    """Fetch core metrics + Platform breakdown from Roblox Open Cloud.
    Returns (DataFrame, error_message).
    """
    url = f"https://apis.roblox.com/analytics-query-api/v1/universes/{universe_id.strip()}/metrics"
    headers = {
        "x-api-key": api_key.strip(),
        "Content-Type": "application/json",
    }

    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days)
    start_time = start_dt.strftime("%Y-%m-%dT00:00:00Z")
    end_time = end_dt.strftime("%Y-%m-%dT00:00:00Z")

    queries = [
        ("DailyActiveUsers", None),
        ("DailyActiveUsers", "Platform"),
        ("AverageSessionLengthMinutes", None),
        ("ForwardD1Retention", None),
        ("DailyRevenue", None),
    ]

    rows = []
    for metric_name, breakdown in queries:
        payload = {
            "metric": metric_name,
            "granularity": "OneDay",
            "startTime": start_time,
            "endTime": end_time,
        }
        if breakdown:
            payload["breakdown"] = [breakdown]

        response = requests.post(url, headers=headers, json=payload, timeout=20)
        if response.status_code != 200:
            return pd.DataFrame(), f"Roblox API returned {response.status_code}: {response.text}"

        data = response.json()
        for series in data.get("response", {}).get("values", []):
            breakdowns = series.get("breakdowns", [])
            if breakdowns:
                first = breakdowns[0]
                platform = first.get("value") or first.get("dimensionValue") or str(first)
            else:
                platform = "All"

            for point in series.get("dataPoints", []):
                rows.append({
                    "date": pd.to_datetime(point["time"][:10]),
                    "metric": metric_name,
                    "platform": platform,
                    "value": point["value"],
                })

    if not rows:
        return pd.DataFrame(columns=["date", "metric", "platform", "value"]), None

    return pd.DataFrame(rows), None