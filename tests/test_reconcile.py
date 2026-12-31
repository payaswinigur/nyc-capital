import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
from reconcile import run_checks


def files(**changes):
    """Three small files that agree with each other, apart from the changes given."""
    v = {"finish": "2027-01-01", "finish_2": "2027-01-01", "budget": 100, "budget_2": 100, "spent": 10, "pid_2": 1} | changes
    details = pd.DataFrame({"managing_agency": ["DOT"], "reporting_period": [202609], "pid": [v["pid_2"]], "fms_id": ["A"],
                            "agency_project_name": ["Bridge"], "fms_project_name": ["Bridge"], "total_budget": [v["budget"]],
                            "spend_to_date": [v["spent"]], "forecast_completion": [v["finish_2"]]})
    schedule = pd.DataFrame({"managing_agency": ["DOT"], "reporting_period": [202609], "pid": [1],
                             "agency_project_name": ["Bridge"], "completion_date": [v["finish"]],
                             "completion_date_type": ["Forecast"]})
    budget = pd.DataFrame({"managing_agency": ["DOT"], "year_month_reported": [202609], "fms_id": ["A"],
                           "total_budget": [v["budget_2"]]})
    return details, schedule, budget


def checks(**changes):
    return run_checks(*files(**changes))["check"].tolist()


def test_matching_files_raise_nothing():
    assert checks() == []


def test_each_problem_is_caught():
    assert checks(finish_2="2027-02-01") == ["Finish dates differ"]
    assert checks(pid_2=2) == ["Missing from details"]
    assert checks(finish="2026-01-01", finish_2="2026-01-01") == ["Finish date already passed"]
    assert checks(budget_2=150) == ["Budgets differ"]
    assert checks(spent=120) == ["Spent more than budget"]


def test_difference_is_measured():
    found = run_checks(*files(finish_2="2027-02-01"))
    assert found["difference"].iloc[0] == 31
