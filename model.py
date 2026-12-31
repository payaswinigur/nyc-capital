"""Predict which projects will run late or grow in cost over the next year.

Two questions, asked at each city report (they come out every four months):
  late    will the forecast finish date move back by more than 90 days within a year?
  budget  will the total budget grow by more than 10% within a year?

Every prediction uses only what was known on that report date. To test fairly, the
model learns from older reports whose outcomes were already known, then predicts a
later report it has not seen.
"""
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import brier_score_loss, roc_auc_score

DB, OUT = Path("data/capital.db"), Path("data/out")
AHEAD = 3  # three reports is one year
LATE_DAYS, BUDGET_GROWTH = 90, 0.10
CATEGORIES = ["agency", "phase", "type", "borough"]
LATE_FEATURES = CATEGORIES + ["last_cause", "budget", "spent_share", "days_to_finish", "overdue", "reports_seen",
                              "times_late", "last_move", "total_move", "days_in_phase"]
BUDGET_FEATURES = CATEGORIES + ["budget", "spent_share", "reports_seen", "times_grown", "last_growth", "total_growth",
                                "days_in_phase"]


def load():
    with sqlite3.connect(DB) as db:
        schedule = pd.read_sql("SELECT * FROM schedule", db, parse_dates=["finish", "data_date"])
        budget = pd.read_sql("SELECT * FROM budget WHERE period >= 202305", db)
        project = pd.read_sql("SELECT * FROM project", db, parse_dates=["phase_start"])
    return schedule, budget, project


def number_reports(*tables):
    """Give the reports numbers 0, 1, 2... so 'one year later' is just plus 3."""
    order = {period: i for i, period in enumerate(sorted(tables[0]["period"].unique()))}
    numbered = [table[table["period"].isin(order)] for table in tables]
    return [table.assign(report=table["period"].map(order).astype(int)) for table in numbered]


def report_date(period):
    return pd.to_datetime(period.astype(str) + "01")


def late_table(schedule, project):
    df = schedule.sort_values(["pid", "report"]).copy()
    by = df.groupby("pid")
    moved = df["days_moved"].fillna(0)
    df["reports_seen"] = by.cumcount()
    df["times_late"] = (moved > 0).groupby(df["pid"]).cumsum()
    df["last_move"] = df["days_moved"]
    df["total_move"] = moved.groupby(df["pid"]).cumsum()
    df["last_cause"] = by["cause"].ffill().fillna("None yet")
    df["days_to_finish"] = (df["finish"] - report_date(df["period"])).dt.days
    df["overdue"] = (df["days_to_finish"] < 0).astype(int)

    details = project.dropna(subset=["pid"]).groupby(["report", "pid"]).agg(
        type=("type", "first"), borough=("borough", "first"), description=("description", "first"),
        phase_start=("phase_start", "first"), budget=("total_budget", "sum"), spent=("spend_to_date", "sum"))
    df = df.merge(details, on=["report", "pid"], how="left")
    df["spent_share"] = df["spent"] / df["budget"].where(df["budget"] > 0)
    df["days_in_phase"] = (report_date(df["period"]) - df["phase_start"]).dt.days

    # Outcome: the latest finish date seen within the next year.
    known = df.dropna(subset=["finish"]).set_index(["pid", "report"])["finish"]
    later = pd.concat([known.rename(f"in_{k}").reset_index().assign(report=lambda t, k=k: t["report"] - k)
                       .set_index(["pid", "report"]) for k in range(1, AHEAD + 1)], axis=1)
    df = df.merge(later.reset_index(), on=["pid", "report"], how="left")
    final = df["in_3"].fillna(df["in_2"]).fillna(df["in_1"])
    df["days_late"] = (final - df["finish"]).dt.days
    # A full year must have passed, or recent projects would look less late than they are.
    year_passed = df["report"] <= df["report"].max() - AHEAD
    df["outcome"] = (df["days_late"] > LATE_DAYS).astype(float).where(df["days_late"].notna() & year_passed)
    return df[(df["finished"] == 0) & df["finish"].notna()].reset_index(drop=True)


def budget_table(budget, project):
    key = ["agency", "fms_id"]
    df = budget.sort_values(key + ["report"]).copy()
    df = df[df["budget"] > 0]
    by = df.groupby(key)
    df["last_growth"] = by["budget"].pct_change()
    grew = (df["last_growth"] > 0.01)
    df["times_grown"] = grew.groupby([df["agency"], df["fms_id"]]).cumsum()
    df["reports_seen"] = by.cumcount()
    df["total_growth"] = df["budget"] / df["first_budget"].where(df["first_budget"] > 0) - 1
    df["spent_share"] = df["spent"] / df["budget"]
    details = project.groupby(["report"] + key).agg(
        name=("name", "first"), type=("type", "first"), borough=("borough", "first"), phase=("phase", "first"),
        phase_start=("phase_start", "first"), description=("description", "first"))
    df = df.merge(details, on=["report"] + key, how="inner")
    df["days_in_phase"] = (report_date(df["period"]) - df["phase_start"]).dt.days
    later = df[key + ["report", "budget"]].assign(report=df["report"] - AHEAD).rename(columns={"budget": "later"})
    df = df.merge(later, on=key + ["report"], how="left")
    df["growth"] = df["later"] / df["budget"] - 1
    df["outcome"] = (df["growth"] > BUDGET_GROWTH).astype(float).where(df["growth"].notna())
    return df.reset_index(drop=True)


def prepare(df, features):
    x = df[features].copy()
    for column in x.columns:
        if x[column].dtype == object or str(x[column].dtype).startswith(("string", "str")):
            x[column] = x[column].fillna("Unknown").astype("category")
        else:
            x[column] = x[column].replace([np.inf, -np.inf], np.nan).astype(float)
    return x


def new_model():
    return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=40,
                                          l2_regularization=1.0, categorical_features="from_dtype", random_state=0)


def simple_guess(train, test):
    """The rule to beat: the usual rate for that agency and phase."""
    rates = train.groupby(["agency", "phase"])["outcome"].mean().rename("guess")
    guess = test[["agency", "phase"]].merge(rates.reset_index(), on=["agency", "phase"], how="left")["guess"]
    return guess.fillna(train["outcome"].mean()).to_numpy()


def test_model(df, features):
    """Predict the last three reports whose outcomes are known."""
    x, known = prepare(df, features), df["outcome"].notna()
    last = df.loc[known, "report"].max()
    parts = []
    for report in range(last - 2, last + 1):
        # A year must pass before an outcome is known, so train on reports at least a year older.
        train, test = known & (df["report"] <= report - AHEAD), known & (df["report"] == report)
        model = new_model().fit(x[train], df.loc[train, "outcome"])
        parts.append(pd.DataFrame({"report": report, "actual": df.loc[test, "outcome"].to_numpy(),
                                   "model": model.predict_proba(x[test])[:, 1],
                                   "guess": simple_guess(df[train], df[test])}))
    return pd.concat(parts, ignore_index=True)


def scores(result):
    actual = result["actual"]
    top = result["model"] >= result.groupby("report")["model"].transform(lambda p: p.quantile(0.9))
    top_guess = result["guess"].rank(method="first", ascending=False) <= top.sum()
    bands = pd.cut(result["model"], np.linspace(0, 1, 6), include_lowest=True)
    calibration = result.groupby(bands, observed=True).agg(said=("model", "mean"), happened=("actual", "mean"),
                                                          projects=("actual", "size"))
    return {"tested": len(result), "usual_rate": actual.mean(),
            "auc_model": roc_auc_score(actual, result["model"]), "auc_guess": roc_auc_score(actual, result["guess"]),
            "brier_model": brier_score_loss(actual, result["model"]),
            "brier_guess": brier_score_loss(actual, result["guess"]),
            "auc_by_report": {str(r): roc_auc_score(g["actual"], g["model"]) for r, g in result.groupby("report")},
            "top_tenth_model": actual[top].mean(), "top_tenth_guess": actual[top_guess].mean(),
            "calibration": calibration.round(3).to_dict("records")}


def what_matters(df, features):
    """How much worse the model does when one column is shuffled."""
    x, known = prepare(df, features), df["outcome"].notna()
    last = df.loc[known, "report"].max()
    train, test = known & (df["report"] <= last - AHEAD), known & (df["report"] == last)
    model, actual = new_model().fit(x[train], df.loc[train, "outcome"]), df.loc[test, "outcome"]
    full, rng, drops = roc_auc_score(actual, model.predict_proba(x[test])[:, 1]), np.random.default_rng(0), {}
    for column in features:
        shuffled, losses = x[test].copy(), []
        for _ in range(5):
            order = rng.permutation(len(shuffled))
            shuffled[column] = x.loc[test, column].iloc[order].set_axis(shuffled.index)
            losses.append(full - roc_auc_score(actual, model.predict_proba(shuffled)[:, 1]))
        drops[column] = round(float(np.mean(losses)), 4)
    return dict(sorted(drops.items(), key=lambda item: -item[1]))


def predict_now(df, features):
    x, known, newest = prepare(df, features), df["outcome"].notna(), df["report"] == df["report"].max()
    model = new_model().fit(x[known], df.loc[known, "outcome"])
    return df[newest].assign(chance=model.predict_proba(x[newest])[:, 1]).sort_values("chance", ascending=False)


def main():
    schedule, budget, project = number_reports(*load())
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    for name, table, features in [("late", late_table(schedule, project), LATE_FEATURES),
                                  ("budget", budget_table(budget, project), BUDGET_FEATURES)]:
        results[name] = scores(test_model(table, features)) | {"what_matters": what_matters(table, features)}
        predict_now(table, features).to_csv(OUT / f"{name}_risk.csv", index=False)
        r = results[name]
        print(f"\n{name}: tested on {r['tested']:,} predictions, {r['usual_rate']:.0%} came true")
        print(f"  ranking score (AUC)      {r['auc_model']:.3f}   simple guess {r['auc_guess']:.3f}   coin flip 0.500")
        print(f"  Brier (lower is better)  {r['brier_model']:.3f}   simple guess {r['brier_guess']:.3f}")
        print(f"  riskiest 10% came true   {r['top_tenth_model']:.0%}     simple guess {r['top_tenth_guess']:.0%}")
    (OUT / "results.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
