import asyncio
import aiohttp
from bs4 import BeautifulSoup
import csv
import os
import random
import time

BASE_URL = "https://www.bgn.go.id/operasional-sppg?page={}&search="

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

CONCURRENT_REQUESTS = 10
BATCH_DELAY = (1.2, 2.0)
MAX_RETRIES = 3


# ===============================
# USER INPUT
# ===============================
while True:
    try:
        start_page = int(input("Enter START page: "))
        end_page = int(input("Enter END page: "))

        if 1 <= start_page <= end_page <= 2610:
            break
        else:
            print("Invalid range. Must be between 1 and 2610.")
    except ValueError:
        print("Please enter valid numbers.")

filename = f"sppg_data_{start_page}_{end_page}.csv"


# ===============================
# FORMAT TIME
# ===============================
def format_time(seconds):
    seconds = int(seconds)

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60

    parts = []

    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0:
        parts.append(f"{minutes}m")
    if secs > 0 or not parts:
        parts.append(f"{secs}s")

    return " ".join(parts)

# ===============================
# PROGRESS BAR WITH ETA
# ===============================
def print_progress(current, total, start_time, bar_length=30):
    percent = current / total
    filled = int(bar_length * percent)
    bar = "█" * filled + "░" * (bar_length - filled)

    elapsed = time.time() - start_time

    if current > 0:
        rate = elapsed / current
        remaining = rate * (total - current)
        eta = format_time(remaining)
    else:
        eta = "calculating..."

    print(
        f"\r[{bar}] {percent*100:.1f}% ({current}/{total}) | ETA: {eta}",
        end="",
        flush=True
    )


# ===============================
# FETCH FUNCTION
# ===============================
async def fetch(session, page):
    url = BASE_URL.format(page)

    for attempt in range(MAX_RETRIES):
        try:
            async with session.get(url, headers=HEADERS, timeout=15) as response:
                text = await response.text()
                return page, text
        except:
            if attempt == MAX_RETRIES - 1:
                print(f"\n❌ Failed page {page}")
                return page, None
            await asyncio.sleep(1)


# ===============================
# PARSER
# ===============================
def parse_html(page, html):
    results = []

    if not html:
        return results

    soup = BeautifulSoup(html, "html.parser")
    rows = soup.select("table tbody tr")

    if not rows:
        print(f"\n⚠️ Empty page {page}")
        return results

    for row in rows:
        cols = row.find_all("td")

        if len(cols) < 7:
            continue

        results.append([
            cols[0].get_text(strip=True),
            cols[1].get_text(strip=True),
            cols[2].get_text(strip=True),
            cols[3].get_text(strip=True),
            cols[4].get_text(strip=True),
            cols[5].get_text(strip=True),
            cols[6].get_text(strip=True),
            page
        ])

    return results


# ===============================
# SAVE FUNCTION
# ===============================
def save_to_csv(data):
    file_exists = os.path.isfile(filename)

    headers = [
        "no",
        "provinsi",
        "kab_kota",
        "kecamatan",
        "desa",
        "alamat",
        "nama_sppg",
        "page"
    ]

    with open(filename, mode="a", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)

        if not file_exists:
            writer.writerow(headers)

        writer.writerows(data)


# ===============================
# MAIN
# ===============================
async def main():
    connector = aiohttp.TCPConnector(limit=CONCURRENT_REQUESTS)

    async with aiohttp.ClientSession(connector=connector) as session:

        total_pages = end_page - start_page + 1
        processed = 0
        start_time = time.time()

        for start in range(start_page, end_page + 1, CONCURRENT_REQUESTS):
            end = min(start + CONCURRENT_REQUESTS, end_page + 1)

            tasks = [fetch(session, page) for page in range(start, end)]

            batch_data = []

            for task in asyncio.as_completed(tasks):
                page, html = await task
                parsed = parse_html(page, html)
                batch_data.extend(parsed)

                processed += 1
                print_progress(processed, total_pages, start_time)

            save_to_csv(batch_data)

            await asyncio.sleep(random.uniform(*BATCH_DELAY))

    print("\n\nScraping complete!")


# ===============================
# RUN
# ===============================
if __name__ == "__main__":
    asyncio.run(main())