
import csv
import os

from datetime import datetime, timedelta


# =========================
# CONFIGURATION
# =========================

INPUT_FILE = "vegetables.csv"
OUTPUT_FILE = "missingdates.csv"

START_DATE = "2014-01-01"


# =========================
# GENERATE EXPECTED DATES
# =========================

def generate_dates():

    start = datetime.strptime(START_DATE, "%Y-%m-%d").date()
    end = datetime.today().date()

    dates = set()

    current = start

    while current <= end:

        dates.add(current.strftime("%Y-%m-%d"))

        current += timedelta(days=1)

    return dates


# =========================
# READ CSV DATES
# =========================

def get_existing_dates():

    existing_dates = set()

    if not os.path.exists(INPUT_FILE):

        raise FileNotFoundError(
            f"{INPUT_FILE} not found."
        )

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        reader = csv.DictReader(f)

        if not reader.fieldnames or "Date" not in reader.fieldnames:
            raise ValueError("CSV must contain a 'Date' column.")

        for row in reader:

            date = row["Date"].strip()

            try:

                parsed_date = datetime.strptime(
                    date,
                    "%Y-%m-%d"
                ).date()

                existing_dates.add(
                    parsed_date.strftime("%Y-%m-%d")
                )

            except ValueError:

                print(f"Invalid date found: {date}")

    return existing_dates


# =========================
# FIND MISSING DATES
# =========================

def find_missing_dates():

    expected_dates = generate_dates()

    existing_dates = get_existing_dates()

    missing_dates = sorted(
        expected_dates - existing_dates
    )

    return missing_dates


# =========================
# SAVE MISSING DATES
# =========================

def save_missing_dates(missing_dates):

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8"
    ) as f:

        writer = csv.writer(f)

        writer.writerow(["MissingDate"])

        for date in missing_dates:

            writer.writerow([date])


# =========================
# MAIN
# =========================

def main():

    print("Checking CSV for missing dates...\n")

    missing_dates = find_missing_dates()

    save_missing_dates(missing_dates)

    print("Total missing dates:", len(missing_dates))

    if missing_dates:

        print("\nMissing dates:")

        for date in missing_dates:
            print(date)

    else:

        print("\nNo missing dates found!")

    print(f"\nResults saved to: {OUTPUT_FILE}")


if __name__ == "__main__":

    main()
