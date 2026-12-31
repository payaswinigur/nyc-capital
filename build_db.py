"""Clean the raw files and save them as a SQLite database.

Tables
  schedule  one row per project per report, with how far its finish date moved
  budget    one row per budget line per report, with how far its budget moved
  project   the latest details for each project
"""
import sqlite3
from pathlib import Path

import pandas as pd

from labels import cause, project_type

RAW, DB = Path("data/raw"), Path("data/capital.db")
PHASES = {"construction": "Construction", "construction procurement": "Procurement", "design": "Design",
          "pre-design": "Pre-design", "close-out": "Close-out", "closed": "Close-out"}


def clean_date(column):
    """Read dates, dropping typos such as the year 3026."""
    dates = pd.to_datetime(column.astype("string").str[:10], errors="coerce")
    return dates.where(dates.dt.year.between(1990, 2060))


def clean_phase(column):
    return column.astype("string").str.strip("() ").str.lower().map(PHASES).fillna("Other")


def make_schedule(raw):
    df = raw.sort_values(["pid", "reporting_period"]).copy()
    df["finish"] = clean_date(df["completion_date"])
    df["data_date"] = clean_date(df["data_date"])
    df["finished"] = (df["completion_date_type"] == "Actual").astype(int)
    df["phase"] = clean_phase(df["current_phase"])
    before = df.groupby("pid")
    df["days_moved"] = (df["finish"] - before["finish"].shift()).dt.days
    df["prior_phase"] = before["phase"].shift()
    labels = df["reason_for_forecast_completion_change"].map(cause)
    late = df["days_moved"] > 0
    df["cause"] = [label[0] if is_late else None for label, is_late in zip(labels, late)]
    df["cause_group"] = [label[1] if is_late else None for label, is_late in zip(labels, late)]
    df = df.rename(columns={"managing_agency": "agency", "agency_project_name": "name", "reporting_period": "period"})
    return df[["period", "pid", "agency", "name", "phase", "prior_phase", "finish", "finished", "data_date",
               "days_moved", "cause", "cause_group"]]


def make_budget(raw):
    key = ["managing_agency", "fms_id"]
    df = raw.drop_duplicates(key + ["year_month_reported"], keep="last").sort_values(key + ["year_month_reported"])
    df = df.rename(columns={"managing_agency": "agency", "year_month_reported": "period", "total_budget": "budget",
                            "spend_to_date": "spent"})
    group = df.groupby(["agency", "fms_id"])["budget"]
    df["first_budget"] = group.transform("first")  # the city treats the earliest record as the original budget
    df["dollars_moved"] = group.diff()
    return df[["period", "agency", "fms_id", "budget", "spent", "first_budget", "dollars_moved"]]


def make_details(raw):
    df = raw.rename(columns={"reporting_period": "period", "managing_agency": "agency"}).copy()
    df["type"] = [project_type(c, a) for c, a in zip(df["ten_year_plan_category"], df["agency"])]
    df["phase_start"] = clean_date(df["current_phase_start"])
    df["phase"] = clean_phase(df["current_phase"])
    df["description"] = df["agency_project_description"].where(df["agency_project_description"] != "<blank>")
    df["name"] = df["agency_project_name"].fillna(df["fms_project_name"])
    return df[["period", "agency", "pid", "fms_id", "name", "description", "type", "borough", "phase", "phase_start",
               "total_budget", "spend_to_date"]]


def main():
    read = lambda name: pd.read_csv(RAW / f"{name}.csv", low_memory=False)
    tables = {"schedule": make_schedule(read("schedule_history")), "budget": make_budget(read("budget_history")),
              "project": make_details(read("project_details"))}
    DB.unlink(missing_ok=True)
    with sqlite3.connect(DB) as db:
        for name, table in tables.items():
            table.to_sql(name, db, index=False)
            print(f"{name}: {len(table):,} rows")
        db.execute("CREATE INDEX schedule_pid ON schedule(pid, period)")
        db.execute("CREATE INDEX project_pid ON project(pid, period)")
        db.execute("CREATE INDEX budget_id ON budget(agency, fms_id, period)")


if __name__ == "__main__":
    main()
