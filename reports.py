from datetime import timedelta
import requests


def _week_over_week(df, metric_name, platform="All"):
    """Compare the latest 7 days vs. the prior 7 days for one metric."""
    sub = df[(df["metric"] == metric_name) & (df["platform"] == platform)].sort_values("date")
    if len(sub) < 2:
        return None, None
    latest_date = sub["date"].iloc[-1]
    this_week = sub[sub["date"] > latest_date - timedelta(days=7)]["value"]
    last_week = sub[
        (sub["date"] <= latest_date - timedelta(days=7))
        & (sub["date"] > latest_date - timedelta(days=14))
    ]["value"]

    curr = this_week.mean() if not this_week.empty else None
    if curr is None or last_week.empty or last_week.mean() == 0:
        return curr, None
    pct = ((curr - last_week.mean()) / last_week.mean()) * 100
    return curr, pct


def build_weekly_report(df, findings, game_label):
    """Build both a clean Markdown report and a color-coded Discord Embed payload."""
    metrics_info = [
        ("DailyActiveUsers", "Avg Daily Active Users", lambda v: f"{v:,.0f}"),
        ("ForwardD1Retention", "Day-1 Retention", lambda v: f"{v * 100:.1f}%"),
        ("AverageSessionLengthMinutes", "Avg Session Length", lambda v: f"{v:.1f} min"),
        ("DailyRevenue", "Avg Daily Revenue", lambda v: f"{v:,.0f} Robux"),
    ]

    md_lines = [f"### Weekly Health Report — {game_label}", ""]
    embed_fields = []

    for m_key, label, formatter in metrics_info:
        curr, pct = _week_over_week(df, m_key)
        if curr is None:
            continue
        delta_str = f" ({pct:+.1f}% vs prior 7d)" if pct is not None else ""
        md_lines.append(f"- **{label}:** {formatter(curr)}{delta_str}")
        embed_fields.append({
            "name": label,
            "value": f"**{formatter(curr)}**{delta_str}",
            "inline": True,
        })

    # Add automated diagnostic callouts
    md_lines.append("")
    if findings:
        md_lines.append("**Automated Alerts & Highlights:**")
        alert_lines = []
        for item in findings[:4]:
            icon = "🔴" if item["severity"] == "alert" else "🟢"
            md_lines.append(f"- {icon} {item['message']}")
            alert_lines.append(f"{icon} {item['message']}")
        summary_text = "\n".join(alert_lines)
        has_alert = any(f["severity"] == "alert" for f in findings)
        embed_color = 0xE74C3C if has_alert else 0x2ECC71  # Red if alert, Green if positive
    else:
        summary_text = "✅ All tracked metrics look healthy (within normal range)."
        md_lines.append(summary_text)
        embed_color = 0x2ECC71

    embed_payload = {
        "embeds": [
            {
                "title": f"Weekly Health Report — {game_label}",
                "description": summary_text,
                "color": embed_color,
                "fields": embed_fields,
            }
        ]
    }

    return "\n".join(md_lines), embed_payload


def send_discord_report(webhook_url, embed_payload):
    """Send the embed payload to a Discord Webhook URL. Returns (ok, message)."""
    url = webhook_url.strip()
    if not (url.startswith("https://discord.com/api/webhooks/") or url.startswith("https://discordapp.com/api/webhooks/")):
        return False, "That doesn't look like a valid Discord Webhook URL."

    try:
        res = requests.post(url, json=embed_payload, timeout=15)
        if res.status_code in (200, 204):
            return True, "Report sent to Discord!"
        return False, f"Discord returned status {res.status_code}: {res.text}"
    except requests.RequestException as exc:
        return False, f"Network error: {exc}"