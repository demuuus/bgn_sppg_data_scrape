import pandas as pd
import requests
import time
import os
import warnings
from dotenv import load_dotenv

warnings.filterwarnings("ignore")

# ===============================
# CONFIG
# ===============================
load_dotenv()

API_KEY = os.getenv("GOOGLE_API_KEY")
if not API_KEY:
    raise ValueError("❌ GOOGLE_API_KEY not found. Check your .env file.")

OUTPUT_FILE = "sppg_geocoded.csv"

if os.path.exists(OUTPUT_FILE):
    INPUT_FILE = OUTPUT_FILE
else:
    INPUT_FILE = "sppg_clean.csv"

REQUEST_DELAY = 0.1
MAX_RETRIES = 3
CHECKPOINT_EVERY = 50


# ===============================
# USER INPUT (HYBRID CONTROL)
# ===============================
start_row = int(input("Enter START row: "))
end_row = int(input("Enter END row: "))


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

    def format_time(seconds):
        seconds = int(seconds)
        m, s = divmod(seconds, 60)
        h, m = divmod(m, 60)
        if h > 0:
            return f"{h}h {m}m {s}s"
        elif m > 0:
            return f"{m}m {s}s"
        else:
            return f"{s}s"

    print(
        f"\r[{bar}] {percent*100:.1f}% ({current}/{total}) | ETA: {format_time(remaining)}",
        end="",
        flush=True
    )


# ===============================
# BUILD ADDRESS
# ===============================
def build_address(row):
    return f"{row['alamat']}, {row['desa']}, {row['kecamatan']}, {row['kab_kota']}, {row['provinsi']}, Indonesia"


# ===============================
# GEOCODER
# ===============================
def geocode(address):
    url = "https://maps.googleapis.com/maps/api/geocode/json"

    params = {
        "address": address,
        "key": API_KEY
    }

    for _ in range(MAX_RETRIES):
        try:
            response = requests.get(url, params=params, timeout=10)
            data = response.json()

            if data["status"] == "OK":
                loc = data["results"][0]["geometry"]["location"]
                return loc["lat"], loc["lng"]

            elif data["status"] == "ZERO_RESULTS":
                return None, None

            elif data["status"] == "OVER_QUERY_LIMIT":
                print("\n⚠️ Rate limit hit, sleeping...")
                time.sleep(2)

            else:
                return None, None

        except Exception:
            time.sleep(1)

    return None, None


# ===============================
# LOAD DATA
# ===============================
df = pd.read_csv(INPUT_FILE)

if "lat" not in df.columns:
    df["lat"] = None
    df["lon"] = None

df["address"] = df.apply(build_address, axis=1)


# ===============================
# CACHE (COST SAVER)
# ===============================
cache = {}
for _, row in df[df["lat"].notnull()].iterrows():
    cache[row["address"]] = (row["lat"], row["lon"])


# ===============================
# MAIN LOOP
# ===============================
start_time = time.time()
failed = []

end_row = min(end_row, len(df))
total = end_row - start_row

for i in range(start_row, end_row):

    # skip if already processed
    if pd.notnull(df.at[i, "lat"]):
        continue

    address = df.at[i, "address"]

    if address in cache:
        lat, lon = cache[address]
    else:
        lat, lon = geocode(address)
        cache[address] = (lat, lon)

    df.at[i, "lat"] = lat
    df.at[i, "lon"] = lon

    if lat is None:
        failed.append(address)

    processed = i - start_row + 1
    print_progress(processed, total, start_time)

    if i % CHECKPOINT_EVERY == 0:
        while True:
            try:
                df.to_csv(OUTPUT_FILE, index=False)
                break
            except PermissionError:
                print("\n❌ File is open. Close it and press Enter to continue...")
                input()

    time.sleep(REQUEST_DELAY)


# ===============================
# FINAL SAVE
# ===============================
while True:
    try:
        df.to_csv(OUTPUT_FILE, index=False)
        break
    except PermissionError:
        print("\n❌ File is open. Close it and press Enter to continue...")
        input()

with open("failed_addresses.txt", "w", encoding="utf-8") as f:
    for addr in failed:
        f.write(addr + "\n")

print("\n\nGeocoding complete!")