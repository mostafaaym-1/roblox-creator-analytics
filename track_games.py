import csv
import json
import os
import urllib.request
from datetime import datetime

# A Python list of Place IDs (just like an ArrayList in Java)
place_ids = [
    920587237, 106859956995355, 123299476541232, 14315258385, 99441509596890
]

csv_file = "game_stats.csv"
file_exists = os.path.isfile(csv_file)

with open(csv_file, mode="a", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)

    # Only write the column headers the very first time the file is created
    if not file_exists:
        writer.writerow(["timestamp", "game_name", "playing", "visits", "favorites"])

    for place_id in place_ids:
        # 1. Place ID -> Universe ID
        u_url = f"https://apis.roblox.com/universes/v1/places/{place_id}/universe"
        with urllib.request.urlopen(u_url) as res:
            universe_id = json.loads(res.read().decode())["universeId"]

        # 2. Fetch live stats
        g_url = f"https://games.roblox.com/v1/games?universeIds={universe_id}"
        with urllib.request.urlopen(g_url) as res:
            game = json.loads(res.read().decode())["data"][0]

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        row = [now, game["name"], game["playing"], game["visits"], game["favoritedCount"]]

        writer.writerow(row)
        print("Saved:", row)