import requests


def generate_action_plan(report_md, api_key, model="gemini-3.5-flash-lite"):
    """Turn a verified Weekly Health Report into a 3-bullet Roblox creator action plan.
    Returns (summary_text, error_message).
    """
    key = api_key.strip()
    if not key:
        return None, "Please enter a Gemini API key."

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "X-goog-api-key": key,
    }

    prompt = (
        "You are a concise Roblox game analytics advisor. "
        "Read the verified weekly health report below and write a 3-bullet 'What to Fix First' action plan. "
        "STRICT RULES:\n"
        "- Use ONLY numbers and milestones explicitly stated in the report. Never invent statistics.\n"
        "- Give concrete, practical advice for an indie Roblox developer.\n"
        "- Keep the entire response under 120 words.\n\n"
        f"VERIFIED REPORT:\n{report_md}"
    )

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
    }

    try:
        res = requests.post(url, headers=headers, json=payload, timeout=25)
        if res.status_code != 200:
            return None, f"Gemini API returned {res.status_code}: {res.text}"
        data = res.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return text, None
    except (requests.RequestException, KeyError, IndexError) as exc:
        return None, f"Could not generate AI summary: {exc}"