import pandas as pd
import requests
import time
import os
from dotenv import load_dotenv

# ===============================
# LOAD ENV
# ===============================
load_dotenv()

API_KEY = os.getenv("GOOGLE_API_KEY")
if not API_KEY:
    raise ValueError("❌ GOOGLE_API_KEY not found in .env")

# ===============================
# CONFIG
# ===============================
OUTPUT_FILE = "sppg_enriched.csv"

if os.path.exists(OUTPUT_FILE):
    INPUT_FILE = OUTPUT_FILE
else:
    INPUT_FILE = "sppg_geocoded.csv"

REQUEST_DELAY = 0.2
MAX_RETRIES = 3
CHECKPOINT_EVERY = 20


# ===============================
# USER INPUT
# ===============================
start_row = int(input("Enter START row: "))
end_row = int(input("Enter END row: "))


# ===============================
# SAFE SAVE FUNCTION
# ===============================
def safe_save(df, filename):
    while True:
        try:
            df.to_csv(filename, index=False)
            break
        except PermissionError:
            print("\n❌ File is open. Close it and press Enter to continue...")
            input()


# ===============================
# FORMAT TIME
# ===============================
def format_time(seconds):
    seconds = int(seconds)

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60

    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    elif minutes > 0:
        return f"{minutes}m {secs}s"
    else:
        return f"{secs}s"


# ===============================
# PROGRESS BAR
# ===============================
def print_progress(current, total, start_time, bar_length=30):
    percent = current / total
    filled = int(bar_length * percent)
    bar = "█" * filled + "░" * (bar_length - filled)

    elapsed = time.time() - start_time

    if current > 0:
        rate = elapsed / current
        remaining = rate * (total - current)
    else:
        remaining = 0

    print(
        f"\r[{bar}] {percent*100:.1f}% ({current}/{total}) | ETA: {format_time(remaining)}",
        end="",
        flush=True
    )


# ===============================
# LOAD DATA WITH PERSISTENCE
# ===============================
if os.path.exists(OUTPUT_FILE):
    df = pd.read_csv(OUTPUT_FILE)
else:
    df = pd.read_csv(BASE_INPUT_FILE)

# Ensure enrichment columns exist and are string/object dtype
new_cols = {
    "google_place_id": "object",
    "google_name": "object",
    "rating": "float64",
    "review_count": "float64",
    "phone": "object",
    "website": "object",
    "maps_url": "object"
}

for col, dtype in new_cols.items():
    if col not in df.columns:
        df[col] = None
    df[col] = df[col].astype(dtype)


# ===============================
# GOOGLE PLACE SEARCH
# ===============================
def search_place(name, lat, lon):
    url = "https://maps.googleapis.com/maps/api/place/textsearch/json"

    params = {
        "query": str(name),
        "location": f"{lat},{lon}",
        "radius": 5000,
        "key": API_KEY
    }

    for _ in range(MAX_RETRIES):
        try:
            r = requests.get(url, params=params, timeout=10)
            data = r.json()

            if data["status"] == "OK":
                return data["results"][0]["place_id"]

            elif data["status"] == "ZERO_RESULTS":
                return None

            elif data["status"] == "OVER_QUERY_LIMIT":
                print("\n⚠️ Over query limit, sleeping...")
                time.sleep(2)

        except Exception:
            time.sleep(1)

    return None


# ===============================
# GOOGLE PLACE DETAILS
# ===============================
def get_place_details(place_id):
    url = "https://maps.googleapis.com/maps/api/place/details/json"

    params = {
        "place_id": place_id,
        "fields": "name,rating,user_ratings_total,formatted_phone_number,website,url",
        "key": API_KEY
    }

    for _ in range(MAX_RETRIES):
        try:
            r = requests.get(url, params=params, timeout=10)
            data = r.json()

            if data["status"] == "OK":
                result = data["result"]

                return {
                    "google_name": result.get("name"),
                    "rating": result.get("rating"),
                    "review_count": result.get("user_ratings_total"),
                    "phone": result.get("formatted_phone_number"),
                    "website": result.get("website"),
                    "maps_url": result.get("url")
                }

            elif data["status"] == "OVER_QUERY_LIMIT":
                print("\n⚠️ Over query limit, sleeping...")
                time.sleep(2)

        except Exception:
            time.sleep(1)

    return None


# ===============================
# MAIN LOOP
# ===============================
end_row = min(end_row, len(df))
total = end_row - start_row
processed = 0
start_time = time.time()

for i in range(start_row, end_row):

    # Skip if already enriched
    if pd.notnull(df.at[i, "google_place_id"]):
        processed += 1
        print_progress(processed, total, start_time)
        continue

    name = df.at[i, "nama_sppg"]
    lat = df.at[i, "lat"]
    lon = df.at[i, "lon"]

    if pd.isna(lat) or pd.isna(lon):
        processed += 1
        print_progress(processed, total, start_time)
        continue

    place_id = search_place(name, lat, lon)

    if place_id:
        details = get_place_details(place_id)

        if details:
            df.at[i, "google_place_id"] = str(place_id)
            df.at[i, "google_name"] = str(details["google_name"]) if details["google_name"] else None
            df.at[i, "rating"] = details["rating"]
            df.at[i, "review_count"] = details["review_count"]
            df.at[i, "phone"] = str(details["phone"]) if details["phone"] else None
            df.at[i, "website"] = str(details["website"]) if details["website"] else None
            df.at[i, "maps_url"] = str(details["maps_url"]) if details["maps_url"] else None

    processed += 1
    print_progress(processed, total, start_time)

    if i % CHECKPOINT_EVERY == 0:
        safe_save(df, OUTPUT_FILE)

    time.sleep(REQUEST_DELAY)


# ===============================
# FINAL SAVE
# ===============================
safe_save(df, OUTPUT_FILE)

print("\n\n Enrichment complete!")