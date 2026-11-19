
import asyncio
import httpx
import csv
import os

from bs4 import BeautifulSoup
from datetime import datetime, timedelta


# =========================
# CONFIGURATION
# =========================

BASE_URL = "https://kalimatimarket.gov.np/price"
LANG_URL = "https://kalimatimarket.gov.np/lang/en"

START_DATE = "2014-01-01"  # Change your starting date here

CONCURRENCY = 5
MAX_RETRIES = 3

CHECKPOINT_FILE = "completed_dates.txt"
OUTPUT_FILE = "vegetables.csv"


# =========================
# DATE GENERATOR
# =========================

def generate_dates():

    start_dt = datetime.strptime(START_DATE, "%Y-%m-%d")
    end_dt = datetime.today()

    while start_dt <= end_dt:

        yield start_dt.strftime("%Y-%m-%d")

        start_dt += timedelta(days=1)


# =========================
# CHECKPOINT SYSTEM
# =========================

def load_checkpoint():

    if not os.path.exists(CHECKPOINT_FILE):
        return set()

    with open(CHECKPOINT_FILE, "r") as f:

        return set(
            line.strip()
            for line in f
            if line.strip()
        )


def save_checkpoint(date):

    with open(CHECKPOINT_FILE, "a") as f:

        f.write(date + "\n")


# =========================
# INITIALIZE CLIENT
# =========================

async def init():

    client = httpx.AsyncClient(

        headers={
            "User-Agent": "Mozilla/5.0"
        },

        timeout=30,

        follow_redirects=True,

        limits=httpx.Limits(
            max_connections=CONCURRENCY,
            max_keepalive_connections=CONCURRENCY
        )
    )

    try:

        # Switch website to English
        response = await client.get(LANG_URL)
        response.raise_for_status()

        # Get CSRF token
        response = await client.get(BASE_URL)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        token_input = soup.find(
            "input",
            {"name": "_token"}
        )

        if not token_input or not token_input.get("value"):
            raise RuntimeError("CSRF token not found.")

        csrf = token_input["value"]

        return client, csrf

    except Exception:

        await client.aclose()
        raise


# =========================
# FETCH ONE DAY
# =========================

async def fetch_day(client, csrf, date, sem):

    async with sem:

        for attempt in range(1, MAX_RETRIES + 1):

            try:

                payload = {
                    "_token": csrf,
                    "datePricing": date
                }

                response = await client.post(
                    BASE_URL,
                    data=payload
                )

                response.raise_for_status()

                soup = BeautifulSoup(
                    response.text,
                    "html.parser"
                )

                table = soup.find(
                    "table",
                    {"id": "commodityPriceParticular"}
                )

                if table is None:

                    raise ValueError(
                        "Price table not found."
                    )

                rows = []

                for tr in table.find_all("tr")[1:]:

                    cols = [
                        c.get_text(strip=True)
                        for c in tr.find_all("td")
                    ]

                    if len(cols) >= 5:

                        rows.append([
                            date,
                            cols[0],
                            cols[1],
                            cols[2],
                            cols[3],
                            cols[4]
                        ])

                return date, rows, True, None

            except Exception as e:

                if attempt < MAX_RETRIES:

                    await asyncio.sleep(attempt * 2)

                else:

                    return date, [], False, str(e)


# =========================
# CSV WRITER
# =========================

def write_rows(rows):

    file_exists = (
        os.path.exists(OUTPUT_FILE)
        and os.path.getsize(OUTPUT_FILE) > 0
    )

    with open(
        OUTPUT_FILE,
        "a",
        newline="",
        encoding="utf-8"
    ) as f:

        writer = csv.writer(f)

        if not file_exists:

            writer.writerow([
                "Date",
                "Commodity",
                "Unit",
                "MinPrice",
                "MaxPrice",
                "AvgPrice"
            ])

        writer.writerows(rows)


# =========================
# SORT CSV
# =========================

def sort_csv():

    if not os.path.exists(OUTPUT_FILE):
        return

    with open(
        OUTPUT_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        reader = csv.reader(f)

        header = next(reader, None)

        if header is None:
            return

        rows = list(reader)

    rows.sort(
        key=lambda row: row[0]
    )

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8"
    ) as f:

        writer = csv.writer(f)

        writer.writerow(header)
        writer.writerows(rows)

    print("CSV sorted by date (ascending).")


# =========================
# MAIN PIPELINE
# =========================

async def main():

    print("Initializing scraper...")

    client, csrf = await init()

    try:

        sem = asyncio.Semaphore(CONCURRENCY)

        dates = list(generate_dates())

        completed_dates = load_checkpoint()

        remaining_dates = [
            date for date in dates
            if date not in completed_dates
        ]

        print("Start date:", START_DATE)
        print("Total dates:", len(dates))
        print("Already completed:", len(completed_dates))
        print("Remaining:", len(remaining_dates))

        if not remaining_dates:

            print("All dates already scraped.")

            sort_csv()
            return

        tasks = [
            fetch_day(client, csrf, date, sem)
            for date in remaining_dates
        ]

        completed = 0
        failed_dates = []

        for task in asyncio.as_completed(tasks):

            date, rows, success, error = await task

            if success:

                if rows:
                    write_rows(rows)

                save_checkpoint(date)

                completed += 1

            else:

                failed_dates.append(date)

                print(
                    f"[FAILED] {date}: {error}"
                )

            processed = completed + len(failed_dates)

            if processed % 50 == 0:

                print(
                    f"Progress: {processed}/{len(remaining_dates)}"
                    f" | Successful: {completed}"
                    f" | Failed: {len(failed_dates)}"
                )

        # Sort data after scraping
        sort_csv()

        print("\n========== SUMMARY ==========")

        print("Successfully scraped:", completed)
        print("Failed dates:", len(failed_dates))

        if failed_dates:

            print("\nFailed dates:")

            for date in failed_dates:
                print(date)

        print("\nOutput file:", OUTPUT_FILE)

    finally:

        await client.aclose()


# =========================
# ENTRY POINT
# =========================

if __name__ == "__main__":

    asyncio.run(main())
