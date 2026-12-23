import json
import urllib.request

place_id = 106859956995355  # Example Place ID (you can swap in any Roblox game's URL ID)

# Step 1: Ask Roblox for the Universe ID that matches this Place ID
universe_url = f"https://apis.roblox.com/universes/v1/places/{place_id}/universe"
with urllib.request.urlopen(universe_url) as response:
    universe_data = json.loads(response.read().decode())

universe_id = universe_data["universeId"]

# Step 2: Ask Roblox for live stats using that Universe ID
game_url = f"https://games.roblox.com/v1/games?universeIds={universe_id}"
with urllib.request.urlopen(game_url) as response:
    game_data = json.loads(response.read().decode())

game = game_data["data"][0]

print("Game:", game["name"])
print("Playing right now:", game["playing"])
print("Total visits:", game["visits"])