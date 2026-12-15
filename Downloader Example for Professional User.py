"""Export recent SARIG Catalogue activity metadata to a CSV file."""

# Author: Alex Zou

from pathlib import Path

import pandas as pd
import requests


ACTIVITY_URL = (
    "https://catalog.sarig.sa.gov.au/api/3/action/"
    "recently_changed_packages_activity_list"
)
OUTPUT = Path("datafolder") / "sarig_recently_changed_packages_activity.csv"


def main():
    response = requests.get(
        ACTIVITY_URL,
        headers={"User-Agent": "SARIG-CKAN-Example/1.0"},
        timeout=(5, 30),
    )
    response.raise_for_status()
    payload = response.json()
    if not payload["success"]:
        raise RuntimeError(f"CKAN activity request failed: {payload.get('error')}")

    activities = payload["result"]
    if not isinstance(activities, list):
        raise ValueError("Expected a list of CKAN activity records")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(activities).to_csv(OUTPUT, index=False)
    print(f"Exported {len(activities)} activity records to {OUTPUT}")


if __name__ == "__main__":
    main()
