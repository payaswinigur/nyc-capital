"""Run the SQL summaries, save them as CSV files for Power BI, and build the dashboard."""
import json
import sqlite3
from pathlib import Path

import pandas as pd

DB, OUT, QUERIES = Path("data/capital.db"), Path("data/out"), Path("queries")
LATE_DAYS, BUDGET_GROWTH = 90, 0.10
SMALLEST_GROUP = 20  # smaller groups are too few projects to compare fairly


def run(db, name):
    return pd.read_sql((QUERIES / f"{name}.sql").read_text(), db)


def by_group(projects, budgets, column):
    late = projects.groupby(column).agg(projects=("pid", "size"), late=("days_late", lambda d: (d > LATE_DAYS).mean()),
                                        typical_days=("days_late", "median"))
    cost = budgets.groupby(column).agg(lines=("growth", "size"), over=("growth", lambda g: (g > BUDGET_GROWTH).mean()))
    table = late.join(cost, how="outer").reset_index().rename(columns={column: "name"})
    table.loc[table["projects"].fillna(0) < SMALLEST_GROUP, ["late", "typical_days"]] = None
    table.loc[table["lines"].fillna(0) < SMALLEST_GROUP, "over"] = None
    return json.loads(table.round(4).to_json(orient="records"))


def risk_rows(name, columns):
    df = pd.read_csv(OUT / f"{name}_risk.csv")
    df["chance"] = df["chance"].round(2)
    df["description"] = df["description"].fillna("").str.slice(0, 220)
    return json.loads(df[columns].to_json(orient="values"))


def main():
    with sqlite3.connect(DB) as db:
        projects, budgets, delays = (run(db, n) for n in ("project_summary", "budget_summary", "delays"))
    for name, table in [("project_summary", projects), ("budget_summary", budgets), ("delays", delays)]:
        table.to_csv(OUT / f"{name}.csv", index=False)

    explained = delays[delays["cause_group"] != "No reason given"]
    data = {
        "headline": {
            "projects": len(projects), "late": (projects["days_late"] > LATE_DAYS).mean(),
            "year_late": (projects["days_late"] > 365).mean(), "typical_days": projects["days_late"].median(),
            "lines": len(budgets), "over": (budgets["growth"] > BUDGET_GROWTH).mean(),
            "delays": len(delays), "explained": len(explained) / len(delays)},
        "times_late": projects["times_late"].clip(upper=6).value_counts().sort_index().to_dict(),
        "groups": {c: by_group(projects, budgets, c) for c in ("type", "agency", "borough", "phase")},
        "delays": explained[["type", "cause", "cause_group", "days_moved"]].astype({"days_moved": int}).values.tolist(),
        "late_risk": risk_rows("late", ["name", "agency", "type", "phase", "finish", "last_cause", "chance", "description"]),
        "budget_risk": risk_rows("budget", ["name", "agency", "type", "phase", "budget", "chance", "description"]),
        "model": json.loads((OUT / "results.json").read_text()),
    }
    page = Path("dashboard_template.html").read_text()
    text = json.dumps(data, separators=(",", ":")).replace("NaN", "null").replace("</", "<\\/")
    Path("docs/index.html").write_text(page.replace("/*DATA*/null", text))
    h = data["headline"]
    print(f"{h['projects']:,} projects: {h['late']:.0%} now finish 90+ days later than first forecast, "
          f"{h['year_late']:.0%} over a year later")
    print(f"{h['lines']:,} budgets: {h['over']:.0%} grew by more than 10%")
    print(f"{h['delays']:,} delays since January 2024, {h['explained']:.0%} with a reason:")
    print(explained["cause_group"].value_counts(normalize=True).map("{:.0%}".format).to_string())
    print("Dashboard saved to docs/index.html")


if __name__ == "__main__":
    main()
