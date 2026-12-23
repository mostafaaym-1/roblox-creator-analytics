import csv
import os
from datetime import datetime, timedelta, timezone
import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("ROBLOX_API_KEY")
UNIVERSE_ID = os.getenv("ROBLOX_UNIVERSE_ID")

URL = f"https://apis.roblox.com/analytics-query-api/v1/universes/{UNIVERSE_ID}/metrics"
HEADERS = {
    "x-api-key": API_KEY,
    "Content-Type": "application/json",
}

# Automatically query the last 30 days in UTC (the timezone Roblox requires)
end_dt = datetime.now(timezone.utc)
start_dt = end_dt - timedelta(days=30)
START_TIME = start_dt.strftime("%Y-%m-%dT00:00:00Z")
END_TIME = end_dt.strftime("%Y-%m-%dT00:00:00Z")


def fetch_metric(metric_name, breakdown=None):
    """Fetch one metric from Roblox Open Cloud and return a list of clean rows."""
    payload = {
        "metric": metric_name,
        "granularity": "OneDay",
        "startTime": START_TIME,
        "endTime": END_TIME,
    }
    if breakdown:
        payload["breakdown"] = [breakdown]

    response = requests.post(URL, headers=HEADERS, json=payload)
    if response.status_code != 200:
        print(f"Warning for {metric_name}: Status {response.status_code} -> {response.text}")
        return []

    data = response.json()
    rows = []

    for series in data.get("response", {}).get("values", []):
        breakdowns = series.get("breakdowns", [])
        if breakdowns:
            first = breakdowns[0]
            platform = first.get("value") or first.get("dimensionValue") or str(first)
        else:
            platform = "All"

        for point in series.get("dataPoints", []):
            date_only = point["time"][:10]  # Turns '2026-12-18T00:00:00+00:00' into '2026-12-18'
            rows.append([date_only, metric_name, platform, point["value"]])

    return rows


# Pull 4 core creator metrics (DAU also broken down by Platform!)
queries = [
    ("DailyActiveUsers", None),
    ("DailyActiveUsers", "Platform"),
    ("AverageSessionLengthMinutes", None),
    ("ForwardD1Retention", None),
    ("DailyRevenue", None),
]

all_rows = []
for metric_name, breakdown in queries:
    result_rows = fetch_metric(metric_name, breakdown)
    print(f"{metric_name} (breakdown={breakdown}): {len(result_rows)} rows")
    all_rows.extend(result_rows)

# Save everything to private_metrics.csv
with open("private_metrics.csv", mode="w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["date", "metric", "platform", "value"])
    writer.writerows(all_rows)

print(f"\nSaved {len(all_rows)} total rows to private_metrics.csv")