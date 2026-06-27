import json
import os

PROFILES_FILE = "profiles.json"

def load_profiles():
    if not os.path.exists(PROFILES_FILE):
        return {}
    with open(PROFILES_FILE, "r") as f:
        return json.load(f)

def save_profile(name, host, port, username, password):
    profiles = load_profiles()
    profiles[name] = {
        "host": host,
        "port": port,
        "username": username,
        "password": password,
    }
    with open(PROFILES_FILE, "w") as f:
        json.dump(profiles, f, indent=2)