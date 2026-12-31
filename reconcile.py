"""Check the city's three files against each other and list everything that disagrees.

The files come from different systems: schedules from each agency, budgets from the
city's finance system. The same project should match in all of them. This saves every
mismatch to data/out/discrepancies.csv so a person can review it.
"""
from pathlib import Path

import pandas as pd

from build_db import clean_date

RAW, OUT = Path("data/raw"), Path("data/out")
COLUMNS = ["check", "period", "agency", "project", "file_1", "file_2", "difference"]


def report(name, rows, file_1, file_2, difference=None):
    """Put one check's problem rows into the shared layout."""
    table = pd.DataFrame({"check": name, "period": rows["period"], "agency": rows["agency"],
                          "project": rows["project"], "file_1": rows[file_1].astype(str),
                          "file_2": rows[file_2].astype(str)})
    table["difference"] = difference
    return table[COLUMNS]


def finish_dates(details, schedule):
    """The same project has two different finish dates."""
    left = details.dropna(subset=["pid"]).drop_duplicates(["pid", "period"])[["pid", "period", "forecast_completion"]]
    both = schedule.merge(left, on=["pid", "period"])
    both["a"], both["b"] = clean_date(both["completion_date"]), clean_date(both["forecast_completion"])
    both["days"] = (both["b"] - both["a"]).dt.days
    bad = both[both["days"].notna() & (both["days"] != 0)]
    return report("Finish dates differ", bad, "a", "b", bad["days"])


def missing_details(details, schedule):
    """A project has a schedule but no entry in the details file."""
    known = details[["pid", "period"]].dropna().drop_duplicates()
    joined = schedule.merge(known, on=["pid", "period"], how="left", indicator=True)
    bad = joined[joined["_merge"] == "left_only"].assign(a="in schedule file", b="missing from details file")
    return report("Missing from details", bad, "a", "b")


def overdue(schedule):
    """The finish date has passed, but the project isn't marked as finished."""
    published = pd.to_datetime(schedule["period"].astype(int).astype(str) + "01")
    df = schedule.assign(a=clean_date(schedule["completion_date"]), b="still a forecast")
    df["days"] = (published - df["a"]).dt.days
    bad = df[(df["days"] > 0) & (df["completion_date_type"] == "Forecast")]
    return report("Finish date already passed", bad, "a", "b", bad["days"])


def budgets(details, budget):
    """The details file and the finance history show different budgets."""
    key = ["agency", "fms_id", "period"]
    one = details.drop_duplicates(key)[key + ["project", "total_budget"]]
    both = one.merge(budget.drop_duplicates(key, keep="last")[key + ["total_budget"]], on=key, suffixes=("_a", "_b"))
    bad = both[both["total_budget_a"] != both["total_budget_b"]]
    return report("Budgets differ", bad, "total_budget_a", "total_budget_b", bad["total_budget_b"] - bad["total_budget_a"])


def overspent(details):
    """More has been paid out than the total budget."""
    one = details.drop_duplicates(["agency", "fms_id", "period"])
    bad = one[(one["total_budget"] > 0) & (one["spend_to_date"] > one["total_budget"])]
    return report("Spent more than budget", bad, "total_budget", "spend_to_date", bad["spend_to_date"] - bad["total_budget"])


def run_checks(details, schedule, budget):
    details = details.rename(columns={"managing_agency": "agency", "reporting_period": "period"})
    details = details.assign(project=details["agency_project_name"].fillna(details["fms_project_name"]))
    schedule = schedule.rename(columns={"managing_agency": "agency", "reporting_period": "period",
                                        "agency_project_name": "project"})
    budget = budget.rename(columns={"managing_agency": "agency", "year_month_reported": "period"})
    return pd.concat([finish_dates(details, schedule), missing_details(details, schedule), overdue(schedule),
                      budgets(details, budget), overspent(details)], ignore_index=True)


def main():
    read = lambda name: pd.read_csv(RAW / f"{name}.csv", low_memory=False)
    found = run_checks(read("project_details"), read("schedule_history"), read("budget_history"))
    OUT.mkdir(parents=True, exist_ok=True)
    found.to_csv(OUT / "discrepancies.csv", index=False)
    newest = found["period"].max()
    print(f"{len(found):,} discrepancies in all reports. By check (newest report in the second column):")
    print(pd.DataFrame({"all": found["check"].value_counts(),
                        str(newest): found[found["period"] == newest]["check"].value_counts()}).fillna(0).astype(int))


if __name__ == "__main__":
    main()
