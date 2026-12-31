"""Download the three NYC Open Data files this project uses."""
from pathlib import Path

import requests

RAW = Path("data/raw")
SOURCES = {
    "schedule_history": "95tx-snak",  # forecast finish date of each project, every report
    "budget_history": "qj5n-h5qp",    # total budget of each budget line, every report
    "project_details": "fb86-vt7u",   # phase, borough, category, description
}


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, dataset in SOURCES.items():
        url = f"https://data.cityofnewyork.us/resource/{dataset}.csv"
        reply = requests.get(url, params={"$limit": 500000, "$order": ":id"}, timeout=300)
        reply.raise_for_status()
        (RAW / f"{name}.csv").write_bytes(reply.content)
        print(f"{name}: {len(reply.content) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
