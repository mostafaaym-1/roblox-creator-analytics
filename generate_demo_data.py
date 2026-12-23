import csv
import random
from datetime import datetime, timedelta

random.seed(42)  # Fixed seed so the demo data stays consistent every time you run it

start_date = datetime(2026, 10, 23)
rows = []

for i in range(60):
    day = start_date + timedelta(days=i)
    date_str = day.strftime("%Y-%m-%d")

    # Roblox traffic normally spikes on weekends (Saturday=5, Sunday=6)
    weekend_boost = 1.35 if day.weekday() >= 5 else 1.0

    # Story 1: TikTok promo spike around days 20-24
    promo_boost = 1.45 if 20 <= i <= 24 else 1.0

    # Story 2: Mobile bug starting on day 42 hurts Phone players & retention
    mobile_bug = 0.70 if i >= 42 else 1.0

    phone = int(700 * weekend_boost * promo_boost * mobile_bug * random.uniform(0.92, 1.08))
    tablet = int(220 * weekend_boost * promo_boost * random.uniform(0.92, 1.08))
    computer = int(300 * weekend_boost * promo_boost * random.uniform(0.92, 1.08))
    total_dau = phone + tablet + computer

    avg_session = round(11.5 * (0.92 if 20 <= i <= 24 else 1.0) * random.uniform(0.94, 1.06), 2)
    d1_retention = round((0.18 if i < 42 else 0.13) * random.uniform(0.92, 1.08), 4)
    revenue = int(total_dau * 0.85 * random.uniform(0.85, 1.15))

    rows.extend([
        [date_str, "DailyActiveUsers", "All", total_dau],
        [date_str, "DailyActiveUsers", "Phone", phone],
        [date_str, "DailyActiveUsers", "Tablet", tablet],
        [date_str, "DailyActiveUsers", "Computer", computer],
        [date_str, "AverageSessionLengthMinutes", "All", avg_session],
        [date_str, "ForwardD1Retention", "All", d1_retention],
        [date_str, "DailyRevenue", "All", revenue],
    ])

with open("demo_metrics.csv", mode="w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["date", "metric", "platform", "value"])
    writer.writerows(rows)

print(f"Created demo_metrics.csv with {len(rows)} rows.")