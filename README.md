# RoLytics - Roblox Analytics Site for Developers

A lightweight analytics companion for Roblox developers built on the **Open Cloud Analytics Query API**. Instead of digging through raw Creator Hub tabs, Patchline helps solo devs and small teams quickly answer *"Did my update help or break something?"*

**Live Demo:** https://roblox-creator-analytics-sove9mbytedgzx7fra3vfi.streamlit.app/

## What It Does
- **Automated Health Check:** Uses 7-day rolling averages (to cancel out weekend spikes), z-score anomaly detection, and linear regression ($R^2$) to flag sudden drops or slow multi-week declines by metric and device (`Phone`, `Tablet`, `Computer`).
- **Update Impact Analysis:** Log game updates or marketing pushes as milestones, overlay them on charts, and compare the 7 days before vs. 7 days after.
- **Weekly Health Report & Discord Webhook:** Auto-generate a Markdown summary or send a color-coded embed straight to a team Discord channel.
- **Grounded AI Action Plan:** Optional 3-bullet "What to Fix First" summary generated strictly from the verified statistical report (never raw guessing).

## Privacy
Read-only Open Cloud API keys (`universe.analytics:read`) and Discord webhook URLs stay in temporary browser session memory and are never saved to disk or any database.